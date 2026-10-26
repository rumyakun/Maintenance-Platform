"""Evaluation-only seed and durable budget boundaries; product code is untouched."""
from __future__ import annotations
import copy
import json
import math
import re
import threading
import time
import urllib.parse
import urllib.request
from unittest.mock import patch
from maintenance_platform.interpretation.runtime import CallBudget, ExaoneAdapter
from maintenance_platform.interpretation.service import RUNTIME_CODES, RuntimeFault

class SeedBoundary:
    def __init__(self, seed):
        if type(seed) is not int or seed not in (11, 22, 33):
            raise ValueError("SEED_NOT_ALLOWED")
        self.seed, self.posts, self.recorded_seed = seed, 0, None

    def transform(self, req):
        url = urllib.parse.urlsplit(req.full_url)
        if url.path != "/v1/chat/completions":
            return req
        if url.scheme != "http" or url.hostname != "127.0.0.1" or not url.port or url.query or url.fragment:
            raise RuntimeFault("EVALUATION_SEED_BOUNDARY")
        payload = json.loads(req.data)
        if req.get_method() != "POST" or type(payload.get("seed")) is not int or payload["seed"] != 11:
            raise RuntimeFault("EVALUATION_SEED_BOUNDARY")
        before = copy.deepcopy(payload)
        payload["seed"] = self.seed
        comparison = copy.deepcopy(payload)
        comparison["seed"] = 11
        if comparison != before:
            raise RuntimeFault("EVALUATION_PAYLOAD_CHANGED")
        self.posts += 1
        self.recorded_seed = payload["seed"]
        return urllib.request.Request(req.full_url,
            data=json.dumps(payload, ensure_ascii=False).encode("utf-8"),
            headers=dict(req.header_items()), method=req.get_method())

class EvaluationBudget(CallBudget):
    """Interrupted reservations and runtime charges survive restarting the tool."""
    VERSION = "phase85-evaluation-budget-v2"
    KEYS = frozenset({
        "state", "actual_call", "process_terminated", "port_released", "energy",
        "seed", "input_tokens", "completion_tokens", "gpu_peak_mib",
        "gpu_delta_peak_mib", "runtime_peak_ws_bytes", "runtime_peak_private_bytes",
        "system_min_available_bytes", "resource_samples", "error_code",
        "total_seconds", "cleanup_seconds",
    })

    def __init__(self, path, limit=240):
        if type(limit) is not int or not 0 <= limit <= 240:
            raise ValueError("EVALUATION_CALL_LIMIT")
        super().__init__(path, limit)
        self.active = None

    def _read(self):
        if not self.path.exists():
            return dict(version=self.VERSION, limit=self.limit, calls=[], trials=[])
        data = json.loads(self.path.read_text(encoding="utf-8"))
        if data.get("version") != self.VERSION or data.get("limit") != self.limit:
            raise RuntimeFault("EVALUATION_LEDGER_MISMATCH")
        if not isinstance(data.get("calls"), list) or not isinstance(data.get("trials"), list):
            raise RuntimeFault("EVALUATION_LEDGER_MISMATCH")
        return data

    @property
    def runtime_seconds(self):
        return sum(t["runtime_seconds_charge"] for t in self._read()["trials"])

    def begin_trial(self, case_id, seed, repeat=1):
        if not re.fullmatch(r"(?:M-0(?:0[1-9]|[1-5][0-9]|60)|P-0(?:0[1-9]|1[0-2])|T-0(?:0[1-9]|1[0-9]|2[0-4])|E-00[1-6])", case_id):
            raise RuntimeFault("EVALUATION_CASE_ID")
        if seed not in (11,22,33) or type(seed) is not int or type(repeat) is not int or repeat not in (1,2):
            raise RuntimeFault("EVALUATION_TRIAL_ID")
        if not case_id.startswith("M-") and seed != 11:
            raise RuntimeFault("EVALUATION_TRIAL_ID")
        tid = f"{case_id}-s{seed}-r{repeat}"
        with self.lock:
            data = self._read()
            if self.active is not None or any(t["trial_id"] == tid for t in data["trials"]):
                raise RuntimeFault("EVALUATION_DUPLICATE_TRIAL")
            if sum(t["runtime_seconds_charge"] for t in data["trials"]) + 80 > 14400:
                raise RuntimeFault("EVALUATION_TIME_LIMIT")
            data["trials"].append(dict(trial_id=tid, case_id=case_id, seed=seed,
                state="runtime_interrupted_uncertain", runtime_seconds_charge=80))
            self._write(data)
            self.active = (len(data["trials"])-1, tid, case_id, seed)

    def reserve(self):
        with self.lock:
            data = self._read()
            if self.active is None:
                raise RuntimeFault("EVALUATION_NOT_PREPARED")
            if len(data["calls"]) >= self.limit:
                raise RuntimeFault("CALL_BUDGET_EXHAUSTED")
            if any(c["trial_id"] == self.active[1] for c in data["calls"]):
                raise RuntimeFault("EVALUATION_DUPLICATE_RESERVATION")
            index = len(data["calls"])
            data["calls"].append(dict(index=index, state="reserved_uncertain",
                trial_id=self.active[1], case_id=self.active[2], seed=self.active[3], product_seed=11))
            self._write(data)
            return index

    def finish(self, index, metadata):
        if self.active is None or set(metadata) - self.KEYS:
            raise RuntimeFault("EVALUATION_METADATA_REJECTED")
        data = dict(metadata)
        if data.get("state") not in {"reserved_uncertain", "completed"}:
            raise RuntimeFault("EVALUATION_METADATA_REJECTED")
        if data.get("error_code") is not None and data["error_code"] not in RUNTIME_CODES:
            raise RuntimeFault("EVALUATION_METADATA_REJECTED")
        if data.get("energy") not in {None, "unmeasured"}:
            raise RuntimeFault("EVALUATION_METADATA_REJECTED")
        # No arbitrary strings (source, body, prompt) can reach this ledger.
        for key, value in data.items():
            if key not in {"state","error_code","energy"} and value is not None and type(value) not in {bool,int,float}:
                raise RuntimeFault("EVALUATION_METADATA_REJECTED")
        with self.lock:
            ledger = self._read()
            if index >= len(ledger["calls"]) or ledger["calls"][index]["trial_id"] != self.active[1]:
                raise RuntimeFault("EVALUATION_LEDGER_MISMATCH")
            ledger["calls"][index] = {**data, "index": index, "trial_id": self.active[1],
                "case_id": self.active[2], "seed": self.active[3], "product_seed": 11}
            self._write(ledger)

    def finish_trial(self, seconds):
        if self.active is None or type(seconds) not in {int,float} or not math.isfinite(seconds) or seconds < 0:
            raise RuntimeFault("EVALUATION_TIME_INVALID")
        with self.lock:
            data = self._read()
            data["trials"][self.active[0]].update(state="runtime_finished",
                runtime_seconds_charge=round(seconds, 3))
            self._write(data)
            self.active = None

class EvaluationAdapter(ExaoneAdapter):
    def __init__(self, *, case_id, seed, repeat=1, on_output=None, **kwargs):
        super().__init__(**kwargs)
        self.case_id, self.seed, self.repeat = case_id, seed, repeat
        self.boundary = SeedBoundary(seed)
        self.on_output = on_output
        self.score_metadata = None

    def _run(self, messages, schema, cancelled):
        # ExaoneAdapter.generate has acquired the shared, nonqueued GPU gate.
        self.budget.begin_trial(self.case_id, self.seed, self.repeat)
        original, owner = urllib.request.build_opener, threading.get_ident()
        boundary = self.boundary
        def factory(*handlers):
            inner = original(*handlers)
            class Delegating:
                def open(self, req, **options):
                    if threading.get_ident() == owner:
                        req = boundary.transform(req)
                    return inner.open(req, **options)
            return Delegating()
        started = time.monotonic()
        try:
            with patch("urllib.request.build_opener", factory):
                raw = super()._run(messages, schema, cancelled)
            if boundary.posts != 1 or boundary.recorded_seed != self.seed:
                raise RuntimeFault("EVALUATION_SEED_MISMATCH")
            if self.on_output is not None:
                self.score_metadata = self.on_output(raw)
            return raw
        finally:
            try:
                self.budget.finish_trial(time.monotonic()-started)
            except Exception:
                type(self)._quarantined = True
                raise RuntimeFault("RUNTIME_CLEANUP") from None
            self.last_metadata.update(seed=self.seed, product_seed=11,
                evaluation_seed_post_count=boundary.posts)
