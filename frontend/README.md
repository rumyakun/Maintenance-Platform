# 프런트엔드

## 현재 일반 앱과 AI 보고 — 2026-11-17

`/`의 ‘보고 초안 작성’은 상급자 보고 안내를 먼저 표시합니다. ‘보고 작성 계속’에서 보고 세션을 열고, ‘근거 자료 검색’은 별도의 검색 세션을 바로 엽니다. 로컬 모델이 연결된 보고는 자연어 관찰, 한 화면의 추가 확인, 가상 후보 채택·폐기, 초안 검토로 이어집니다. 직접 입력은 모델 미설정·실패 시에도 이용할 수 있습니다. 구현 위치와 실행 조건은 [인계 안내](../docs/REPORT_WORKFLOW_TRANSITION_PLAN.md)와 [로컬 데모 안내](../docs/phase-09-deployment/LOCAL_DEMO_GUIDE.md)를 참조하세요.

현재 폴더에서 `pnpm run build`로 화면을 빌드한 뒤 `pnpm exec playwright test --config=playwright.report-search.config.ts report-intake.spec.ts`로 AI 보고 시나리오 4개를 모의 모델과 실제 API에서 재현할 수 있습니다. 기본 데모 회귀에는 `pnpm exec playwright test --config=playwright.demo.config.ts`를 사용합니다.

## 전환 5 화면·검증 이력 — 2026-11-04

[구현 기록](../docs/report-workflow/TRANSITION_03_FRONTEND_IMPLEMENTATION.md)에 따라 기본 / 진입은 report-v1 상황보고 작성·요약·RP 12개 초안 검토·별도 종료입니다. /legacy.html은 기존 연결 화면의 명시적 회귀 진입이며 API 실패의 대체 성공 경로가 아닙니다. MockApp도 회귀용으로 보존합니다.

[전환 5 기록](../docs/report-workflow/TRANSITION_05_SEARCH_IMPLEMENTATION.md)에 따라 요약 확인/현재 초안의 `참고자료 찾아보기`에서 일반 검색·선택적 검색 조건 후보 요청·가상 자료 상세/제한 확인·선택·보고 복귀와 RP-12·재검토를 제공합니다. 시작 화면의 독립 열람은 보고 선택/구성을 제공하지 않습니다. 기존 v1 화면은 /legacy.html로 보존합니다.

pytest466개·Vitest107개·기본 Chrome61개/별도 모의10개·정적 검사/빌드 통과입니다. 기본 실행 제외23개 중 새 후보 모의10개는 `node node_modules/@playwright/test/cli.js test --config playwright.report-search.config.ts`로 별도 실행했고 구 해석12·SQLite1의 전용 브라우저 실행은 이번에 재실행하지 않았습니다. 새 모의 서버는 테스트 설정으로만 연결하며 제품에 모의 성공 경로를 넣지 않았습니다. 의존성 추가·실제 모델 호출은0회이고 새 역할의 실제 품질/효과는 미검증입니다. 다음 전환 6은 별도 요청/승인 대상입니다.

아래는 기존 단계의 실행/검증 이력입니다.

# Frontend

해수 냉각 스트레이너 지식지원 플랫폼의 React·TypeScript·Vite 프런트엔드입니다. 기본 앱은 실제 로컬 API·가상 자료 통합 검토본이며 8-4의 선택적 해석 초안 확인·수정을 연결했습니다.

세션 수명주기, 상황 입력·서버 질문·품질별 요약·수정, 가상 검색·상세·선택·참조 보고·검토 후 종료를 FastAPI에 연결했습니다. 기존 4단계 모의 화면은 `MockApp` 회귀 테스트에만 사용하며 API 오류의 대체 화면으로 실행하지 않습니다. 실제 자료·영구 저장·외부 업무 시스템에는 연결하지 않습니다.

## 실행

Node.js 22.12 이상과 pnpm 11이 필요합니다.

```bash
pnpm install --frozen-lockfile
pnpm dev
```

별도 터미널의 저장소 루트에서 백엔드도 실행합니다.

기존 백엔드가 실행 중이면 다시 실행해야 8-4의 검색 원문 보존·별도 답변 상태 응답이 적용됩니다.

```powershell
backend/.venv/Scripts/python.exe -m uvicorn maintenance_platform.app:app --app-dir backend/src --host 127.0.0.1 --port 8000 --no-access-log
```

`/api`는 고정 루프백 서버로만 프록시됩니다. 서버가 없으면 정제된 오류·동일 요청 재전달을 표시합니다. 쿠키·브라우저 저장소를 사용하지 않으며 새로고침 후 세션을 복구하지 않습니다. 서버 종료 미확인 시 서버 만료 정책이 적용됩니다.

Chrome에서 `http://127.0.0.1:5173` 또는 터미널에 안내된 주소를 엽니다. ‘상황 정리 시작’ → 가상 상황 접수 → 항목별 답변 또는 미확인·확인 불가 선택 → ‘선택한 답변 제출’ → ‘요약 준비’ → ‘요약 확인’을 따라갑니다. ‘상황 수정’에서는 변경한 항목만 답한 뒤 새 요약을 다시 확인할 수 있습니다. 종료할 때 ‘세션 종료’를 누릅니다. 상세 범위·검증은 [7-3 구현 기록](../docs/phase-07-integration/SITUATION_INTEGRATION_IMPLEMENTATION.md)을 참고하세요.

확정 요약에서 ‘상황 기반 지식 검색’ → ‘관찰·고장 관련 정보’ → 검색어 `차압` → ‘가상 자료 검색’ → 상세·제한 확인·선택 → ‘보고 초안 생성’ → 검토 체크·종료를 확인할 수 있습니다. 직접 검색은 ‘지식 찾기 시작’에서 질문·범주·단어를 입력하며 선택·보고 기능은 제공하지 않습니다. 같은 범주에서 `일치하지않는가상검색어`는 0건, ‘정비·보고 관련 정보’의 `보고`는 다른 가상 카드로 표시됩니다. [7-4 직접 확인 안내](../docs/phase-07-integration/KNOWLEDGE_REPORT_INTEGRATION_IMPLEMENTATION.md)를 참고하세요.

첫 접수·직접 검색·확정 요약 검색에서 ‘해석 초안 사용’을 선택할 수 있습니다. 원문과 안전 답변을 입력한 뒤 후보마다 채택/수정/제외하고 필수 접수·품질/수치 맥락·범주/참조·안전 답변을 직접 확인합니다. 실제 추론은 기본 미설정/한도0이며 설정·승인 예산 없이는 실패 안내와 빈 수동 복귀를 제공합니다. [8-4 화면·실패/수명·검증 안내](../docs/phase-08-llm-interpretation/FRONTEND_INTERPRETATION_IMPLEMENTATION.md)와 [백엔드 설정](../backend/README.md)을 참고하세요. 보고 문장 생성이나 전체 품질 합격을 제공하지 않습니다.

## 검증

```bash
pnpm lint
pnpm test
pnpm build
pnpm test:e2e
pnpm test:e2e:sqlite
```

종단 테스트 전에 `pnpm build`를 실행합니다. Playwright가 preview(4173)와 별도 테스트 API(8001)를 시작·정리하며 실제 Chrome으로 기존 메모리 경로 33개 흐름을 검증합니다. SQLite 전용 1개와 전용 해석12개는 기본 실행에서 생략합니다. `pnpm test:e2e:sqlite`의 기존 대표4개·변조 실패1개 결과는 유지하며 이번에는 재실행하지 않았습니다. Vitest 전체 **78개**가 통과했습니다. 기존 개발 DB 환경을 테스트 서버에 상속하지 않으며 임시 파일은 종료 시 정리합니다. 실행 환경에서 브라우저·프로세스 종료 권한이 필요할 수 있습니다. 해당 포트를 다른 서비스가 사용 중이면 테스트는 기존 서버를 재사용하지 않습니다.

8-4의 전용12건은 모델/runtime을 열지 않는 추론 double과 실제 검증·업무 API로 실행합니다. 실제 모델 한도를 사용하지 않습니다. 환경변수는 실행 터미널에만 설정하며 기본 검사는 이를 설정하지 않습니다. 이 환경에서 `pnpm exec` 대신 설치된 CLI를 직접 실행했습니다.

```powershell
$env:MAINTENANCE_INTERPRETATION_E2E='1'
node node_modules/@playwright/test/cli.js test --config playwright.interpretation.config.ts
```

7-5의 실제 API·전송 교란·시간 주입 구분과 검증 한계는 [종단 예외·안전 검증 기록](../docs/phase-07-integration/END_TO_END_EXCEPTION_AND_SAFETY_VERIFICATION.md)을 참고하세요. SQLite 명령은 정상 대표와 변조 시험을 순서대로 별도 실행하므로 HTML 리포트에는 마지막 실행이 남습니다.

## 구현 범위

- 기본 앱 SC-01∼SC-04: 실제 API 세션 수명주기, 접수, 서버 질문, 품질별 현재 요약·확정·수정
- API 어댑터: 상태·버전, 동일 본문 재전달, 상황·검색·선택·보고 연산 후 sync, 검토·종료, 폐기·만료·422 수정·409 복구
- 안전·조작 요청·범위 외 보류와 명시적 미확인·확인 불가·모순 수정
- 기존 `MockApp`: 4단계 전체 화면의 테스트용 모의 회귀; 기본 앱의 대체 경로가 아님
- SC-05∼SC-07: 서버 가상 검색·같은 버전 카드·명시적 선택·제외·현재 참조 보고·검토 후 종료
- 8-4: 세 해석 진입점·원문 근거·항목별 확인/수정·빈 수동 복귀·취소/재해석·유실 조회/동일 적용 봉투·종료/만료

## 제외 범위

- 7-6 실제 사용자 관찰, 실제 지식자료 및 운영 데이터베이스
- 브라우저 저장소 또는 사용자 입력 영구 보관
- 실제 근거·선박·센서·정비이력
- 인증, 외부 전송 및 배포
- 자동 진단, 운전 판단 또는 구체적인 조작·정비 절차
