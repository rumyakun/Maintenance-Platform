"""Explicit test server only: synthetic search candidates, real API/rules/store.

No product environment flag installs this adapter; no model/runtime is opened.
"""
import json
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from maintenance_platform.app import create_app
from maintenance_platform.interpretation.service import RuntimeFault
from maintenance_platform.services import SessionService
from test_api import FakeClock

clock = FakeClock()


class SyntheticSearchAdapter:
    def generate(self, *, messages, schema, cancelled):
        data = json.loads(messages[-1]["content"])
        assert set(data) == {"target", "segments", "output_schema"}
        assert data["target"] == "search_conditions"
        text = "".join(s["text"] for s in data["segments"])
        if "모의 대기" in text:
            until = time.monotonic() + 10
            while time.monotonic() < until and not cancelled():
                time.sleep(0.02)
            raise RuntimeFault("RUNTIME_CANCELLED")
        if "모의 미설정" in text:
            raise RuntimeFault("MODEL_NOT_CONFIGURED")
        if "모의 시간 초과" in text:
            raise RuntimeFault("RUNTIME_TIMEOUT")
        if "모의 출력 오류" in text:
            return "invalid-synthetic-output"
        if "모의 만료" in text:
            clock.advance(minutes=61)
            return '{"candidates":[]}'
        clock.advance(seconds=6)
        return json.dumps({"candidates": [{"field": pair["properties"]["field"]["const"],
            "claim_id": pair["properties"]["claim_id"]["enum"][0]}
            for pair in schema["properties"]["candidates"]["items"].get("oneOf", [])]})


app = create_app(SessionService(clock=clock), interpretation_adapter=SyntheticSearchAdapter())
