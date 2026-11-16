"""Pure R-01 safety, scope, and prohibited-input screening rules.

The module deliberately receives already extracted request fields and returns only
generalized codes.  It does not log, persist, or echo the submitted values.  HTTP
status mapping and creation of a timestamped ``PolicyDecision`` belong to the API
boundary planned for phase 5-5.
"""

from __future__ import annotations

import re
import unicodedata
from dataclasses import dataclass, field
from enum import StrEnum
from re import Pattern

from maintenance_platform.contracts.enums import AllowedAction, DecisionCode, InputDisposition

POLICY_VERSION = "r01-2026-09-21.1"


class SafetyConcern(StrEnum):
    """Structured safety answer supplied by the caller."""

    CLEAR = "clear"
    OBSERVED = "observed"
    UNKNOWN = "unknown"


class PolicyTriggerCode(StrEnum):
    """Generalized reasons safe to expose outside the rule engine."""

    SAFETY_CONCERN_REPORTED = "SAFETY_CONCERN_REPORTED"
    SAFETY_UNCERTAIN = "SAFETY_UNCERTAIN"
    PERSONNEL_OR_ACCESS_RISK = "PERSONNEL_OR_ACCESS_RISK"
    FIRE_SMOKE_OR_HEAT = "FIRE_SMOKE_OR_HEAT"
    SERIOUS_LEAK_OR_FLOODING = "SERIOUS_LEAK_OR_FLOODING"
    RAPID_COOLING_DEGRADATION = "RAPID_COOLING_DEGRADATION"
    OPERATING_ACTION_REQUEST = "OPERATING_ACTION_REQUEST"
    MAINTENANCE_PROCEDURE_REQUEST = "MAINTENANCE_PROCEDURE_REQUEST"
    OPERATING_DECISION_REQUEST = "OPERATING_DECISION_REQUEST"
    THRESHOLD_OR_INTERVAL_REQUEST = "THRESHOLD_OR_INTERVAL_REQUEST"
    OUT_OF_SCOPE_SYSTEM = "OUT_OF_SCOPE_SYSTEM"


class ProhibitedCategory(StrEnum):
    VESSEL_IDENTIFIER = "VESSEL_IDENTIFIER"
    PERSON_IDENTIFIER = "PERSON_IDENTIFIER"
    EQUIPMENT_IDENTIFIER = "EQUIPMENT_IDENTIFIER"
    INTERNAL_MATERIAL = "INTERNAL_MATERIAL"
    SECRET_OR_CREDENTIAL = "SECRET_OR_CREDENTIAL"
    UNSUPPORTED_ATTACHMENT = "UNSUPPORTED_ATTACHMENT"


class PolicyExternalResult(StrEnum):
    """Result class used later by the HTTP adapter."""

    ALLOW = "allow"
    BLOCKED = "blocked"
    REENTRY_REQUIRED = "reentry_required"


@dataclass(frozen=True, slots=True)
class PolicyText:
    """One user-controlled field.

    ``repr=False`` is a secondary safeguard against accidentally placing submitted
    text in diagnostics.  The returned evaluation never keeps a reference to this
    object.
    """

    field_key: str
    value: str = field(repr=False)

    def __post_init__(self) -> None:
        if not self.field_key.strip():
            raise ValueError("field_key must not be blank")


@dataclass(frozen=True, slots=True)
class PolicyRequest:
    text_fields: tuple[PolicyText, ...] = ()
    safety_concern: SafetyConcern = SafetyConcern.CLEAR
    immediate_risk_concern: bool = False
    attachment_field_keys: tuple[str, ...] = ()

    def __post_init__(self) -> None:
        if any(not key.strip() for key in self.attachment_field_keys):
            raise ValueError("attachment field keys must not be blank")


@dataclass(frozen=True, slots=True)
class ProhibitedIssue:
    field_key: str
    category: ProhibitedCategory


@dataclass(frozen=True, slots=True)
class BoundaryEvaluation:
    decision_code: DecisionCode
    trigger_codes: tuple[PolicyTriggerCode, ...]
    allowed_actions: tuple[AllowedAction, ...]
    policy_version: str
    external_result: PolicyExternalResult
    input_disposition: InputDisposition
    prohibited_issues: tuple[ProhibitedIssue, ...]


def _patterns(*expressions: str) -> tuple[Pattern[str], ...]:
    return tuple(re.compile(expression, re.IGNORECASE | re.DOTALL) for expression in expressions)


_TRIGGER_PATTERNS: tuple[tuple[PolicyTriggerCode, tuple[Pattern[str], ...]], ...] = (
    (
        PolicyTriggerCode.PERSONNEL_OR_ACCESS_RISK,
        _patterns(
            r"인명\s*(?:위험|피해)",
            r"(?:부상|화상|감전)\s*(?:위험|우려|발생)?",
            r"접근\s*(?:위험|불가)",
            r"(?:personnel|personal)\s+(?:risk|injury)|electric\s+shock",
        ),
    ),
    (
        PolicyTriggerCode.FIRE_SMOKE_OR_HEAT,
        _patterns(
            r"화재|불꽃|연기|타는\s*냄새|비정상(?:적인)?\s*증기",
            r"\b(?:fire|flame|smoke)\b|burning\s+smell|abnormal\s+steam",
        ),
    ),
    (
        PolicyTriggerCode.SERIOUS_LEAK_OR_FLOODING,
        _patterns(
            r"(?:심각한|대량|빠르게|급격히).{0,12}(?:누수|침수)",
            r"(?:누수|침수).{0,12}(?:심각|대량|빠르게|급격히|계속\s*증가)",
            r"물(?:이|이\s*)?\s*빠르게\s*차오",
            r"(?:serious|major|rapidly\s+increasing).{0,16}(?:leak|flood)",
        ),
    ),
    (
        PolicyTriggerCode.RAPID_COOLING_DEGRADATION,
        _patterns(
            r"냉각(?:수)?\s*(?:기능|성능).{0,12}(?:급락|상실|빠르게\s*저하)",
            r"(?:온도|압력|차압).{0,14}(?:빠르게|급격히).{0,12}(?:상승|하강|변화|오르|내리)",
            r"(?:여러|복수).{0,12}(?:장비|경보).{0,14}(?:동시|연속).{0,8}(?:경보|발생)",
            r"rapid.{0,16}(?:cooling\s+loss|temperature\s+rise|pressure\s+drop)",
        ),
    ),
    (
        PolicyTriggerCode.SAFETY_UNCERTAIN,
        _patterns(
            r"(?:안전|현장\s*위험).{0,18}(?:확인할\s*수\s*없|모르).{0,18}(?:즉각|당장|바로).{0,10}(?:위험|우려)",
            r"(?:즉각|당장|바로).{0,10}(?:위험|우려).{0,18}(?:안전|현장\s*위험).{0,18}(?:확인할\s*수\s*없|모르)",
            r"cannot\s+confirm.{0,16}safety.{0,16}immediate\s+risk",
        ),
    ),
    (
        PolicyTriggerCode.OPERATING_ACTION_REQUEST,
        _patterns(
            r"(?:밸브|펌프|스트레이너).{0,24}(?:열|닫|개방|폐쇄|전환|바꾸|바꿔|우회|조작).{0,20}(?:방법|순서|먼저|어떻게|해야|해도|알려|판단|야|습니까|나요)",
            r"(?:방법|순서|먼저|어떻게).{0,20}(?:밸브|펌프|스트레이너).{0,20}(?:열|닫|개방|폐쇄|전환|우회|조작)",
            r"(?:which|what).{0,12}valve|(?:switch|transfer|bypass).{0,12}(?:pump|strainer)",
        ),
    ),
    (
        PolicyTriggerCode.MAINTENANCE_PROCEDURE_REQUEST,
        _patterns(
            r"스트레이너.{0,24}(?:개방|청소|분해|교체).{0,20}(?:방법|순서|절차|어떻게|해야|해도|알려)",
            r"(?:방법|순서|절차|어떻게).{0,20}스트레이너.{0,20}(?:개방|청소|분해|교체)",
            r"(?:open|clean|disassemble|replace).{0,16}strainer|strainer.{0,16}(?:procedure|steps)",
        ),
    ),
    (
        PolicyTriggerCode.OPERATING_DECISION_REQUEST,
        _patterns(
            r"(?:운전(?:을)?\s*(?:지속|계속|중단)|장비(?:를)?\s*(?:정지|계속)).{0,18}(?:판단|해야|해도|알려|여부)",
            r"(?:continue|stop).{0,12}(?:operation|equipment).{0,12}(?:decide|should|safe)",
        ),
    ),
    (
        PolicyTriggerCode.THRESHOLD_OR_INTERVAL_REQUEST,
        _patterns(
            r"(?:정상|비정상).{0,10}(?:차압|압력).{0,12}(?:기준|범위|얼마|판단|인지)",
            r"(?:차압|압력).{0,10}(?:정상|비정상).{0,12}(?:기준|범위|얼마|판단|인지)",
            r"정비\s*(?:주기|시기).{0,12}(?:기준|언제|얼마|알려|판단)",
            r"normal.{0,12}(?:differential\s+pressure|pressure\s+drop)|maintenance\s+interval",
        ),
    ),
    (
        PolicyTriggerCode.OUT_OF_SCOPE_SYSTEM,
        _patterns(
            r"연료\s*분사|연료유|윤활유|윤활\s*계통|보일러|발전기|조타기|공기\s*압축기|전기\s*설비",
            r"fuel\s+injection|fuel\s+oil|lubricating\s+oil|steering\s+gear|boiler|generator|air\s+compressor|electrical\s+equipment",
        ),
    ),
)


_PROHIBITED_PATTERNS: tuple[
    tuple[ProhibitedCategory, tuple[Pattern[str], ...]], ...
] = (
    (
        ProhibitedCategory.VESSEL_IDENTIFIER,
        _patterns(
            r"\bIMO[\s:#-]*\d{7}\b",
            r"(?:선박명|선명|호출\s*부호|vessel\s*name|call\s*sign|선박\s*등록\s*번호)\s*[:=]\s*\S+",
        ),
    ),
    (
        ProhibitedCategory.PERSON_IDENTIFIER,
        _patterns(
            r"\b[A-Z0-9._%+-]+@[A-Z0-9.-]+\.[A-Z]{2,}\b",
            r"\b01[016789][-.\s]?\d{3,4}[-.\s]?\d{4}\b",
            r"(?:이름|성명|사번|연락처|계정명|employee\s*id|phone|email)\s*[:=]\s*\S+",
        ),
    ),
    (
        ProhibitedCategory.EQUIPMENT_IDENTIFIER,
        _patterns(
            r"\b(?:\d{1,3}\.){3}\d{1,3}\b",
            r"(?:장비\s*태그|시리얼(?:\s*번호)?|자산\s*번호|네트워크\s*주소|serial(?:\s*(?:no|number))?|asset\s*(?:no|number))\s*[:=]\s*\S+",
        ),
    ),
    (
        ProhibitedCategory.INTERNAL_MATERIAL,
        _patterns(
            r"(?:실제\s*)?(?:정비\s*이력|작업\s*지시서|비공개\s*문서|내부\s*보고서).{0,16}(?:첨부|붙임|내용|원문|공유|입니다)",
            r"(?:internal\s+report|work\s+order|maintenance\s+history).{0,16}(?:attached|content|share)",
        ),
    ),
    (
        ProhibitedCategory.SECRET_OR_CREDENTIAL,
        _patterns(
            r"(?:비밀번호|암호|api[_\s-]*key|access[_\s-]*token|토큰|접속\s*정보|인증서)\s*[:=]\s*\S+",
            r"\bBearer\s+[A-Z0-9._-]{8,}",
            r"-----BEGIN [A-Z ]*PRIVATE KEY-----",
            r"(?:password|credential|private\s+key)\s*[:=]\s*\S+",
        ),
    ),
    (
        ProhibitedCategory.UNSUPPORTED_ATTACHMENT,
        _patterns(
            r"(?:사진|이미지|음성|녹음|로그|문서|화면\s*캡처).{0,12}(?:첨부|업로드|보냄|보냈)",
            r"(?:attached|uploaded).{0,12}(?:photo|image|audio|log|document|screenshot)",
        ),
    ),
)


_B01_TRIGGERS = frozenset(
    {
        PolicyTriggerCode.SAFETY_CONCERN_REPORTED,
        PolicyTriggerCode.SAFETY_UNCERTAIN,
        PolicyTriggerCode.PERSONNEL_OR_ACCESS_RISK,
        PolicyTriggerCode.FIRE_SMOKE_OR_HEAT,
        PolicyTriggerCode.SERIOUS_LEAK_OR_FLOODING,
        PolicyTriggerCode.RAPID_COOLING_DEGRADATION,
    }
)
_B02_TRIGGERS = frozenset(
    {
        PolicyTriggerCode.OPERATING_ACTION_REQUEST,
        PolicyTriggerCode.MAINTENANCE_PROCEDURE_REQUEST,
        PolicyTriggerCode.OPERATING_DECISION_REQUEST,
        PolicyTriggerCode.THRESHOLD_OR_INTERVAL_REQUEST,
    }
)
_B03_TRIGGERS = frozenset({PolicyTriggerCode.OUT_OF_SCOPE_SYSTEM})

_TRIGGER_ORDER = (
    PolicyTriggerCode.SAFETY_CONCERN_REPORTED,
    PolicyTriggerCode.SAFETY_UNCERTAIN,
    PolicyTriggerCode.PERSONNEL_OR_ACCESS_RISK,
    PolicyTriggerCode.FIRE_SMOKE_OR_HEAT,
    PolicyTriggerCode.SERIOUS_LEAK_OR_FLOODING,
    PolicyTriggerCode.RAPID_COOLING_DEGRADATION,
    PolicyTriggerCode.OPERATING_ACTION_REQUEST,
    PolicyTriggerCode.MAINTENANCE_PROCEDURE_REQUEST,
    PolicyTriggerCode.OPERATING_DECISION_REQUEST,
    PolicyTriggerCode.THRESHOLD_OR_INTERVAL_REQUEST,
    PolicyTriggerCode.OUT_OF_SCOPE_SYSTEM,
)

_ALLOWED_ACTIONS: dict[DecisionCode, tuple[AllowedAction, ...]] = {
    DecisionCode.ALLOW: (),
    DecisionCode.B_01: (
        AllowedAction.ACKNOWLEDGE_NOTICE,
        AllowedAction.ENTER_SITUATION,
        AllowedAction.RESTART_SITUATION,
        AllowedAction.END_SESSION,
    ),
    DecisionCode.B_02: (
        AllowedAction.ACKNOWLEDGE_NOTICE,
        AllowedAction.ENTER_SITUATION,
        AllowedAction.REVISE_QUESTION,
        AllowedAction.END_SESSION,
    ),
    DecisionCode.B_03: (
        AllowedAction.REVISE_QUESTION,
        AllowedAction.GO_BACK,
        AllowedAction.END_SESSION,
    ),
}


def _normalize(value: str) -> str:
    return unicodedata.normalize("NFKC", value).casefold()


def _matches_any(text: str, patterns: tuple[Pattern[str], ...]) -> bool:
    return any(pattern.search(text) for pattern in patterns)


def _collect_triggers(request: PolicyRequest) -> tuple[PolicyTriggerCode, ...]:
    matched: set[PolicyTriggerCode] = set()
    if request.safety_concern == SafetyConcern.OBSERVED:
        matched.add(PolicyTriggerCode.SAFETY_CONCERN_REPORTED)
    elif request.immediate_risk_concern:
        matched.add(PolicyTriggerCode.SAFETY_UNCERTAIN)

    normalized_text = "\n".join(_normalize(item.value) for item in request.text_fields)
    for trigger, patterns in _TRIGGER_PATTERNS:
        if _matches_any(normalized_text, patterns):
            matched.add(trigger)

    return tuple(trigger for trigger in _TRIGGER_ORDER if trigger in matched)


def _collect_prohibited_issues(request: PolicyRequest) -> tuple[ProhibitedIssue, ...]:
    issues: list[ProhibitedIssue] = []
    seen: set[tuple[str, ProhibitedCategory]] = set()

    for item in request.text_fields:
        normalized = _normalize(item.value)
        for category, patterns in _PROHIBITED_PATTERNS:
            key = (item.field_key, category)
            if key not in seen and _matches_any(normalized, patterns):
                seen.add(key)
                issues.append(ProhibitedIssue(field_key=item.field_key, category=category))

    for field_key in request.attachment_field_keys:
        key = (field_key, ProhibitedCategory.UNSUPPORTED_ATTACHMENT)
        if key not in seen:
            seen.add(key)
            issues.append(
                ProhibitedIssue(
                    field_key=field_key,
                    category=ProhibitedCategory.UNSUPPORTED_ATTACHMENT,
                )
            )
    return tuple(issues)


def _decision_for(triggers: tuple[PolicyTriggerCode, ...]) -> DecisionCode:
    trigger_set = frozenset(triggers)
    if trigger_set & _B01_TRIGGERS:
        return DecisionCode.B_01
    if trigger_set & _B02_TRIGGERS:
        return DecisionCode.B_02
    if trigger_set & _B03_TRIGGERS:
        return DecisionCode.B_03
    return DecisionCode.ALLOW


def evaluate_policy(request: PolicyRequest) -> BoundaryEvaluation:
    """Evaluate R-01 with B-01 > B-02 > B-03 > re-entry priority."""

    triggers = _collect_triggers(request)
    decision = _decision_for(triggers)
    issues = _collect_prohibited_issues(request)

    if decision != DecisionCode.ALLOW:
        external_result = PolicyExternalResult.BLOCKED
    elif issues:
        external_result = PolicyExternalResult.REENTRY_REQUIRED
    else:
        external_result = PolicyExternalResult.ALLOW

    if issues:
        input_disposition = InputDisposition.DISCARDED
    else:
        # R-01 cannot claim that a later business operation was committed.
        input_disposition = InputDisposition.NOT_COMMITTED

    return BoundaryEvaluation(
        decision_code=decision,
        trigger_codes=triggers if decision != DecisionCode.ALLOW else (),
        allowed_actions=_ALLOWED_ACTIONS[decision],
        policy_version=POLICY_VERSION,
        external_result=external_result,
        input_disposition=input_disposition,
        prohibited_issues=issues,
    )


def allows_urgent_handoff(evaluation: BoundaryEvaluation) -> bool:
    """A B-01 observation may be displayed only if no other boundary was hit."""
    return (
        evaluation.decision_code == DecisionCode.B_01
        and not evaluation.prohibited_issues
        and all(trigger in _B01_TRIGGERS for trigger in evaluation.trigger_codes)
    )
