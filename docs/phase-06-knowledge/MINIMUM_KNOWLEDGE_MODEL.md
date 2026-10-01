# 6-2 최소 지식 모델과 관계 설계

## 1. 문서 상태와 설계 경계

- 단계: 6-2 — 최소 지식 모델과 관계 정의
- 상태: 설계 검토본 작성 완료, 사용자 검토 대기
- 작성일: 2026-09-28
- 기준: [6-1 대표 질문·자료 범위·검토 책임](./KNOWLEDGE_QUESTIONS_SOURCE_SCOPE_AND_REVIEW.md), [3-3 핵심 데이터 계약](../phase-03-system-design/CORE_DATA_CONTRACTS.md)
- 구현 여부: 기존 계약 코드·API·가상 fixture를 변경하지 않음. 실제 자료 반입·저장소 생성·검색 연결을 수행하지 않음

사용자가 6-2 설계를 직접 요청했으므로 6-1 검토본을 이번 설계의 입력 기준으로 사용한다. 이 문서는 지식의 의미와 검증 규칙을 정하며, 운영 기술과 실제 자료 목록을 확정하지 않는다. 데이터는 3-2의 P(검토된 지속 지식)와 T(사용자 세션 임시 데이터) 경계를 따른다.

## 2. 모델의 중심 결정

**하나의 `KnowledgeRecord` 버전에는 출처가 뒷받침하는 하나의 검토 가능한 주장만 둔다.** 문서 전체의 긴 요약이나 여러 사건을 합친 결론을 한 항목으로 만들지 않는다. 한 주장은 필요한 경우 같은 의미를 뒷받침하는 여러 원문 구간을 참조할 수 있다. 한 원문 구간에서 여러 주장을 만들 수도 있다.

```text
SourceRecord [P] 1 ── N SourceSpan [P]
                         │
                         N
                         │ ClaimSupport [P] (근거 역할)
                         │
                         N
                         │
KnowledgeRecord [P] 1 ── N ReviewRecord [P]
       │
       └── 0..N ClaimRelation [P] (명시적·같은 사건 안의 관계만)

KnowledgeQuery [T] ── EvidenceMatch [T] ── KnowledgeRecord [P]의 ID·버전
SituationSummary [T] ── 검색 문맥으로만 사용
```

`SourceSpan`, `ClaimSupport`, `ClaimRelation`은 **6-2의 논리 모델 제안**이다. 3-3의 기존 세 객체와 API에 아직 필드나 엔드포인트를 추가하지 않는다. `SourceRecord`와 `KnowledgeRecord`는 사용자 세션을 참조하지 않으며, 사용자 상황과의 일치·차이·순위는 T `EvidenceMatch`에서만 계산한다.

## 3. 객체와 관계

### 3.1 기존 객체의 유지 범위

| 객체 | 유지할 의미 | 6-2에서 명확히 하는 규칙 |
|---|---|---|
| `SourceRecord` | 공개 문서의 기관·제목·식별자·버전·권리·접근·상태 | `source_id`는 특정 발행본을 가리킨다. 새 개정판은 새 출처로 연결하고 이전 발행본의 상태를 대체로 변경한다. 원문 본문은 저장하지 않는다. |
| `KnowledgeRecord` | 자체 작성 요약, 장비·현상 범위, 조건·제한, 자료 유형·버전·상태 | 실제 자료 항목은 하나의 주장 유형과 검증 가능한 근거 구간을 가진다. `summary_text`에 서로 다른 주장 유형이나 사건을 혼합하지 않는다. |
| `ReviewRecord` | 역할별 검토 결과와 지식 버전 이력 | 원문 대조, 기관 분야 검토, 노출 승인 결과를 역할 코드로 구분해 해당 지식 버전에 연결한다. 작성자 단독 승인을 허용하지 않는다. |
| `EvidenceMatch` | 질문별 관련성·이유·적용 제한 | 같은 P 지식이라도 사용자 질문과 확인된 상황에 따라 T 결과가 달라진다. 고장 확률이나 원인 순위로 재해석하지 않는다. |

### 3.2 새 논리 객체

아래 필드는 기술 독립적인 의미 계약이다. ID는 불투명 값이며 선박·사건·개인 식별정보를 담지 않는다. `source_id`가 가리키는 발행본과 `knowledge_id`·`record_version`이 가리키는 지식 버전은 검토 시점의 스냅샷을 뜻한다.

| 객체 | 필수 의미 필드 | 관계와 불변 조건 |
|---|---|---|
| `SourceSpan` | `span_id`, `source_id`, `location_kind`, `locator`, `content_role`, `verification_state` | 하나의 출처 발행본에 속한다. `locator`는 쪽·절·표·그림 등 원문에서 재확인 가능한 위치이며 원문 문장이나 인용문이 아니다. 위치가 확인되지 않으면 사용자 노출 근거가 될 수 없다. |
| `ClaimSupport` | `knowledge_id`, `record_version`, `span_id`, `support_role` | 하나의 주장을 한 원문 구간에 연결한다. 주된 근거(`primary`)가 최소 1개 필요하다. 보강 근거(`corroborating`)는 다른 문서도 허용하지만 각 구간이 같은 주장을 독립적으로 뒷받침하는지 검토한다. 서로 다른 출처의 일부 문장을 이어 새 결론을 만들지 않는다. |
| `ClaimRelation` | `from_knowledge_id/version`, `to_knowledge_id/version`, `relation_kind`, `support_span_id`, `review_ref` | 선택 객체다. 같은 공개 사건·문서 범위 안에서만 만들며, 관계 자체를 명시적으로 뒷받침하는 원문 구간과 전문가 검토가 필요하다. 출처가 두 현상을 함께 언급했다는 이유만으로 인과관계를 만들지 않는다. |

`SourceSpan.content_role`은 원문 구간의 성격이고, `KnowledgeRecord.statement_kind`는 내부에서 작성한 주장의 성격이다. 두 값이 다르면 원문 대조 검토가 필요하다. 예컨대 원문의 관찰 구간만으로 조사기관의 원인 분석 유형을 만들 수 없다.

`location_kind`는 `page`, `section`, `table`, `figure` 중 하나로 시작하고, `content_role`은 아래 주장 유형과 같은 코드 집합을 사용한다. `verification_state`는 `unchecked`, `verified`, `invalidated`로 구분한다. 주장에 사용되는 주 근거는 `verified`여야 한다. 관계의 두 주장이 같은 공개 사건을 가리킨다는 점을 출처 식별자와 관련 구간으로 확인해야 한다.

`ClaimRelation`은 출발점 `KnowledgeRecord`의 **해당 버전에 귀속되는 불변 연결**로 취급한다. `review_ref`는 관계 ID가 승인 범위에 명시된 기관 분야 전문가의 `ReviewRecord`를 가리킨다. 관계를 추가·수정·제거하면 출발점 지식의 새 버전과 관계 검토가 필요하다. 기존 `ReviewRecord`에는 검토한 관계 ID 목록이 없으므로, 이 승인 범위를 표현하는 필드 또는 별도 검토 기록은 6-3 표본에서 확인할 계약 간극이다. 현재 계약의 일반 `approved` 기록만으로 관계 승인이라고 간주하지 않는다.

### 3.3 `KnowledgeRecord`에 필요한 의미 확장

| 제안 필드 | 허용값 또는 형식 | 필요한 이유 |
|---|---|---|
| `statement_kind` | `documented_observation`, `investigation_analysis`, `safety_lesson`, `manufacturer_description`, `general_reference` | 사고의 사실·분석·교훈과 제조사 설명을 분리한다. |
| `context_codes` | 아래 통제어휘의 0개 이상 코드 | 해수·운전·계측 맥락을 검색하되 사용자 값을 P에 복사하지 않는다. |
| `source_span_refs` 또는 `ClaimSupport` 참조 | 1개 이상의 확인된 원문 구간 | 기존 `source_refs`와 `SourceRecord.relevant_locations`만으로는 주장별 근거 위치를 지정할 수 없다. |
| `scope_specificity` | `type_only`, `configuration_known`, `model_specific` | 장비 형식까지만 맞는지, 구성·모델까지 확인된 자료인지 구분한다. |

기존 `source_refs`, `review_refs`, `applicability_conditions`, `limitations`는 유지한다. `source_refs`는 `ClaimSupport → SourceSpan → SourceRecord`에서 유도되는 집합과 일치해야 한다. `SourceRecord.relevant_locations`는 문서 전체에서 관심 있는 위치의 개요로만 사용하고 주장별 근거 위치를 대체하지 않는다. 새 필드의 실제 직렬화 형식과 마이그레이션은 6-3·6-4의 승인된 구현 범위에서 결정한다.

### 3.4 관계의 허용 범위

| 관계 | 의미 | 허용 조건 | 화면에서의 표현 |
|---|---|---|---|
| `supported_by` | 주장을 원문 구간이 뒷받침 | 검증된 `SourceSpan`과 유효한 출처 | 문서·발행본·쪽/절 표시 |
| `co_documented` | 같은 사건에서 두 관찰이 함께 기록 | 두 주장이 같은 사건 범위에 속하고 같은 원문 또는 명시적으로 연결된 구간에 있음 | “같은 사건에서 함께 기록” |
| `investigator_attributed` | 조사기관이 한 조건을 원인·기여 요인으로 분석 | 공식 조사자료의 분석·결론 구간이 그 관계를 명시하고 분야 전문가가 검토 | “해당 조사보고서의 분석”과 사건 적용 제한 |
| `superseded_by` | 출처나 지식 버전이 새 발행본·버전으로 대체 | 공개 개정·정정·철회 근거 및 대체 대상 확인 | 기존 항목 노출 중단, 대체 자료 표시 |

`supported_by`는 `ClaimSupport`, `superseded_by`는 출처·지식의 수명주기 참조다. **`ClaimRelation`에 저장하는 관계는 `co_documented`와 `investigator_attributed` 두 가지뿐이다.** `co_documented`에서 `investigator_attributed`를 추론하지 않는다. `investigator_attributed`도 현재 사용자 상황의 원인 관계가 아니다. 서로 다른 사건의 주장끼리 P 관계를 자동 생성하지 않는다. 공통 장비·현상으로 찾아지는 유사성은 질의 시 T 결과로 계산한다. 관계를 증명할 구간이 없으면 `ClaimRelation`을 만들지 않는다.

## 4. 최소 통제어휘

통제어휘는 문서 내용과 사용자 입력을 일반화된 검색 코드로 연결하기 위한 초안이다. 문서의 원문 표현과 일대일로 같을 필요가 없으며, 해당 의미로 정규화한 근거는 원문 대조 검토에서 확인한다. 새 코드 추가는 전문가 검토와 버전 갱신이 필요하다.

| 축 | 초기 코드 | 사용 원칙 |
|---|---|---|
| 계통·장비 | `sea_water_cooling`, `strainer`, `duplex_strainer`, `type_unknown` | `strainer` 밖의 펌프·냉각기는 직접 지원 대상이 아니라 연관 맥락으로만 표시한다. |
| 현상 | `differential_pressure_rising`, `differential_pressure_fluctuating`, `pressure_falling`, `temperature_rising`, `flow_reduced`, `alarm_reported`, `leak_observed`, `flooding_observed`, `repeated_issue` | 기록된 현상만 부여한다. `differential_pressure_rising`을 `blockage_confirmed`로 변환하지 않는다. |
| 계측·출처 맥락 | `measurement_point_known`, `instrument_source_known`, `value_unit_known`, `trend_known`, `time_known`, `not_confirmed` | 숫자만으로 정상·비정상을 판정하지 않는다. 위치·단위가 빠지면 미확인으로 남긴다. |
| 운전·환경 맥락 | `operating_state_known`, `recent_change_reported`, `sea_water_condition_changed`, `load_context_known`, `context_unknown` | 문서나 사용자에게 실제로 확인된 맥락만 사용한다. 시간적 선후를 인과관계로 만들지 않는다. |
| 주장 유형 | `documented_observation`, `investigation_analysis`, `safety_lesson`, `manufacturer_description`, `general_reference` | 원문 성격과 작성 요약의 성격을 각각 확인한다. |

`type_unknown`, `not_confirmed`, `context_unknown`은 자료가 그 조건을 명시하지 않은 경우와 사용자 상황에서 확인하지 못한 경우를 **별도 축의 상태**로 가진다. 검색 과정에서 두 미확인을 같은 사실로 결합하지 않는다. 실제 자료 표본에서 의미가 겹치거나 쓰이지 않는 코드는 6-3 검토를 통해 정리한다.

## 5. 검색 관련성과 적용 제한의 결정 규칙

검색은 먼저 자료의 노출 자격을 평가하고, 그 뒤 사용자 질문과의 관련성을 계산한다. `KnowledgeQuery`에 확인된 상황 요약이 없는 직접 질문도 가능하나 그 경우 사용자 장비와의 일치를 주장하지 않는다.

| 단계 | 판정 |
|---|---|
| 1. 노출 자격 | `reviewed_source`, `expert_reviewed`, 현재 활성 지식·출처, 검증된 주 근거 구간, 요약 사용 가능 권리, 접근 가능 상태와 해당 버전의 원문 대조·분야 검토·노출 승인 기록을 모두 요구한다. 실패하면 결과에서 제외한다. |
| 2. 범위 | 지식의 장비 범위가 스트레이너 또는 직접 관련 맥락인지 확인한다. 범위 밖이면 결과에서 제외한다. |
| 3. 관련성 | `direct`: 장비 유형과 핵심 현상이 일치하고 자료의 필수 적용 조건을 현재 문맥에서 확인함. `similar`: 핵심 현상이나 구성 일부가 일치하지만 필수 조건이 다르거나 미확인임. `reference`: 일반 구조·위험 설명으로 도움이 되지만 사건 조건이 직접 맞지 않음. |
| 4. 적용 표시 | `equipment_match`, `partial_match`, `unknown`, `not_directly_applicable` 중 하나를 관련성과 별도로 기록한다. 모델·구성이 미확인이면 `equipment_match`를 사용하지 않는다. |
| 5. 이유와 제한 | 일치한 코드, 다른 조건, 미확인 조건을 각각 기록하고 원문에 근거한 제한을 함께 보여준다. 결여된 조건을 사실처럼 보충하지 않는다. |
| 6. 순서 | 관련성 등급과 확인된 조건 수, 안정적인 지식 ID·버전 순으로 결정론적으로 정렬한다. 순서나 점수를 고장 가능성으로 표시하지 않는다. |

미확인 조건을 확인하기 위한 CQ-06의 후속 질문은 현재 승인된 입력 항목과 안전 규칙에 한정한다. 장비 조작·현장 접근이 필요한 확인을 요구하지 않는다. `KnowledgeRecord` 내용이 바뀌거나 자료가 철회되면 기존 `EvidenceMatch`·선택·보고 초안은 현재 유효한 근거로 재사용하지 않고 다시 조회한다. 관련 결과가 없으면 E-03, 선택한 자료의 원문 접근만 실패하면 E-04의 기존 의미를 유지한다.

## 6. 검토·노출 상태 전이

`review_state`는 지식 내용의 검토 수준, `record_status`는 항목의 유효성, `access_status`와 `rights_status`는 출처의 사용 가능성을 각각 나타낸다. 이 축을 하나의 “승인 여부”로 합치지 않는다.

| 사건 | 지식·출처 상태 | 필요한 처리 |
|---|---|---|
| 후보 등록 | `source_unchecked`, 출처 접근·권리 미확인 가능 | 사용자 노출 금지. 출처 메타데이터와 검토할 위치만 조사. |
| 원문 대조 완료 | `internally_prepared` | 원문 위치·주장 유형·요약 충실성 기록. 전문가 검토 전 노출 금지. |
| 분야 검토·노출 승인 완료 | `expert_reviewed`, 활성, 출처 접근·요약 권리 확인 | 두 역할의 승인 기록과 주 근거 구간을 대조한 뒤 노출 가능. |
| 지식 내용 또는 근거 변경 | 새 `record_version`; 이전 버전은 대체·재검토 | 기존 검토 기록을 새 버전에 자동 승계하지 않음. 현재 검색·선택·보고 참조 무효화. |
| 출처 개정·정정 | 새 발행본 `SourceRecord`, 기존 발행본 `superseded` | 새 구간과 주장 재대조, 영향받는 지식 버전 재검토. |
| 출처 철회·권리 불명확·접근 불가 | `withdrawn` 또는 접근·권리 상태 변경 | 즉시 검색 노출 중단. 다른 유효 출처가 같은 주장을 독립적으로 뒷받침하면 그 구간만으로 새 버전을 검토. |
| 가상 검증자료 | `synthetic_only` | 실제 출처와 연결하지 않고 실근거 목록·보고 참고 근거에서 분리. |

출처 메타데이터는 철회·접근 불가 후에도 내부 추적을 위해 유지할 수 있지만, 사용자에게 유효한 근거로 추천하지 않는다. `public_metadata_only` 또는 `unknown` 권리로는 자체 요약을 노출하지 않는다. 검토 역할의 실제 담당자·방법·상태 변경 절차는 현재 미정으로 남기고, 실제 자료를 사용자에게 제공하기 전에 별도로 확정한다. 빈 기록만으로 상태를 승격하지 않는다.

## 7. 대표 질문과 모델의 추적표

| 질문 | 읽는 객체·코드 | 검증할 답변 경계 |
|---|---|---|
| CQ-01 | `KnowledgeRecord.equipment_scope`, `phenomenon_scope`, `statement_kind`, 노출 게이트 | 차압 관련 검토 항목만 제시; 막힘 판정 금지 |
| CQ-02 | `documented_observation`, `SourceSpan`, `ClaimSupport` | 사건별 관찰과 출처 구간 유지 |
| CQ-03 | `investigation_analysis`·`safety_lesson`, 공식 `SourceRecord` | 조사기관의 분석을 해당 사건에 한정 |
| CQ-04 | 환경·운전 `context_codes`, `co_documented` 또는 `investigator_attributed` | 명시적 분석이 없으면 동시 기록으로만 표시 |
| CQ-05 | T `KnowledgeQuery`·`EvidenceMatch`, P 적용 조건·제한 | 일치·차이·미확인을 분리; 고장 확률 없음 |
| CQ-06 | T 미확인 항목, P 필수 적용 조건 | 허용된 질문만 제시; 위험한 확인 행동 금지 |
| CQ-07 | 제조사 `SourceRecord`, `manufacturer_description`, `scope_specificity` | 모델·발행본이 미확인이면 일반 참고 |
| CQ-08 | `safety_lesson`·`manufacturer_description`·`general_reference` | 비절차적인 관점만 설명 |
| CQ-09 | `ClaimSupport → SourceSpan → SourceRecord`, `ReviewRecord` | 발행기관·식별자·쪽/절·검토 상태 추적 |
| CQ-10 | 출처·지식 `record_status`, `access_status`, 대체 관계 | 철회·대체·접근 불가 항목 노출 중단 |
| CQ-11 | T `SituationSummary`·`EvidenceSelection`·`ReportDraft`, 지식 ID·버전 | 확인된 상황과 현재 선택 근거를 별도 구역으로 배열 |

각 질문의 평가 사례에는 기대 결과뿐 아니라 `근거 없음`, `조건 미확인`, `철회`, `원문 접근 불가` 중 해당하는 반례를 포함한다. 실제 표본에 없는 답변을 생성해 충족률을 높이지 않는다.

6-3의 4∼7건은 위 관계와 상태가 **실제 문서에 적용되는지 보는 첫 검증 묶음**이다. 모델이 작동한다는 확인과 제품 지식이 충분하다는 판단은 분리한다. 자료의 충분성은 문서 수가 아니라 질문·현상·장비 조건별 실제 근거의 범위, 독립 주장 수, 적용 제한과 공백을 기록해 평가한다. 가상 표본은 관계·상태의 반례 검증에만 사용하며 실제 근거 충족에 포함하지 않는다.

## 8. 완전 가상 모델 예시

아래는 **실제 재결서·MAIB 보고서와 무관한 구조 검증 예시**다. 문서명, 위치와 관찰은 모두 가상이며 제품 카탈로그에 넣지 않는다. 실제 근거로 검색·노출하지 않는다.

```text
설계상의 SourceRecord 후보: example-source-a / 가상 사고보고서 A
SourceSpan S1: example-source-a, 12쪽 2절, 관찰 사실 구간
SourceSpan S2: example-source-a, 18쪽 1절, 조사 분석 구간

KnowledgeRecord K1 v1: documented_observation
  요약: 이 가상 사건에서 스트레이너 차압 변화가 기록되었다.
  주 근거: S1
  범위: 해수 냉각 스트레이너 / 차압 상승
  제한: 현재 사용자 장비와 구성 일치 여부 미확인

KnowledgeRecord K2 v1: investigation_analysis
  요약: 가상 조사기관은 이 사건의 특정 조건을 기여 요인으로 분석했다.
  주 근거: S2
  제한: 이 분석은 가상 사건의 조건에 한정

ClaimRelation: K1과 K2의 인과 연결은 S2가 그 관계를 명시하고
  전문가가 검토한 경우에만 investigator_attributed로 생성한다.
  단순한 선후 관계라면 관계를 생성하지 않는다.

가상 사용자 상황: 차압 상승은 확인, 스트레이너 모델은 미확인.
EvidenceMatch: K1을 제시한다면 직접 적용 표시가 아닌
  유사 사례·모델 미확인으로 표시하고 K2를 현재 고장 원인으로 사용하지 않는다.
```

이 예시는 객체 간 관계만 보여준다. 위의 `SourceRecord`·`SourceSpan` 표기는 설계상의 가상 후보이며 유효한 P 출처 객체가 아니다. 제품 fixture로 만들 때는 가상 자료에 실제 `SourceRecord`를 연결하지 않는 기존 계약을 유지하고 `synthetic_only`로 표현해야 한다.

## 9. 표현 방식 비교와 선택 기준

| 방식 | 현재 질문에 대한 적합성 | 비용·한계 | 6-2 판단 |
|---|---|---|---|
| 관계형 객체와 명시적 연결 | 출처→구간→주장→검토, 버전·노출 조건을 표현할 수 있음 | 관계가 늘면 조인과 무결성 규칙이 필요 | 최소 논리 모델의 기본 형태로 채택 |
| 제한된 관계 그래프 | 사건 안의 `co_documented`·`investigator_attributed` 탐색을 분명하게 표현 | 관계마다 원문 근거·검토를 강제해야 함 | 위 관계를 명시적 연결 객체로만 표현; 그래프 저장소 도입 근거는 아직 없음 |
| 온톨로지·추론 | 장비·현상 계층과 관계 의미를 형식화할 수 있음 | 무심코 추론된 관계가 진단처럼 보일 수 있고 현재 11개 질문에 대한 필요성이 검증되지 않음 | 6-3 표본과 6-5 평가 후 필요성 재검토 |

PostgreSQL·전문검색은 6-4의 우선 비교 후보이지 6-2의 설치 결정이 아니다. 6-3 실제 표본에서 동일 명칭의 다의성, 관계 추적 요구 또는 통제어휘 유지 비용이 드러나면 온톨로지 필요성을 다시 평가한다. 그때도 추론 결과를 검토된 원문 사실처럼 노출하지 않는다.

## 10. 기존 계약과의 간극 및 후속 결정

| 간극 | 현재 계약 | 이 설계의 제안 | 결정 시점 |
|---|---|---|---|
| 주장별 원문 위치 | `SourceRecord.relevant_locations`가 문서 단위 목록 | `SourceSpan`·`ClaimSupport`로 주장별 위치 연결 | 6-3 예시 검토 후 계약 변경 범위 승인 |
| 주장 유형 | `KnowledgeRecord.summary_text`만 있음 | `statement_kind` 추가, 한 항목 한 주장 | 6-3 표본으로 값과 표현 검증 |
| 사건 안의 관계 | `phenomenon_scope`가 현상 목록만 가짐 | 증명 가능한 경우에만 `ClaimRelation` | 실제 보고서 표본에서 필요성 확인 |
| 검토 역할별 게이트 | `ReviewRecord`에 역할·결과·버전은 있음 | 원문 대조·기관 분야·노출 승인 기록을 해당 버전에서 함께 확인 | 실제 담당자·절차 승인 후 구현 |
| 관계 자체의 검토 | `ReviewRecord`가 `knowledge_id`만 가리킴 | 관계 ID를 승인 범위에 포함하고 변경 시 새 지식 버전 검토 | 6-3 표본에서 필요성과 형식 검증 |
| 출처 대체 연결 | 상태값 `superseded`만 있음 | 대체 발행본 ID와 영향받는 지식 버전 추적 | 6-3 표본·6-4 저장 모델 검토 |
| 출처 제목의 식별정보 | `SourceRecord.title`이 원문 제목을 요구함 | 원문 제목에 선박·개인·회사 식별정보가 있으면 내부 추적용 메타데이터와 비식별 화면 제목을 구분하거나, 분리가 승인되기 전 자료를 후보로 유지 | 6-3 문서 선정·권리·비식별 검토 |
| 코드·동의어 관리 | 자유 텍스트 범위와 일부 현상 코드 | 통제어휘 버전과 문서 용어 매핑 근거 | 6-3 표본으로 확정 |

현재 5단계 가상 fixture와 순수 결정론적 규칙은 이 설계의 실제 자료 노출 조건을 충족하지 않는다. 6-4에서 실제 자료 읽기 어댑터를 연결할 때 계약 확장, 버전 충돌과 비영구 T 경계를 함께 검증한다.

## 11. 6-2 완료 판단과 다음 승인 지점

- 6-1의 CQ-01∼CQ-11이 객체·관계·상태와 각각 연결되어 있다.
- 한 주장을 발행본의 특정 원문 구간까지 추적할 수 있다.
- 관찰 사실, 조사 분석, 안전 교훈, 제조사 설명을 구분한다.
- 동시 기록과 조사기관이 명시한 기여 요인을 구분하고 근거 없는 관계를 차단한다.
- 검토·권리·접근·철회 상태가 사용자 노출에 미치는 영향이 정의되어 있다.
- 사용자 상황은 T에만 남고 지식 P와 역참조되지 않는다.
- 실제 표본에서 검증할 간극과 구현 전 결정 사항이 목록화되어 있다.

위 기준을 충족하는 6-2 설계 검토본을 작성했다. 이후 사용자의 요청으로 6-3의 내부 실제 자료 표본과 카드 문안까지 작성했다. 실제 검토 담당자·방식·권리 판단은 [후속 검토·권리 확인 자리표](./REVIEW_AND_RIGHTS_PLACEHOLDERS.md)에 미정으로 남겼다. 이를 정하지 않은 상태에서 실제 지식을 제품 검색에 노출하거나 `expert_reviewed`로 전환하지 않는다. 기존 계약의 실제 변경은 별도 승인 대상이다.
