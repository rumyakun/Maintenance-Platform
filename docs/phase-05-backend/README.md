# 5단계 백엔드 구현 기록

## 현재 상태

- 5-1 기반과 계약 모델: 구현 및 자동 검증 완료, 사용자 검토 대기
- 5-2 이후: 미착수, 별도 승인 필요

## 5-1 목적

Python·FastAPI·Pydantic·pytest 실행 환경을 고정하고, 3-3의 15개 핵심 객체와 3-4의 공통 요청·응답·오류 봉투를 API 프레임워크 내부 처리와 분리된 계약 계층으로 구현한다.

## 구현 결과

- CPython 3.12 계열과 검증 패치 버전 3.12.14를 기록했다.
- FastAPI, Pydantic, Uvicorn, pytest 및 HTTPX 직접 의존성을 정확한 버전으로 고정했다.
- 검증 당시 전이 의존성을 `backend/requirements.lock.txt`에 기록했다.
- 모든 모델에서 알 수 없는 필드를 거부한다.
- 시스템 시각은 시간대가 있는 `datetime`만 허용한다.
- 식별자·버전·순서·불리언과 조건부 필드의 기본 불변조건을 검사한다.
- 진단 결과, 고장 확률, 권장 조작 및 정비 절차 필드를 핵심 계약에 만들지 않았다.

15개 핵심 객체는 다음과 같다.

1. `SessionContext`
2. `PolicyDecision`
3. `SituationIntake`
4. `EquipmentContext`
5. `ObservationItem`
6. `TimeExpression`
7. `FollowupExchange`
8. `SituationSummary`
9. `KnowledgeQuery`
10. `SourceRecord`
11. `KnowledgeRecord`
12. `ReviewRecord`
13. `EvidenceMatch`
14. `EvidenceSelection`
15. `ReportDraft`

## 검증 결과

2026-09-21에 Windows와 Python 3.12.14 환경에서 다음을 확인했다.

- pytest: 19개 테스트 통과
- Python `compileall`: 통과
- Git 공백 오류 검사: 통과
- 15개 객체의 유효 표본 생성 및 JSON 직렬화
- 알 수 없는 필드·시간대 없는 시각·잘못된 조건부 필드 거부
- 가상 지식과 실제 출처 참조의 혼합 차단
- 요청 세션 ID 조건, 허용되지 않은 연산 및 오류 없는 실패 응답 거부
- 오류 객체가 거부 입력값 대신 필드·범주 코드만 전달하는 구조 확인

## 이번 단계에서 하지 않은 일

- 안전·범위 판정 실행
- 누락정보·모순·상태 전이·멱등성 실행
- 지식 검색·보고 초안 생성
- HTTP 엔드포인트와 메모리 세션 저장소
- 프런트엔드 연결, 실제 자료, 데이터베이스, LLM, 인증, 배포

## 다음 승인 지점

5-1 결과를 사용자가 확인한 뒤에만 5-2 R-01 안전·범위 규칙으로 이동한다.
