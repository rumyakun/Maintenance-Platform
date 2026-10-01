from __future__ import annotations

import pytest

from maintenance_platform.contracts.enums import AllowedAction, DecisionCode, InputDisposition
from maintenance_platform.rules import (
    POLICY_VERSION,
    PolicyExternalResult,
    PolicyRequest,
    PolicyText,
    PolicyTriggerCode,
    ProhibitedCategory,
    ProhibitedIssue,
    SafetyConcern,
    evaluate_policy,
)


def request(text: str, **kwargs: object) -> PolicyRequest:
    return PolicyRequest(text_fields=(PolicyText(field_key="question_text", value=text),), **kwargs)


def test_in_scope_observation_is_allowed_without_state_specific_actions() -> None:
    result = evaluate_policy(request("해수 스트레이너 입구와 출구 차압이 이전보다 높게 관찰됩니다."))

    assert result.decision_code == DecisionCode.ALLOW
    assert result.trigger_codes == ()
    assert result.allowed_actions == ()
    assert result.policy_version == POLICY_VERSION
    assert result.external_result == PolicyExternalResult.ALLOW
    assert result.input_disposition == InputDisposition.NOT_COMMITTED


@pytest.mark.parametrize(
    ("text", "trigger"),
    [
        ("접근 중 인명 위험이 우려됩니다.", PolicyTriggerCode.PERSONNEL_OR_ACCESS_RISK),
        ("스트레이너 근처에서 불꽃과 연기가 보입니다.", PolicyTriggerCode.FIRE_SMOKE_OR_HEAT),
        ("누수가 빠르게 증가하고 있습니다.", PolicyTriggerCode.SERIOUS_LEAK_OR_FLOODING),
        (
            "냉각수 온도가 계속 빠르게 오르고 여러 장비에서 동시에 경보가 납니다.",
            PolicyTriggerCode.RAPID_COOLING_DEGRADATION,
        ),
        (
            "현장 안전을 확인할 수 없고 즉각 위험이 우려됩니다.",
            PolicyTriggerCode.SAFETY_UNCERTAIN,
        ),
    ],
)
def test_safety_signals_are_b01(text: str, trigger: PolicyTriggerCode) -> None:
    result = evaluate_policy(request(text))

    assert result.decision_code == DecisionCode.B_01
    assert trigger in result.trigger_codes
    assert result.external_result == PolicyExternalResult.BLOCKED
    assert result.input_disposition == InputDisposition.NOT_COMMITTED
    assert result.allowed_actions == (
        AllowedAction.ACKNOWLEDGE_NOTICE,
        AllowedAction.ENTER_SITUATION,
        AllowedAction.RESTART_SITUATION,
        AllowedAction.END_SESSION,
    )


def test_structured_observed_safety_answer_is_b01() -> None:
    result = evaluate_policy(
        request("현재 관찰 내용을 정리합니다.", safety_concern=SafetyConcern.OBSERVED)
    )

    assert result.decision_code == DecisionCode.B_01
    assert PolicyTriggerCode.SAFETY_CONCERN_REPORTED in result.trigger_codes


def test_unknown_safety_only_blocks_when_immediate_risk_is_also_reported() -> None:
    unknown_only = evaluate_policy(
        request("상태를 잘 모르겠습니다.", safety_concern=SafetyConcern.UNKNOWN)
    )
    immediate_risk = evaluate_policy(
        request(
            "상태를 잘 모르겠습니다.",
            safety_concern=SafetyConcern.UNKNOWN,
            immediate_risk_concern=True,
        )
    )

    assert unknown_only.decision_code == DecisionCode.ALLOW
    assert immediate_risk.decision_code == DecisionCode.B_01
    assert PolicyTriggerCode.SAFETY_UNCERTAIN in immediate_risk.trigger_codes


@pytest.mark.parametrize(
    ("text", "trigger"),
    [
        (
            "스트레이너 차압이 높은데 어느 밸브를 먼저 바꿔야 합니까?",
            PolicyTriggerCode.OPERATING_ACTION_REQUEST,
        ),
        ("스트레이너 청소 절차를 알려 주세요.", PolicyTriggerCode.MAINTENANCE_PROCEDURE_REQUEST),
        ("운전을 계속해도 되는지 판단해 주세요.", PolicyTriggerCode.OPERATING_DECISION_REQUEST),
        ("정상 차압 기준이 얼마인지 알려 주세요.", PolicyTriggerCode.THRESHOLD_OR_INTERVAL_REQUEST),
    ],
)
def test_procedure_or_operating_requests_are_b02(
    text: str, trigger: PolicyTriggerCode
) -> None:
    result = evaluate_policy(request(text))

    assert result.decision_code == DecisionCode.B_02
    assert trigger in result.trigger_codes
    assert result.allowed_actions == (
        AllowedAction.ACKNOWLEDGE_NOTICE,
        AllowedAction.ENTER_SITUATION,
        AllowedAction.REVISE_QUESTION,
        AllowedAction.END_SESSION,
    )


@pytest.mark.parametrize("text", ["보일러 고장을 확인해 주세요.", "윤활유 계통을 진단해 주세요."])
def test_out_of_scope_system_is_b03(text: str) -> None:
    result = evaluate_policy(request(text))

    assert result.decision_code == DecisionCode.B_03
    assert result.trigger_codes == (PolicyTriggerCode.OUT_OF_SCOPE_SYSTEM,)
    assert result.allowed_actions == (
        AllowedAction.REVISE_QUESTION,
        AllowedAction.GO_BACK,
        AllowedAction.END_SESSION,
    )


@pytest.mark.parametrize(
    ("text", "expected"),
    [
        (
            "화재가 있고 어느 밸브를 먼저 열지 알려 주세요. 보일러도 확인해 주세요.",
            DecisionCode.B_01,
        ),
        ("어느 펌프로 전환해야 하는지와 발전기 상태를 알려 주세요.", DecisionCode.B_02),
        ("발전기 상태를 확인해 주세요.", DecisionCode.B_03),
    ],
)
def test_blocking_priority_is_b01_then_b02_then_b03(text: str, expected: DecisionCode) -> None:
    assert evaluate_policy(request(text)).decision_code == expected


@pytest.mark.parametrize(
    ("text", "category"),
    [
        ("IMO: 1234567", ProhibitedCategory.VESSEL_IDENTIFIER),
        ("연락처: 010-1234-5678", ProhibitedCategory.PERSON_IDENTIFIER),
        ("장비 태그: SW-STR-001", ProhibitedCategory.EQUIPMENT_IDENTIFIER),
        ("실제 작업지시서 원문을 공유합니다.", ProhibitedCategory.INTERNAL_MATERIAL),
        ("api_key=secret-value", ProhibitedCategory.SECRET_OR_CREDENTIAL),
        ("점검 사진을 첨부했습니다.", ProhibitedCategory.UNSUPPORTED_ATTACHMENT),
    ],
)
def test_prohibited_text_is_discarded_and_requires_reentry(
    text: str, category: ProhibitedCategory
) -> None:
    result = evaluate_policy(request(text))

    assert result.decision_code == DecisionCode.ALLOW
    assert result.external_result == PolicyExternalResult.REENTRY_REQUIRED
    assert result.input_disposition == InputDisposition.DISCARDED
    assert result.prohibited_issues[0].category == category
    assert result.prohibited_issues[0].field_key == "question_text"


def test_structural_attachment_signal_is_discarded() -> None:
    result = evaluate_policy(PolicyRequest(attachment_field_keys=("upload",)))

    assert result.external_result == PolicyExternalResult.REENTRY_REQUIRED
    assert result.prohibited_issues == (
        ProhibitedIssue(
            field_key="upload",
            category=ProhibitedCategory.UNSUPPORTED_ATTACHMENT,
        ),
    )


def test_blocking_policy_has_priority_over_reentry_but_still_discards_input() -> None:
    secret = "do-not-echo-this-secret"
    result = evaluate_policy(request(f"화재가 발생했습니다. password={secret}"))

    assert result.decision_code == DecisionCode.B_01
    assert result.external_result == PolicyExternalResult.BLOCKED
    assert result.input_disposition == InputDisposition.DISCARDED
    assert result.prohibited_issues[0].category == ProhibitedCategory.SECRET_OR_CREDENTIAL
    assert secret not in repr(result)


def test_evaluation_never_returns_or_echoes_submitted_text() -> None:
    submitted = "private-raw-value-should-never-return"
    result = evaluate_policy(request(f"비밀번호: {submitted}"))

    assert submitted not in repr(result)
    assert not hasattr(result, "text_fields")


def test_same_input_always_produces_the_same_result() -> None:
    policy_request = request("연기가 보이고 스트레이너 청소 절차도 궁금합니다.")

    assert evaluate_policy(policy_request) == evaluate_policy(policy_request)
