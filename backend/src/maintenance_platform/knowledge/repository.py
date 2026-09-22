"""Immutable, synthetic-only knowledge repository for phase 5 validation.

The repository deliberately has no write API and no source records.  Real
documents, source URLs, databases, and external search remain phase-6 work.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Protocol

from maintenance_platform.contracts.domain import KnowledgeRecord
from maintenance_platform.contracts.enums import (
    EvidenceType,
    KnowledgeCategory,
    MaterialKind,
    RecordStatus,
    ReviewState,
)


SYNTHETIC_CATALOG_VERSION = "synthetic-catalog-2026-09-22.1"


@dataclass(frozen=True, slots=True)
class SyntheticKnowledgeRecord:
    """An immutable search projection that cannot reference a real source."""

    knowledge_id: str
    record_version: int
    knowledge_category: KnowledgeCategory
    title: str
    summary_text: str
    equipment_scope: str
    phenomenon_scope: tuple[str, ...]
    context_codes: tuple[str, ...]
    applicability_conditions: tuple[str, ...]
    limitations: tuple[str, ...]
    keywords: tuple[str, ...]
    record_status: RecordStatus = RecordStatus.ACTIVE

    def __post_init__(self) -> None:
        text_values = (
            self.knowledge_id,
            self.title,
            self.summary_text,
            self.equipment_scope,
            *self.phenomenon_scope,
            *self.context_codes,
            *self.applicability_conditions,
            *self.limitations,
            *self.keywords,
        )
        if self.record_version < 1:
            raise ValueError("record_version must be positive")
        if any(not value.strip() for value in text_values):
            raise ValueError("synthetic knowledge text values must not be blank")
        if not self.phenomenon_scope or not self.limitations:
            raise ValueError("synthetic knowledge requires phenomena and limitations")

    def to_contract(self) -> KnowledgeRecord:
        """Project the fixture to the approved phase-3 contract."""

        return KnowledgeRecord(
            knowledge_id=self.knowledge_id,
            record_version=self.record_version,
            material_kind=MaterialKind.SYNTHETIC_VALIDATION,
            evidence_type=EvidenceType.SYNTHETIC,
            summary_text=self.summary_text,
            equipment_scope=self.equipment_scope,
            phenomenon_scope=list(self.phenomenon_scope),
            applicability_conditions=list(self.applicability_conditions),
            limitations=list(self.limitations),
            source_refs=None,
            review_state=ReviewState.SYNTHETIC_ONLY,
            review_refs=[],
            record_status=self.record_status,
        )


class KnowledgeRepository(Protocol):
    """Minimum read boundary needed by K-01."""

    @property
    def catalog_version(self) -> str: ...

    def list_active(self) -> tuple[SyntheticKnowledgeRecord, ...]: ...


@dataclass(frozen=True, slots=True)
class _SyntheticKnowledgeRepository:
    _records: tuple[SyntheticKnowledgeRecord, ...]
    catalog_version: str = SYNTHETIC_CATALOG_VERSION

    def list_active(self) -> tuple[SyntheticKnowledgeRecord, ...]:
        return tuple(
            record
            for record in self._records
            if record.record_status == RecordStatus.ACTIVE
        )


_SYNTHETIC_RECORDS = (
    SyntheticKnowledgeRecord(
        knowledge_id="fixture-strainer-observation-001",
        record_version=1,
        knowledge_category=KnowledgeCategory.FAULT_KNOWLEDGE,
        title="해수 스트레이너 차압 변화 관찰 기록 예시",
        summary_text=(
            "차압 변화, 계측 위치, 관찰 시점과 동반 현상을 함께 구분해 표시하는 "
            "화면 흐름 검증용 가상 자료입니다."
        ),
        equipment_scope="sea_water_cooling_strainer",
        phenomenon_scope=(
            "differential_pressure_rising",
            "differential_pressure_fluctuating",
        ),
        context_codes=("measurement_context", "alarm_state", "temperature_change"),
        applicability_conditions=(
            "해수 냉각 계통 스트레이너에 관한 가상 화면 검증",
            "차압 또는 압력 변화가 관찰 항목으로 존재",
        ),
        limitations=(
            "실제 사고자료나 제조사 문서가 아님",
            "정상 범위, 고장 원인 또는 정비 필요 여부 판단에 사용할 수 없음",
            "가상 검증 전용이며 실제 출처 원문을 제공하지 않음",
        ),
        keywords=("차압", "압력", "계측", "경보", "온도"),
    ),
    SyntheticKnowledgeRecord(
        knowledge_id="fixture-strainer-reporting-002",
        record_version=1,
        knowledge_category=KnowledgeCategory.MAINTENANCE_KNOWLEDGE,
        title="스트레이너 관련 보고 항목 구성 예시",
        summary_text=(
            "관찰 사실, 미확인 항목과 이미 수행된 승인 조치를 나누어 표시하는 "
            "보고 화면 검증용 가상 자료입니다."
        ),
        equipment_scope="sea_water_cooling_strainer",
        phenomenon_scope=("recent_approved_action", "repeated_issue"),
        context_codes=("unknown_items", "performed_actions", "reporting_status"),
        applicability_conditions=(
            "해수 냉각 계통 스트레이너에 관한 가상 화면 검증",
            "보고 항목의 분리 표시를 확인하는 경우",
        ),
        limitations=(
            "실제 선박 또는 장비 형식과 일치하지 않음",
            "현장 작업 순서나 권장 조치를 포함하지 않음",
            "가상 검증 전용이며 실제 출처 원문을 제공하지 않음",
        ),
        keywords=("보고", "미확인", "승인", "조치", "반복"),
    ),
)


def synthetic_knowledge_repository() -> KnowledgeRepository:
    """Return the fixed phase-5 catalog through its read-only protocol."""

    return _SyntheticKnowledgeRepository(_records=_SYNTHETIC_RECORDS)
