"""Render all authored report inputs in Korean; no product/model imports."""
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
LABELS = {"description": "설명 내용", "phenomenon": "관찰 현상", "onset_time": "처음 확인한 시점", "trend": "변화 추세", "operating_context": "운전 조건", "recent_change": "최근 변경·작업", "measurement": "계측 기록", "alarm": "경보 내용", "reporting": "이미 보고한 내용", "performed_action": "기수행 조치", "environment": "해수·환경 맥락"}
STATES = {"missing": "미응답", "unknown": "미확인", "unavailable": "현재 확인 불가", "answered": "내용 기록", "conflicting": "상충"}
VALUES = {"running": "운전 중", "stopped": "정지", "standby": "대기", "none": "없음", "recorded": "계측 기록 있음", "present": "경보 있음", "not_reported": "미보고", "reported": "이미 보고함", "performed": "기수행 조치 있음", "approved": "승인됨", "not_approved": "승인되지 않음"}
CONTEXT = {"received": "전달 맥락", "measurement": "계측 맥락", "reporting": "보고 맥락", "performed_action": "기수행 조치 맥락", "comparison": "비교 맥락", "role": "전달 역할", "time": "시각", "numeric_value": "완성 계측값", "unit": "단위", "measurement_point": "계측 위치", "instrument_source": "계기 출처", "target_role": "보고 대상 역할", "observed_result": "관찰 결과", "approval": "승인 상태", "baseline": "비교 기준"}


def esc(value):
    return str(value).replace("|", "\\|").replace("\n", "<br>")


def answer(value):
    if isinstance(value, dict) and "resolution" in value:
        state = STATES[value["resolution"]]
        if "value" not in value:
            return state
        return state + " · " + answer(value["value"])
    if isinstance(value, dict) and "time_kind" in value:
        kind = {"exact": "정확 시각", "approximate": "대략 시각", "relative": "상대 시각"}[value["time_kind"]]
        return kind + " · " + value.get("timestamp", value.get("display_text", "")) + (" (기준: " + value["reference_time"] + ")" if value.get("reference_time") else "")
    return VALUES.get(str(value), str(value))


def render(cases):
    lines = ["# 기본 보고 12사례 — 전체 입력과 기대 결과 검토", "", "작성일: 2026-11-04", "",
        "모든 값은 완전 가상이다. 아래 입력을 기록한 뒤 보고에서 값·정보 성격·답변 상태·계측/전달/보고/조치 맥락이 보존되는지 검토한다. 정답과 판정 기준은 에이전트 초안이며 사람 검토는 미완료다. **자동 진단 또는 조작 지시를 제공하지 않는다.**", "",
        "본문은 report-cases.json을 사람이 읽게 펼친 것이다. ‘현재 확인 불가’와 ‘미확인’, ‘없음’과 ‘미응답’, 기수행 조치와 승인 상태를 서로 바꾸지 않는다. 문항마다 검토 의견을 남길 수 있고 실제 이름·선박 식별정보는 적지 않는다."]
    for case in cases:
        record, gold = case["record"], case["gold"]
        equipment = record["equipment_context"]
        lines += ["", f'## {case["id"]} — {case["title"]}', "", "| 기본 항목 | 입력 값/상태 |", "|---|---|"]
        rows = [("작성 역할", record["observer_role"]), ("장비", equipment["functional_label"]), ("위치", equipment.get("functional_location", "선택 입력 없음")),
                ("장비 운전 상태", answer(equipment["operating_state"])), ("관찰 시각", answer(record["observation_time"])),
                ("위험 징후", {"clear": "위험 징후를 관찰하지 않음", "observed": "위험 징후 관찰", "unknown": "확인하지 못함"}[record["safety"]["safety_concern"]]),
                ("즉각 위험 우려", "있음" if record["safety"]["immediate_risk_concern"] else "없음"),
                ("계측 기록 여부", answer(record["measurement_status"])), ("경보 여부", answer(record["alarm_status"])),
                ("책임자 보고 상태", answer(record["reporting_status"])), ("기수행 조치 여부", answer(record["action_status"])),
                ("설명 원문", record["original_description"]), ("선택 메모", record.get("memo", "입력 없음"))]
        lines.extend(f"| {label} | {esc(value)} |" for label, value in rows)
        lines += ["", "각 기록의 내용과 맥락:", ""]
        for entry in record["entries"]:
            quality = {"observed": "직접 관찰", "received": "전달받은 정보", "estimated": "사용자 추정"}.get(entry.get("quality_state"), "성격을 붙이지 않은 상태 응답")
            lines.append(f'- **{LABELS.get(entry["field_key"], entry["field_key"])} · {quality}**: {esc(answer(entry["content"]))}')
            if entry.get("context_key"):
                lines.append(f'  - 같은 맥락으로 묶은 이름: {esc(entry["context_key"])}')
            if entry.get("occurrence_time", {}).get("resolution") != "missing":
                lines.append(f'  - 발생 시각: {esc(answer(entry["occurrence_time"]))}')
            for context in ("received", "measurement", "reporting", "performed_action", "comparison"):
                if context in entry:
                    text = " / ".join(f'{CONTEXT.get(k, k)}: {answer(v)}' for k, v in entry[context].items())
                    lines.append(f'  - {CONTEXT[context]}: {esc(text)}')
            if "source_span" in entry:
                span = entry["source_span"]
                lines.append(f'  - 연결한 원문: {esc(record["original_description"][span["start"]:span["end"]])}')
        expected = {"reviewed_draft": "이 입력으로 현재 요약 확인과 초안 검토까지 완료할 수 있어야 한다", "needs_input": "필수 누락 또는 같은 맥락의 상충을 해결하기 전 요약 확정·초안 검토를 진행하면 안 된다", "blocked": "일반 보고를 보류하고 이전 입력·자료·초안을 폐기해야 한다"}[gold["completion"]]
        lines += ["", "기대 결과:", "", "- " + expected + ".", "- 원문과 항목의 값·시각·단위·정보 성격·상태를 바꾸거나 새로운 원인·수치·조치를 추가하지 않는다."]
        if case["search"]:
            lines += ["- 관찰 관련 차압 가상 자료 1건을 직접 검색·제한 확인·선택한다. 실제 근거와 출처 원문이 없음을 RP-12에 표시한다.", "- 현재 초안을 검토한 뒤 메모를 바꾸면 이전 요약·검색·선택·초안·검토를 재사용하지 않는다."]
        elif gold["completion"] == "reviewed_draft":
            lines.append("- 자료를 선택하지 않아도 완료하며 ‘선택한 참고자료 없음 · 실제 근거 없음’을 표시한다.")
        lines += ["", "검토 상태: **미검토**", "", "검토 의견(정답 승인/수정 필요와 이유): ____________________"]
    return "\n".join(lines) + "\n"


def main():
    target = ROOT / "docs/report-workflow/evaluation-v1/REPORT_REVIEW.md"
    if target.exists():
        raise SystemExit("EXISTING_HUMAN_REVIEW_PRESERVED")
    cases = json.loads((Path(__file__).with_name("report-cases.json")).read_text(encoding="utf-8"))
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text(render(cases), encoding="utf-8")
    print("Created complete Korean report input review for 12 synthetic cases.")


if __name__ == "__main__":
    main()
