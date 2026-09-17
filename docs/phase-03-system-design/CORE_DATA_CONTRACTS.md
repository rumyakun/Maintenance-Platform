# 핵심 데이터 계약

## 1. 문서 상태

- 단계: 3-3 — 핵심 데이터 계약
- 상태: 사용자 승인 완료
- 작성일: 2026-09-17
- 선행 문서: `SYSTEM_BOUNDARIES_AND_RESPONSIBILITIES.md`, `DATA_SCOPE_AND_RETENTION_POLICY.md`
- 구현 여부: API, 데이터베이스, 스키마 코드 및 외부 연동은 아직 구현되지 않음

이 문서는 2단계의 화면·상태와 3-1의 구성요소 사이에서 교환할 핵심 업무 객체, 식별자, 관계 및 불변 조건을 기술 독립적으로 정의한다. 표의 계약명과 필드명은 구현 시 일관성을 위한 의미 이름이며 특정 프로그래밍 언어, 데이터베이스 또는 직렬화 형식을 뜻하지 않는다.

## 2. 계약 설계 원칙

1. 모든 객체는 3-2의 P 지속 보관 또는 T 세션 임시 등급을 가진다. X 비수집 정보에는 필드를 만들지 않는다.
2. 세션 객체는 세션 밖에서 재사용하지 않고, 지속 지식 객체는 사용자 세션을 역참조하지 않는다.
3. 사용자 원문, 구조화된 관찰, 근거 지식 및 보고 초안은 서로 다른 객체로 유지한다.
4. 객체 간 연결은 내용을 복사하기보다 식별자와 버전 참조를 사용한다.
5. 사용자 수정으로 상황 요약 버전이 바뀌면 이전 검색 결과, 근거 선택 및 보고 초안은 재검토 대상으로 전환한다.
6. `미확인`, `확인할 수 없음`, `모순`은 빈값이나 오류가 아니라 명시적인 업무 상태다.
7. 관련성은 현재 질문과 자료 사이의 관계이며 고장 확률이나 진단 순위가 아니다.
8. 가상 검증자료와 실제 근거는 자료 유형 단계에서 구분하고 이후 화면까지 그 구분을 유지한다.
9. 진단 결과, 고장 확률, 정상·비정상 판정, 권장 조작 및 정비 절차 필드는 만들지 않는다.

## 3. 공통 표기와 기본 형식

| 표기 | 의미 |
|---|---|
| 필수 | 객체를 만들 때 값 또는 명시적 상태가 반드시 필요함 |
| 조건부 | 특정 상태나 다른 필드가 존재할 때 필요함 |
| 선택 | 없어도 객체가 유효함 |
| P | 지속 보관 가능 데이터 |
| T | 활성 세션에서만 사용하는 임시 데이터 |
| 참조 | 다른 객체의 식별자와 필요한 경우 버전을 가리킴 |
| 열거값 | 계약에서 허용된 값 중 하나이며 임의 문구로 대체하지 않음 |

### 식별자

- 모든 식별자는 의미를 포함하지 않는 불투명 값이다.
- 세션 식별자와 T 객체 식별자는 세션 범위를 벗어나 사용하지 않는다.
- P 객체 식별자는 자료 버전과 출처 관계를 추적할 수 있도록 안정적으로 유지한다.
- 사용자, 선박, IMO 번호, 고유 장비 태그, 회사명 또는 위치를 식별자에 넣지 않는다.

### 시각

- 시스템이 생성한 시각은 시간대가 포함된 표준 시각으로 교환한다.
- 사용자가 말한 관찰 시각은 `정확`, `대략`, `상대 표현`, `미확인`을 구분한다.
- 상대 시각을 임의의 절대 시각으로 변환하지 않는다.
- 정확한 시각을 기록할 때 사용자가 제공하지 않은 시간대를 추정하지 않는다.

### 버전

- 사용자 상황 요약은 수정될 때마다 증가하는 세션 범위 버전을 가진다.
- P 지식 객체는 자료 변경과 철회를 추적할 수 있는 버전을 가진다.
- 규칙·문구·지식 카탈로그 버전은 결과가 어떤 기준으로 만들어졌는지 확인하기 위한 참조이며 사용자 입력과 결합해 지속 저장하지 않는다.

## 4. 전체 객체 관계

```text
SessionContext [T]
├─ PolicyDecision [T]
├─ SituationIntake [T]
│  ├─ EquipmentContext [T]
│  ├─ ObservationItem [T] *
│  └─ FollowupExchange [T] *
│      └─ SituationSummary [T] (버전 관리)
├─ KnowledgeQuery [T]
│  └─ EvidenceMatch [T] * ──────────────┐
├─ EvidenceSelection [T] *              │ 참조
└─ ReportDraft [T]                      ▼
                                  KnowledgeRecord [P] *
                                  ├─ SourceRecord [P] *
                                  └─ ReviewRecord [P] *
```

- `*`는 0개 이상 존재할 수 있음을 뜻한다.
- T 객체가 P 객체를 참조할 수 있지만 P 객체는 세션·사용자·보고 초안 같은 T 객체를 참조할 수 없다.
- `SituationSummary`가 없는 직접 지식 찾기는 가능하지만 `ReportDraft`는 만들 수 없다.

## 5. SessionContext — 세션 문맥

- 등급: T
- 의미 책임: A-01 요청 경계와 흐름 조정
- 목적: 한 번의 익명 작업에서 상태와 만료를 연결한다.

| 필드 | 필수성 | 형식 | 의미·제약 |
|---|---|---|---|
| `session_id` | 필수 | 불투명 식별자 | 사용자·선박 정보를 포함하지 않으며 세션 만료 시 폐기 |
| `created_at` | 필수 | 시스템 시각 | 세션 생성 시각 |
| `last_activity_at` | 필수 | 시스템 시각 | 비활성 만료 계산 기준 |
| `idle_expires_at` | 필수 | 시스템 시각 | 마지막 활동 후 최대 60분 |
| `absolute_expires_at` | 필수 | 시스템 시각 | 생성 후 최대 24시간 |
| `current_flow` | 필수 | `situation`, `knowledge` | 현재 사용자 흐름 |
| `current_screen` | 필수 | `SC-01`∼`SC-07` | 현재 표시 화면 |
| `state_code` | 필수 | `N-*`, `E-*`, `B-*` | 2단계에서 정의한 현재 상태 |
| `policy_version` | 필수 | 버전 참조 | 안전·범위 규칙 기준 |
| `copy_version` | 필수 | 버전 참조 | 화면 문구 기준 |
| `knowledge_catalog_version` | 조건부 | 버전 참조 | 지식 조회가 발생했을 때 사용한 카탈로그 기준 |

세션 객체에는 사용자 계정, IP 주소, 선박 식별자 또는 장기 추적값을 두지 않는다.

## 6. PolicyDecision — 안전·범위 판정

- 등급: T
- 의미 책임: R-01 안전·범위 규칙
- 목적: 각 관련 요청에 대한 허용·보류 결과와 허용 행동을 전달한다.

| 필드 | 필수성 | 형식 | 의미·제약 |
|---|---|---|---|
| `decision_id` | 필수 | 세션 식별자 | 현재 판정 참조 |
| `decision_code` | 필수 | `allow`, `B-01`, `B-02`, `B-03` | 우선순위가 적용된 최종 판정 |
| `trigger_codes` | 조건부 | 열거값 목록 | 원문이 아닌 일반화된 위험·요청·범위 코드 |
| `allowed_actions` | 필수 | 행동 코드 목록 | 현재 판정에서 화면이 제공할 수 있는 행동 |
| `policy_version` | 필수 | 버전 참조 | 판정에 사용한 규칙 기준 |
| `evaluated_at` | 필수 | 시스템 시각 | 판정 시각 |

`trigger_codes`에는 사용자의 위험 문장, 개인·선박 정보 또는 입력 원문을 복사하지 않는다.

## 7. SituationIntake — 상황 접수

- 등급: T
- 의미 책임: R-02 상황 정리 규칙
- 목적: 사용자가 제공한 원문과 최초 맥락을 구조화 정보와 분리해 유지한다.

| 필드 | 필수성 | 형식 | 의미·제약 |
|---|---|---|---|
| `intake_id` | 필수 | 세션 식별자 | 상황 접수 단위 |
| `original_narrative` | 필수 | 사용자 원문 | 금지 정보 검사를 통과한 현재 세션의 원문 |
| `observer_role` | 필수 | 일반 역할 | 이름·사번·연락처 없이 역할만 기록 |
| `equipment_context` | 필수 | `EquipmentContext` | 현재 스트레이너 맥락 |
| `observation_time` | 필수 | `TimeExpression` | 정확·대략·상대·미확인 구분 |
| `safety_responses` | 필수 | 일반화된 응답 목록 | 인명 위험·누수·화재 등 안전 질문 결과 |
| `created_at` | 필수 | 시스템 시각 | 접수 시각 |
| `updated_at` | 필수 | 시스템 시각 | 마지막 사용자 수정 시각 |

금지 정보가 발견된 입력은 `SituationIntake`를 만들지 않고 3-4의 재입력 응답으로 전환한다.

## 8. EquipmentContext — 장비 맥락

- 등급: T
- 의미 책임: R-02 상황 정리 규칙

| 필드 | 필수성 | 형식 | 의미·제약 |
|---|---|---|---|
| `system_scope` | 필수 | `sea_water_cooling` | 현재 연구 계통 |
| `equipment_type` | 필수 | `strainer` | 현재 지원 장비 |
| `functional_label` | 선택 | 일반 표현 | `스트레이너 A`, `사용 중인 스트레이너` 등 비식별 표현 |
| `functional_location` | 선택 | 일반 표현 | 입구·출구·현장 계기 등 기능 위치 |
| `operating_state` | 필수 | `running`, `stopped`, `standby`, `unknown` | 사용자가 관찰한 상태이며 운전 판단이 아님 |

고유 장비 태그, 시리얼 번호, 회사 자산번호 및 네트워크 주소 필드는 정의하지 않는다.

## 9. ObservationItem — 관찰 항목

- 등급: T
- 의미 책임: R-02 상황 정리 규칙
- 목적: 관찰, 전달, 추정, 미확인 및 모순을 필드 단위로 표현한다.

| 필드 | 필수성 | 형식 | 의미·제약 |
|---|---|---|---|
| `observation_id` | 필수 | 세션 식별자 | 관찰 항목 참조 |
| `field_key` | 필수 | 항목 코드 | 계측, 경보, 운전 조건, 환경 조건, 최근 변경 등 의미 |
| `value_kind` | 필수 | `text`, `number`, `choice`, `boolean`, `time` | 값의 표현 방식 |
| `value` | 조건부 | 형식에 맞는 값 | 상태가 `unknown`이면 만들지 않음 |
| `unit` | 조건부 | 단위 코드 또는 사용자 표현 | 수치 계측값이 있을 때 값과 함께 사용 |
| `measurement_point` | 조건부 | 일반 기능 위치 | 수치 계측값의 위치 또는 `unknown` 상태 |
| `observed_time` | 조건부 | `TimeExpression` | 항목별 시각 또는 원래 접수 시각 참조 |
| `trend` | 선택 | `rising`, `falling`, `fluctuating`, `steady`, `temporary`, `unknown` | 사용자가 표현한 변화 추세 |
| `quality_state` | 필수 | `observed`, `received`, `estimated`, `unknown`, `conflicting` | 값의 확인 수준 |
| `origin_type` | 필수 | `narrative`, `followup_answer` | 값이 나온 사용자 입력 위치 |
| `origin_ref` | 필수 | T 객체 참조 | 원문 또는 답변을 복사하지 않고 참조 |
| `conflict_group_id` | 조건부 | 세션 식별자 | 충돌하는 항목들을 같은 그룹으로 연결 |

### 관찰 불변 조건

- `unknown`은 빈 문자열이나 숫자 0으로 표현하지 않는다.
- 충돌 값 중 하나를 자동 선택하지 않고 각 값을 별도 항목으로 보존한다.
- 수치값만 있고 단위·측정 위치·시각이 없으면 해당 필드를 `unknown`으로 명시한다.
- 비교값과 현재값은 별도 관찰 항목으로 유지하고 기준 시점을 연결한다.

## 10. TimeExpression — 사용자 관찰 시각

- 등급: 상위 T 객체를 따름

| 필드 | 필수성 | 형식 | 의미·제약 |
|---|---|---|---|
| `time_kind` | 필수 | `exact`, `approximate`, `relative`, `unknown` | 사용자 표현의 정확도 |
| `timestamp` | 조건부 | 시간대 포함 시각 | `exact`이며 시간대를 확인했을 때 |
| `display_text` | 조건부 | 사용자 표현 | `약 10분 전` 같은 대략·상대 표현 |
| `reference_time` | 조건부 | 시스템 시각 | 상대 표현의 접수 기준 시각 |

## 11. FollowupExchange — 후속 질문과 답변

- 등급: T
- 의미 책임: R-02 상황 정리 규칙

| 필드 | 필수성 | 형식 | 의미·제약 |
|---|---|---|---|
| `question_id` | 필수 | 세션 식별자 | 질문과 답변 연결 |
| `target_field_key` | 필수 | 항목 코드 | 확인하려는 한 가지 정보 |
| `template_key` | 필수 | 문구 키 | 승인된 질문 형식의 의미 식별자 |
| `copy_version` | 필수 | 버전 참조 | 질문 문구를 만든 승인 문구 버전 |
| `purpose_code` | 필수 | 열거값 | 질문 목적이며 원인 후보를 포함하지 않음 |
| `priority` | 필수 | 순서 값 | 안전 확인 이후의 질문 순서 |
| `response_state` | 필수 | `pending`, `answered`, `unknown`, `unavailable`, `conflicting` | 사용자 답변 상태 |
| `answer_value` | 조건부 | 사용자 답변 | `answered` 또는 `conflicting`일 때 |
| `observation_refs` | 선택 | `ObservationItem` 참조 목록 | 답변에서 만들어진 관찰 항목 |
| `answered_at` | 조건부 | 시스템 시각 | 답변을 기록한 시각 |

`answer_value`를 얻기 위해 장비 조작이나 위험 장소 접근을 요구하지 않는다.

## 12. SituationSummary — 확인 가능한 상황 요약

- 등급: T
- 의미 책임: R-02 상황 정리 규칙
- 목적: 원본을 복제하지 않고 구분된 관찰 참조를 사용자에게 검토 가능한 형태로 제공한다.

| 필드 | 필수성 | 형식 | 의미·제약 |
|---|---|---|---|
| `summary_id` | 필수 | 세션 식별자 | 상황 요약 참조 |
| `summary_version` | 필수 | 증가 번호 | 수정 시 새 버전 생성 |
| `intake_id` | 필수 | `SituationIntake` 참조 | 원문 접수 연결 |
| `observed_refs` | 필수 | 관찰 참조 목록 | 직접 관찰된 사실 |
| `received_refs` | 필수 | 관찰 참조 목록 | 전달받은 내용 |
| `estimated_refs` | 필수 | 관찰 참조 목록 | 사용자 추정 |
| `unknown_refs` | 필수 | 관찰 또는 항목 코드 목록 | 미확인·확인 불가 항목 |
| `conflict_groups` | 필수 | 충돌 그룹 참조 목록 | 해결되지 않은 모순 |
| `reporting_status_ref` | 필수 | 관찰 참조 | 책임자 보고 여부와 역할 |
| `performed_action_refs` | 필수 | 관찰 참조 목록 | 이미 수행된 승인 조치와 승인자 역할 |
| `confirmation_state` | 필수 | `draft`, `confirmed`, `invalidated` | 사용자 확인 상태 |
| `confirmed_at` | 조건부 | 시스템 시각 | `confirmed`일 때만 존재 |

새로운 사용자 수정이 반영되면 이전 버전을 `invalidated`로 표시하고 그 버전을 참조한 검색·근거 선택·보고 초안을 재검토 대상으로 만든다.

## 13. KnowledgeQuery — 지식 질문 문맥

- 등급: T
- 의미 책임: K-01 지식 조회 경계

| 필드 | 필수성 | 형식 | 의미·제약 |
|---|---|---|---|
| `query_id` | 필수 | 세션 식별자 | 한 번의 지식 조회 참조 |
| `entry_mode` | 필수 | `direct`, `from_summary` | 직접 질문 또는 상황 기반 진입 |
| `question_text` | 조건부 | 사용자 질문 | 직접 질문 또는 사용자가 보완한 질문 |
| `knowledge_category` | 필수 | `fault_knowledge`, `maintenance_knowledge` | 찾고 싶은 지식 범주 |
| `summary_id` | 조건부 | `SituationSummary` 참조 | 상황 기반 진입일 때 필요 |
| `summary_version` | 조건부 | 버전 | 검색에 사용한 확인 요약 버전 |
| `context_observation_refs` | 선택 | 관찰 참조 목록 | 검색에 필요한 최소 관찰만 포함 |
| `excluded_context_codes` | 필수 | 항목 코드 목록 | 금지·미지원·검색 미반영 정보 |
| `catalog_version` | 필수 | P 버전 참조 | 조회한 지식 카탈로그 기준 |
| `created_at` | 필수 | 시스템 시각 | 조회 문맥 생성 시각 |

상황 기반 진입에서는 `confirmation_state=confirmed`인 요약만 사용할 수 있다.

## 14. SourceRecord — 출처

- 등급: P
- 의미 책임: D-01 검토 지식 자료

| 필드 | 필수성 | 형식 | 의미·제약 |
|---|---|---|---|
| `source_id` | 필수 | 지속 식별자 | 출처 참조 |
| `source_type` | 필수 | `official_investigation`, `manufacturer`, `general_reference` | 가상 자료에는 사용하지 않음 |
| `title` | 필수 | 문서 제목 | 원문에서 확인한 제목 |
| `issuing_body` | 필수 | 기관·제조사 | 공개 출처 기준 |
| `document_identifier` | 선택 | 공개 식별자 | 내부 문서번호나 접근 토큰 금지 |
| `published_on` | 선택 | 날짜 | 확인 가능한 발행일 |
| `document_version` | 선택 | 버전 | 문서 버전 또는 개정 정보 |
| `relevant_locations` | 필수 | 쪽·절·표시 목록 | 요약 근거 위치 |
| `public_url` | 선택 | 정리된 URL | 접근 토큰·세션 값·불필요한 추적 매개변수 제거 |
| `rights_status` | 필수 | `public_metadata_only`, `summary_allowed`, `storage_approved`, `unknown` | 저장·요약 권리 상태 |
| `access_status` | 필수 | `available`, `unavailable`, `restricted`, `unchecked` | 원문 접근 상태 |
| `last_verified_at` | 조건부 | 시스템 시각 | 마지막 원문 확인 시각 |
| `record_status` | 필수 | `active`, `withdrawn`, `superseded` | 검색 노출 여부 기준 |

원문 전체와 최소 인용문 필드는 현재 계약에 포함하지 않는다.

## 15. KnowledgeRecord — 검토 지식 항목

- 등급: P
- 의미 책임: D-01과 K-01

| 필드 | 필수성 | 형식 | 의미·제약 |
|---|---|---|---|
| `knowledge_id` | 필수 | 지속 식별자 | 지식 항목 참조 |
| `record_version` | 필수 | 버전 | 변경 이력 추적 |
| `material_kind` | 필수 | `reviewed_source`, `synthetic_validation` | 실제 근거와 가상 자료 분리 |
| `evidence_type` | 필수 | 공식·제조사·일반 참고·가상 중 하나 | 화면 표시 유형 |
| `summary_text` | 필수 | 내부 작성 요약 | 출처 없는 원인 설명이나 절차 금지 |
| `equipment_scope` | 필수 | 범위 코드 | 스트레이너와 직접 연관된 범위 |
| `phenomenon_scope` | 필수 | 현상 코드 목록 | 자료가 다루는 현상 |
| `applicability_conditions` | 필수 | 조건 목록 | 적용을 검토할 수 있는 조건 |
| `limitations` | 필수 | 제한 목록 | 직접 적용할 수 없는 조건과 미확인 사항 |
| `source_refs` | 조건부 | `SourceRecord` 참조 목록 | 실제 근거이면 하나 이상 필요 |
| `review_state` | 필수 | `expert_reviewed`, `internally_prepared`, `source_unchecked`, `synthetic_only` | 검토 상태 |
| `review_refs` | 필수 | `ReviewRecord` 참조 목록 | 상태 근거 |
| `record_status` | 필수 | `active`, `withdrawn`, `superseded` | 노출 가능 상태 |

`synthetic_validation`은 실제 `SourceRecord`를 근거처럼 연결하지 않고 `synthetic_only` 상태를 유지한다.

## 16. ReviewRecord — 지식 검토 기록

- 등급: P
- 의미 책임: D-01 검토 지식 자료

| 필드 | 필수성 | 형식 | 의미·제약 |
|---|---|---|---|
| `review_id` | 필수 | 지속 식별자 | 검토 이력 참조 |
| `knowledge_id` | 필수 | `KnowledgeRecord` 참조 | 검토 대상 |
| `reviewer_role_code` | 필수 | 비식별 역할 코드 | 개인 이름·계정·연락처 금지 |
| `review_result` | 필수 | `approved`, `changes_required`, `withdrawn`, `pending` | 검토 결과 |
| `reviewed_at` | 조건부 | 시스템 시각 | 검토가 수행됐을 때 |
| `change_reason_codes` | 선택 | 열거값 목록 | 원문이나 개인 의견을 복제하지 않는 변경 이유 |
| `resulting_version` | 조건부 | 지식 버전 | 승인·변경으로 생성된 버전 |

실제 전문가 검토 책임과 승인 권한은 자료 반입 전에 별도 운영 절차로 확정한다.

## 17. EvidenceMatch — 질의별 근거 연결

- 등급: T
- 의미 책임: K-01 지식 조회 경계

| 필드 | 필수성 | 형식 | 의미·제약 |
|---|---|---|---|
| `match_id` | 필수 | 세션 식별자 | 현재 질의의 결과 참조 |
| `query_id` | 필수 | `KnowledgeQuery` 참조 | 결과를 만든 질문 |
| `knowledge_id` | 필수 | `KnowledgeRecord` 참조 | 연결된 지속 지식 |
| `knowledge_version` | 필수 | 버전 | 당시 확인한 지식 버전 |
| `relevance_level` | 필수 | `direct`, `similar`, `reference` | 현재 질문과의 관련성 |
| `match_reason_codes` | 필수 | 열거값 목록 | 장비·현상·조건 연결 이유 |
| `applicability_display` | 필수 | 범위 상태 | 장비 형식 일치·일부 일치·미확인·직접 적용 불가 |
| `limitation_refs` | 필수 | 지식 제한 참조 목록 | 화면에 숨기지 않고 표시할 제한 |
| `display_order` | 필수 | 양의 정수 | 비교를 위한 표시 순서이며 원인 가능성 순위가 아님 |
| `created_at` | 필수 | 시스템 시각 | 결과 생성 시각 |

검색 결과가 없으면 가상 `EvidenceMatch`를 만들지 않고 E-03 상태를 반환한다.

## 18. EvidenceSelection — 보고 참고 근거 선택

- 등급: T
- 의미 책임: 사용자 선택과 A-01 흐름 조정

| 필드 | 필수성 | 형식 | 의미·제약 |
|---|---|---|---|
| `selection_id` | 필수 | 세션 식별자 | 선택 참조 |
| `match_id` | 필수 | `EvidenceMatch` 참조 | 선택한 질의 결과 |
| `summary_id` | 필수 | `SituationSummary` 참조 | 연결할 확인 상황 |
| `summary_version` | 필수 | 버전 | 선택 당시의 상황 버전 |
| `selected_at` | 필수 | 시스템 시각 | 사용자 선택 시각 |
| `limitation_acknowledged` | 필수 | 참·거짓 | 적용 제한을 확인했는지 표시 |

상황 요약 버전이 바뀌면 선택을 자동 승계하지 않고 재검토 상태로 전환한다.

## 19. ReportDraft — 검토용 보고 초안

- 등급: T
- 의미 책임: R-03 보고 초안 구성

| 필드 | 필수성 | 형식 | 의미·제약 |
|---|---|---|---|
| `draft_id` | 필수 | 세션 식별자 | 초안 참조 |
| `draft_version` | 필수 | 증가 번호 | 재구성 이력 |
| `summary_id` | 필수 | `SituationSummary` 참조 | 사용자 확인 상황 |
| `summary_version` | 필수 | 버전 | 반드시 `confirmed` 상태여야 함 |
| `observation_refs` | 필수 | 관찰 참조 목록 | 관찰·전달·추정 구분을 유지 |
| `unknown_refs` | 필수 | 관찰 또는 항목 참조 목록 | 미확인·모순 표시 |
| `evidence_selection_refs` | 선택 | `EvidenceSelection` 참조 목록 | 사용자가 선택한 참고 근거 |
| `performed_action_refs` | 필수 | 관찰 참조 목록 | 이미 수행된 승인 조치만 포함 |
| `rendered_sections` | 필수 | 구역별 파생 문구 | 원본을 변경하지 않는 검토용 표현 |
| `draft_state` | 필수 | `review_only`, `invalidated` | 저장·전송 완료 상태는 존재하지 않음 |
| `generated_at` | 필수 | 시스템 시각 | 초안 구성 시각 |

`rendered_sections`에는 고장 원인, 운전 판단, 권장 조치 및 작업 순서를 생성하지 않는다.

## 20. 공통 상태와 행동 코드

### 흐름 상태

- 일반 진행: `N-01`, `N-02`, `N-03`, `N-04`
- 복구 가능 예외: `E-01`, `E-02`, `E-03`, `E-04`, `E-05`
- 안전·제품 경계: `B-01`, `B-02`, `B-03`

상태의 의미와 우선순위는 2단계 `STATE_AND_EXCEPTION_FLOWS.md`를 그대로 따른다. 3-3에서는 새 상태를 추가하지 않는다.

### 허용 행동

행동 코드는 화면 문구와 분리해 다음 이동 의도를 나타낸다.

- 상황 입력·수정
- 다음 질문 답변
- 미확인·확인 불가·모순 유지
- 상황 요약 확인
- 지식 질문 입력·수정
- 근거 목록·상세 확인
- 상황 기반 근거 재검토
- 보고 초안 구성·재구성
- 이전 화면 복귀·재시도·흐름 종료
- 안전 안내 확인·일반 지식 질문으로 변경·범위 안 질문으로 수정

상태별 구체적인 요청·응답 및 허용 행동 조합은 3-4에서 정의한다.

## 21. 데이터 수명과 참조 규칙

| 원본 | 참조 가능 대상 | 금지된 참조 |
|---|---|---|
| P `SourceRecord` | P `KnowledgeRecord`, T `EvidenceMatch` | 사용자 세션·상황·보고 초안 역참조 |
| P `KnowledgeRecord` | P `ReviewRecord`, T `EvidenceMatch` | 특정 사용자의 질문·선택·보고 역참조 |
| T `SituationSummary` | T `KnowledgeQuery`, `EvidenceSelection`, `ReportDraft` | P 지식 객체에서의 참조 |
| T `KnowledgeQuery` | T `EvidenceMatch` | P 출처·지식에 질의 원문 저장 |
| T `EvidenceMatch` | T `EvidenceSelection` | P 자료에 관련성·표시 순서 저장 |
| T `EvidenceSelection` | T `ReportDraft` | 세션 밖 저장 또는 다른 요약 버전 자동 승계 |

세션이 끝나면 모든 T 객체와 참조를 함께 폐기한다. P 객체에는 T 식별자가 남지 않으므로 사용자 상황과 지식 카탈로그가 영구 결합되지 않는다.

## 22. 변경과 무효화 규칙

1. 사용자 원문 또는 관찰이 수정되면 새 `SituationSummary.summary_version`을 만든다.
2. 이전 요약 버전은 `invalidated`로 표시한다.
3. 이전 버전을 참조한 `KnowledgeQuery`, `EvidenceMatch`, `EvidenceSelection`, `ReportDraft`는 재검토가 필요하다.
4. 지식 항목 버전이 바뀌거나 철회되면 해당 버전을 참조한 세션 결과에 변경 상태를 알리고 다시 조회한다.
5. `SourceRecord.access_status=unavailable`이면 출처 메타데이터는 유지하되 적용 범위를 확대하지 않는다.
6. 정책 판정이 B-01이면 지식 조회와 보고 초안 구성 객체를 새로 만들지 않는다.
7. B-02와 B-03은 허용된 전환 행동만 반환하며 차단된 절차·범위의 객체를 생성하지 않는다.

## 23. 화면·상태·계약 연결

| 화면 | 읽는 주요 객체 | 만드는·수정하는 객체 |
|---|---|---|
| SC-01 시작 | `SessionContext`, `PolicyDecision` | 흐름 선택에 따른 `SessionContext` |
| SC-02 상황 입력 | `SessionContext` | `SituationIntake`, `EquipmentContext`, 최초 `ObservationItem`, `PolicyDecision` |
| SC-03 누락정보 확인 | `SituationIntake`, `ObservationItem`, `FollowupExchange` | 답변, 추가 관찰, 상태 변경 |
| SC-04 상황 요약 | `SituationSummary`와 참조 관찰 | 확인·수정에 따른 요약 버전·상태 |
| SC-05 지식 질문·근거 목록 | `KnowledgeQuery`, `EvidenceMatch`, `KnowledgeRecord` | 질문 문맥과 질의별 근거 연결 |
| SC-06 근거 상세 | `EvidenceMatch`, `KnowledgeRecord`, `SourceRecord`, `ReviewRecord` | 선택 시 `EvidenceSelection` |
| SC-07 보고 초안 | `SituationSummary`, `EvidenceSelection`, `KnowledgeRecord` | `ReportDraft` |

## 24. 금지 필드 점검

다음 필드는 어떠한 핵심 객체에도 만들지 않는다.

- 사용자 계정·이름·사번·연락처·서명
- 실제 선박명·IMO 번호·호출부호·등록번호·위치·항해 일정
- 고유 장비 태그·시리얼 번호·회사 자산번호·네트워크 주소
- 실제 정비이력 원문·작업지시서·비공개 문서·첨부파일
- 비밀번호·토큰·인증서·접속정보
- 고장 원인·고장 확률·정상 판정·운전 지속 판단
- 권장 조작·정비 절차·자동 작업지시
- 사용자 입력이 포함된 로그·분석·학습·검색 색인 필드

금지 정보 탐지 결과는 값 자체가 아니라 일반화된 재입력 사유 코드만 세션 안에서 사용할 수 있다.

## 25. 이후 하위 단계로 넘기는 항목

### 3-4 API·오류·안전 계약

- 각 객체를 생성·조회·수정·만료하는 요청 단위
- 요청마다 R-01을 적용하는 위치와 `PolicyDecision` 반환 형식
- 금지 정보 감지, 세션 만료, 버전 충돌 및 무효화 오류
- E-03·E-04·E-05 응답과 재시도·복귀 행동
- T 데이터가 URL·로그·오류 응답에 복제되지 않게 하는 규칙
- 동일 요청 재시도와 중복 객체 생성을 막는 조건

### 3-5 기술 비교와 종합 검토

- T 객체의 메모리 세션과 자동 만료 지원
- P 객체 버전·철회·출처 추적 지원
- 계약 검증, 열거값, 참조 무결성 및 금지 필드 검사 지원
- 특정 DB나 검색 방식 없이 계약을 테스트할 수 있는지 확인

## 26. 3-3 완료 판단 기준

- [x] 세션, 안전 판정, 상황 입력, 관찰, 질문·답변 및 상황 요약 계약이 정의되어 있다.
- [x] 지식 질문, 출처, 지식 항목, 검토 기록, 질의별 관련성 및 근거 선택 계약이 정의되어 있다.
- [x] 보고 초안이 확인된 요약과 선택 근거를 참조하며 원본을 변경하지 않는다.
- [x] P 객체와 T 객체의 참조 방향 및 세션 종료 시 폐기 규칙이 정의되어 있다.
- [x] 상황·지식 버전 변경 시 검색 결과와 보고 초안의 무효화 규칙이 정의되어 있다.
- [x] 미확인·모순·가상 자료·검토 상태가 명시적 값으로 유지된다.
- [x] 7개 화면과 핵심 객체의 읽기·쓰기 관계를 확인할 수 있다.
- [x] 금지 정보와 진단·조작·정비 지시 필드가 포함되지 않았다.
- [x] 특정 데이터베이스, API 형식, LLM 또는 온톨로지를 전제로 하지 않는다.

문서 작성 기준과 사용자 검토를 모두 충족해 3-3을 완료했다. 3-4는 별도 승인에 따라 진행한다.
