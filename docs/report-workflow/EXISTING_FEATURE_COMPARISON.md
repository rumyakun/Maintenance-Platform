# 전환 1 — RP 항목과 기존 기능 대조

- 기준일: 2026-11-02, `codex/report-workflow-docs`의 현재 작업 트리
- 분류: 문서·소스 정적 대조. 코드 변경·제품 시험·모델 호출 없음
- 요구사항: [보고 명세](../REPORT_DRAFT_SPEC.md), 설계: [전환 1 상세 설계](./TRANSITION_01_DETAILED_DESIGN.md)
- 판정: `기반 있음`은 재사용 가능한 부분이 있다는 뜻이다. `부분 지원`은 일부 의미만 기록·표시하며 RP 전체를 충족하지 못한다. 자유문자열에 쓸 수 있다는 사실을 구조화 검증 지원으로 계산하지 않는다.

## 1. 실제 확인한 코드 경로

| 근거 | 확인 대상·핵심 의미 |
|---|---|
| [main.tsx](../../frontend/src/main.tsx), [App.tsx](../../frontend/src/App.tsx), [ConnectionApp.tsx](../../frontend/src/ConnectionApp.tsx) | 실제 기본 앱·시작 화면·연결/보류 표시. MockApp은 별도 회귀 경로 |
| [상황 화면](../../frontend/src/situation/SituationWorkspace.tsx), [상황 모델](../../frontend/src/situation/model.ts) | IntakeForm·AnswerFields·Observation·Summary, 수동 payload·명시 품질/시간 처리 |
| [지식·보고 화면](../../frontend/src/knowledge/KnowledgeWorkspace.tsx), [검색 모델](../../frontend/src/knowledge/model.ts) | ConnectedWorkspace의 세 해석 target, 검색·선택·Report·독립 탐색 제한 |
| [프런트 계약](../../frontend/src/api/contracts.ts), [세션 어댑터](../../frontend/src/api/sessionAdapter.ts) | snapshot·reportSections의 엄격 참조 검사, resolution 보조 맵, finishReport의 확인 후 종료 |
| [도메인](../../backend/src/maintenance_platform/contracts/domain.py), [기본 계약](../../backend/src/maintenance_platform/contracts/base.py), [전송 계약](../../backend/src/maintenance_platform/contracts/transport.py) | TimeExpression·ObservationItem·Summary·ReportDraft, extra=forbid·v1 snapshot |
| [업무 payload](../../backend/src/maintenance_platform/services/payloads.py), [세션 서비스](../../backend/src/maintenance_platform/services/session_service.py) | 초기 metadata 관찰 생성, 항목당 현재 관찰·질문·요약·초안·검토 연산 |
| [상황 규칙](../../backend/src/maintenance_platform/rules/session.py), [보고 규칙](../../backend/src/maintenance_platform/rules/report.py), [안전 규칙](../../backend/src/maintenance_platform/rules/policy.py), [투영](../../backend/src/maintenance_platform/services/session_projection.py) | 18개 필수 키·허용 상태·확정·무효화, 9개 참조 구역, B-01 우선·서버 허용 행동 |
| [해석 서비스](../../backend/src/maintenance_platform/interpretation/service.py), [원문 규칙](../../backend/src/maintenance_platform/interpretation/source_rules.py), [해석 계약](../../backend/src/maintenance_platform/contracts/interpretation.py) | 기존 세 target, 검색 후보 intent/search_term와 사용자 확인·현재성 |

## 2. RP-01∼RP-12 지원 대조

| RP | 현재 입력·계약·규칙 | 현재 요약·보고 출력 | 부족 내용·변경 연결 |
|---|---|---|---|
| RP-01 기본 정보 | `observer_role`, EquipmentContext의 label/location/operating_state, TimeExpression. 수동 화면은 정확·대략·미확인 시각 제공 | 일반 품질 구역에서 메타데이터 관찰 표시. 위치는 intake에는 있으나 독립 보고 참조 없음 | **부분 지원.** 위치를 포함한 RP 기본 정보 구역 필요. 역할·장비·설명의 기본 observed 분류와 관찰 사실 구분. G-01·02·07 |
| RP-02 관찰 현상 | `original_narrative`, `phenomenon`, `onset_time`, `trend`. 후속 값의 품질 명시 선택 | 현재 관찰을 observed/received/estimated 등으로 분리 | **부분 지원.** 최초 설명 성격·선택 메모 구분, 원문→각 사실 연결과 비교 기준의 명시 상태 필요. G-02·03·07 |
| RP-03 계측 | ObservationItem의 숫자·단위·위치·observed_time, payload의 숫자 시각 필수, 유한값 검사 | 참조된 값·단위·위치·시각 표시 | **부분 지원.** 계기 출처 전용 필드 없음. 불완전 계측 설명+누락 맥락별 상태, 복수 계측·비교 기록 연결 필요. 미확인 TimeExpression은 이미 허용. G-03·06·07 |
| RP-04 운전·환경 | `operating_state`, `operating_context`, `recent_change`; 환경 설명은 기존 텍스트에 가능 | 품질별 일반 관찰 구역에 표시 | **부분 지원.** 보고용 구역·관련 환경/최근 작업 맥락 연결과 조건부 검증 필요. 텍스트에 원인을 추가하지 않음. G-01·03·07 |
| RP-05 경보·연관 관찰 | `alarm_state`, `impact_scope`, `measurement_context`와 명시 답변 상태 | 일반 관찰의 참조 표시 | **부분 지원.** 경보 여부와 내용/시각, 복수 연관 계측의 구조적 연결 없음. 경보 없음과 미확인 구분 필요. G-03·06·07 |
| RP-06 전달 정보 | `quality_state=received`, `origin_type/origin_ref`로 입력 출처 추적 | `received_refs`와 전달받은 정보 구역 | **부분 지원.** origin_ref는 접수/질문 ID이며 전달 업무 역할·전달 시각이 아니다. 해당 맥락과 원 사실 연결 필요. G-02·03·06·07 |
| RP-07 사용자 추정 | 후속 `quality_state=estimated`, `estimated_refs` | 추정 구역이 이미 있음 | **부분 지원.** 최초 설명 기본 observed 문제·혼합 설명 연결 필요. 선택 자료로 성격 승격 금지 유지. G-02·07 |
| RP-08 안전 응답 | 수동 화면에서 징후·즉각 우려를 직접 선택. `safety_responses`, policy 재검사·B 우선순위 | `safety_status` 참조 및 보류 시 업무 화면 차단 | **기반 있음·보완 필요.** RP 구역에 두 직접 응답·미확인 성격을 읽기 쉽게 표시. 새 항목 전체 검사와 새 보고 경계의 필수 응답 강제 필요. 서버 payload 기본값을 직접 응답 증거로 간주하지 않음. G-02·03·07 |
| RP-09 책임자 보고 | `reporting_status`와 summary의 `reporting_status_ref`; 일반 값·미확인/확인 불가 기록 가능 | 전용 참조 구역 있음 | **부분 지원.** 이미 보고함/미보고 구분의 업무값, 대상 역할·시각·내용별 검증 없음. 실제 전송과 분리. G-03·04·07 |
| RP-10 기수행 조치 | `performed_actions`와 `performed_action_refs`; 일반 텍스트/상태 | 전용 구역 있으나 제목이 `이미 수행된 승인 조치와 결과` | **부분 지원.** 승인 미확인 조치를 빠뜨리지 않는 제목·입력, 시각·결과·승인 상태·복수 조치 필요. 승인 여부 자동 부여 금지. G-03·04·06·07 |
| RP-11 미확인·상충 | FieldResolution은 missing/answered/unknown/unavailable/conflicting, 서버 진행 판정·질문/관찰·무효화 | Summary는 unknown_refs와 conflict_groups. 후속 답변은 followup에서 unavailable 복원; 초기 해석은 별도 resolution_refs | **부분 지원.** 모든 새 보고 입력의 상태를 동기화에 보존해야 함. missing은 완료 아님. 초기 metadata에 일반 unavailable 표현 없음. 상충 플래그는 있지만 자유문장 의미 충돌 자동 탐지는 아님. G-03·05·06·07·08 |
| RP-12 참고자료 | from_summary 검색, limitation_acknowledged, 선택·제외·자료/요약 버전 검사 | 실제 근거·가상 자료 구역 분리. 선택 없음 보고 가능 | **현재 가상 범위의 기반 있음.** 실제 출처·권리·검토·품질은 미지원/노출 보류. 보고 중 복귀 표시와 새 검색 후보/범주 정합화 필요. G-07·09·10 |

12개 행을 대조했으며 어느 행도 RP 요구사항 전체의 구현·검증 완료로 판정하지 않는다. 전환 2·3은 기존 기반을 재사용하되 위 간극을 해소해야 한다.

## 3. 간극별 필요한 변경과 담당 단계

| ID·우선 | 현행 근거·문제 | 최소 변경 후보·주요 파일 | 담당·인수 기준 |
|---|---|---|---|
| G-01 기본 보고·필수 | 18개 전역 필수 키는 있으나 RP 조건부 세부 맥락/해당 없음과 일치하지 않음 | session 규칙·payload·질문 생성: 보고 필수/조건부 세트와 값/상태 구분. 이미 답한 항목 반복 금지 | 2→3→4. RW-01∼03·08 |
| G-02 최초 성격·필수 | `_update_situation`의 metadata가 default quality를 사용; IntakeDraft에 설명 성격 없음 | 보고용 설명/사실/업무 기본정보 분리와 명시 품질. 숫자·안전 필수도 클라이언트에만 의존하지 않음 | 2→3→4. RW-06·08 |
| G-03 세부 맥락·필수 | 일반 ObservationValue만으로 계기·전달/보고/조치의 세부 필드를 검증 못함 | domain·payload·service·projection: 연결된 맥락과 각 하위 값/미확인/확인 불가. 불완전 계측 설명 보존 | 2→3→4. RW-02∼07 |
| G-04 보고/승인·필수 | 보고·조치 전용 ref는 있으나 업무값/승인 계약은 없고 조치 제목이 승인 전제 | 명시 보고/조치 여부·알고 있는 대상/시각/결과/승인 상태, 제목을 기수행 조치로 변경 | 2→3→4. RW-07 |
| G-05 상태 투영·필수 | server field_resolutions와 품질 unknown은 다른 정보; v1 snapshot은 전체 resolution 맵 없음 | 새 보고 snapshot에 현재 기록별 상태. 기존 followup·해석 보조 맵만으로 일반 입력 상태 보존을 보증하지 않음 | 2→3→4. RW-02·03·10 |
| G-06 복수·상충·필수 | `current_observation_ids`는 항목당 하나, 한 요청의 중복 field_key 금지. conflict_group은 명시 플래그 기반 | 보고용 복수 기록 식별·맥락·연결/수정·현재 참조. 같은 field의 새 값으로 과거의 다른 계측을 덮어쓰지 않음 | 2→3→4. RW-05·09 |
| G-07 RP 서식·호환·필수 | R-03과 reportSections는 고정 9개 구역·현재 ID 검사. 임의 RP 키는 거절됨 | 새 보고 투영/렌더 계약·RP 12구역·원본 연결, 기본 위치·안전 응답 포함; 기존 v1 형식 보존 | 2→3→4. RW-01·09·11·12 |
| G-08 검토 수명·필수 | `_acknowledge_draft`는 응답 플래그, finishReport는 바로 end; snapshot에 검토 완료 상태 없음 | 초안 버전에 묶인 세션 내 검토 상태와 무효화, 검토 후 화면 유지·별도 종료. store의 필요한 메모리 필드만 후보 | 2→3→4. RW-09∼11 |
| G-09 시작/접수 진입·필수 | 실제 시작은 상황 정리/지식 찾기 카드, ConnectedWorkspace는 situation_intake 패널 제공; 연결/단계 코드 강조 | App의 실제 StartScreen·ConnectionApp·작업 화면: 보고 주 행동, 항목 도움말, 접수 해석 노출 제외. 기존 API/MockApp 이력 보존 | 3→4. RW-01·06·08·12 |
| G-10 선택 검색·후속 | summary/direct 검색·intent/search_term은 있으나 목표의 범주 후보와 동일 계약 아님 | interpretation 서비스/계약/패널·knowledge: 새 질문만·명시 호출·원문 근거·조건 후보 확인·복귀 | 5 이후. 전환 2∼4와 새 모델 시험에 포함하지 않음 |
| G-11 검사 경계·필수 | 과거 7-5/8-4·부분 8-5는 새 보고 전체의 품질 근거가 아님 | 필요한 계약/규칙/화면 회귀와 RW 인수 사례 추가, 결과 버전·미실행 범위 문서 | 2·3의 최소 검사→4의 기본 종단. 6·7은 별도 |

`필수`는 새 보고 중심 흐름의 구현·검증 때 다룰 필요가 있다는 뜻이며 지금 구현하라는 승인이 아니다. 전환 5의 검색/LLM 변경과 전환 6·7의 평가 자산·실제 실행을 앞당기지 않는다.

## 4. 계약 호환에서 특히 확인할 사항

1. `ContractModel(extra="forbid")`와 프런트의 `contract_version === v1`, 보고 키/참조 목록 검사는 실제 코드에 있다. 응답에 필드를 추가하는 것만으로 호환을 보장하지 못한다.
2. `Reporting`·`Action` 같은 자유문자열을 숨은 구분자로 분해해 새 계약을 대신하지 않는다. 원문 입력과 구조화 맥락이 불일치하면 사용자 확인을 받는다.
3. 상세 설계의 별도 보고 계약은 권고 후보다. 전환 2에서 주소·입출력·오류·허용 행동·sync·버전·멱등·구버전 쓰기 차단/허용을 고정해야 한다. 이 문서는 구체적인 새 wire schema를 이미 확정한 것으로 사용하지 않는다.
4. 기존 R-03은 확정 요약을 전제로 참조를 구성한다. 새 보고 경계에서도 필수/모순/보류 검증을 거쳐야 하며 클라이언트의 확인 표시만 신뢰하면 안 된다.
5. 실제 자료가 없는 현재 서비스의 보고 선택은 synthetic으로 구성한다. 실제 출처 구역과 메타데이터를 추가 설계했다고 실제 자료를 연결하지 않는다.

## 5. 기존 검사의 재사용·한계

| 기존 자산 | 재사용할 근거 | 새로 확인할 차이 |
|---|---|---|
| [도메인 검사](../../backend/tests/test_domain_contracts.py), [상황 규칙 검사](../../backend/tests/test_session_rules.py), [보고 규칙 검사](../../backend/tests/test_report_rules.py) | 타입·명시 상태·버전/참조, 결정론적 보고 | 새 세부 맥락·복수 기록·RP 구역·검토 수명 |
| [API 검사](../../backend/tests/test_api.py), [기존 보완 회귀](../../backend/tests/test_review_regressions.py), [예외 검사](../../backend/tests/test_end_to_end_exceptions.py) | 서버 입력/보류·원자성·수명·오래된 참조 | 새 계약 경계에서도 같은 제한, 구버전 호환 |
| [프런트 계약 검사](../../frontend/src/api/foundation.test.ts), [상황 모델 검사](../../frontend/src/situation/model.test.ts), [검색 모델 검사](../../frontend/src/knowledge/model.test.ts) | 엄격 응답·현재 객체·수동 payload | 보고용 입력 상태·후속 화면의 RP 렌더링 |
| [상황 종단](../../frontend/e2e/situation-flow.spec.ts), [검색·보고 종단](../../frontend/e2e/knowledge-flow.spec.ts), [예외 종단](../../frontend/e2e/exception-flow.spec.ts) | 수동 요약·자료 없는 보고·선택/제외·실패 | V2 동선·검토 후 화면 유지·새 필수/조건부 인수 |
| [해석 종단](../../frontend/e2e/interpretation-flow.spec.ts), 기존 8-5 자산 | 기존 역할의 회귀·과거 준비 이력 | 새 검색 보조의 품질/효과 점수로 재명명하지 않음 |

이번에는 위 소스·검사 정의를 읽고 요구사항과 대조했다. 기존 전체 검사를 재실행하거나 과거 통과 수를 갱신하지 않았다. 실제 모델 호출 0회·기존 잔여 1회, 실제 지식 제품 노출 0건·가상 자료 2건을 유지한다.
