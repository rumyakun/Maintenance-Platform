"""UI verification server: synthetic inference double, real API/rules/store.

Only explicitly launched by playwright.interpretation.config.ts. No environment
switch can install this adapter in the product app; no model/runtime is opened.
"""
import json
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from maintenance_platform.app import create_app
from maintenance_platform.services import SessionService
from maintenance_platform.interpretation.service import RuntimeFault
from test_api import FakeClock

clock = FakeClock()

class SyntheticAdapter:
    def generate(self, *, messages, schema, cancelled):
        data = json.loads(messages[-1]["content"])
        text = "".join(s["text"] for s in data["segments"])
        if "모의 대기" in text:
            until = time.monotonic() + 10
            while time.monotonic() < until and not cancelled():
                time.sleep(0.02)
            raise RuntimeFault("RUNTIME_CANCELLED")
        if "모의 시간 초과" in text:
            raise RuntimeFault("RUNTIME_TIMEOUT")
        if "모의 출력 오류" in text:
            return "invalid-synthetic-output"
        if "모의 만료" in text:
            clock.advance(minutes=61)
            return '{"candidates":[]}'
        permitted = {"measurement_context", "alarm_state"} if data["target"] == "situation_intake" else {"search_term", "intent"}
        candidates = []
        for pair in schema["properties"]["candidates"]["items"].get("oneOf", []):
            field = pair["properties"]["field"]["const"]
            if field in permitted:
                candidates.append({"field": field, "claim_id": pair["properties"]["claim_id"]["enum"][0]})
        # The test clock permits explicit re-interpretation without real waiting.
        clock.advance(seconds=6)
        return json.dumps({"candidates": candidates})

app = create_app(SessionService(clock=clock), interpretation_adapter=SyntheticAdapter())
