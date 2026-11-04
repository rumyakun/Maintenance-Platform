# 전환 5 — 선택적 자료 검색과 검색 조건 후보 연결

- 날짜: 2026-11-04
- 승인: 사용자의 전환 5 직접 진행 요청. 목적·계약 차이·변경 파일·제외·완료 기준을 설명한 뒤 구현했다(D-070).
- 시작 기준: `codex/report-workflow-docs`의 `5082988`, 작업 트리 깨끗함. [전환 4 결과](./TRANSITION_04_BASIC_FLOW_VERIFICATION.md)와 [보고 명세](../REPORT_DRAFT_SPEC.md)를 따른다.
- 결과: 일반 검색 또는 명시적 후보 요청 → 후보 채택/수정/제외 → 확인한 조건으로 검색 → 가상 자료 상세·제한 확인/선택 → 현재 보고 복귀·RP-12·재검토를 연결했다. **자동 진단 또는 조작 지시를 제공하지 않는다.**

## 구현과 호환 경계

| 파일 | 역할 |
|---|---|
| [보고 계약](../../backend/src/maintenance_platform/contracts/report_workflow.py) | 검색 조건·가상 카드·현재 선택·원문 후보/검토·browse 시작과 6개 연산 |
| [보고 서비스](../../backend/src/maintenance_platform/services/report_workflow.py), [검색 서비스](../../backend/src/maintenance_platform/services/report_search.py) | 기존 SessionStore·안전 규칙·카탈로그/K-01 재사용, 낙관적 버전·재전달·선택/검토 무효화·추론 예약/게시 |
| [세션](../../backend/src/maintenance_platform/store/memory.py), [RP 규칙](../../backend/src/maintenance_platform/rules/report_workflow.py), [앱](../../backend/src/maintenance_platform/app.py) | 같은 메모리 수명, RP-12 선택 참조, 같은 추론 어댑터 공유 |
| [검색 전용 원문 규칙](../../backend/src/maintenance_platform/interpretation/search_conditions.py) | 별도 검색 스키마/프롬프트와 명시 범주·검색어/구절 검증 |
| [화면](../../frontend/src/report/SearchWorkspace.tsx), [카드](../../frontend/src/report/MaterialCard.tsx) | 직접 조건/안전 입력, 명시 요청, 후보별 확인·수정·제외, 출처 부재·버전·제한·가상 선택 |
| [앱](../../frontend/src/report/ReportApp.tsx), [초안](../../frontend/src/report/ReportPreview.tsx) | 확인한 요약/현재 초안의 자료 진입, 독립 열람, RP-12·최종 검토 |
| [계약](../../frontend/src/report/contracts.ts), [검색 응답 검사](../../frontend/src/report/searchContracts.ts), [어댑터](../../frontend/src/report/adapter.ts) | 현재 카탈로그/요약/선택·후보 인용 엄격 검사, 직렬화 동일 재전달·취소 확정/늦은 응답 폐기 |
| [서버 검사](../../backend/tests/test_report_search.py), [단위 검사](../../frontend/src/report/search.test.ts), [일반 화면 검사](../../frontend/e2e/report-search.spec.ts), [후보 화면 검사](../../frontend/e2e/search-assistance-flow.spec.ts) | 가상 자료와 무호출 검증. 모의 서버는 아래 별도 설정만 사용 |

기존 `/api/v1`·`/api/interpretation-v1`·LegacyApp·MockApp·기존 검사/평가 이력은 보존한다. report-v1 세션에 구 계약을 섞지 않으며 기존 교차 접근 409를 유지한다. 새 독립 열람도 report-v1의 browse 전용 세션으로 시작하고 보고 기록·자료 선택·보고 구성·접수 해석 전환을 제공하지 않는다.

report-v1에 새 연산·선택적 응답 필드를 명시적으로 확장했다. 새 서버는 이번 프런트엔드와 함께 사용해야 한다. 이전 엄격 클라이언트가 새 allowed_operations/검색 응답을 이해한다는 하위 호환 보장은 하지 않는다. 구 v1/interpretation-v1의 형식을 바꾸거나 기존 세션을 마이그레이션하지 않았다. 의존성·새 저장소·외부 연동·실제 카탈로그 자료·모델/runtime 설정은 추가하지 않았다.

## API와 현재성

주소는 기존 report-v1의 본문 POST 3개를 유지한다. 시작 때만 선택적 `mode: "browse"`를 허용하며 모드를 이후에 바꿀 수 없다. 기본 보고는 mode 없이 시작한다. 모든 변경은 request_id와 현재 expected_version을 요구하고, 조회는 버전을 변경하지 않는다. 카탈로그 변경으로 오래된 검색/선택/초안을 폐기한 조회는 버전을 증가시킨다.

| 새 연산 | 필수 추가 본문 | 반영 |
|---|---|---|
| search_materials | search | 직접 확인한 조건으로 기존 가상 카탈로그 검색. 0건과 실패를 구분 |
| select_material | match_id, limitation_acknowledged=true | 현재 검색의 카드·자료 버전·확인한 요약에 묶인 명시 선택 |
| remove_material | selection_id | 현재 선택 제외·초안/검토 무효화 |
| request_search_assistance | assistance_input | 질문/안전 검사 후 원문 후보만 예약·추론·게시 |
| discard_search_assistance | 없음 | 후보·원문 폐기. 아직 예약되지 않은 요청도 오래된 버전으로 차단하는 취소 경계 |
| apply_search_assistance | assistance_id, reviews, search | 모든 후보 검토와 최종 조건 일치를 검증한 뒤 실제 검색 |

`search`는 question(원문 공백 보존, 1∼1,000자), category(fault_knowledge 또는 maintenance_knowledge), terms(1∼6개, 중복 없는 검색어), safety(두 직접 응답)다. assistance_input에는 새 question과 safety만 넣는다. 적용 때 질문을 바꾸면 거부하고 새 후보 요청 또는 일반 검색을 사용한다.

`snapshot.search`에는 query ID·카탈로그 버전·확인한 검색 조건·보고인 경우 summary ID/버전·가상 카드가 있다. 카드에는 자료 ID/버전·제목/요약·가상 분류·검토 상태·출처 해당 없음·적용 조건·제한이 있다. 실제 URL·출처 원문은 생성하지 않는다. `snapshot.selections`와 evidence_selection_refs, RP-12의 selection_refs는 현재 검색 카드와 확인한 요약에만 연결한다. 자료가 없어도 기존 빈 구역 문구와 기본 보고를 유지한다.

재검색·선택/제외는 초안과 검토를 무효화한다. 상황 수정·새 요약 준비는 검색·선택·후보도 폐기한다. 카탈로그 버전·활성 카드/내용·자료 버전이 달라지면 오래된 검색/선택/초안/검토를 숨기고 상태 조회로 정리한 뒤 다시 검색한다. 같은 초안의 단순 화면 이동은 검토를 유지한다. 검색·후보는 상황 기록을 수정하거나 보고 사실로 복제하지 않는다.

## 검색 후보의 역할과 제한

기존 모델 출력의 intent는 검색 범주가 아니므로 이를 자동 변환하지 않는다. 새 검색 전용 모델 계약은 `{field, claim_id}` 목록만 받으며 field는 category 또는 search_term, claim_id는 서버가 나눈 질문 원문의 구간 ID다. 기존 세 target·스키마/프롬프트·원문 규칙·해석 API는 과거 역할 회귀용으로 보존한다.

범주는 `관찰·고장`, `고장 관련`, `관찰 관련`, `이상 현상`, `정비·보고`, `보고 항목`, `보고 자료`, `정비 관련`처럼 정해진 명시 표현이 있는 경우에만 후보로 제안한다. 검색어는 기존 원문 용어 범위에서 뽑는다. 모델이 고른 구간에서 서버가 값과 코드 포인트 구간/인용을 검증·구성하며 UI에 이 책임을 표시한다. 원문 표현이 없거나 모델이 선택하지 않은 범주는 사용자가 직접 선택한다. 모델 출력이 없는 항목을 새 규칙 후보로 자동 보충하지 않는다.

새 질문과 허용 스키마만 기존 로컬 추론 어댑터에 전달한다. record·요약/보고·카드 본문·세션 식별자·안전 답변은 모델 메시지에 넣지 않는다. 질문의 명령문을 실행하지 않는 별도 프롬프트를 사용하며 허용 밖 필드/값·중복/없는 구간·근거 없는 범주/검색어·잘못된 JSON을 거부한다. 생성 값은 원문 검색어 또는 허용 범주 코드이고 원문/인용은 별도로 보존한다. 임의 사실·새 근거·진단·조작·보고 문장을 생성하지 않는다.

모든 후보는 처음에 미선택이다. 채택한 값은 최종 조건과 일치해야 하고 수정 값은 직접 입력·확인하며 제외한 후보는 자동 적용하지 않는다. 검색 범주와 안전 응답도 직접 확인한다. 별도 사실 추출이나 원인 판단으로 확대하지 않는다.

## 실패·취소·비보관

기존 안전/범위/비수집 우선순위를 일반 검색·후보 요청·적용 직전에 검사한다. 보류이면 원문/보고/자료를 폐기하고 검색/후보로 우회할 수 없다. 비수집 입력은 422·값 없는 오류로 거부하고 해당 입력/재전달 사본을 폐기한다. 종료·유휴/절대 만료·앱 종료의 같은 메모리 폐기를 유지한다. URL/query/cookie·브라우저 저장소·파일에 사용자 입력을 보관하지 않는다.

추론은 저장소 잠금 밖에서 실행한다. 예약한 ID·업무 버전·pending 상태가 그대로일 때만 게시하고, 수정/취소/종료/만료 뒤 결과는 거부한다. 동일 요청 재전달은 현재 후보/실패 상태를 조회하며 추론을 다시 실행하지 않는다. 현재 receipt만 응답 본문을 보유하고 오래된 receipt는 지문만 남긴다.

취소는 클라이언트의 늦은 응답을 먼저 무효화하고 현재 상태 조회 → 서버 discard를 확정한 뒤 일반 검색을 연다. 취소가 원 요청의 예약보다 먼저 도착해도 discard의 버전 증가로 원 요청을 거부한다. 예약과 취소 사이의 실제 409는 재조회 후 취소를 확정하며, 조회 유실 중에는 일반 검색/완료를 잠그고 같은 요청으로 복구한다. 취소만으로 모델을 재호출하지 않는다.

미설정·시간 초과·잘못된 출력 등은 assistance.unavailable의 정제된 코드이며 원문과 후보를 폐기한다. 검색 0건을 만들지 않고 자동 재시도하지 않는다. 일반 검색/자료 없는 기본 보고로 복귀할 수 있다. 이전 검색이 있으면 이전 검색으로 구분해 유지하며 새 후보의 검색 결과로 바꾸지 않는다. 세션당 요청 최대10회·최소5초 간격·원문 구간32개·후보16개·receipt128개는 기술적 상한이며 **실제 호출 예산 승인이 아니다**. 기존 어댑터의 승인 예산·자원/정리 제한을 공유하고 이번에는 실제 모델을 호출하지 않았다.

## 검증 결과와 재현

| 검사 | 최종 결과 | 구분 |
|---|---|---|
| 전체 pytest | 466개 통과(신규35), 기존 경고2건 | 실제 API/업무 규칙, 가상 저장소/추론 double 또는 미설정 어댑터 |
| 전체 Vitest | 107개 통과(신규18) | 현재 카드/선택/후보 인용 거부, 예약 전/후 취소·조회 유실/충돌·늦은 응답 |
| ESLint·TypeScript·빌드 | 통과 | 의존성 추가 없음 |
| 기본 Chrome 전체 | 61개 통과(기존53+신규8), 23개 제외 | 실제 제품 API·가상 카탈로그. 새 후보 요청은 정책 차단 사례만 전송 |
| 별도 모의 추론 Chrome | 10개 통과 | 후보 수정/제외·적용·실패·취소/예약 전 취소·유실·만료·독립 탐색 |
| 시각 확인 | RP-12에 가상 출처 부재/버전·조건·제한·재검토 표시 확인 | 1440×1000 Chrome 캡처 |

기본 실행의 제외23개는 구 해석12·SQLite1·별도 모의10이다. 새 모의10개는 아래 전용 설정으로 실제 실행했으며 구 해석12·SQLite1의 브라우저 전용 실행은 이번에 재실행하지 않았다. 기존 v1 화면33개·보고 기본20개의 회귀를 기본61개에 포함한다. 층별 숫자를 합산한 품질 점수나 실제 모델 품질/효과로 사용하지 않는다. 미해결 검사 실패는 없다.

backend에서 `./.venv/Scripts/python.exe -m pytest -q`, frontend에서 다음 명령을 실행한다. 모의 서버는 [전용 파일](../../backend/tests/transition05_ui_server.py)과 [전용 설정](../../frontend/playwright.report-search.config.ts)으로만 시작한다. 제품 환경변수로 모의 성공을 켜는 경로는 없다. 새 모델 자산을 열거나 외부 네트워크/새 의존성을 사용하지 않는다.

```powershell
node node_modules/vitest/vitest.mjs run
node node_modules/eslint/bin/eslint.js .
pnpm run build
node node_modules/@playwright/test/cli.js test --workers=2 --reporter=list
node node_modules/@playwright/test/cli.js test --config playwright.report-search.config.ts
```

Windows에서 테스트 본문 완료 후 서버 종료 대기가 있어 각 실행의 PID·시작 시각을 확인해 테스트 API/preview만 정리했고 두 최종 실행의 종료 코드0을 확인했다. 캡처 `frontend/test-results/transition05-selected-report.png`는 Git 무시 산출물이며 기존 발표자료를 덮어쓰지 않았다.

## 남은 범위

실제 모델 호출0회·기존 잔여1회·전체누적 최대382/관리383회, 실제 지식 제품 노출0건·가상2건, 8-5 실제 평가 미실행/품질 미판정·7-6 지속 보류·9단계 별도 판단을 유지한다. 새 후보 스키마/프롬프트를 실제 EXAONE에서 검증하거나 정확도·검색 효과·대기/검토/수정 시간을 측정한 결과가 아니다. 모든 표현·브라우저·접근성·실제 사용자·현장 안전·제품 전체 품질 합격도 주장하지 않는다. 원래 평가 자산·정답·점수·원장은 수정하지 않았다.

다음 후보는 전환 6 새 역할의 평가 자료·정답·측정·실행 조건 준비이며 별도 요청/승인 대상이다. 실제 모델·전환 7·실제 자료·배포로 자동 진행하지 않는다. D-068에 따라 구현·검증·상태 기록 후 현재 브랜치에 커밋하고 푸시·병합·배포는 하지 않는다.
