"""Pinned offline EXAONE runner. No content files, logs, proxies or retries."""
from __future__ import annotations

import hashlib
import json
import os
from pathlib import Path
import secrets
import socket
import subprocess
import threading
import time
import urllib.error
import urllib.request
from .service import RuntimeFault
from .source_rules import strict_json

class NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        raise RuntimeFault("RUNTIME_CONNECTION")

class CallBudget:
    """Reservations remain counted on interruption. Stores only bounded metadata."""
    def __init__(self, path: Path, limit: int):
        if not isinstance(limit, int) or not 0 <= limit <= 1000:
            raise ValueError("invalid research call limit")
        self.path, self.limit = path, limit
        self.lock = threading.Lock()

    def _read(self):
        if not self.path.exists():
            return {"version": "phase-8-3-calls-v1", "limit": self.limit, "calls": []}
        data = json.loads(self.path.read_text(encoding="utf-8"))
        if data.get("version") != "phase-8-3-calls-v1" or data.get("limit") != self.limit or not isinstance(data.get("calls"), list):
            raise RuntimeFault("CALL_BUDGET_EXHAUSTED")
        return data

    def _write(self, data):
        self.path.parent.mkdir(parents=True, exist_ok=True)
        temporary = self.path.with_suffix(self.path.suffix + ".tmp")
        with temporary.open("w", encoding="utf-8") as stream:
            json.dump(data, stream, indent=2)
            stream.flush()
            os.fsync(stream.fileno())
        os.replace(temporary, self.path)

    def reserve(self):
        with self.lock:
            data = self._read()
            if len(data["calls"]) >= self.limit:
                raise RuntimeFault("CALL_BUDGET_EXHAUSTED")
            index = len(data["calls"])
            data["calls"].append({"index": index, "state": "reserved_uncertain"})
            self._write(data)
            return index

    def finish(self, index, metadata):
        with self.lock:
            data = self._read()
            data["calls"][index] = {"index": index, **metadata}
            self._write(data)

def listener_pid(port):
    import ctypes
    from ctypes import wintypes
    api = ctypes.WinDLL("iphlpapi", use_last_error=True)
    get = api.GetExtendedTcpTable
    get.argtypes = [ctypes.c_void_p, ctypes.POINTER(wintypes.DWORD), wintypes.BOOL, wintypes.ULONG, ctypes.c_int, wintypes.ULONG]
    size = wintypes.DWORD()
    if get(None, ctypes.byref(size), False, 2, 5, 0) not in (0, 122): raise RuntimeFault("RESOURCE_MEASUREMENT")
    buf = ctypes.create_string_buffer(size.value)
    if get(buf, ctypes.byref(size), False, 2, 5, 0): raise RuntimeFault("RESOURCE_MEASUREMENT")
    count = ctypes.cast(buf, ctypes.POINTER(wintypes.DWORD))[0]
    return [int(row[5]) for i in range(count)
        if (row := (wintypes.DWORD * 6).from_buffer(buf, 4 + i * 24))[0] == 2 and socket.ntohs(row[2] & 0xffff) == port]

def argv_for(server: Path, model: Path, port: int):
    return [str(server), "--model", str(model), "--alias", "exaone", "--host", "127.0.0.1", "--port", str(port),
        "--ctx-size", "4096", "--gpu-layers", "all", "--fit", "off", "--threads", "8", "--parallel", "1",
        "--offline", "--log-disable", "--no-webui", "--cache-ram", "0", "--no-cache-prompt", "--ctx-checkpoints", "0",
        "--no-slots", "--no-context-shift", "--jinja", "--reasoning", "off", "--chat-template-kwargs", '{"enable_thinking":false}']

class ExaoneAdapter:
    _gate = threading.Lock()
    _quarantined = False

    def __init__(self, *, server: Path, model: Path, budget: CallBudget, generation_timeout: float = 45):
        if not 0 < generation_timeout <= 45:
            raise ValueError("generation timeout must be positive and at most 45 seconds")
        self.server, self.model, self.budget = server.resolve(), model.resolve(), budget
        self.generation_timeout = generation_timeout
        self.generation_started = threading.Event()
        self.stopping = threading.Event()
        self.last_metadata = {}
        self._asset_stats = None

    def verify_assets(self):
        manifest = json.loads(Path(__file__).with_name("assets.json").read_text(encoding="utf-8-sig"))
        specs = [(self.model, manifest["model"])] + [(self.server.parent / name, item) for name, item in manifest["runtime"].items()]
        try:
            stats = [(p.stat().st_size, p.stat().st_mtime_ns) for p, _ in specs]
            if self._asset_stats != stats:
                for p, spec in specs:
                    with p.open("rb") as stream:
                        digest = hashlib.file_digest(stream, "sha256").hexdigest()
                    if p.stat().st_size != spec["bytes"] or digest != spec["sha256"]:
                        raise RuntimeFault("ASSET_MISMATCH")
                self._asset_stats = stats
        except OSError:
            raise RuntimeFault("ASSET_MISMATCH") from None

    def close(self):
        self.stopping.set()

    def generate(self, *, messages, schema, cancelled):
        if type(self)._quarantined or self.stopping.is_set(): raise RuntimeFault("RUNTIME_QUARANTINED")
        if self.budget.limit == 0: raise RuntimeFault("CALL_BUDGET_EXHAUSTED")
        if not self._gate.acquire(blocking=False): raise RuntimeFault("RUNTIME_BUSY")
        try:
            self.verify_assets()
            return self._run(messages, schema, cancelled)
        finally:
            self._gate.release()

    def _run(self, messages, schema, cancelled):
        if os.name != "nt": raise RuntimeFault("MODEL_NOT_CONFIGURED")
        from . import native_windows as native
        started = time.monotonic()
        deadline = started + 75  # reserve the last five seconds for cleanup
        process = job = monitor = watchdog = None
        self.generation_started.clear()
        generation_at = None
        index = port = None
        done = threading.Event()
        interrupt = []
        metadata = {"state": "not_called", "actual_call": False, "process_terminated": False, "port_released": False,
            "energy": "unmeasured", "seed": 11}
        reply = None
        fault = None
        try:
            try:
                used, free, _ = native.gpu_stats()
                if free < 5120 or native.free_ram() < 8 * native.GIB: raise RuntimeFault("RESOURCE_LIMIT")
            except RuntimeFault: raise
            except Exception: raise RuntimeFault("RESOURCE_MEASUREMENT") from None
            with socket.socket() as sock:
                sock.bind(("127.0.0.1", 0)); port = sock.getsockname()[1]
            key = secrets.token_hex(32)
            env = {k: os.environ[k] for k in ("SystemRoot", "WINDIR", "TEMP", "TMP", "PATH") if k in os.environ}
            env["LLAMA_API_KEY"] = key
            process = subprocess.Popen(argv_for(self.server, self.model, port), cwd=self.server.parent, env=env,
                stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
                creationflags=subprocess.CREATE_NO_WINDOW)
            job = native.KillJob(process)
            monitor = native.Monitor(process, used)
            def watch():
                while not done.wait(.05):
                    try:
                        code = "RUNTIME_CANCELLED" if self.stopping.is_set() or cancelled() else "RUNTIME_TIMEOUT" if time.monotonic() >= deadline or (generation_at is not None and time.monotonic() - generation_at >= self.generation_timeout) else None
                    except Exception:
                        code = "RUNTIME_CANCELLED"
                    if code:
                        interrupt.append(code)
                        if process.poll() is None: process.kill()
                        return
            watchdog = threading.Thread(target=watch, daemon=True)
            watchdog.start()
            opener = urllib.request.build_opener(urllib.request.ProxyHandler({}), NoRedirect())
            base = f"http://127.0.0.1:{port}"
            def http(path, payload=None, timeout=2):
                if interrupt: raise RuntimeFault(interrupt[0])
                if process.poll() is not None: raise RuntimeFault("RUNTIME_EXIT")
                body = None if payload is None else json.dumps(payload, ensure_ascii=False).encode("utf-8")
                req = urllib.request.Request(base + path, data=body,
                    headers={"Authorization": "Bearer " + key, "Content-Type": "application/json"})
                with opener.open(req, timeout=max(.01, min(timeout, deadline - time.monotonic()))) as response:
                    raw = response.read(65537)
                if len(raw) > 65536: raise RuntimeFault("TRUNCATED_OUTPUT")
                return strict_json(raw.decode("utf-8"))
            while time.monotonic() - started < 30:
                if interrupt: raise RuntimeFault(interrupt[0])
                try:
                    http("/health"); break
                except urllib.error.URLError:
                    done.wait(.1)
            else: raise RuntimeFault("RUNTIME_TIMEOUT")
            if listener_pid(port) != [process.pid]: raise RuntimeFault("RUNTIME_CONNECTION")
            rendered = http("/apply-template", {"messages": messages, "chat_template_kwargs": {"enable_thinking": False}})["prompt"]
            if not rendered.rstrip().endswith("[|assistant|]") or "<think>" in rendered:
                raise RuntimeFault("TEMPLATE_MISMATCH")
            count = len(http("/tokenize", {"content": rendered, "add_special": False})["tokens"])
            if count > 2560: raise RuntimeFault("INPUT_TOKEN_LIMIT")
            if cancelled(): raise RuntimeFault("RUNTIME_CANCELLED")
            index = self.budget.reserve()
            generation_at = time.monotonic()
            self.generation_started.set()
            metadata["state"] = "reserved_uncertain"
            metadata["input_tokens"] = count
            response = http("/v1/chat/completions", {"model": "exaone", "messages": messages, "max_tokens": 1024,
                "temperature": .1, "top_p": .8, "top_k": 20, "min_p": 0, "presence_penalty": 0, "repeat_penalty": 1,
                "seed": 11, "cache_prompt": False, "chat_template_kwargs": {"enable_thinking": False}, "reasoning_effort": "none",
                "response_format": {"type": "json_schema", "json_schema": {"name": "interpretation_v1", "strict": True, "schema": schema}},
                "stream": False}, timeout=self.generation_timeout)
            metadata.update(actual_call=True, state="completed")
            choice = response["choices"][0]
            if choice["finish_reason"] != "stop" or choice["message"].get("reasoning_content"):
                raise RuntimeFault("TRUNCATED_OUTPUT")
            metadata["completion_tokens"] = response.get("usage", {}).get("completion_tokens", 0)
            if not isinstance(metadata["completion_tokens"], int) or metadata["completion_tokens"] > 1024:
                raise RuntimeFault("TRUNCATED_OUTPUT")
            reply = choice["message"]["content"]
            if not isinstance(reply, str): raise RuntimeFault("TRUNCATED_OUTPUT")
        except RuntimeFault as exc:
            fault = str(exc)
        except Exception as exc:
            fault = interrupt[0] if interrupt else "RUNTIME_TIMEOUT" if isinstance(exc, TimeoutError) or time.monotonic() >= deadline else "RUNTIME_CONNECTION"
        finally:
            cleanup = time.monotonic()
            done.set()
            if job: job.close()
            elif process and process.poll() is None: process.kill()
            if process:
                try:
                    process.wait(timeout=max(.01, 5 - (time.monotonic() - cleanup)))
                    metadata["process_terminated"] = True
                    if not listener_pid(port):
                        with socket.socket() as sock: sock.bind(("127.0.0.1", port))
                        metadata["port_released"] = True
                except Exception:
                    fault = "RUNTIME_CLEANUP"
            if watchdog: watchdog.join(timeout=max(.01, 5 - (time.monotonic() - cleanup)))
            if monitor:
                monitor.finish()
                metadata.update({k: monitor.metrics[k] for k in ("gpu_peak_mib", "gpu_delta_peak_mib", "runtime_peak_ws_bytes", "runtime_peak_private_bytes", "system_min_available_bytes", "resource_samples")})
                if monitor.failure or not monitor.metrics["resource_samples"]:
                    fault = "RESOURCE_LIMIT" if monitor.failure == "resource_limit" else "RESOURCE_MEASUREMENT"
                elif metadata["gpu_delta_peak_mib"] <= 0:
                    fault = "RESOURCE_MEASUREMENT"
            if process and (not metadata["process_terminated"] or not metadata["port_released"] or time.monotonic() - cleanup > 5 or (watchdog and watchdog.is_alive())):
                type(self)._quarantined = True
                fault = "RUNTIME_CLEANUP"
            metadata.update(error_code=fault, total_seconds=round(time.monotonic() - started, 3), cleanup_seconds=round(time.monotonic() - cleanup, 3))
            self.last_metadata = metadata
            if index is not None:
                try: self.budget.finish(index, metadata)
                except Exception:
                    type(self)._quarantined = True
                    fault = "RUNTIME_CLEANUP"
        if fault: raise RuntimeFault(fault)
        return reply

def adapter_from_environment():
    from .service import UnavailableAdapter
    server = os.environ.get("MAINTENANCE_EXAONE_SERVER")
    model = os.environ.get("MAINTENANCE_EXAONE_MODEL")
    ledger = os.environ.get("MAINTENANCE_INTERPRETATION_LEDGER")
    if not server or not model or not ledger:
        return UnavailableAdapter()
    limit = int(os.environ.get("MAINTENANCE_INTERPRETATION_CALL_LIMIT", "0"))
    return ExaoneAdapter(server=Path(server), model=Path(model), budget=CallBudget(Path(ledger), limit))
