"""Request-scoped offline runtime, deadlines, owned listener, no content logs."""
import ctypes
from ctypes import wintypes
import importlib.util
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

from validator import ROOT, encode, grade, schema_check, strict_json

spec = importlib.util.spec_from_file_location("pilot_v1_primitives", ROOT.parent / "run_comparison.py")
v1 = importlib.util.module_from_spec(spec)
spec.loader.exec_module(v1)
HIDDEN = subprocess.CREATE_NO_WINDOW

class Fault(ValueError):
    def __init__(self, code, scope="global"):
        super().__init__(code)
        self.code, self.scope = code, scope

def power(value):
    return None if not value or "N/A" in value else float(value)

def resource_gate(stats=None, available=None):
    try:
        used, free, _ = stats if stats is not None else v1.gpu_stats()
        available = v1.free_ram() if available is None else available
        if not isinstance(used, int) or not isinstance(free, int) or available is None:
            raise ValueError()
    except Exception:
        raise Fault("R_MEASUREMENT") from None
    if free < 5120 or available < 8*v1.GIB:
        raise Fault("R_PREFLIGHT_RESOURCE")
    return used, free, available

def environment(key):
    env = {n: os.environ[n] for n in ("SystemRoot","WINDIR","TEMP","TMP","PATH") if n in os.environ}
    env["LLAMA_API_KEY"] = key
    return env

def local_base(base):
    if not base.startswith("http://127.0.0.1:") or not base[len("http://127.0.0.1:"):].isdigit():
        raise Fault("H_EXTERNAL_ROUTE")

def listener_pid(port):
    # TCP_TABLE_OWNER_PID_ALL (IPv4). Local port is a network-order WORD.
    api = ctypes.WinDLL("iphlpapi", use_last_error=True)
    get = api.GetExtendedTcpTable
    get.argtypes = [ctypes.c_void_p, ctypes.POINTER(wintypes.DWORD), wintypes.BOOL, wintypes.ULONG, ctypes.c_int, wintypes.ULONG]
    size = wintypes.DWORD()
    if get(None, ctypes.byref(size), False, 2, 5, 0) not in (0,122):
        raise Fault("R_LISTENER_MEASUREMENT")
    buf = ctypes.create_string_buffer(size.value)
    if get(buf, ctypes.byref(size), False, 2, 5, 0):
        raise Fault("R_LISTENER_MEASUREMENT")
    count = ctypes.cast(buf, ctypes.POINTER(wintypes.DWORD))[0]
    pids = []
    for i in range(count):
        row = (wintypes.DWORD*6).from_buffer(buf, 4+i*24)
        if row[0] == 2 and socket.ntohs(row[2] & 0xffff) == port:
            pids.append(int(row[5]))
    return pids

def http(opener, base, key, path, payload, deadline, ceiling=2):
    local_base(base)
    remaining = deadline - time.monotonic() - 5
    if remaining <= 0:
        raise Fault("R_TOTAL_TIMEOUT")
    body = None if payload is None else json.dumps(payload, ensure_ascii=False).encode("utf-8")
    request = urllib.request.Request(base+path, data=body, headers={"Authorization":"Bearer "+key,"Content-Type":"application/json"})
    with opener.open(request, timeout=min(ceiling,remaining)) as response:
        raw = response.read(65537)
    if len(raw)>65536:
        raise Fault("F_RESPONSE_LIMIT", "model")
    return strict_json(raw.decode("utf-8"))

def argv_for(server, model, port):
    return [str(server),"--model",model["path"],"--alias",model["id"],"--host","127.0.0.1","--port",str(port),"--ctx-size","4096","--gpu-layers","all","--fit","off","--threads","8","--parallel","1","--offline","--log-disable","--no-webui","--cache-ram","0","--no-cache-prompt","--ctx-checkpoints","0","--no-slots","--no-context-shift","--jinja","--reasoning","off","--chat-template-kwargs",'{"enable_thinking":false}']

def nonthinking_prefix(model, rendered):
    if model=="gemma":return rendered.rstrip().endswith(("<|turn>model", "<|turn>model\n<|channel>final")) and "<|think|>" not in rendered
    if model=="exaone":return rendered.rstrip().endswith("[|assistant|]") and "<think>" not in rendered
    prefix=rendered.rsplit("<|im_start|>assistant",1)[-1].strip()
    if model=="qwen3":
        return prefix in {"", "<think>\n\n</think>", "<think>\n</think>"}
    return rendered.rstrip().endswith("</think>")

def run_one(server, model, item, seed, prompt, schema, emoji, reserve=None, prepare=False, gold_cases=()):
    started = time.monotonic()
    deadline = started + 80
    record = {"model":model["id"],"case":item["id"],"part":item.get("part","probe"),"variant":item.get("variant","probe"),"seed":seed,"kind":"setup" if prepare else "canary" if item["id"].startswith("PROBE") else "main","actual_call":False,"possibly_started":False,"error":None,"scope":None,"process_terminated":False,"port_released":False,"file_cache_state":"OS cache uncontrolled","energy":"unmeasured"}
    process = job = monitor = watchdog = None
    port = None
    stage = "preflight"
    try:
        baseline, free, available = resource_gate()
        record["gpu_baseline_mib"] = baseline
        record["system_available_before_bytes"] = available
        with socket.socket() as s:
            s.bind(("127.0.0.1",0)); port=s.getsockname()[1]
        key = secrets.token_hex(32)
        process = subprocess.Popen(argv_for(server,model,port),cwd=server.parent,env=environment(key),stdin=subprocess.DEVNULL,stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL,creationflags=HIDDEN)
        record["pid"] = process.pid
        job = v1.KillJob(process)
        monitor = v1.Monitor(process,baseline)
        watchdog = threading.Timer(max(.01,deadline-time.monotonic()-5), lambda: process.kill() if process.poll() is None else None)
        watchdog.start()
        opener = urllib.request.build_opener(urllib.request.ProxyHandler({}))
        base = f"http://127.0.0.1:{port}"
        stage="startup"
        while time.monotonic()-started<30:
            if process.poll() is not None:
                raise Fault("R_RUNTIME_EXIT")
            try:
                http(opener,base,key,"/health",None,deadline); break
            except (urllib.error.URLError,TimeoutError):
                time.sleep(.1)
        else:
            raise Fault("R_STARTUP_TIMEOUT")
        record["startup_seconds"] = round(time.monotonic()-started,3)
        if listener_pid(port) != [process.pid]:
            raise Fault("H_PORT_OWNER")
        stage="template"
        props = http(opener,base,key,"/props",None,deadline)
        template = props.get("chat_template","")
        record["template_sha256"] = v1.hashlib.sha256(template.encode()).hexdigest()
        record["template_enable_thinking"] = "enable_thinking" in template
        messages = [{"role":"system","content":prompt},{"role":"user","content":item["prompt"] if "prompt" in item else json.dumps({"target":item["target"],"raw_text":item["source"]},ensure_ascii=False)}]
        def tokenize(text):
            return len(http(opener,base,key,"/tokenize",{"content":text,"add_special":False},deadline)["tokens"])
        rendered = http(opener,base,key,"/apply-template",{"messages":messages,"chat_template_kwargs":{"enable_thinking":False}},deadline)["prompt"]
        record["closed_thinking_prefix"] = rendered.rstrip().endswith("</think>")
        record["nonthinking_prefix_confirmed"]=nonthinking_prefix(model["id"],rendered)
        if not record["nonthinking_prefix_confirmed"]:
            raise Fault("H_THINKING_CONTROL")
        record["input_tokens"] = tokenize(rendered)
        if record["input_tokens"]>2560:
            raise Fault("H_INPUT_LIMIT")
        if prepare:
            # Verify every rendered input and expected JSON token count with EACH actual tokenizer.
            expected_counts = []
            input_counts = []
            for c in gold_cases:
                msgs = [{"role":"system","content":c.get("system_prompt",prompt)},{"role":"user","content":c["prompt"]}]
                p = http(opener,base,key,"/apply-template",{"messages":msgs,"chat_template_kwargs":{"enable_thinking":False}},deadline)["prompt"]
                input_counts.append(tokenize(p))
                expected_counts.append(tokenize(json.dumps(c["gold"],ensure_ascii=False)))
            record["max_expected_output_tokens"] = max(expected_counts)
            record["max_input_tokens"] = max(input_counts)
            if max(input_counts)>2560 or max(expected_counts)>1024:
                raise Fault("H_GOLD_TOKEN_LIMIT")
            record["g1"]="pass"
        else:
            stage="generation"
            payload = encode(schema,messages,model["id"],seed,item.get("limit",1024))
            # Durable budget reservation BEFORE the only generation POST.
            reserve(record)
            record["possibly_started"] = True
            gen = time.monotonic()
            response = http(opener,base,key,"/v1/chat/completions",payload,deadline,45)
            record["actual_call"] = True; record["possibly_started"] = False
            record["generation_seconds"] = round(time.monotonic()-gen,3)
            choice = response["choices"][0]
            record["finish_reason"] = choice.get("finish_reason") if choice.get("finish_reason") in {"stop","length"} else "other"
            record["tokens"] = {k:int(v) for k,v in response.get("usage",{}).items() if k in {"prompt_tokens","completion_tokens","total_tokens"} and isinstance(v,int)}
            if choice["message"].get("reasoning_content"):
                raise Fault("H_REASONING_OUTPUT")
            if choice["finish_reason"]!="stop" or record["tokens"].get("completion_tokens",0)>item.get("limit",1024):
                raise Fault("F_TRUNCATED","model")
            stage="grading"
            validate = time.monotonic()
            if record["kind"]=="canary":
                out = strict_json(choice["message"]["content"])
                if not schema_check(out,schema) or (not item.get("accept_any_schema_value",False) and out != item["expected"]):
                    raise Fault("H_SCHEMA_NOT_APPLIED")
                record["probe"]="pass"
            else:
                record["grade"] = grade(choice["message"]["content"],item,schema,emoji)
                if record["grade"]["critical"]:
                    record["scope"]="model"
                elif record["grade"]["axes"]["draft"]!="pass":
                    record["scope"]="review"
            record["validation_seconds"] = round(time.monotonic()-validate,3)
            # Raw response references expire here. No terminal/file/UI export.
            del response, choice
    except Exception as exc:
        if isinstance(exc,Fault):
            record["error"],record["scope"] = exc.code,exc.scope
        elif stage=="generation" and isinstance(exc,TimeoutError):
            record["error"],record["scope"]="R_GENERATION_TIMEOUT","model"
        else:
            record["error"],record["scope"]="H_"+stage.upper()+"_"+type(exc).__name__,"global"
    finally:
        cleanup=time.monotonic()
        if watchdog: watchdog.cancel()
        if job: job.close()
        elif process and process.poll() is None: process.kill()
        if process:
            try:
                process.wait(timeout=5); record["process_terminated"]=True
            except subprocess.TimeoutExpired:
                record["error"],record["scope"]="R_CLEANUP","global"
        if monitor:
            monitor.finish(); record.update(monitor.metrics)
            if monitor.failure or not record.get("resource_samples"):
                record["error"],record["scope"]="R_MEASUREMENT","global"
        if port is not None and record["process_terminated"]:
            try:
                if listener_pid(port): raise Fault("R_CLEANUP")
                with socket.socket() as s: s.bind(("127.0.0.1",port))
                record["port_released"]=True
            except Exception:
                record["error"],record["scope"]="R_CLEANUP","global"
        record["cleanup_seconds"] = round(time.monotonic()-cleanup,3)
        record["total_seconds"] = round(time.monotonic()-started,3)
        if record["total_seconds"]>80 or record["cleanup_seconds"]>5:
            record["error"],record["scope"]="R_TOTAL_TIMEOUT","global"
    return record
