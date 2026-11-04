"""Deterministic report completeness and reference-only RP projections."""

from __future__ import annotations

import re

from pydantic import BaseModel

from maintenance_platform.contracts.report_workflow import (
    ActionContext, ComparisonContext, MeasurementContext, ReceivedContext,
    ReportIssue, ReportRecord, ReportSection, ReportingContext, TextAnswer, TimeAnswer,
)


REQUIRED_FACT_FIELDS = ("phenomenon", "onset_time", "trend", "operating_context", "recent_change")
_COMPARISON = re.compile(r"평소|평상시|전보다|이전보다|비교")
SECTION_TITLES = (
    "기본 정보", "관찰 현상", "계측 기록", "운전·환경 맥락", "관련 경보·연관 관찰",
    "전달받은 정보", "사용자 추정", "안전 관련 응답", "책임자 보고 상태", "기수행 조치",
    "미확인·확인 불가·상충", "선택한 참고자료",
)


def answer_paths(value: object, path: str = "record"):
    """Schema paths only; no user-provided keys or values in issue locations."""
    if isinstance(value, (TextAnswer, TimeAnswer)):
        yield path, value
    elif isinstance(value, BaseModel):
        for name in type(value).model_fields:
            yield from answer_paths(getattr(value, name), f"{path}.{name}")
    elif isinstance(value, list):
        for index, item in enumerate(value):
            yield from answer_paths(item, f"{path}.{index}")


def report_issues(record: ReportRecord) -> list[ReportIssue]:
    issues: list[ReportIssue] = []

    def require(answer, path):
        if answer.resolution in {"missing", "conflicting"}:
            issue = ReportIssue(field_path=path, code="required" if answer.resolution == "missing" else "conflicting")
            if issue not in issues:
                issues.append(issue)

    require(record.observation_time, "record.observation_time")
    require(record.equipment_context.operating_state, "record.equipment_context.operating_state")
    for name in ("alarm_status", "reporting_status", "action_status"):
        require(getattr(record, name), f"record.{name}")
    if any(e.field_key == "measurement" for e in record.entries) or record.measurement_status.resolution != "missing":
        require(record.measurement_status, "record.measurement_status")
    for field in REQUIRED_FACT_FIELDS:
        if not any(e.field_key == field for e in record.entries):
            issues.append(ReportIssue(field_path=f"record.entries.{field}", code="required"))
    for field, status, present_value in (
        ("measurement", record.measurement_status, "recorded"),
        ("alarm", record.alarm_status, "present"),
        ("reporting", record.reporting_status, "reported"),
        ("performed_action", record.action_status, "performed"),
    ):
        if status.resolution == "answered" and status.value == present_value:
            if not any(e.field_key == field for e in record.entries):
                issues.append(ReportIssue(field_path=f"record.entries.{field}", code="required"))

    groups: dict[tuple, list[tuple[int, object]]] = {}
    for index, entry in enumerate(record.entries):
        path = f"record.entries.{index}"
        require(entry.content, f"{path}.content")
        known = entry.content.resolution in {"answered", "conflicting"}
        required_event = (
            (entry.field_key == "alarm" and record.alarm_status.value == "present")
            or (entry.field_key == "reporting" and record.reporting_status.value == "reported")
            or (entry.field_key == "performed_action" and record.action_status.value == "performed")
        )
        if not known and not required_event:
            continue
        if entry.quality_state == "received":
            received = entry.received or ReceivedContext()
            require(received.role, f"{path}.received.role")
            require(received.time, f"{path}.received.time")
        if entry.field_key == "measurement":
            measurement = entry.measurement or MeasurementContext()
            for name in ("unit", "measurement_point", "instrument_source", "time"):
                require(getattr(measurement, name), f"{path}.measurement.{name}")
        if entry.field_key == "alarm":
            require(entry.occurrence_time, f"{path}.occurrence_time")
        if entry.field_key == "reporting":
            reporting = entry.reporting or ReportingContext()
            require(reporting.target_role, f"{path}.reporting.target_role")
            require(reporting.time, f"{path}.reporting.time")
        if entry.field_key == "performed_action":
            action = entry.performed_action or ActionContext()
            for name in ("time", "observed_result", "approval"):
                require(getattr(action, name), f"{path}.performed_action.{name}")
        if entry.comparison is not None or _COMPARISON.search(entry.content.value or ""):
            comparison = entry.comparison or ComparisonContext()
            require(comparison.baseline, f"{path}.comparison.baseline")
            require(comparison.time, f"{path}.comparison.time")
        # Explicitly marked conflicts anywhere, including optional contexts, block.
        for answer_path, answer in answer_paths(entry, path):
            if answer.resolution == "conflicting":
                require(answer, answer_path)
        if entry.context_key is not None:
            measurement = entry.measurement
            context = (
                measurement.measurement_point.model_dump_json(),
                measurement.time.model_dump_json(), measurement.unit.model_dump_json(),
                measurement.instrument_source.model_dump_json(),
            ) if measurement else (entry.occurrence_time.model_dump_json(),)
            key = (entry.field_key, entry.context_key, *context)
            signature = measurement.numeric_value if measurement and measurement.numeric_value is not None else entry.content.value
            groups.setdefault(key, []).append((index, signature))
    for entries in groups.values():
        if len({signature for _, signature in entries}) > 1:
            for index, _ in entries:
                issue = ReportIssue(field_path=f"record.entries.{index}.content", code="conflicting")
                if issue not in issues:
                    issues.append(issue)
    return issues


def report_sections(record: ReportRecord, selection_refs=()) -> list[ReportSection]:
    """Arrange current references only; never produce facts or instructions."""
    field_sets = (
        (), ("description", "phenomenon", "onset_time", "trend"), ("measurement",),
        ("operating_context", "recent_change", "environment"),
        ("alarm", "related_observation", "impact_scope"), (), (), (),
        ("reporting",), ("performed_action",), ("unknown_items",), (),
    )
    base_fields = {
        1: ["record.observer_role", "record.equipment_context.functional_label",
            "record.equipment_context.operating_state", "record.observation_time"],
        3: ["record.measurement_status"], 5: ["record.alarm_status"],
        8: ["record.safety"], 9: ["record.reporting_status"], 10: ["record.action_status"],
    }
    if record.equipment_context.functional_location is not None:
        base_fields[1].append("record.equipment_context.functional_location")
    if record.memo is not None:
        base_fields[2] = ["record.memo"]
    sections = []
    for number, (title, fields) in enumerate(zip(SECTION_TITLES, field_sets, strict=True), 1):
        refs = [entry.entry_id for entry in record.entries if entry.field_key in fields]
        paths = list(base_fields.get(number, []))
        if number in {6, 7}:
            quality = "received" if number == 6 else "estimated"
            refs = [entry.entry_id for entry in record.entries if entry.quality_state == quality]
        if number == 11:
            paths = [path for path, answer in answer_paths(record) if answer.resolution in {"unknown", "unavailable", "conflicting"}]
            refs = list(dict.fromkeys([*refs, *[
                entry.entry_id for entry in record.entries
                if any(answer.resolution in {"unknown", "unavailable", "conflicting"} for _, answer in answer_paths(entry))
            ]]))
        empty_key = None
        if number == 12:
            empty_key = None if selection_refs else "report.no_selected_materials_no_actual_evidence"
        elif number == 3 and not refs:
            empty_key = ("report.rp_03.no_entries" if record.measurement_status.value == "none"
                         else "report.rp_03.not_included")
        elif not refs and number in {6, 7, 11}:
            empty_key = f"report.rp_{number:02d}.no_entries"
        sections.append(ReportSection(section_id=f"RP-{number:02d}", title=title,
                                      field_refs=paths, entry_refs=refs, empty_message_key=empty_key,
                                      selection_refs=list(selection_refs) if number == 12 and selection_refs else None))
    return sections
