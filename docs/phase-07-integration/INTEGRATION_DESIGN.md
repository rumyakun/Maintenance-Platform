# 7-1 — 프런트엔드·백엔드 통합 설계

- 작성일: 2026-10-01
- 상태: **설계 검토본·구현 미착수**
- 요청 분류: 설계
- 기준 작업 트리: `dev-lvl-6`, 작업 시작 시 미커밋 변경 없음

## 1. 목적과 승인 범위

4단계의 SC-01∼SC-07 화면을 5단계의 보완된 API와 6단계의 가상 지식 검색에 연결할 방법을 정의한다. 화면 입력, 서버 객체, 질문·요약·검색·보고, 안전 보류, 오류 복구를 한 흐름으로 검토할 수 있어야 한다.

이번 결과물은 설계 문서와 단계 안내·진행 상태·결정 기록이다. 제품 코드, 설정, 의존성, 실행 서버, 저장소 데이터는 변경하지 않는다. 후속 UI 변경과 API 응답 보완은 아래에 **구현 후보**로 명시하며, 이번 문서 작성 요청을 그 구현 승인으로 해석하지 않는다.

7단계는 로컬·데스크톱·완전 가상 검증 범위다. 실제 자료의 전문가 검토·권리 확인 미정은 이 범위의 설계를 막지 않는다. 실제 자료 노출, 자동 진단·조작 지시, 외부 LLM·업무 시스템, 새 DB, 인증, 모바일 및 배포는 제외한다.

## 2. 대조 기준과 현재 사실

문서보다 최근인 보완 계약과 실제 코드를 함께 읽었다. 아래의 ‘현재’는 코드 읽기로 확인한 내용이며, 이번 작업에서 통합 실행을 검증했다는 뜻은 아니다.

| 근거 | 확인 대상 |
|---|---|
| [프로젝트 기준서](../PROJECT_CHARTER.md), [결정 기록](../DECISION_LOG.md) | 스트레이너 범위, 서버 판정, 메모리 세션, 가상 자료 경계 |
| [화면 흐름](../phase-02-ux-design/USER_FLOW.md), [API 계약](../phase-03-system-design/API_ERROR_AND_SAFETY_CONTRACTS.md) | 7개 화면, 상태·오류·버전 원칙 |
| [5단계 보완 계약](../phase-05-backend/REMEDIATION_AND_API_CONTRACT.md) | 실제 입력, 질문 ID, 수정 후 재확인, 필수 버전 |
| [6-5 평가](../phase-06-knowledge/QUALITY_AND_SEARCH_EVALUATION.md) | 실제 자료 0건, 가상 카드 표현과 카탈로그 변조 실패 |
| [화면 모델](../../frontend/src/model.ts), [화면](../../frontend/src/App.tsx), [모의 어댑터](../../frontend/src/mockAdapter.ts) | 고정 질문 3개, 로컬 상태 전이, 고정 카드, 모의 보고 |
| [전송 계약](../../backend/src/maintenance_platform/contracts/transport.py), [입력 계약](../../backend/src/maintenance_platform/services/payloads.py) | 공통 봉투, 연산별 엄격한 payload |
| [세션 서비스](../../backend/src/maintenance_platform/services/session_service.py) | 실제 응답, 객체 생성·무효화, 상태 동기화의 한계 |
| [상황 규칙](../../backend/src/maintenance_platform/rules/session.py), [검색 규칙](../../backend/src/maintenance_platform/rules/knowledge.py), [보고 규칙](../../backend/src/maintenance_platform/rules/report.py) | 18개 정보 항목, 결정론적 일치, 참조 기반 보고 |

핵심 간극은 다음과 같다.

| ID | 현재 차이 | 설계상 처리 | 구현 후보 단계 |
|---|---|---|---|
| G-01 | 화면에 역할·운전 상태가 없고 시각은 자유문자열 | 역할·운전 상태·시각 종류를 명시적으로 입력 | 7-3 |
| G-02 | 고정 질문 3개와 서버의 18개 정보 항목이 다름 | 서버 pending 질문과 필드별 입력을 사용 | 7-3 |
| G-03 | 전달·추정 독립 텍스트와 서버의 항목별 품질 모델이 다름 | 관찰 항목마다 품질을 선택; 무관한 필드로 자동 배정하지 않음 | 7-3 |
| G-04 | 모의 화면은 모순을 가진 채 요약 가능, 공개 API는 재입력 필요 | E-02에서 모순 내용을 보여주고 해당 답변 수정 후 진행 | 7-3 |
| G-05 | 질문 원문만으로 검색되지 않음; 코드·검색어가 필요 | 질문과 별도로 사용자가 검색 범주·검색어를 확인 | 7-4 |
| G-06 | 검색 matches에 카드 제목·요약·자료 종류가 없음 | 검색 응답의 카드 표시 정보 추가 제안 | 7-4 |
| G-07 | sync는 버전만 반환; 잃어버린 질문·선택·초안 복원 불가 | 활성 세션의 현재 객체 조회 응답 보완 제안 | 7-2 |
| G-08 | 상태별 allowed_actions와 실제 서비스 연산의 맥락이 일부 다름 | 상태·요약·질문·선택·초안에 맞는 허용 행동 투영 보완 제안 | 7-2 |
| G-09 | 화면 fixture ID와 서버 지식 ID가 다르고 보고는 참조 배열 | 서버 ID·버전과 현재 객체로만 표시 | 7-4 |
| G-10 | ‘브라우저에만 보관·전송 안 됨’ 문구가 API 연결 후 부정확 | 로컬 서버 세션 처리와 영구 저장·외부 전송의 구분 표시 | 7-2∼7-4 |

G-06∼G-08은 이미 제공되는 API 기능으로 간주하지 않는다. 승인 후 응답 계약과 회귀 검증을 함께 보완해야 한다.

## 3. 연결 구조와 상태 소유권

```mermaid
flowchart LR
    UI[SC-01~SC-07 화면] --> Client[API 요청·응답 어댑터]
    Client --> Proxy[Vite 로컬 /api 프록시]
    Proxy --> API[FastAPI 단일 프로세스]
    API --> Rules[안전·상황·검색·보고 규칙]
    API --> Session[활성 세션 메모리]
    Rules --> Catalog[가상 카탈로그 읽기]
    API --> Client
    Client --> State[서버 응답을 반영한 화면 상태]
    State --> UI
```

- 서버가 업무 상태, 질문 ID, 현재 관찰, 요약 확인, 검색 결과, 선택·초안과 버전을 소유한다. 클라이언트가 성공을 선반영하지 않는다.
- 화면은 입력 중인 초안, 초점·펼침, 진행 중 요청과 마지막 검증된 응답만 메모리에 보관한다. 서버 객체와 편집 초안을 구분한다.
- 단일 탭의 단일 활성 세션을 초기 범위로 둔다. 다른 탭과 세션 ID를 공유하지 않는다. 새로고침 후 이전 세션 복구는 지원하지 않는다.
- React의 기존 구조를 유지하고 내장 `fetch`를 사용한다. 상태·요청 라이브러리와 새 의존성은 기본안에 없다.
- 로컬 프록시는 `/api`만 루프백 FastAPI로 전달한다. 실제 입력을 URL·로그에 넣지 않는다. 운영 프록시·공개 바인딩·CORS 전체 허용은 이 설계에 포함하지 않는다.
- 런타임의 묵시적 모의 데이터 대체를 금지한다. API 실패 시 가상 고정 카드로 성공처럼 보이게 하지 않는다. 모의 어댑터가 테스트에 남더라도 통합 실행 경로와 구분한다.

## 4. 요청·응답 공통 계약

### 4.1 경로와 요청

기존 `contract_version="v1"`과 세 POST 경로를 사용한다.

| 목적 | 경로 | operation |
|---|---|---|
| 시작 | `/api/v1/sessions/start` | `start_session` |
| 업무·조회 | `/api/v1/session-operations` | 아래 화면별 연산 |
| 종료 | `/api/v1/sessions/end` | `end_session` |

각 요청은 `contract_version`, `operation`, `request_id`, `client_screen`, `payload`를 갖는다. 시작 이후에는 `session_id`를 본문에 넣는다. 일반 업무 연산은 최신 `expected_state_code`와 필요한 `expected_versions`를 보낸다. sync는 오래된 상태 선행조건을 넣지 않고 현재 상태를 조회한다. 시작·종료는 별도 계약을 따른다.

새 사용자 행동에는 새 `request_id`를 발급한다. 결과를 받지 못한 요청을 재전달할 때만 **같은 ID·본문·예상 버전·client_screen 전체**를 그대로 사용한다. 입력을 수정하거나 현재 버전으로 다시 작성한 요청에는 새 ID를 쓴다. 요청 본문을 메모리 밖에 저장하지 않는다.

### 4.2 응답 반영

1. HTTP 상태와 함께 JSON 봉투·계약 버전·요청 ID·허용된 코드를 확인한다. 알 수 없는 구조나 HTML 오류 페이지는 성공으로 처리하지 않는다.
2. 세션 ID와 클라이언트 세션 세대를 확인해 종료·재시작 전의 늦은 응답을 폐기한다.
3. `input_disposition`, `policy_decision`, `effects`를 먼저 적용한다. 폐기 지시를 받은 입력과 그 재시도 사본을 제거한다.
4. `state_code`, `current_screen`, `allowed_actions`, `session`, `data.current_versions`와 해당 업무 객체를 한 번에 반영한다. null 버전은 이전 값을 유지하라는 뜻이 아니다.
5. B-01∼B-03은 current_screen보다 우선해 보류 화면을 표시한다. HTTP 200도 blocked·needs_input·no_result일 수 있다.

숫자 버전의 `knowledge_version`은 현재 검색 집합에 대한 선행조건 값이고, 개별 match의 같은 이름 필드는 해당 지식 레코드 버전이다. 요청 봉투에는 `data.current_versions` 값을 사용하며 카드에서 최대값을 계산하지 않는다. query_id·match_id와 무효화 effects도 확인해 같은 숫자의 이전 결과를 재사용하지 않는다.

### 4.3 필수 예상 버전

| 연산 | 필수 조건 |
|---|---|
| 상황 접수·답변·요약 준비 | 요약이 이미 있으면 현재 summary_version |
| 요약 확인·수정 | 현재 summary_version |
| 상황 기반 검색 | confirmed 요약과 summary_version |
| 모든 재검색 | 요약·검색·선택·초안이 이미 존재하면 해당 summary/knowledge/selection/draft 버전 |
| 근거 상세 | knowledge_version |
| 근거 선택 | summary_version, knowledge_version, 선택 집합이 있으면 selection_version |
| 근거 제거 | summary_version, selection_version |
| 보고 생성·검토 확인 | summary_version, 존재하는 선택 집합·선택 근거·초안에 따라 selection/knowledge/draft 버전 |

클라이언트는 최신의 null이 아닌 정책·카탈로그 버전도 보낼 수 있다. 충돌을 피하려고 필수 버전을 생략하거나 임의로 증가시키지 않는다.

## 5. 화면별 연산과 표시

| 화면·행동 | 요청 payload 핵심 | 응답·화면 반영 |
|---|---|---|
| SC-01 시작 | `start_session {initial_flow}` → `choose_flow {flow}` | 시작은 SC-01을 반환하므로 선택 연산 성공 후 SC-02 또는 SC-05로 이동 |
| SC-02 상황 제출 | `submit_situation {intake, field_states, policy}` | intake, observations, current_observation_ids, followups와 누락·모순 목록 |
| SC-03 답변 | `answer_followup {field_states:[…question_id…], policy}` | 현재 pending 질문의 답변·현재 관찰을 갱신; 서버 priority 순서 사용 |
| SC-03 접수 메타정보 수정 | `submit_situation {intake, policy}` | 메타정보를 field_states에 넣지 않음; 기존 안전 응답도 함께 유지 |
| SC-04 요약 준비 | `prepare_summary {intake_id}` | N-03이어도 요약 객체는 별도 준비 필요; 서버 summary 참조를 해석 |
| SC-04 확인 | `confirm_summary {}` | draft인 현재 요약이 confirmed로 바뀐 뒤 검색·보고 허용 |
| SC-04/07 상황 수정 | `revise_situation {}` → 접수·답변 수정 → prepare → confirm | 기존 요약·검색·선택·초안 무효화; 변경하지 않은 필드 재답변 강제 안 함 |
| SC-05 지식 검색 | `search_knowledge {entry_mode, knowledge_category, equipment_scope, query_terms, …}` | query_id, matches와 현재 버전; 고정 2건을 표시하지 않음 |
| SC-06 상세 | `open_evidence {match_id}` | title, summary_text, material_kind, review_state, limitations, source_access_applicable |
| SC-06 선택 | `select_evidence {match_id, limitation_acknowledged:true}` | 실제 제한 확인 후 selection_id 보관; 선택 성공 후 별도 보고 생성 |
| SC-06/07 제외 | `remove_evidence {selection_id}` | match_id·knowledge_id로 대신하지 않음; 초안 무효화 후 필요 시 재생성 |
| SC-07 생성 | `build_report_draft {}` | summary·관찰 객체와 rendered_sections 참조로 구성 |
| SC-07 검토 완료 | `acknowledge_draft_review {}` → `end_session {}` | 검토 확인과 서버 종료를 구분; 종료 성공 후 완료 안내 |
| 보류 안내·새 시작 | 필요 시 `acknowledge_policy_notice {}` → `restart_after_hold {target_state:"N-01"}` → choose_flow | 안내 확인만으로 보류 해제 안 함; 이전 업무 자동 재실행 안 함 |
| 충돌 복구 | `sync_session_state {}` | 8절의 제안된 현재 객체 응답으로 교체 후 사용자 재검토 |

읽기용 화면 뒤로 이동은 현재 버전의 이미 받은 객체만 표시하는 로컬 탐색으로 처리할 수 있다. 서버 state_code를 임의 변경하지 않는다. 업무 버튼은 최신 서버 허용 행동과 객체 선행조건을 함께 만족해야 한다. G-08 보완 전에는 누락된 행동을 클라이언트가 임의로 허용하지 않는다.

## 6. 상황 입력과 질문 모델

### 6.1 접수 매핑

| 현재 화면 정보 | 통합 입력 | 처리 기준 |
|---|---|---|
| description | intake.original_narrative | 사용자 서술 그대로; 현상·수치 자동 추출 없음 |
| 신규 역할 선택 | intake.observer_role | 초급 기관사 등 일반 역할; 개인 이름 수집 안 함 |
| equipment | equipment_context.functional_label | 실제 태그 대신 일반 장비 표현; 선택 장비 유형은 strainer, 계통은 sea_water_cooling |
| 신규 운전 상태 | equipment_context.operating_state | running/stopped/standby/unknown 명시 선택 |
| observedAt | intake.observation_time | exact+시간대 포함 timestamp, approximate+display_text, 또는 unknown 선택 |
| safety | policy.safety_concern | clear/observed/unknown; 미선택을 clear로 채우지 않음 |
| 즉각 위험 응답 | policy.immediate_risk_concern | 사용자가 표시한 값과 실제 텍스트 모두 서버 재검사 |

relative 시각은 reference_time이 필요하므로 초기 UI에서는 approximate로 입력받거나 정확한 기준시각을 함께 받는다. 사용자 문장으로 임의 timestamp를 만들지 않는다. ‘기관실’ 같은 일반 위치는 functional_location으로 받을 수 있지만 실제 식별 태그를 추가하지 않는다.

잘못된 장비명은 고정 equipment_type으로 감추지 않는다. 사용자가 쓴 표현을 전달하고 범위 확인을 요구한다. 알려진 범위 외 요청은 B-03을 표시한다. 모든 오타·장비를 자동 식별한다는 보장은 하지 않으며, 모호한 표현은 사용자 수정 대상으로 둔다.

### 6.2 18개 항목과 동적 질문

접수에서 생성되는 7개 항목은 observation_time, observer_role, system_scope, equipment_context, operating_state, original_narrative, safety_status다. 이들은 intake와 policy로 수정한다.

나머지 11개 항목은 다음과 같이 SC-03에서 질문·답변한다. 실제 순서는 서버 followups의 priority를 따른다.

| 필드 | 화면 레이블 |
|---|---|
| phenomenon | 관찰한 현상 |
| onset_time | 처음 확인한 시점 |
| trend | 변화 양상 |
| measurement_context | 계측값·단위·계측 위치 |
| alarm_state | 경보와 동반 현상 |
| impact_scope | 관찰된 영향 범위 |
| operating_context | 당시 운전 맥락 |
| recent_change | 최근 변경사항 |
| reporting_status | 책임자 보고 여부 |
| performed_actions | 이미 수행된 승인 조치와 결과 |
| unknown_items | 그 밖의 미확인 정보 |

- 현재 pending question_id와 target_field_key를 함께 사용한다. 과거 질문과 다른 세션의 ID를 재사용하지 않는다.
- 미응답은 제출에서 생략한다. 사용자가 명시적으로 선택한 unknown/unavailable은 값 없이 보낸다. 요약 버튼이 빈 답변 전부를 자동으로 미확인 처리하지 않는다.
- answered/conflicting에는 실제 값이 필요하다. answered는 observed/received/estimated 품질을 선택한다. 모순은 conflicting으로 보내고 E-02에서 내용 확인·수정을 요구한다.
- 수치는 value_kind=number, 유한한 숫자, unit, measurement_point, observed_time을 함께 받는다. 시각을 모르면 unknown 시각을 명시한다. 필수 맥락 부족을 text로 몰래 바꾸어 제출하지 않는다.
- 현재 모델은 필드마다 하나의 ‘현재 관찰’을 갖는다. 같은 필드의 복수 주장·출처를 동시에 구조화하는 확장은 보류한다. 상충하는 두 내용은 한 conflicting 답변에 기술하고 해결 전 요약 확정을 막는다.
- 기존 reportedInfo/assumption 독립 입력란은 필드별 품질 입력으로 재구성하는 안이다. 근거 없이 phenomenon 등에 자동 합치거나 브라우저에만 남긴 내용을 서버 보고에 섞지 않는다. 기존 모의 세션의 데이터 이관은 없다.
- 수정 응답에는 이전 관찰도 포함될 수 있다. 현재 값은 current_observation_ids와 현재 summary 참조로 선택한다. 관찰 배열 전체를 최신 요약처럼 출력하지 않는다.

## 7. 검색·근거·보고 표시

### 7.1 검색 입력

question_text는 현재 서버에서 검사·질문 기록에 쓰이지만 K-01이 자연어를 분석해 query_terms를 만들어 주지는 않는다. from_summary 역시 서버가 요약 내용을 자동 검색 코드로 변환하지 않는다.

초기 통합안은 SC-05에 ‘찾을 정보 종류’와 ‘검색에 사용할 단어’를 명시한다. 종류는 fault_knowledge 또는 maintenance_knowledge다. 단어는 사용자가 직접 입력·확인한 목록을 공백 정리·중복 제거만 해서 query_terms에 보낸다. 검색 문장을 자동으로 진단·현상 코드로 분류하지 않는다. 지원 검색어 예시는 현재 가상 카탈로그의 차압·압력·계측·경보·온도, 보고·미확인·승인·조치·반복이다. 예시 외 단어도 검색할 수 있으며 일치하지 않으면 0건이다.

초기 UI는 phenomenon_codes/context_codes를 자동 생성하지 않고 빈 목록으로 보낸다. 코드 선택 확장이 필요하면 별도 매핑표를 검토한다. 따라서 기본안의 검색 적중 관련성은 키워드 일치에 따른 reference일 수 있으며, 실제 장비 적용성이 확인됐다는 문구로 바꾸지 않는다.

상황 기반 검색은 confirmed 요약과 현재 버전을 요구한다. context_observation_refs에는 사용자가 검색 맥락으로 확인한 현재 관찰 ID만 넣고, 미확인·모순·추정을 관찰 사실로 승격하지 않는다. 이 참조와 excluded_context_codes는 현재 순위 계산의 필터가 아니므로 화면에 ‘검색 순위에 자동 반영’이라고 표시하지 않는다. 검색 조건은 사용자가 확인한 범주·단어로 명확히 보여준다.

직접 검색에는 entry_mode=direct와 question_text가 필요하며 요약 참조는 보내지 않는다. 직접 검색에서 보고·근거 선택은 숨기고 ‘내 상황 정리’는 기존 세션 종료 후 새 situation 세션을 시작한다.

### 7.2 자료 표시

- 가상 카탈로그는 범주별 필터가 있으므로 매 검색에 두 자료가 모두 나오는 것이 아니다.
- 목록은 G-06의 표시 응답을 사용한다. 상세 선조회로 목록을 채우는 방식은 open_evidence가 서버 화면·상태를 바꾸므로 기본안에서 사용하지 않는다.
- synthetic_validation/synthetic_only를 ‘가상 검증자료·실제 근거 아님’으로 표시한다. 서버가 제공하지 않는 발행자·작성일·검토일·사실 목록을 기존 mockData에서 보충하지 않는다.
- source_access_applicable=false는 ‘가상 자료에는 실제 원문이 없습니다’로 표시한다. ‘원문 접근 실패’나 E-04로 바꾸지 않는다.
- 관련성·적용 표시·한계는 서버 값과 고정 문구표로 표현한다. ‘같은 장비·현상 조건의 가상 검증 일치’가 실제 선박 적합성 또는 원인 가능성을 뜻하지 않도록 한다.
- 검색 결과 없음은 ‘현재 가상 검증 카탈로그에서 일치 자료 없음’이다. 실제 분야의 근거 부재나 안전 확인으로 해석하지 않는다.

### 7.3 보고와 종료

rendered_sections는 완성 문장이 아니라 고정 문구 키 → 쉼표로 연결된 참조 ID 문자열이다. 알려진 report.observed_refs, received_refs, estimated_refs, unknown_refs, conflict_refs, reporting_status_ref, performed_action_refs, reviewed_evidence_refs, synthetic_validation_refs만 해석한다. 빈 값은 빈 목록으로 처리하고, ID는 서버 객체 표에서 조회한다. 지원하지 않는 키나 해석 불가능한 참조가 있으면 불완전 보고의 검토 완료를 막고 상태를 다시 확인한다.

관찰·전달·추정·미확인·기수행 조치를 구분한다. synthetic_validation_refs는 선택 ID를 현재 선택→match→자료로 해석한다. 실제 reviewed_evidence_refs는 현재 0건이어야 한다. 초기 공개 API에서는 해결되지 않은 모순을 가진 요약을 생성할 수 없으므로, conflict_refs 처리 준비와 실제 모순 종단 지원을 혼동하지 않는다.

제한사항 확인은 사용자의 명시적 체크를 받으며 true를 자동 대입하지 않는다. 근거가 없는 보고도 confirmed 요약에서 생성 가능하지만 실제 근거가 있는 것처럼 채우지 않는다. 자료 선택·제외 후에는 이전 초안을 표시 완료 상태로 남기지 않고 다시 생성한다.

‘검토 마치기’는 검토 확인 응답을 받은 뒤 종료 요청을 보낸다. 종료 요청 직전에 업무 화면의 내용을 비우고, 종료 결과가 불명확하면 재전달에 필요한 최소 종료 봉투만 메모리에 둔다. 이미 종료돼 SESSION_UNAVAILABLE인 경우에도 이전 세션 데이터에 접근할 수 없음을 표시한다. 응답 유실을 ‘서버 삭제 확인 완료’라고 표현하지 않는다.

탭 종료·새로고침에는 서버 종료 도달을 보장할 수 없다. 브라우저 메모리는 사라지고 서버 세션은 기존 60분 비활성·24시간 절대 만료와 정리 주기에 따른다. 주기적 sync로 비활성 만료를 계속 연장하지 않는다.

통합 화면의 문구 후보: ‘입력은 이 브라우저와 로컬 서버의 활성 세션에서 임시 처리됩니다. 영구 저장하거나 외부 업무 시스템으로 전송하지 않습니다.’ 보고는 ‘세션 내 규칙 기반 검토 초안’으로 표시한다.

## 8. 필요한 API 응답 보완 후보

이 절은 **신규 구현 제안**이다. 기존 요청의 엄격성·안전 검사·필수 버전·세 POST 경로를 유지하고 응답을 보완한다. 상세 필드와 회귀 사례를 후속 단계에서 함께 구현한다.

### G-07 — sync의 현재 객체 투영 (7-2)

data.current_versions에 더해 data.snapshot을 제안한다. 정상 상태의 snapshot은 intake, 현재 observations, current_observation_ids, 현재 pending followups와 필요한 답변 상태, summary, knowledge_query, matches, selections, report_draft를 제공한다. 객체는 기존 계약을 사용하고 없는 단일 객체는 null, 집합은 빈 배열로 명시한다. 일관된 한 시점의 세션에서 만들어 클라이언트가 전체 교체할 수 있게 한다.

현재 요약·보고 참조를 해석하는 데 필요한 자료 표시 정보도 승인된 읽기 저장소에서 같은 ID·버전으로 투영한다. 과거 관찰·폐기된 입력·원문 로그·실제 자료는 확장하지 않는다. 삭제된 객체는 이전 브라우저 사본으로 복구하지 않는다.

invalidated 요약은 ID·버전·무효화 상태를 추적하되 현재 보고 내용으로 렌더링하지 않는다. 현재 유효한 참조를 해석하는 데 필요한 객체만 포함하고, 해당 객체가 없으면 복구 불완전 상태로 처리한다. 7-2에서는 기존 응답에 있는 지식 식별·참조를 복구하고, G-06의 카드 표시 필드와 snapshot의 같은 투영은 7-4에서 함께 보완한다.

보류 상태에서는 버전·보류·허용 복귀 행동만 제공하고 업무 snapshot은 null로 둔다. 종료·만료 세션은 기존 410을 유지한다. 카탈로그 조회가 실패하면 현재 근거를 검증했다고 표시하지 않고 정제된 실패를 반환한다. 이 응답은 활성 세션의 읽기 기능이며 새 저장소나 새로고침 후 복구 기능이 아니다.

### G-08 — 맥락에 맞는 허용 행동 (7-2)

현재 N-03은 ‘요약 준비’, ‘검색 결과’, ‘근거 상세’, ‘보고 초안’에 함께 쓰인다. sync는 N-03의 공통 행동을 반환해 실제 객체와 다른 요약 확인 버튼을 유도할 수 있다. E-02는 preserve_conflict를 표시하지만 공개 payload에는 그 진행 연산이 없다. 직접 검색 응답의 select_evidence도 confirmed 요약 없이는 서비스에서 거부된다.

응답의 allowed_actions를 현재 상태·흐름·요약 확인 상태·pending 질문·선택·초안에 맞춰 구성하도록 보완한다. sync·정상 응답·오류 recovery_actions에서 같은 기준을 사용한다. 직접 검색의 선택·보고, 이미 확인된 요약의 재확인, E-02의 미지원 모순 보존 진행을 노출하지 않는다. 검색 후 재검색과 confirmed 요약의 보고·수정은 실제 서비스 선행조건에 맞춰 노출한다. 안전 보류는 기존 우선순위와 허용 복귀만 유지한다.

새 업무 연산을 추가하지 않는다. 기존 연산이 거부하는 동작을 UI 편의를 위해 허용하지 않으며, 행동과 서비스 결과가 일치하는 회귀 테스트를 완료 기준에 넣는다.

### G-06 — 검색 카드 표시 응답 (7-4)

각 data.matches 항목에 title, summary_text, material_kind, review_state, limitations, source_access_applicable, match_reason_codes를 추가하는 안이다. 현재 승인 가상 레코드와 검색 판정에서 직접 투영하며 별도 프런트 fixture 사본을 만들지 않는다. 기존 match_id, knowledge_id, knowledge_version, relevance_level, applicability_display, display_order는 유지한다. 값은 같은 검색 평가의 레코드 버전에 대응해야 한다.

현재 synthetic 자료의 source_access_applicable은 false다. source URL, 발행일·검토일과 실제 출처 객체는 추가하지 않는다. snapshot의 matches도 같은 표시 투영을 사용한다. 실제 자료 대응을 위한 6-2 계약 확장은 별도 승인 대상으로 남긴다.

## 9. 보류·오류·복구 규칙

| 상태·사건 | 화면 처리 | 다음 행동 |
|---|---|---|
| B-01 위험 우려 | 최우선 안전 안내, 업무 내용·동작 차단 | 안내 확인·명시적 새 시작 또는 종료 |
| B-02 조작·정비 요청 | 제품 경계 안내 | 명시적 재시작 후 허용 범위 입력 |
| B-03 범위 외 | 스트레이너 범위 안내 | 명시적 재시작 또는 종료 |
| E-01 누락정보 | 서버 missing 목록·질문 표시 | 답변 또는 명시적 미확인·확인 불가 |
| E-02 모순 | 해당 답변과 모순 상태 표시, 확정·검색·보고 차단 | pending 질문에 수정 답변; 자동 한쪽 선택 금지 |
| E-03 결과 없음 | 가상 카탈로그의 일치 자료 없음 | 검색 조건 수정; 근거 없는 가상 보충 금지 |
| E-04 원문 접근 불가 | 실제 출처 접근 상태에만 사용 | 현재 가상 경로에서는 발생했다고 가장하지 않음 |
| E-05 또는 통신 실패 | 업무 성공 표시 중단, 오류와 결과 불확실 여부 구분 | 허용된 재시도·sync·종료 |
| 422 형식·필수값 오류 | 정제된 field_issues를 입력에 대응 | 수정 후 새 요청 |
| INPUT_REENTRY_REQUIRED + discarded | 해당 입력·관련 요청 사본 폐기 | 허용된 비식별 내용으로 새 입력 |
| 409 상태·버전 충돌 | 이전 결과를 최신으로 표시하지 않음 | sync 후 현재 내용 확인, 새 요청 |
| 410 만료·세션 없음 | 모든 세션·파생 데이터 폐기 | 빈 새 세션; 자동 복원 금지 |
| 카탈로그 변조·서버 내부 실패 | 정제된 실패, 이전 결과로 대체 금지 | 상태 확인 또는 종료; 내부 예외 노출 금지 |

원문을 받을 수 없는 오류에서도 서버 오류 본문·내부 예외·요청 내용을 그대로 렌더링하지 않는다. 승인된 message_key/issue_code를 문구로 바꾼다. 미지정 폐기 범위는 좁게 추측하지 않고 해당 제출 초안을 비운다.

세션당 업무 요청은 한 번에 하나만 진행한다. 재검색·수정·선택을 동시에 보내지 않는다. 네트워크 취소는 서버 취소나 미반영의 증거가 아니다. 결과가 불명확하면 후속 업무를 잠그고 동일 봉투 재시도를 먼저 제공한다. 409이면 sync로 전환하고, 최신 snapshot 확인 후 사용자가 재실행한다. retry_mode가 new_request/new_session/not_allowed이면 같은 요청을 무한 반복하지 않는다.

동일 요청 재전달도 서버 상태·버전이 바뀌면 거부될 수 있다. 시작 응답을 잃으면 같은 시작 봉투를 재시도한다. session_id를 얻기 전에 임의 새 시작을 반복하지 않는다. 새 세션을 시작하거나 종료한 뒤 도착한 응답은 세대 번호로 버린다.

화면의 즉시 안전 안내는 유지하되 서버가 실제 payload를 다시 검사한다. 미완성 폼의 로컬 보류를 서버 보류 완료로 표시하지 않는다. 정상적인 서버 요청 없이 로컬 allow만으로 업무를 진행하지 않는다.

## 10. 변경 파일 후보와 단계 인계

현재 변경은 docs 아래 문서뿐이다. 아래 경로는 **향후 승인 시**의 생성·수정 후보이며 신규 파일명은 구현 때 최종 조정할 수 있다.

| 단계 | 파일 후보 | 책임 |
|---|---|---|
| 7-2 | `frontend/src/api/contracts.ts`, `client.ts`, `sessionAdapter.ts` 신규 | 명시적 타입·응답 검사·요청 직렬화·재시도·snapshot 적용 |
| 7-2 | `frontend/src/model.ts`, `frontend/src/App.tsx`, `frontend/vite.config.ts` | 서버 상태와 편집 초안 분리, 세션 수명주기, 로컬 프록시 |
| 7-2 | `backend/src/maintenance_platform/services/session_service.py`, 필요한 응답 모델·테스트 | G-07/G-08 응답 보완; 기존 안전·버전 경계 유지 |
| 7-3 | `frontend/src/App.tsx`, `model.ts`, 필요 시 필드·문구 매핑 파일, 관련 테스트 | 접수·동적 질문·요약·모순 수정 |
| 7-4 | 화면·어댑터·서비스 및 계약 테스트 | G-06 카드 응답, 검색 입력·선택·참조 보고 |
| 7-2∼7-4 | `frontend/src/styles.css` | 추가 입력·로딩·오류의 기존 디자인 적용 |
| 7-5 | `frontend/e2e/core-flow.spec.ts`, 필요 시 통합 사례 파일·Playwright 설정 | 실제 로컬 API로 종단 검증; HTTP 모의 검증과 구분 |
| 각 단계 | 단계 문서, `docs/CURRENT_STATUS.md`, 필요한 `docs/DECISION_LOG.md`, 실행 README | 결과·실행법·알려진 한계 기록 |

기존 mockAdapter/mockData는 통합 경로에서 제거하거나 테스트 전용으로 격리한다. 요청 범위 밖 파일 삭제·대규모 디렉터리 개편은 하지 않는다. 신규 패키지 설치는 계획하지 않는다. 필요해지면 이유와 범위를 먼저 확인한다.

## 11. 검증 계획과 완료 판단

### 11.1 후속 단계의 최소 검증 사례

| ID | 사례 | 기대 결과 | 주 검증 층 |
|---|---|---|---|
| IT-01 | 가상 상황 접수→누락 답변→요약 준비·확인 | 실제 서버 ID·현재 관찰·confirmed 요약 일치 | UI/API 종단 |
| IT-02 | 역할·시각·계측 맥락 누락, 명시적 unknown/unavailable | 누락과 미확인 구분, 422 보완, 자동 값 생성 없음 | 계약·화면 |
| IT-03 | 같은 항목의 모순과 수정 | E-02에서 진행 보류, 수정 후 새 요약 확인 | UI/API 종단 |
| IT-04 | 잘못된 장비명·범위 외·위험·조작 요청 | 서버 판정과 보류 우선순위·복귀 일치 | API·종단 |
| IT-05 | 직접 질문 ‘차압’ 검색어·fault 범주, 미일치 단어 | 실제 필터 결과와 0건 표시, 보고 진입 차단 | 종단 |
| IT-06 | 상황 검색→상세→제한 확인→선택→보고 | 선택 ID·지식 버전·가상 구역 일치 | 종단 |
| IT-07 | 근거 없이 보고, 선택 제외·재검색·상황 수정 | confirmed 조건, 파생 결과 무효화, 오래된 초안 재사용 차단 | API·종단 |
| IT-08 | 동일 요청 이중 클릭·응답 유실·늦은 응답 | 단일 진행, 같은 봉투 재전달, 이전 세대 응답 폐기 | 클라이언트·API |
| IT-09 | 409 후 sync, 검색/상세/보고 상태에서 sync | snapshot과 허용 행동 일치, 객체 없는 가짜 복구 없음 | API·화면 |
| IT-10 | 만료·서버 재시작·종료 응답 유실 | 410 폐기, 빈 새 세션, 삭제 미확인 문구 구분 | API·화면 |
| IT-11 | 메모리와 기존 SQLite 경로, SQLite 변조 | 승인 fixture 검색 동등성, 변조 실패를 0건으로 대체하지 않음 | API; 대표 종단 |
| IT-12 | 가상 카드 출처·검토·관련성·보고 문구 | 실제 근거·전문가 승인·원문 접근 실패로 오인하지 않음 | 화면·사용자 관찰 |
| IT-13 | 폐기 입력·URL·로그·브라우저 저장소·외부 요청 | 원문 비노출, 영구 저장·외부 전송 없음 | 경계 점검 |
| IT-14 | 데스크톱 키보드·로딩·보류·오류 초점 | 진행 안내, 포커스·읽기 순서와 사용 가능 동작 명확 | 접근성·사용자 관찰 |

Vitest/React Testing Library는 어댑터·화면의 요청 및 상태 반영을, pytest는 응답 보완·버전·안전 계약을, Playwright는 실제 로컬 FastAPI와 대표 흐름을 검증한다. lint·타입 검사·빌드를 수행한다. E-04 등 현재 가상 API로 발생시킬 수 없는 상태는 화면 계약 시험으로 기록하며 실제 출처 종단 성공으로 집계하지 않는다.

7-6의 사용자 관찰은 테스트 수행자·날짜·과업·막힌 지점·사용자 해석·수정·재확인 결과를 기록한다. AI의 코드 검토나 자동 테스트를 초급 기관사의 실제 관찰 결과로 대신 기록하지 않는다. 참여자 관찰이 아직 없으면 그 항목은 미완료로 남긴다.

### 11.2 7-1 작성 완료 기준과 이번 확인

- [x] SC-01∼SC-07의 입력·연산·응답과 공통 보류·종료를 매핑했다.
- [x] 18개 상황 항목과 고정 질문·전달/추정·모순 처리의 차이를 기록했다.
- [x] 서버 상태·버전·허용 행동, 동일 요청 재전달과 세션 폐기를 정의했다.
- [x] 검색어·목록 표시·보고 참조의 실제 구현 간극과 API 보완 후보를 구분했다.
- [x] 후속 단계별 변경 파일·검증 사례·미지원 범위를 정리했다.
- [x] 문서 링크와 변경 범위를 점검하고 Git 공백 오류 검사를 수행했다.

이번 검증은 문서와 기존 코드의 대조 및 문서 무결성 점검이다. 제품 실행·테스트를 새로 수행하지 않았으며, 6-5의 pytest 193개·프런트엔드 14개 통과 기록은 과거 결과로만 유지한다. 설계 작성 완료와 사용자 설계 승인·구현 완료를 구분한다.

## 12. 다음 승인 후보

7-1 검토 대상은 구조화 입력·항목별 품질 UI, 명시적 검색어, G-06∼G-08 응답 보완, 로컬 세션·실제 자료 보류 경계다. 다음 실행 후보는 **7-2 API 연결 기반과 G-07/G-08 보완**이다. 7-2 완료 후 7-3으로 자동 진행하지 않는다. 실제 자료의 검토 주체·권리 판단은 현재 결정하도록 요구하지 않는다.
