"""Exercise the full runner with owned process/HTTP doubles; no model launches."""
import json
import subprocess
from pathlib import Path
import pytest
from maintenance_platform.interpretation import native_windows as native
from maintenance_platform.interpretation import runtime
from maintenance_platform.interpretation.service import RuntimeFault

@pytest.mark.parametrize("failure,expected", [(None, None), ("timeout", "RUNTIME_TIMEOUT"), ("connection", "RUNTIME_CONNECTION"),
    ("truncated", "TRUNCATED_OUTPUT"), ("cleanup", "RUNTIME_CLEANUP"), ("template", "TEMPLATE_MISMATCH"), ("tokens", "INPUT_TOKEN_LIMIT")])
def test_request_scoped_runner_cleans_up_and_reserves_only_generation(monkeypatch, tmp_path, failure, expected):
    class Process:
        pid = 999999
        dead = False
        def poll(self): return 0 if self.dead else None
        def kill(self): self.dead = True
        def wait(self, timeout):
            if failure == "cleanup": raise subprocess.TimeoutExpired("owned-server", timeout)
            self.dead = True
            return 0
    process = Process()
    launched = []
    def launch(argv, **kwargs):
        launched.append(kwargs)
        assert kwargs["stdin"] == subprocess.DEVNULL and kwargs["stdout"] == subprocess.DEVNULL and kwargs["stderr"] == subprocess.DEVNULL
        assert kwargs["creationflags"] == subprocess.CREATE_NO_WINDOW
        return process
    class Job:
        def __init__(self, _): pass
        def close(self): process.kill()
    class Monitor:
        failure = None
        metrics = {"gpu_peak_mib": 2000, "gpu_delta_peak_mib": 1000, "runtime_peak_ws_bytes": 100,
            "runtime_peak_private_bytes": 100, "system_min_available_bytes": 16 * native.GIB, "resource_samples": 1}
        def __init__(self, *_): pass
        def finish(self): pass
    class Reply:
        def __init__(self, value): self.value = value
        def __enter__(self): return self
        def __exit__(self, *_): pass
        def read(self, _): return json.dumps(self.value).encode()
    class Opener:
        def open(self, req, timeout):
            if req.full_url.endswith("/health"): return Reply({"status": "ok"})
            if req.full_url.endswith("/apply-template"): return Reply({"prompt": "wrong" if failure == "template" else "[|assistant|]"})
            if req.full_url.endswith("/tokenize"): return Reply({"tokens": [1] * (2561 if failure == "tokens" else 10)})
            if failure == "timeout": raise TimeoutError("DO_NOT_PUBLISH")
            if failure == "connection": raise OSError("DO_NOT_PUBLISH")
            return Reply({"choices": [{"finish_reason": "length" if failure == "truncated" else "stop", "message": {"content": '{"candidates":[]}'}}], "usage": {"completion_tokens": 10}})
    monkeypatch.setattr(runtime.subprocess, "Popen", launch)
    monkeypatch.setattr(runtime.urllib.request, "build_opener", lambda *_: Opener())
    monkeypatch.setattr(runtime, "listener_pid", lambda _: [] if process.dead else [process.pid])
    monkeypatch.setattr(native, "gpu_stats", lambda: (1000, 6000, None))
    monkeypatch.setattr(native, "free_ram", lambda: 16 * native.GIB)
    monkeypatch.setattr(native, "KillJob", Job)
    monkeypatch.setattr(native, "Monitor", Monitor)
    monkeypatch.setattr(runtime.ExaoneAdapter, "_quarantined", False)
    ledger = tmp_path / "calls.json"
    adapter = runtime.ExaoneAdapter(server=tmp_path / "server.exe", model=tmp_path / "model.gguf", budget=runtime.CallBudget(ledger, 1))
    adapter.verify_assets = lambda: None
    if expected:
        with pytest.raises(RuntimeFault, match=expected): adapter.generate(messages=[], schema={}, cancelled=lambda: False)
    else:
        assert adapter.generate(messages=[], schema={}, cancelled=lambda: False) == '{"candidates":[]}'
    assert process.dead and launched
    assert runtime.ExaoneAdapter._quarantined == (failure == "cleanup")
    assert ledger.exists() == (failure not in {"template", "tokens"})
    assert "DO_NOT_PUBLISH" not in str(adapter.last_metadata)

def test_asset_hash_mismatch_stops_before_process_start(tmp_path):
    adapter = runtime.ExaoneAdapter(server=tmp_path / "server.exe", model=tmp_path / "model.gguf", budget=runtime.CallBudget(tmp_path / "ledger", 1))
    with pytest.raises(RuntimeFault, match="ASSET_MISMATCH"): adapter.verify_assets()

def test_redirects_to_other_addresses_are_rejected():
    with pytest.raises(RuntimeFault, match="RUNTIME_CONNECTION"):
        runtime.NoRedirect().redirect_request(None, None, 302, None, None, "https://external.invalid")
