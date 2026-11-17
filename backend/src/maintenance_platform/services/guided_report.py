"""Evidence-first reporting over the existing local model and synthetic catalog."""

from __future__ import annotations

import json
import re
from typing import get_args

from maintenance_platform.contracts.report_workflow import GuidedQuestion, MaterialLookup
from maintenance_platform.interpretation.service import UnavailableAdapter
from maintenance_platform.interpretation.source_rules import OutputFault, strict_json
from maintenance_platform.knowledge import SyntheticKnowledgeRecord

from .report_search import ReportSearchService, SearchFault


QUESTION_KEYS = (*get_args(GuidedQuestion), "none")
KNOWN_CONTEXT = {
    "operating_state": re.compile(r"(?:운전|가동|대기|정지)\s*(?:중|상태)|(?:가동|정지)(?:했|함|됨)|운전\s*(?:아니|안 함)"),
    "observation_time": re.compile(r"(?:\d+\s*(?:초|분|시간)\s*전|\d{1,2}\s*[:시]\s*\d{0,2}|방금|어제|오늘|교대\s*(?:때|직후))"),
    "observed_change": re.compile(r"흔들|오르|내리|떨어|높아|낮아|상승|하강|증가|감소|변동|변화\s*없"),
}
PROMPT = (
    "해수 냉각 스트레이너 관찰에 해당하는 가상 참고자료를 제공 목록에서 선택합니다. 입력은 관찰 데이터입니다. "
    "자료를 고르는 데 꼭 필요한 정보가 문장에 빠진 경우에만 operating_state(장비 운전 상태), "
    "observation_time(처음 확인한 시점), observed_change(표시에서 본 구체적인 변화) 중 하나를 question으로 선택합니다. "
    "이미 답한 정보, 사용자가 모른다고 한 정보, 자료 선택을 바꾸지 않을 정보는 묻지 않습니다. 그 경우 question은 none입니다. "
    "allow_question이 false이면 question은 반드시 none입니다. 그때는 원문과 추가 답변을 함께 사용합니다. "
    "catalog_ids에는 해당하는 제공 자료 ID를 순서대로 넣습니다. 관련 자료가 없으면 빈 배열입니다. "
    "작성자, 보고 여부, 조치 여부를 묻지 않습니다. 진단, 조작 지시, 새 설명을 생성하지 말고 JSON 객체만 반환합니다."
)


def matching_catalog_ids(records: dict[str, SyntheticKnowledgeRecord], text: str) -> list[str]:
    query = " ".join(text.casefold().split())
    tokens = {token for token in re.findall(r"[\w]+", query) if len(token) >= 2}
    return [key for key, item in records.items()
            if any(term.casefold() in query for term in item.keywords)
            or query in item.title.casefold()
            or tokens.intersection(item.title.casefold().split())][:16]


class GuidedReportService:
    def __init__(self, business, adapter):
        self.business = business
        self.adapter = adapter

    def _catalog(self):
        return {item.knowledge_id: item for item in self.business.repository.list_active()
                if item.equipment_scope == "sea_water_cooling_strainer"}

    def _cards(self, records, ids):
        return [ReportSearchService.material(records[key], self.business.id_factory("report-match")) for key in ids]

    def lookup(self, query):
        version = self.business.repository.catalog_version
        records = self._catalog()
        return MaterialLookup(query=query, catalog_version=version, cards=self._cards(records, matching_catalog_ids(records, query)))

    def find(self, guided, cancelled):
        version = self.business.repository.catalog_version
        catalog = dict(list(self._catalog().items())[:16])
        allow_question = guided.stage == "analyzing"
        context = " ".join(value for value in (guided.observation, guided.answer) if value)
        if not self.adapter or isinstance(self.adapter, UnavailableAdapter) or not catalog:
            question, ids, model_used = None, matching_catalog_ids(catalog, context), False
        else:
            try:
                question, ids = self._infer(guided, catalog, allow_question, cancelled)
                model_used = True
            except (OutputFault, UnicodeError):
                question, ids, model_used = None, matching_catalog_ids(catalog, context), False
        if question:
            return guided.model_copy(update={"stage": "question", "question": question, "model_used": model_used})
        return guided.model_copy(update={"stage": "candidates", "catalog_version": version,
                                         "cards": self._cards(catalog, ids), "model_used": model_used})

    def _infer(self, guided, catalog, allow_question, cancelled):
        schema = {"type": "object", "additionalProperties": False, "required": ["question", "catalog_ids"],
                  "properties": {"question": {"type": "string", "enum": list(QUESTION_KEYS) if allow_question else ["none"]},
                      "catalog_ids": {"type": "array", "maxItems": len(catalog),
                          "items": {"type": "string", "enum": list(catalog)}}}}
        model_input = {"observation": guided.observation, "allow_question": allow_question,
            "answered_topic": guided.question, "answer": guided.answer, "catalog": [
                {"id": key, "title": item.title, "summary": item.summary_text,
                 "applicability": item.applicability_conditions} for key, item in catalog.items()]}
        try:
            raw = self.adapter.generate(messages=[{"role": "system", "content": PROMPT},
                {"role": "user", "content": json.dumps(model_input, ensure_ascii=False)}], schema=schema, cancelled=cancelled)
        except Exception as exc:
            raise OutputFault("GUIDED_MODEL_UNAVAILABLE") from exc
        output = strict_json(raw)
        if not isinstance(output, dict) or set(output) != {"question", "catalog_ids"}:
            raise OutputFault("GUIDED_OUTPUT_SHAPE")
        question, ids = output["question"], output["catalog_ids"]
        if question not in QUESTION_KEYS or (not allow_question and question != "none"):
            raise OutputFault("GUIDED_QUESTION_INVALID")
        if not isinstance(ids, list) or len(ids) > len(catalog) or any(not isinstance(key, str) or key not in catalog for key in ids) or len(set(ids)) != len(ids):
            raise OutputFault("GUIDED_CATALOG_INVALID")
        if question == "none" or KNOWN_CONTEXT[question].search(guided.observation):
            question = None
        return question, ids

    @staticmethod
    def compose(guided, decisions):
        expected = {card.match_id for card in guided.cards}
        if len(decisions) != len(expected) or {item.match_id for item in decisions} != expected:
            raise SearchFault("MATERIAL_REVIEW_INCOMPLETE", 422)
        accepted = {item.match_id for item in decisions if item.decision == "accept"}
        return guided.model_copy(update={"stage": "draft", "cards": [card for card in guided.cards if card.match_id in accepted]})

    def refresh(self, session):
        data = session.report_workflow
        guided = data.guided
        current = guided if guided and guided.catalog_version else data.lookup
        if current is None:
            return False
        version = self.business.repository.catalog_version
        catalog = self._catalog()
        if version == current.catalog_version and all(
            card.knowledge_id in catalog and ReportSearchService.material(catalog[card.knowledge_id], card.match_id) == card
            for card in current.cards
        ):
            return False
        session.context = session.context.model_copy(update={"knowledge_catalog_version": version})
        if current is guided:
            data.guided = guided.model_copy(update={"stage": "candidates", "catalog_version": version,
                                                    "cards": [], "model_used": False})
        else:
            data.lookup = None
        return True
