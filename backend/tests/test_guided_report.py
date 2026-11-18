"""Evidence-first report operations through the real HTTP and memory-session boundary."""

import json

import pytest
from fastapi.testclient import TestClient

from maintenance_platform.app import create_app
from maintenance_platform.interpretation.service import UnavailableAdapter
from maintenance_platform.services import SessionService
from test_report_workflow import Clock, body, post


OBSERVATION = "약 20분 전 차압 표시계가 흔들리는 사항 발견"


def start(client, mode="guided"):
    return client.post("/api/report-v1/sessions/start", json={
        "contract_version": "report-v1", "operation": "start_session", "request_id": "start", "mode": mode,
    }).json()


class Model:
    def __init__(self, question="operating_state"):
        self.question = question
        self.inputs = []

    def generate(self, *, messages, schema, cancelled):
        data = json.loads(messages[-1]["content"])
        self.inputs.append(data)
        ids = [item["id"] for item in data["catalog"]]
        return json.dumps({"questions": [self.question] if data["allow_question"] and self.question != "none" else [], "excerpts": [data["observation"]],
                           "catalog_ids": ids if data["answer"] else ids[:1]})


def client_with(adapter):
    return TestClient(create_app(SessionService(clock=Clock()), interpretation_adapter=adapter))


def test_one_answer_changes_the_candidates_and_only_adopted_cards_make_the_draft():
    adapter = Model()
    client = client_with(adapter)
    state = start(client)
    assert "update_report" not in state["allowed_operations"]
    assert post(client, state, "update_guided_author", "early-role", author_role="당직 기관사").status_code == 409
    state = post(client, state, "begin_guided_report", "observe", narrative=OBSERVATION).json()
    assert state["outcome"] == "needs_input"
    assert state["snapshot"]["guided"]["question"] == "operating_state"
    assert state["snapshot"]["guided"]["cards"] == []
    answer_request = body(state, "answer_guided_report", "answer", narrative="운전 중이었고 차압 표시만 변동했습니다.")
    state = client.post("/api/report-v1/session-operations", json=answer_request).json()
    assert client.post("/api/report-v1/session-operations", json=answer_request).json()["replayed"]
    assert len(adapter.inputs) == 2
    assert adapter.inputs[1]["observation"] == OBSERVATION
    assert adapter.inputs[1]["answer"] == answer_request["narrative"]
    assert adapter.inputs[1]["allow_question"] is False
    assert post(client, state, "answer_guided_report", "again").status_code == 409
    guided = state["snapshot"]["guided"]
    accept, omit = [card["match_id"] for card in guided["cards"]]
    decision = {"match_id": accept, "decision": "accept", "limitation_acknowledged": True}
    assert post(client, state, "compose_guided_draft", "incomplete", material_decisions=[decision]).status_code == 422
    state = post(client, state, "compose_guided_draft", "compose", material_decisions=[
        decision, {"match_id": omit, "decision": "omit"},
    ]).json()
    assert state["snapshot"]["guided"]["stage"] == "draft"
    assert [card["match_id"] for card in state["snapshot"]["guided"]["cards"]] == [accept]
    assert "author_role" not in state["snapshot"]["guided"]
    state = post(client, state, "update_guided_author", "role", author_role="당직 기관사").json()
    assert state["snapshot"]["guided"]["author_role"] == "당직 기관사"


@pytest.mark.parametrize("model", [Model("observation_time"), UnavailableAdapter()])
def test_known_time_or_missing_model_does_not_force_a_question(model):
    client = client_with(model)
    state = post(client, start(client), "begin_guided_report", "ready", narrative=OBSERVATION).json()
    assert state["snapshot"]["guided"]["stage"] == "candidates"
    assert state["snapshot"]["guided"]["cards"]
    assert "answer_guided_report" not in state["allowed_operations"]


def test_unknown_answer_still_exhausts_the_question():
    client = client_with(Model())
    state = post(client, start(client), "begin_guided_report", "observe", narrative=OBSERVATION).json()
    state = post(client, state, "answer_guided_report", "unknown").json()
    assert state["snapshot"]["guided"]["stage"] == "candidates"
    assert "answer" not in state["snapshot"]["guided"]
    assert "answer_guided_report" not in state["allowed_operations"]


def test_model_attempt_to_ask_a_second_question_uses_catalog_fallback():
    class RepeatingModel(Model):
        def generate(self, **kwargs):
            result = json.loads(super().generate(**kwargs))
            result["questions"] = ["operating_state"]
            return json.dumps(result)

    client = client_with(RepeatingModel())
    state = post(client, start(client), "begin_guided_report", "observe", narrative=OBSERVATION).json()
    state = post(client, state, "answer_guided_report", "answer", narrative="운전 중이었습니다.").json()
    guided = state["snapshot"]["guided"]
    assert guided["stage"] == "candidates" and guided["model_used"] is False
    assert guided["cards"] and "answer_guided_report" not in state["allowed_operations"]


def test_safety_precedes_model_and_browse_is_read_only():
    adapter = Model()
    client = client_with(adapter)
    held = post(client, start(client), "begin_guided_report", "danger", narrative="스트레이너 근처 화재").json()
    assert held["state_code"] == "B-01" and "snapshot" not in held and not adapter.inputs
    client = client_with(adapter)
    state = post(client, start(client, "browse"), "lookup_materials", "lookup", lookup_query="차압 표시계").json()
    assert state["snapshot"]["lookup"]["cards"]
    assert "public_references" not in state["snapshot"]["lookup"]
    assert "compose_guided_draft" not in state["allowed_operations"]
    assert "select_material" not in state["allowed_operations"]


def test_public_references_use_current_session_ids_and_survive_as_citations_in_the_draft():
    client = TestClient(create_app(SessionService(clock=Clock()), interpretation_adapter=UnavailableAdapter(),
                                   report_public_references_enabled=True))
    browse = start(client, "browse")
    assert len(browse["snapshot"]["lookup"]["public_references"]) == 5
    lookup = post(client, browse, "lookup_materials", "lookup", lookup_query="차압").json()
    browse_cards = lookup["snapshot"]["lookup"]["public_references"]
    assert sum(card["matches_query"] for card in browse_cards) == 2
    assert "compose_guided_draft" not in lookup["allowed_operations"]

    session = client.post("/api/report-v1/sessions/start", json={
        "contract_version": "report-v1", "operation": "start_session", "request_id": "report", "mode": "guided",
    }).json()
    state = post(client, session, "begin_guided_report", "observe", narrative=OBSERVATION).json()
    guided = state["snapshot"]["guided"]
    assert guided["model_used"] is False
    refs = guided["public_references"]
    adopt = refs[0]
    omit = [{"match_id": card["match_id"], "decision": "omit"} for card in guided["cards"]]
    accept = {"match_id": adopt["match_id"], "decision": "accept", "limitation_acknowledged": True}
    foreign = {**accept, "match_id": browse_cards[0]["match_id"]}
    for name, decisions in (
        ("foreign", [*omit, foreign]),
        ("duplicate", [*omit, accept, accept]),
        ("unacknowledged", [*omit, {"match_id": adopt["match_id"], "decision": "accept"}]),
    ):
        result = post(client, state, "compose_guided_draft", name, material_decisions=decisions)
        assert result.status_code == 422

    draft_request = body(state, "compose_guided_draft", "compose", material_decisions=[*omit, accept])
    assert client.post("/api/report-v1/session-operations", json=draft_request).status_code == 200
    replay = client.post("/api/report-v1/session-operations", json=draft_request).json()
    assert replay["replayed"]
    draft = replay["snapshot"]["guided"]
    assert draft["stage"] == "draft" and draft["cards"] == []
    assert draft["public_references"] == [adopt]
    assert adopt["review_state"] == "expert_review_pending"
    assert adopt["source"]["publisher_document"] == "MAIB Safety Digest 1/2023"
    assert adopt["source"]["locator"] == "인쇄 4쪽, 사례 1"


def test_follow_up_safety_uses_original_and_answer_together():
    adapter = Model()
    client = client_with(adapter)
    state = post(client, start(client), "begin_guided_report", "observe", narrative="스트레이너 냉각수 압력").json()
    assert state["snapshot"]["guided"]["stage"] == "question"
    held = post(client, state, "answer_guided_report", "answer", narrative="급격히 하강했습니다.", handoff_requested=True).json()
    assert held["state_code"] == "B-01" and held["handoff_allowed"] is True
    assert "snapshot" not in held and len(adapter.inputs) == 1

def test_multiple_missing_fields_and_exact_source_excerpts_reach_draft():
    class AnalysisModel(Model):
        def generate(self, **kwargs):
            data = json.loads(kwargs["messages"][-1]["content"])
            return json.dumps({
                "questions": ["persistence", "temperature_values", "observation_time"] if data["allow_question"] else [],
                "excerpts": [data["observation"]],
                "catalog_ids": [data["catalog"][0]["id"]],
            })
    client = client_with(AnalysisModel())
    source = "차압계 표시가 흔들렸으며 냉각수 온도가 올라갔습니다"
    state = post(client, start(client), "begin_guided_report", "observe", narrative=source).json()
    guided = state["snapshot"]["guided"]
    assert guided["questions"] == ["persistence", "temperature_values", "observation_time"]
    assert guided["excerpts"] == [source]
    answer = "현재도 지속, 온도는 모름, 10분 전 관찰"
    state = post(client, state, "answer_guided_report", "answer", narrative=answer).json()
    guided = state["snapshot"]["guided"]
    assert guided["answer"] == answer
    assert guided["analysis_status"] == "complete"
    state = post(client, state, "compose_guided_draft", "draft", material_decisions=[
        {"match_id": card["match_id"], "decision": "omit"} for card in guided["cards"]
    ]).json()
    assert state["snapshot"]["guided"]["answer"] == answer
