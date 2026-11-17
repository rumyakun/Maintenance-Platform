# Backend

## 2026-11-17 — 일반 앱 근거 우선 보고

`/api/report-v1/sessions/start`의 `mode: guided`는 이상 현상 → 필요시 한 질문 → 가상 자료 후보 → 초안으로 전환한다. `begin_guided_report`와 `answer_guided_report`는 새 텍스트의 안전·범위·비수집 검사를 거친다. `compose_guided_draft`가 후보 전체의 채택·폐기를 받고 초안을 구성하며 `update_guided_author`는 그때 열린다. 독립 `browse`의 `lookup_materials`는 검색어만 받는다. [구현·검증 인계](../docs/REPORT_WORKFLOW_TRANSITION_PLAN.md)

## 2026-11-17 — AI 우선 보고 접수 및 근거 검토

`POST /api/report-v1/session-operations`의 `analyze_report_intake`는 스크리닝을 통과한 관찰 원문에서 구절과 가상 자료 ID 후보를 한 번 얻습니다. 기록을 확인한 뒤 `review_report_materials`가 현재 후보 전체의 채택·폐기와 채택 시 적용 제한 확인을 받습니다. 초안은 확인된 기록과 채택한 자료의 참조로 구성합니다. 개발 검증은 모의 추론과 실제 API에서 수행했습니다. [구현 위치·검증·보류 상태](../docs/REPORT_WORKFLOW_TRANSITION_PLAN.md)

## 2026-11-04 전환 5 — 보고 소유 검색·선택과 검색 전용 후보

[전환 5 기록](../docs/report-workflow/TRANSITION_05_SEARCH_IMPLEMENTATION.md)에 따라 report-v1에 일반 검색·현재 가상 자료 선택/제외·검색 원문 후보 요청/폐기/확인을 추가했습니다. 같은 본문 POST 주소·SessionStore·카탈로그/K-01·안전 규칙·추론 어댑터를 사용하며 구 v1/interpretation-v1 형식과 교차 접근 거부는 유지합니다. 새 서버와 새 보고 프런트엔드를 함께 사용하세요. 이전 엄격 report-v1 클라이언트의 새 연산 이해를 보장하지 않습니다.

전체 pytest466개(신규35)·기존 경고2건, 프런트 단위107개·기본 Chrome61개/별도 모의10개·정적 검사/빌드 통과입니다. 새 질문과 별도 검색 스키마만 추론 입력에 사용하며 최초 상황 해석·보고 문장 생성으로 확대하지 않습니다. 새 의존성/저장소·실제 모델 호출0회, 기존 모델/runtime 실행 설정·호출 원장 보존입니다. 아래 전환 2 설명은 당시 이력입니다.

## 2026-11-02 전환 2 — 보고 전용 백엔드

[전환 2 구현·계약 기록](../docs/report-workflow/TRANSITION_02_BACKEND_IMPLEMENTATION.md)에 따라 report-v1의 상황 기록·누락/상충·요약 확인·RP 12구역·초안별 검토와 별도 종료를 추가했습니다. 기존 v1·interpretation-v1 형식은 보존하며 계약이 다른 세션 접근은 409로 거부합니다. 새 주소는 본문 POST인 `/api/report-v1/sessions/start`, `/api/report-v1/session-operations`, `/api/report-v1/sessions/end`입니다.

같은 메모리 저장소·안전 규칙·만료/폐기 경계를 사용하며 새 저장소·의존성·모델 실행은 없습니다. 전체 pytest **431개(새 보고 55개 포함) 통과·기존 경고 2건**입니다. 화면은 아직 기존 v1을 사용합니다. report-v1 화면 연결은 전환 3, 선택적 검색/자료 선택은 전환 5의 별도 범위입니다. 자동 진단 또는 조작 지시를 제공하지 않습니다.

아래는 기존 단계의 구현·검증 이력과 실행 안내입니다.

5-1의 데이터·전송 계약, 5-2∼5-4의 결정론적 규칙과 5-5의 FastAPI·단일 프로세스 메모리 세션을 구현한 Python 백엔드입니다. 6-4에서 완전 가상 지식 카탈로그의 선택적 SQLite 저장·검색 연결을 추가했습니다. 실제 사고자료·제조사 자료 및 외부 서비스와는 연결하지 않습니다.

7-2에서 기본 프런트엔드의 세션 수명주기를 연결하고 `sync_session_state`의 현재 객체 snapshot과 맥락별 허용 행동 응답을 보완했습니다. 상세 계약·검증은 [7-2 구현 기록](../docs/phase-07-integration/API_FOUNDATION_IMPLEMENTATION.md)을 참고하세요. 전체 pytest 206개가 통과했습니다.

7-3에서는 기존 상황·질문·요약 연산을 프런트엔드에 연결했습니다. 백엔드 요청·규칙은 변경하지 않았으며 실제 Chrome에서 접수·답변·모순 수정·요약 확인·수정을 검증했습니다. 상세 결과는 [7-3 구현 기록](../docs/phase-07-integration/SITUATION_INTEGRATION_IMPLEMENTATION.md)에 있습니다.

7-4에서는 검색·상세·sync에 같은 버전의 가상 카드 표시 정보를 추가하고 현재 질의에 제출된 검색어를 보존합니다. 선택은 확정 요약과 상황 기반 질의에만 허용하며 검토 확인에서도 현재 카탈로그를 재검증합니다. 검색·선택·참조 보고 화면 연결과 전체 pytest **217개 통과** 기록은 [7-4 구현 기록](../docs/phase-07-integration/KNOWLEDGE_REPORT_INTEGRATION_IMPLEMENTATION.md)을 참고하세요. 기존 서버는 재시작해야 새 응답이 적용됩니다.

7-5에서는 두 저장소의 전체 보고 이후 만료·메모리 초기화·보류·폐기 입력 경계를 검증했습니다. 전체 pytest **231개 통과**와 실제 Chrome 예외·SQLite 변조 실패 결과는 [7-5 검증 기록](../docs/phase-07-integration/END_TO_END_EXCEPTION_AND_SAFETY_VERIFICATION.md)에 있습니다. 제품 코드·계약·규칙·의존성은 변경하지 않았습니다.

## 실행 환경

8-3에서 [EXAONE 해석 백엔드](../docs/phase-08-llm-interpretation/BACKEND_INTERPRETATION_IMPLEMENTATION.md)를 추가했고 8-4에서 [확인·수정 화면](../docs/phase-08-llm-interpretation/FRONTEND_INTERPRETATION_IMPLEMENTATION.md)을 연결했습니다. 기존 수동 v1 응답은 유지하며 별도 `interpretation-v1` API가 초안 생성·조회·폐기·사용자 확인 적용을 제공합니다. 8-4 연결 간극에 한해 검색 질문의 공백 보존과 현재 관찰의 답변 상태 `resolution_refs`를 별도 해석 응답에 보완했습니다. 전체 pytest **299개**, frontend **78개**, 모의 추론+실제 API의 새Chrome12/기존33건을 통과했습니다. 8-3 실제 v2 정상4/timeout·취소2와 첫 출력 실패는 당시 기록이며 이번 실제 모델 호출은0회입니다. 전체 품질 합격 판정이 아닙니다.

실제 추론을 기본으로 켜지 않습니다. 기존 다운로드한 고정 자산을 사용하려면 다음 환경변수를 명시하고 서버를 다시 시작합니다. 예시는 호출 한도0으로 실행을 막아 둡니다. 실제 검증/추론에는 승인 범위와 내용 없는 원장의 한도가 필요합니다. 새 파일로 원장을 바꿔 예산을 초기화하지 않습니다.

```powershell
$env:MAINTENANCE_EXAONE_SERVER = 'C:\Users\Public\Documents\ESTsoft\CreatorTemp\maintenance-llm-comparison-20261006\runtime\llama-server.exe'
$env:MAINTENANCE_EXAONE_MODEL = 'C:\Users\Public\Documents\ESTsoft\CreatorTemp\maintenance-llm-alternatives-20261007\EXAONE-3.5-2.4B-Instruct-Q4_K_M.gguf'
$env:MAINTENANCE_INTERPRETATION_LEDGER = (Resolve-Path '..\docs\phase-08-llm-interpretation\comparison-results\phase83-20261007-ledger.json').Path
$env:MAINTENANCE_INTERPRETATION_CALL_LIMIT = '0'
```

현재8-3 검증은 승인8회 중확정5+불확실2=최대7회 사용·잔여1회입니다. 해당 한도에서 추가 호출을 자동으로 수행하지 않습니다. 모델/runtime/Unicode 자산 hash, 로컬 IP·proxy/redirect 차단, 요청별 process/port 정리·동시1/큐0·실행/자원 한도를 강제합니다. 패키지 추가·상주 모델·외부 추론은 없습니다. standalone 연구 실행 도구 `tests/phase83_model_check.py`는 pytest에 수집되지 않으며 같은 원장을 자동 재실행/덮어쓰지 않습니다.

- Python 3.12.14 (`.python-version`)
- FastAPI 0.141.1
- Pydantic 2.13.5
- Uvicorn 0.53.0
- pytest 9.1.1, HTTPX 0.28.1

직접 의존성은 `pyproject.toml`, 검증 당시의 전이 의존성은 `requirements.lock.txt`에 고정되어 있습니다.

## 설치와 검증

PowerShell 기준입니다.

```powershell
py -3.12 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.lock.txt
.\.venv\Scripts\python.exe -m pip install --no-deps -e .
.\.venv\Scripts\python.exe -m pytest
```

개발용 API는 저장소 루트가 아니라 `backend/`에서 다음과 같이 실행합니다.

```powershell
.\.venv\Scripts\python.exe -m uvicorn maintenance_platform.app:app --app-dir src --host 127.0.0.1 --port 8000
```

단일 프로세스 메모리 세션이므로 worker를 여러 개 사용하지 않습니다. 프로세스를 종료하면 모든 세션이 사라지며 복구하지 않습니다.

## 6-4 가상 지식 저장·검색 선택 연결

기본 실행은 기존 읽기 전용 메모리 fixture 2건을 사용합니다. 로컬 SQLite 파일에서 같은 가상 카탈로그를 읽어 검색하려면 패키지 설치 후 다음처럼 **새 파일을 한 번 생성**합니다.

```powershell
.\.venv\Scripts\python.exe -m maintenance_platform.knowledge.create_catalog .\local-catalog.sqlite3
$env:MAINTENANCE_SYNTHETIC_CATALOG_DB = (Resolve-Path .\local-catalog.sqlite3).Path
.\.venv\Scripts\python.exe -m uvicorn maintenance_platform.app:app --app-dir src --host 127.0.0.1 --port 8000
```

기존 파일을 덮어쓰지 않으며 런타임은 읽기 전용입니다. 이 파일은 Git에서 제외합니다. 실제 자료와 사용자 상황은 저장하지 않고, 검색 결과도 계속 `synthetic_only`입니다. 선택 이유와 남은 자료 연결 조건은 [6-4 구현 기록](../docs/phase-06-knowledge/STORAGE_AND_SEARCH_IMPLEMENTATION.md)에 있습니다.

## HTTP 경계

- `POST /api/v1/sessions/start`: 새 세션 시작
- `POST /api/v1/session-operations`: 상황·요약·지식·근거·보고 연산
- `POST /api/v1/sessions/end`: 세션의 모든 임시 객체 폐기
- `POST /api/interpretation-v1/session-operations`: opt-in 해석 생성·조회·폐기·명시적 확인 적용

세션 ID와 사용자 내용은 URL·쿼리·쿠키에 넣지 않고 JSON 본문에서만 받습니다. 모든 API 응답에는 `Cache-Control: no-store`가 적용됩니다.

독립 검토 보완 후 상황 입력은 실제 접수·관찰값을 받고 서버가 요약 참조를 구성합니다. 값 없는 `answered` 및 임의의 요약 참조 목록은 거부합니다. 연산별 상태·버전 필수 조건과 예시는 [보완 API 계약](../docs/phase-05-backend/REMEDIATION_AND_API_CONTRACT.md)을 참고하세요.

앱 lifespan은 기본 30초마다 만료 세션과 캐시를 정리하고 종료 시 모두 폐기합니다. 요청 시에는 만료를 즉시 검사합니다. TestClient에서 이 동작을 검증하려면 컨텍스트 매니저를 사용합니다. 6-4 연결 후 전체 백엔드 테스트 189개가 통과했습니다.

## 구조

```text
src/maintenance_platform/contracts/
├─ base.py       # 공통 엄격 검증과 기본 타입
├─ enums.py      # 승인된 상태·행동·오류 코드
├─ domain.py     # 15개 핵심 업무 객체
└─ transport.py  # 공통 요청·응답·오류 봉투
src/maintenance_platform/rules/
├─ policy.py     # 순수 R-01 안전·범위·금지정보 판정
├─ session.py    # 순수 R-02 완성도·상태·버전·멱등성 계획
├─ knowledge.py  # 순수 K-01 조회·접근 판정
└─ report.py     # 순수 R-03 보고 참조 배열 계획
src/maintenance_platform/knowledge/  # 읽기 전용 완전 가상 fixture·선택적 SQLite 카탈로그
src/maintenance_platform/store/      # 단일 프로세스 메모리 SessionStore
src/maintenance_platform/services/   # A-01 연산 조정과 엄격한 payload
src/maintenance_platform/app.py      # FastAPI·오류 정제·no-store 경계
tests/                               # 계약, 규칙, 저장소 및 HTTP 테스트
```

계약 계층과 규칙 계층은 FastAPI를 import하지 않습니다. 규칙 판정은 시간·난수·저장소에 의존하지 않으며 입력 원문을 결과에 포함하지 않습니다. A-01은 복사한 세션에서 계획을 실행하고 성공할 때만 전체 세션을 교체하므로 충돌·검증 실패·예외에서 부분 변경을 반영하지 않습니다.

## 현재 제외 범위

- 7-6 실제 사용자 관찰과 운영 환경 평가
- 실제 지식자료·원문 접근과 운영 데이터베이스
- 다중 worker·공유 세션·프로세스 재시작 복구
- 파일 업로드·보고서 다운로드·외부 전송
- 외부 LLM·업무 서비스, 인증 및 배포
