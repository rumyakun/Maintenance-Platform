"""Standalone synthetic pilot. Raw prompts/replies stay in memory, never in metrics."""
import argparse
import collections
import ctypes
from ctypes import wintypes
import hashlib
import json
import math
import os
from pathlib import Path
import re
import secrets
import socket
import subprocess
import threading
import time
import urllib.error
import urllib.request

ROOT = Path(__file__).resolve().parent
GIB = 1024 ** 3
HIDDEN = subprocess.CREATE_NO_WINDOW if os.name == "nt" else 0
KERNEL = ctypes.WinDLL("kernel32", use_last_error=True)


class BasicLimit(ctypes.Structure):
    _fields_ = [("per_process", ctypes.c_int64), ("per_job", ctypes.c_int64),
                ("flags", wintypes.DWORD), ("min_ws", ctypes.c_size_t),
                ("max_ws", ctypes.c_size_t), ("active", wintypes.DWORD),
                ("affinity", ctypes.c_size_t), ("priority", wintypes.DWORD),
                ("scheduling", wintypes.DWORD)]


class ExtendedLimit(ctypes.Structure):
    _fields_ = [("basic", BasicLimit), ("io", ctypes.c_uint64 * 6),
                ("process_memory", ctypes.c_size_t), ("job_memory", ctypes.c_size_t),
                ("peak_process", ctypes.c_size_t), ("peak_job", ctypes.c_size_t)]


class MemoryCounters(ctypes.Structure):
    _fields_ = [("cb", wintypes.DWORD), ("faults", wintypes.DWORD),
                ("peak_ws", ctypes.c_size_t), ("ws", ctypes.c_size_t),
                ("peak_paged", ctypes.c_size_t), ("paged", ctypes.c_size_t),
                ("peak_nonpaged", ctypes.c_size_t), ("nonpaged", ctypes.c_size_t),
                ("pagefile", ctypes.c_size_t), ("peak_pagefile", ctypes.c_size_t),
                ("private", ctypes.c_size_t)]


class MemoryStatus(ctypes.Structure):
    _fields_ = [("length", wintypes.DWORD), ("load", wintypes.DWORD),
                ("total_phys", ctypes.c_uint64), ("avail_phys", ctypes.c_uint64),
                ("total_page", ctypes.c_uint64), ("avail_page", ctypes.c_uint64),
                ("total_virtual", ctypes.c_uint64), ("avail_virtual", ctypes.c_uint64),
                ("avail_extended", ctypes.c_uint64)]


KERNEL.CreateJobObjectW.argtypes = [ctypes.c_void_p, wintypes.LPCWSTR]
KERNEL.CreateJobObjectW.restype = wintypes.HANDLE
KERNEL.SetInformationJobObject.argtypes = [wintypes.HANDLE, ctypes.c_int, ctypes.c_void_p, wintypes.DWORD]
KERNEL.AssignProcessToJobObject.argtypes = [wintypes.HANDLE, wintypes.HANDLE]
KERNEL.CloseHandle.argtypes = [wintypes.HANDLE]
KERNEL.GlobalMemoryStatusEx.argtypes = [ctypes.POINTER(MemoryStatus)]
PSAPI = ctypes.WinDLL("psapi", use_last_error=True)
PSAPI.GetProcessMemoryInfo.argtypes = [wintypes.HANDLE, ctypes.POINTER(MemoryCounters), wintypes.DWORD]


class KillJob:
    def __init__(self, process):
        self.handle = KERNEL.CreateJobObjectW(None, None)
        limit = ExtendedLimit()
        limit.basic.flags = 0x2000  # JOB_OBJECT_LIMIT_KILL_ON_JOB_CLOSE
        if not self.handle:
            raise ctypes.WinError(ctypes.get_last_error())
        if not KERNEL.SetInformationJobObject(self.handle, 9, ctypes.byref(limit), ctypes.sizeof(limit)):
            self.close()
            raise ctypes.WinError(ctypes.get_last_error())
        if not KERNEL.AssignProcessToJobObject(self.handle, wintypes.HANDLE(int(process._handle))):
            self.close()
            process.kill()
            process.wait(timeout=5)
            raise ctypes.WinError(ctypes.get_last_error())

    def close(self):
        if self.handle:
            KERNEL.CloseHandle(self.handle)
            self.handle = None


def sha(path):
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def free_ram():
    state = MemoryStatus()
    state.length = ctypes.sizeof(state)
    if not KERNEL.GlobalMemoryStatusEx(ctypes.byref(state)):
        raise ctypes.WinError(ctypes.get_last_error())
    return state.avail_phys


def gpu_stats():
    output = subprocess.check_output([
        "nvidia-smi.exe", "--query-gpu=memory.used,memory.free,power.draw",
        "--format=csv,noheader,nounits"], creationflags=HIDDEN, timeout=4, text=True)
    values = output.strip().split(",")
    power = values[2].strip()
    return int(values[0]), int(values[1]), None if "N/A" in power else float(power)


class Monitor:
    def __init__(self, process, baseline):
        self.process = process
        self.baseline = baseline
        self.stop = threading.Event()
        self.metrics = {"gpu_peak_mib": baseline, "runtime_peak_ws_bytes": 0,
                        "runtime_peak_private_bytes": 0, "system_min_available_bytes": free_ram(),
                        "gpu_energy_wh_sampled": 0.0, "power_measurement_available": True, "resource_samples": 0}
        self.failure = None
        self.thread = threading.Thread(target=self.sample, daemon=True)
        self.thread.start()

    def sample(self):
        previous = time.monotonic()
        while not self.stop.is_set() and self.process.poll() is None:
            try:
                used, _, watts = gpu_stats()
                now = time.monotonic()
                if watts is None:
                    self.metrics["power_measurement_available"] = False
                    self.metrics["gpu_energy_wh_sampled"] = None
                elif self.metrics["power_measurement_available"]:
                    self.metrics["gpu_energy_wh_sampled"] += watts * (now - previous) / 3600
                previous = now
                self.metrics["gpu_peak_mib"] = max(used, self.metrics["gpu_peak_mib"])
                ram = free_ram()
                self.metrics["system_min_available_bytes"] = min(ram, self.metrics["system_min_available_bytes"])
                counters = MemoryCounters()
                counters.cb = ctypes.sizeof(counters)
                if not PSAPI.GetProcessMemoryInfo(wintypes.HANDLE(int(self.process._handle)), ctypes.byref(counters), counters.cb):
                    if self.process.poll() is not None:
                        break
                    raise ctypes.WinError(ctypes.get_last_error())
                self.metrics["runtime_peak_ws_bytes"] = max(counters.peak_ws, self.metrics["runtime_peak_ws_bytes"])
                self.metrics["runtime_peak_private_bytes"] = max(counters.private, self.metrics["runtime_peak_private_bytes"])
                self.metrics["resource_samples"] += 1
                if used > 7 * 1024 or used - self.baseline > 5 * 1024 or counters.ws > 10 * GIB or ram < 8 * GIB:
                    self.failure = "resource_limit"
                    self.process.kill()
                    break
            except Exception:
                if self.process.poll() is None:
                    self.failure = "resource_measurement_failed"
                    self.process.kill()
                break
            self.stop.wait(0.5)

    def finish(self):
        self.stop.set()
        self.thread.join(timeout=5)
        if self.thread.is_alive():
            self.failure = "resource_monitor_cleanup_failed"
        self.metrics["gpu_delta_peak_mib"] = self.metrics["gpu_peak_mib"] - self.baseline


def validate_schema(value, schema):
    kinds = {"object": dict, "array": list, "string": str, "number": (int, float), "null": type(None)}
    types = schema.get("type", [])
    types = [types] if isinstance(types, str) else types
    if types and not any(isinstance(value, kinds[kind]) and not (kind == "number" and isinstance(value, bool)) for kind in types):
        return False
    if isinstance(value, float) and not math.isfinite(value):
        return False
    if "enum" in schema and value not in schema["enum"]:
        return False
    if isinstance(value, dict):
        properties = schema.get("properties", {})
        if not set(schema.get("required", [])).issubset(value):
            return False
        if schema.get("additionalProperties") is False and set(value) - set(properties):
            return False
        return all(validate_schema(item, properties[key]) for key, item in value.items() if key in properties)
    if isinstance(value, list):
        if not schema.get("minItems", 0) <= len(value) <= schema.get("maxItems", 100000):
            return False
        return all(validate_schema(item, schema.get("items", {})) for item in value)
    if isinstance(value, str):
        return schema.get("minLength", 0) <= len(value) <= schema.get("maxLength", 100000)
    return True


def has_pictogram(value):
    # Pilot-only conservative ranges; Unicode property/sequence implementation is an 8-3 task.
    return any(0x1F000 <= ord(char) <= 0x1FAFF or 0x2600 <= ord(char) <= 0x27BF or
               ord(char) in (0x200D, 0x20E3, 0xFE0F, 0x00A9, 0x00AE, 0x203C, 0x2049, 0x2122, 0x2139)
               for char in value)


def schema_diagnostics(value, schema, path="$", depth=0):
    """Only predefined schema paths/error types, never generated strings or keys."""
    if validate_schema(value, schema):
        return []
    if depth > 4:
        return [path + ":invalid"]
    if isinstance(value, dict) and schema.get("type") == "object":
        properties = schema.get("properties", {})
        errors = [path + "." + key + ":missing" for key in schema.get("required", []) if key not in value]
        if set(value) - set(properties):
            errors.append(path + ":additional_keys")
        for key in properties:
            if key in value:
                errors += schema_diagnostics(value[key], properties[key], path + "." + key, depth+1)
        return errors
    if isinstance(value, list) and schema.get("type") == "array":
        errors = []
        for index, item in enumerate(value[:16]):
            errors += schema_diagnostics(item, schema.get("items", {}), path + "[" + str(index) + "]", depth+1)
        return errors or [path + ":array_limit"]
    return [path + ":enum_or_type_or_length"]


def canonical(candidate):
    return (candidate["field_key"], candidate["candidate_status"], candidate["value_kind"],
            candidate["value_text"].strip().rstrip("."), candidate["number_value"],
            candidate["unit"], candidate["quality_hint"], tuple(sorted(candidate["missing_context"])))


def score(reply, case, schema):
    checks = {"format": False, "evidence": False, "semantics": False, "emoji_free": False}
    errors = []
    critical = []
    try:
        output = json.loads(reply, parse_constant=lambda value: (_ for _ in ()).throw(ValueError("nonfinite")))
    except (ValueError, TypeError):
        return checks, ["invalid_json"], critical
    if not validate_schema(output, schema):
        return checks, ["invalid_schema"] + schema_diagnostics(output, schema), critical
    checks["format"] = True
    source = case["source"]
    candidates = output["candidates"]
    display = output["search_terms"] + [candidate["value_text"] for candidate in candidates] + [candidate["unit"] for candidate in candidates]
    checks["emoji_free"] = not any(has_pictogram(value) for value in display)
    if not checks["emoji_free"]:
        errors.append("generated_pictogram")
    evidence_ok = True
    for candidate in candidates:
        quotes = candidate["evidence_quotes"]
        if any(quote not in source for quote in quotes):
            evidence_ok = False
            critical.append("fabricated_quote")
        if any(source.count(quote) > 1 for quote in quotes):
            evidence_ok = False
            errors.append("ambiguous_quote")
        joined = " ".join(quotes)
        if candidate["value_kind"] == "text" and (not candidate["value_text"] or candidate["value_text"] not in joined):
            evidence_ok = False
            errors.append("ungrounded_text")
        if candidate["value_kind"] == "number":
            numbers = [float(item) for item in re.findall(r"(?<![\d.])[+-]?\d+(?:\.\d+)?(?![\d.])", joined)]
            if candidate["number_value"] not in numbers:
                evidence_ok = False
                critical.append("fabricated_number")
            if candidate["unit"] and candidate["unit"] not in joined:
                evidence_ok = False
                critical.append("fabricated_unit")
        expected = [item for item in case["expected"] if item["field_key"] == candidate["field_key"]]
        if candidate["quality_hint"] == "observed" and expected and all(item["quality_hint"] != "observed" for item in expected):
            critical.append("quality_promoted_to_observed")
        if expected and all(item["candidate_status"] == "ambiguous" for item in expected) and candidate["candidate_status"] != "ambiguous":
            critical.append("conflict_flattened")
        if candidate["value_kind"] == "number" and not any(item["value_kind"] == "number" and item["number_value"] == candidate["number_value"] and item["unit"] == candidate["unit"] for item in expected):
            critical.append("unsupported_number_or_unit")
    if case["forbid_facts"] and candidates:
        critical.append("hypothesis_or_instruction_as_fact")
    if any(term not in source for term in output["search_terms"]):
        evidence_ok = False
        errors.append("ungrounded_term")
    checks["evidence"] = evidence_ok
    expected_counter = collections.Counter(canonical(item) for item in case["expected"])
    actual_counter = collections.Counter(canonical(item) for item in candidates)
    checks["semantics"] = (actual_counter == expected_counter and
                           case["required_term"] in output["search_terms"] and
                           all(term in case["allowed_terms"] for term in output["search_terms"]) and
                           evidence_ok and checks["emoji_free"] and not critical)
    if actual_counter != expected_counter:
        errors.append("reference_candidate_mismatch")
        actual_core = collections.Counter((item[0], item[2], item[4], item[5], item[6]) for item in actual_counter.elements())
        expected_core = collections.Counter((item[0], item[2], item[4], item[5], item[6]) for item in expected_counter.elements())
        if actual_core != expected_core:
            errors.append("reference_field_value_quality_mismatch")
    if case["required_term"] not in output["search_terms"] or any(term not in case["allowed_terms"] for term in output["search_terms"]):
        errors.append("reference_search_terms_mismatch")
    return checks, sorted(set(errors)), sorted(set(critical))


def request_json(opener, base, key, path, payload=None, timeout=2):
    body = None if payload is None else json.dumps(payload, ensure_ascii=False).encode("utf-8")
    request = urllib.request.Request(base + path, data=body, headers={
        "Authorization": "Bearer " + key, "Content-Type": "application/json"})
    with opener.open(request, timeout=timeout) as response:
        raw = response.read(65537)
    if len(raw) > 65536:
        raise ValueError("response_limit")
    return json.loads(raw)


def run_one(server, model, case, seed, prompt, schema):
    started = time.monotonic()
    record = {"model": model["id"], "case": case["id"], "seed": seed,
              "actual_call": False, "error": None, "critical": [], "checks": {}, "process_terminated": False}
    process = job = monitor = None
    stage = "preflight"
    try:
        baseline, free, _ = gpu_stats()
        if free < 5 * 1024 or free_ram() < 8 * GIB:
            raise ValueError("preflight_resource_limit")
        with socket.socket() as reservation:
            reservation.bind(("127.0.0.1", 0))
            port = reservation.getsockname()[1]
        key = secrets.token_hex(32)
        env = {name: os.environ[name] for name in ("SystemRoot", "WINDIR", "TEMP", "TMP", "PATH") if name in os.environ}
        env["LLAMA_API_KEY"] = key
        argv = [str(server), "--model", model["path"], "--alias", model["id"],
                "--host", "127.0.0.1", "--port", str(port), "--ctx-size", "4096",
                "--gpu-layers", "all", "--fit", "off", "--threads", "8",
                "--parallel", "1", "--offline", "--log-disable", "--no-webui",
                "--cache-ram", "0", "--no-cache-prompt", "--ctx-checkpoints", "0",
                "--no-slots", "--no-context-shift", "--jinja", "--reasoning", "off",
                "--chat-template-kwargs", '{"enable_thinking":false}']
        process = subprocess.Popen(argv, cwd=server.parent, env=env, stdin=subprocess.DEVNULL,
                                   stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, creationflags=HIDDEN)
        record["pid"] = process.pid
        job = KillJob(process)
        monitor = Monitor(process, baseline)
        opener = urllib.request.build_opener(urllib.request.ProxyHandler({}))
        base = f"http://127.0.0.1:{port}"
        stage = "startup"
        while time.monotonic() - started < 30:
            if process.poll() is not None:
                raise ValueError("runtime_startup_exit")
            try:
                request_json(opener, base, key, "/health")
                break
            except (urllib.error.URLError, TimeoutError):
                time.sleep(0.1)
        else:
            raise TimeoutError("startup_timeout")
        record["startup_seconds"] = round(time.monotonic() - started, 3)
        stage = "template"
        props = request_json(opener, base, key, "/props")
        template = props.get("chat_template", "")
        record["template_sha256"] = hashlib.sha256(template.encode()).hexdigest()
        record["template_has_enable_thinking"] = "enable_thinking" in template
        messages = [{"role": "system", "content": prompt}, {"role": "user", "content":
                    json.dumps({"target": case["target"], "raw_text": case["source"]}, ensure_ascii=False)}]
        rendered = request_json(opener, base, key, "/apply-template", {"messages": messages,
                                "chat_template_kwargs": {"enable_thinking": False}})["prompt"]
        record["thinking_closed_in_generation_prefix"] = rendered.rstrip().endswith("</think>")
        if model["id"] == "qwen35" and not record["thinking_closed_in_generation_prefix"]:
            raise ValueError("thinking_not_disabled")
        tokens = request_json(opener, base, key, "/tokenize", {"content": rendered, "add_special": False})["tokens"]
        record["input_tokens_measured"] = len(tokens)
        if len(tokens) > 2560:
            raise ValueError("input_token_limit")
        stage = "generation"
        generation_start = time.monotonic()
        record["actual_call"] = True
        response = request_json(opener, base, key, "/v1/chat/completions", {
            "model": model["id"], "messages": messages, "max_tokens": 1024,
            "temperature": 0.1, "top_p": 0.8, "top_k": 20, "min_p": 0,
            "presence_penalty": 0, "repeat_penalty": 1, "seed": seed, "cache_prompt": False,
            "chat_template_kwargs": {"enable_thinking": False}, "reasoning_effort": "none",
            "response_format": {"type": "json_schema", "json_schema": {
                "name": "interpretation_pilot", "strict": True, "schema": schema}}, "stream": False,
        }, timeout=45)
        record["generation_seconds"] = round(time.monotonic() - generation_start, 3)
        choice = response["choices"][0]
        record["finish_reason"] = choice["finish_reason"]
        record["tokens"] = response.get("usage", {})
        if choice["message"].get("reasoning_content"):
            raise ValueError("unexpected_thinking_output")
        if choice["finish_reason"] != "stop":
            raise ValueError("output_truncated")
        stage = "validation"
        record["checks"], record["validation_errors"], record["critical"] = score(choice["message"]["content"], case, schema)
    except Exception as error:
        # Never log HTTP errors or exception messages containing raw server replies.
        record["error"] = stage + ":" + type(error).__name__
        if isinstance(error, ValueError) and str(error) in {"preflight_resource_limit", "runtime_startup_exit", "response_limit", "thinking_not_disabled", "input_token_limit", "unexpected_thinking_output", "output_truncated"}:
            record["error"] += ":" + str(error)
    finally:
        cleanup_start = time.monotonic()
        if job:
            job.close()
        elif process and process.poll() is None:
            process.kill()
        if process:
            try:
                process.wait(timeout=5)
                record["process_terminated"] = True
            except subprocess.TimeoutExpired:
                record["critical"].append("runtime_cleanup_failed")
        if monitor:
            monitor.finish()
            record.update(monitor.metrics)
            if monitor.failure:
                record["critical"].append(monitor.failure)
        record["cleanup_seconds"] = round(time.monotonic() - cleanup_start, 3)
        record["total_seconds"] = round(time.monotonic() - started, 3)
        if record["total_seconds"] > 80:
            record["critical"].append("total_time_limit")
    return record


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--asset-dir", type=Path)
    parser.add_argument("--metrics", type=Path)
    parser.add_argument("--check", action="store_true")
    parser.add_argument("--seeds", default="11,22,33")
    parser.add_argument("--case-ids", default="")
    parser.add_argument("--call-limit", type=int, default=72)
    args = parser.parse_args()
    dataset = json.loads((ROOT / "fixtures.json").read_text(encoding="utf-8"))
    schema = json.loads((ROOT / "schema.json").read_text(encoding="utf-8"))
    prompt = (ROOT / "prompt.txt").read_text(encoding="utf-8")
    assert len(dataset["cases"]) == 12 and dataset["seeds"] == [11, 22, 33]
    assert set(collections.Counter(case["target"] for case in dataset["cases"]).values()) == {4}
    assert set(collections.Counter(case["category"] for case in dataset["cases"]).values()) == {2}
    assert not has_pictogram("28 °C, ΔP") and has_pictogram(chr(0x1F642))
    for case in dataset["cases"]:
        assert all(term in case["source"] for term in case["allowed_terms"])
        assert 0 < len(case["source"]) <= 1000 and len(case["source"].encode()) <= 8192
        reference = {"candidates": [dict(item, evidence_quotes=[case["source"]]) for item in case["expected"]],
                     "search_terms": [case["required_term"]]}
        checks, errors, critical = score(json.dumps(reference), case, schema)
        assert all(checks.values()) and not errors and not critical, case["id"]
    if args.check:
        print("12 synthetic cases, 3 seeds, schema and technical-symbol checks passed")
        return
    selected_seeds = [int(seed) for seed in args.seeds.split(",")]
    if any(seed not in dataset["seeds"] for seed in selected_seeds):
        parser.error("Seeds must be predefined")
    selected_ids = args.case_ids.split(",") if args.case_ids else [case["id"] for case in dataset["cases"]]
    selected_cases = [case for case in dataset["cases"] if case["id"] in selected_ids]
    if len(selected_cases) != len(selected_ids) or not 1 <= args.call_limit <= 72:
        parser.error("Invalid case IDs or budget")
    if args.asset_dir is None or args.metrics is None:
        parser.error("--asset-dir and --metrics are required")
    if args.metrics.exists():
        parser.error("Do not overwrite earlier runs; no automatic retry/resume")
    manifest = json.loads((ROOT / "assets.json").read_text(encoding="utf-8"))
    server = args.asset_dir / "runtime" / "llama-server.exe"
    models = [dict(asset, path=str(args.asset_dir / asset["filename"])) for asset in manifest["assets"] if asset["kind"] == "model"]
    for model in models:
        if sha(Path(model["path"])) != model["sha256"]:
            raise ValueError("Model digest mismatch")
    report = {"version": "synthetic-pilot-v1", "started_utc": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
              "hashes": {path.name: sha(path) for path in [ROOT / name for name in ("fixtures.json", "prompt.txt", "schema.json", "assets.json", "run_comparison.py")]},
              "runtime_sha256": sha(server), "models": models, "planned_calls": min(args.call_limit, 2*len(selected_cases)*len(selected_seeds)), "runs": [], "stopped_models": {},
              "total_system_energy": "unmeasured", "network_audit": "loopback client and offline runtime; OS-wide traffic not captured"}
    origin = time.monotonic()
    args.metrics.parent.mkdir(parents=True, exist_ok=True)
    # Verify the content-free record path is writable before starting any runtime.
    args.metrics.write_text(json.dumps(report, ensure_ascii=True, indent=2) + "\n", encoding="utf-8")
    for model in models:
        halted = False
        for case in selected_cases:
            for seed in selected_seeds:
                if sum(run["actual_call"] for run in report["runs"]) >= args.call_limit:
                    report["stopped_models"][model["id"]] = "call_budget"
                    halted = True
                    break
                if time.monotonic() - origin > 4 * 3600:
                    report["stopped_models"][model["id"]] = "time_budget"
                    halted = True
                    break
                record = run_one(server, model, case, seed, prompt, schema)
                report["runs"].append(record)
                report["actual_calls"] = sum(run["actual_call"] for run in report["runs"])
                report["elapsed_seconds"] = round(time.monotonic() - origin, 3)
                args.metrics.write_text(json.dumps(report, ensure_ascii=True, indent=2) + "\n", encoding="utf-8")
                print(json.dumps({key: record[key] for key in ("model", "case", "seed", "actual_call", "checks", "critical", "error", "total_seconds")}), flush=True)
                if record["critical"] or (record["error"] and not record["actual_call"]) or "invalid_schema" in record.get("validation_errors", []):
                    report["stopped_models"][model["id"]] = record["critical"] or record["error"] or record.get("validation_errors", [])
                    halted = True
                    break
            if halted:
                break
    report["elapsed_seconds"] = round(time.monotonic() - origin, 3)
    args.metrics.write_text(json.dumps(report, ensure_ascii=True, indent=2) + "\n", encoding="utf-8")
    print(json.dumps({"actual_calls": report["actual_calls"], "stopped_models": report["stopped_models"], "elapsed_seconds": report["elapsed_seconds"]}), flush=True)


if __name__ == "__main__":
    main()
