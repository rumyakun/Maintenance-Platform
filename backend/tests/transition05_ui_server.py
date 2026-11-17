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
        if "observation" in data:
            text = data["observation"]
            if "모의 미설정" in text:
                raise RuntimeFault("MODEL_NOT_CONFIGURED")
            should_ask = data["allow_question"] and "차압" in text and "운전 중" not in text
            available_ids = [item["id"] for item in data["catalog"]]
            selected = available_ids if data["answer"] else available_ids[:1]
            return json.dumps({"questions": ["operating_state"] if should_ask else [], "excerpts": [data["observation"]], "catalog_ids": selected if "차압" in text else []})
        if "narrative" in data:
            return self.intake(data)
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

    @staticmethod
    def intake(data):
        text = data["narrative"]
        if "모의 미설정" in text:
            raise RuntimeFault("MODEL_NOT_CONFIGURED")
        possible = {"observer_role": "당직 기관사", "observation_time": "약 20분 전",
            "phenomenon": "차압 표시계가 흔들리는 사항 발견", "onset_time": "순찰 중 처음 발견",
            "trend": "표시가 반복해서 흔들림", "operating_state": "운전 중", "operating_context": "펌프 운전 중",
            "recent_change": "교대 후 작업 없음", "alarm_status": "경보 미확인" if "경보 미확인" in text else "경보 없음",
            "reporting_status": "아직 보고하지 않음", "action_status": "수행한 조치 없음"}
        return json.dumps({"excerpts": [{"field": field, "quote": quote} for field, quote in possible.items() if quote in text],
            "catalog_ids": [item["id"] for item in data["catalog"]] if "차압" in text else []})


app = create_app(SessionService(clock=clock), interpretation_adapter=SyntheticSearchAdapter())
