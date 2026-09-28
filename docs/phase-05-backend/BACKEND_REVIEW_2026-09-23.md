# 5단계 백엔드 독립 검토

검토일: 2026-09-23  
기준 커밋: `4c838af`  
범위: 백엔드 계약·규칙·서비스·메모리 저장소·HTTP 경계 및 기존 테스트와 3·5단계 문서 대조

## 결론

후속 상태: 사용자 승인으로 아래 9건을 보완했다. 이 문서는 수정 전 발견 기록이며, 현재 결과는 [보완 구현·API 계약](./REMEDIATION_AND_API_CONTRACT.md)을 따른다.

기존 pytest 147개는 모두 통과했지만, 아래 9개 문제를 확인했다. 현재 테스트 통과만으로 5단계 계약 충족을 승인하기는 어렵다. P1은 승인 전에 우선 보완할 기능·안전·데이터 계약 문제, P2는 함께 수정할 오류 처리·동시성 문제다. 제품 코드는 수정하지 않았다.

추가 재현은 기존 TestClient, 가상 시계, 합성 입력과 메모리 객체 검사로 수행했다. 외부 시스템·실제 자료·브라우저 통합·배포 환경은 검사하지 않았다. 임시 재현 스크립트는 파일로 저장하지 않았다.

## R1 — P1: 클라이언트의 검사 사본으로 실제 질문 검사를 우회할 수 있음

- 위치: `backend/src/maintenance_platform/services/session_service.py:1301`
- 실제 `question_text`를 검사 목록에 넣는 조건이 같은 `field_key`의 존재 여부다. 클라이언트가 `policy.text_fields`에 동일 키와 다른 정상 문장을 넣으면 실제 질문은 검사하지 않는다.
- 재현: 직접 검색의 질문에 합성 비밀정보 표기를 넣으면 기본 요청은 422 `INPUT_REENTRY_REQUIRED`가 된다. 동일 요청에 `policy.text_fields=[{field_key: question_text, value: strainer}]`를 넣으면 200 N-03이며 실제 질문이 `session.knowledge_query.question_text`에 보관된다. 검색 범주는 `fault_knowledge`, 현상 코드는 `differential_pressure_rising`을 사용했다.
- 영향: 금지정보 폐기와 서버의 권위 있는 안전 검사 계약이 우회된다. 같은 구조로 위험·조작 요청의 실제 질문 검사도 빠질 수 있다.
- 보완: 서버가 실제 업무 payload에서 검사 입력을 직접 구성하고 클라이언트의 사본이 실제 필드를 대체하지 못하게 한다. 중복 키·다른 값·정상 사본과 위험 원문의 조합을 회귀 검증한다.

## R2 — P1: 수정 후 새 요약 생성이 막히고 무효화된 이전 요약은 재확정됨

- 위치: `backend/src/maintenance_platform/services/session_service.py:717`, `:778`, `:825`
- 재현: 요약 v1 확인 → `revise_situation` → `answer_followup`으로 `trend` 변경 → N-03 → `prepare_summary`는 409 `STATE_TRANSITION_CONFLICT`다. 그 상태에서 `confirm_summary`에 v1을 보내면 200으로 이전 요약이 다시 confirmed가 된다.
- 원인: 수정 시 이전 요약을 invalidated로 남기는데, 새 요약 준비는 기존 요약이 있으면 N-03에서 허용하지 않는 전환 검사를 수행한다. 확인 로직은 invalidated 여부를 검사하지 않는다.
- 영향: 수정 내용이 반영된 새 요약을 확인하는 정상 흐름이 끊기며, 이전 참조로 검색·보고를 다시 진행할 수 있다.
- 문서 기준: 3-3의 수정 시 버전 증가 및 파생 결과 무효화, 3-4의 현재 버전 확인 계약.
- 보완: 수정 중 객체와 확인 가능한 draft를 구분하고 새 요약을 생성한 뒤에만 확인을 허용한다. 수정부터 재확인·검색·보고까지 전체 왕복 흐름을 테스트한다.

## R3 — P1: 상황 접수·관찰·후속 답변 객체가 API 흐름에 연결되지 않음

- 위치: `backend/src/maintenance_platform/services/payloads.py:50`, `backend/src/maintenance_platform/store/memory.py:47`, `backend/src/maintenance_platform/services/session_service.py:729`
- `SituationUpdatePayload`는 필드별 resolution과 정책 검사 입력만 받고 실제 관찰값을 받지 않는다. `MemorySession`에도 SituationIntake·ObservationItem·FollowupExchange 보관 구조가 없다. 해당 모델은 정의되어 있지만 서비스에서 생성되지 않는다.
- 재현: 원문·관찰값 없이 18개 필드를 `answered`로 보내고 생성된 적 없는 `intake-1`, `observed-1`, `reporting-1` 등의 참조를 주면 요약 확인과 보고 초안 생성까지 200으로 성공한다. 기존 `prepare_confirmed_summary` 테스트 헬퍼도 이 경로를 사용한다.
- 영향: 필수값·단위·관찰 출처 등을 서버에서 검증할 수 없고, 보고 참조의 실체도 조회할 수 없다. 보고가 참조 전용인 설계는 허용되지만 참조 대상 자체가 없는 것은 별도 문제다.
- 문서 기준: 3-3의 SituationIntake·ObservationItem·FollowupExchange, 3-4 `submit_situation`의 접수·관찰 생성 및 `answer_followup`의 관찰 갱신 계약. 5단계 계획의 입력 검증·상황 구조화.
- 보완: 승인된 세션 객체 생성과 참조 무결성을 API에 연결해야 한다. 현 구현을 상태 코드 검증용 프로토타입으로 한정하려면 그 범위 축소를 명시적으로 합의해야 하며, 현재 완료 문구만으로 이를 추정할 수 없다.

## R4 — P1: 만료 시점에 세션이 폐기되지 않고 만료된 시작 응답도 재전달됨

- 위치: `backend/src/maintenance_platform/store/memory.py:120`, `:178`, `backend/src/maintenance_platform/services/session_service.py:211`
- 만료 제거는 해당 세션에 `transact` 또는 종료 요청이 들어올 때만 수행된다. 청소 주기나 앱 수명주기 작업이 없다. `start_cache_entry`는 시간 검사를 하지 않는다.
- 재현: 시작 후 가상 시간을 25시간 이동해도 저장소에 세션이 남고, 동일 시작 요청을 보내면 410 대신 200 재전달이 반환된다.
- 영향: 떠난 사용자의 T 객체와 요청 캐시가 프로세스 종료까지 보관될 수 있고 메모리도 누적된다. 삭제된 세션 ID를 담는 tombstone 집합에도 정리 정책이 없다.
- 문서 기준: 3-4 12절의 “만료 직후 모든 T 객체와 멱등성 기록을 폐기”, 5-5의 만료 시 업무 객체·캐시 폐기 설명.
- 보완: 요청 재방문에 의존하지 않는 만료 정리와 시작 캐시의 만료 검사를 추가하고, 재접속하지 않는 세션의 물리적 삭제를 검증한다.

## R5 — P1: 필수 버전을 생략하면 선행조건 검사를 건너뜀

- 위치: `backend/src/maintenance_platform/rules/session.py:582`, `backend/src/maintenance_platform/services/session_service.py:1132`
- 공통 검사에서는 예상 버전이 None이면 비교를 생략한다. 보고 생성은 요청의 요약 버전 대신 서버의 현재 요약 버전을 expected 값으로 전달한다. 상황 기반 검색과 근거 선택도 필요한 예상 버전의 존재를 강제하지 않는다.
- 재현: 요약 확인 후 `expected_state_code`와 `expected_versions` 모두 없이 최초 `build_report_draft`를 보내도 200으로 생성된다.
- 영향: 오래된 화면이 버전을 누락한 요청은 최신 상황·선택으로 조용히 실행된다. “잘못된 버전 거부” 테스트만으로 “버전 필수” 계약을 검증할 수 없다.
- 문서 기준: 3-4 13절의 상황 기반 검색·근거 선택·보고 초안 필수 선행조건과 최초 생성 외 버전 생략 금지. 초안을 최초 생성하더라도 참조하는 기존 요약·선택 버전은 필요하다.
- 보완: 연산별 필수 버전을 검증하고 누락과 불일치를 모두 거부한다. 서버 현재 버전을 요청의 예상 버전으로 대입하지 않는다.

## R6 — P1: 기존 B-01 안전 보류가 새 B-02 판정으로 덮어써짐

- 위치: `backend/src/maintenance_platform/services/session_service.py:438`
- 새 입력의 BLOCKED 판정을 기존 보류 상태 검사보다 먼저 세션에 반영한다.
- 재현: 즉각 위험 신호로 B-01 진입 후 명시적 재시작 없이 청소 방법 질문을 포함한 `submit_situation`을 보내면 B-02로 바뀐다.
- 영향: 원래 안전 보류가 해제되지 않았는데 더 낮은 우선순위 안내가 반환된다. 기존 테스트는 보류 중 새 allow 결과만 검사하므로 이 경로를 놓친다.
- 문서 기준: B-01 최우선 및 B 상태의 명시적 복귀 원칙, R-02 상태표의 B-01 → B-02 불허.
- 보완: 명시적인 허용 복귀 전에는 더 높은 기존 보류를 유지하고, B-01·B-02·B-03 간 조합을 검증한다.

## R7 — P2: 오류 필드 경로에 임의 사용자 입력이 반사됨

- 위치: `backend/src/maintenance_platform/app.py:130`, `backend/src/maintenance_platform/services/session_service.py:1412`
- Pydantic 오류의 loc를 그대로 `field_key`로 변환한다. 알 수 없는 JSON 키는 사용자 제어 문자열이므로 일반화된 필드 이름이 아니다.
- 재현: 시작 요청에 합성 비밀정보 표기를 키로 추가하면 422 응답의 `error.field_issues[].field_key`에 그 키가 그대로 반환된다.
- 영향: 오류에는 일반화된 필드·범주만 포함하고 제출 내용을 반환하지 않는다는 문서와 다르다. 값뿐 아니라 키도 검증 대상이어야 한다.
- 보완: 승인된 필드 경로만 반환하고 extra key는 고정된 일반 경로로 치환한다. 최상위와 중첩 payload 모두 검증한다.

## R8 — P2: 동시 세션 시작 요청의 멱등성이 보장되지 않음

- 위치: `backend/src/maintenance_platform/services/session_service.py:211`, `:260`, `backend/src/maintenance_platform/store/memory.py:102`
- 시작 캐시 조회와 세션 생성이 별도의 잠금 구간이다. 같은 요청이 동시에 캐시 miss를 관찰하면 서로 다른 세션을 생성하고 캐시를 덮어쓴다. 단일 worker도 동기 FastAPI 핸들러는 여러 스레드에서 실행될 수 있다.
- 재현: 두 스레드의 캐시 조회 뒤에 Barrier를 두고 같은 시작 요청을 동시에 처리하면 세션 2개와 서로 다른 session_id가 반환된다.
- 영향: 응답 유실·병렬 재시도 시 중복 세션과 접근하기 어려운 잔여 세션이 생긴다. 같은 ID의 다른 본문 충돌 검사도 같은 경쟁 조건에 노출된다.
- 보완: 시작 캐시 조회·본문 충돌 검사·생성 전체를 저장소의 단일 원자적 연산으로 수행한다.

## R9 — P2: 요약이 없는 상황 기반 검색을 재시도 가능한 내부 오류로 처리함

- 위치: `backend/src/maintenance_platform/services/session_service.py:857`, `backend/src/maintenance_platform/rules/knowledge.py:104`
- 재현: 새 세션에서 `entry_mode=from_summary`와 유효한 검색 범주·현상 코드를 보내면 500 `TEMPORARY_PROCESSING_FAILURE`, `retry_mode=same_request`가 반환된다.
- 원인: 요약 존재 여부를 검사하기 전에 KnowledgeSearchRequest를 생성해 dataclass의 ValueError가 HTTP 최상위 예외 처리기로 전달된다.
- 영향: 사용자가 고쳐야 할 상태·참조 오류를 일시 장애로 표시하고, 성공할 수 없는 동일 요청 재시도를 유도한다.
- 보완: 요약 유무·확인 상태를 먼저 검사하고 계약에 맞는 4xx 충돌·입력 오류와 복구 행동을 반환한다.

## 기존 검증 기록의 해석과 보완 순서

- `FINAL_VERIFICATION.md`의 147개 통과 기록은 재현됐다. 다만 사례 3·4·7·10·14 등의 테스트 입력 범위가 위 반례를 포함하지 않으므로 계약 전체 충족의 증거로 확대 해석하면 안 된다.
- 계약·순수 규칙·서비스·저장소 분리, 복사 후 교체 방식, 가상 자료의 실제 출처 미참조, 정상 응답의 no-store 등 기본 구조는 유지할 가치가 있다.
- 우선 R1·R2·R4·R5·R6을 보완하고, R3의 승인된 API 객체 연결 범위를 구체화한 뒤 구현한다. R7·R8·R9도 5단계 최종 승인 전에 회귀 검증에 포함하는 것을 권고한다.
- 이번 작업은 검토이므로 제품 코드·의존성·배포 설정을 변경하지 않았다. 보완 구현과 다음 단계 착수는 별도 요청이 필요하다.
- 테스트 결과: `backend/.venv/Scripts/python.exe -m pytest -q` → 147 passed, 2 warnings. 경고는 기존 TestClient 의존성의 deprecation warning이다. 의존성 변경은 하지 않았다.
