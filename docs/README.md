# 프로젝트 문서 안내

## 2026-11-17 현재 진행

일반 앱의 ‘보고 초안 작성’을 누르면 상급자 보고 안내를 먼저 표시한다(D-082). 계속하면 모델 연결 상태에 따라 자연어 또는 직접 입력이 열린다(D-080, D-081, `a5e287c`). 다음 세션은 [인계 안내](./REPORT_WORKFLOW_TRANSITION_PLAN.md)와 [현재 진행 상태](./CURRENT_STATUS.md)에서 구현 파일, 확인 방법, 검증 결과와 보류 항목을 확인한다. 현재 보고 항목과 완료 조건은 [보고 명세](./REPORT_DRAFT_SPEC.md), 로컬 모델 실행은 [로컬 데모 안내](./phase-09-deployment/LOCAL_DEMO_GUIDE.md#ai-우선-보고를-이-pc에서-확인)를 따른다. 실제 EXAONE 품질·응답 시간은 확인 대기다.

## 2026-11-06 로컬 데모 준비 이력

사용자 직접 요청으로 **9-1 이 PC의 데모 서버 준비**를 완료했다(D-073). [로컬 데모 실행·접속 안내](./phase-09-deployment/LOCAL_DEMO_GUIDE.md)에 Docker 없는 단일 화면/API 서버, 시작·종료, 회사 VPN/전산팀 HTTPS 접속 요청과 제한된 방화벽 범위를 정리했다. pytest65·단일 데모 서버 Chrome12·빌드/TypeScript·새 설정 ESLint 통과이며 실제 회사 밖 접속은 경로 설정·확인 대기다. 가상자료2건·LLM 비활성·메모리 세션을 유지한다. 아래는 이전 단계의 진행 이력이다.

## 2026-11-04 이전 진행

전환 7은 사용자의 우선순위 조정에 따라 **기본 보고 중심 평가**로 수행했다(D-072). [평가 결과](./report-workflow/TRANSITION_07_CORE_REPORT_EVALUATION.md)·[내용/읽기 검토와 개선 권고3건](./report-workflow/core-evaluation-v1/CONTENT_REVIEW.md)에 실제 API12사례/83항목·관련 서버90/화면29·Chrome30과 판정의 한계를 기록했다. 정보 보존/차단/검토 흐름은 시험 범위 통과, 업무 내용 충분성/현장 적합성은 미판정이다. LLM 실제 호출0회·평가 후순위이며 전환 6의 자료·정답/기준 검토 대기와 제안100회를 보존한다. 다음 후보는 기본 보고 표시 개선 설계로 별도 요청/승인 대상이다. 아래 대기 표현은 각 단계 당시 기록이다.

전환 6 평가 자료·판정안 작성과 무호출 검증을 완료했다(D-071). [준비 자료 안내](./report-workflow/TRANSITION_06_EVALUATION_PREPARATION.md)에서 [사람 정답 검토표](./report-workflow/evaluation-v1/preparation-r2/HUMAN_REVIEW.md)·[전체 보고 입력](./report-workflow/evaluation-v1/REPORT_REVIEW.md)·[판정 규약](./report-workflow/evaluation-v1/PROTOCOL.md)·[준비 결과](./report-workflow/evaluation-v1/PREPARATION_RESULTS.md)로 연결한다. R12·S24·P4·L12·U8, 준비 검사72개와 보고12개 대조를 확인했다. 사람 검토·계약 간극13개 처리 판단은 대기이며 실제 모델 호출0회·새 승인0회·품질 미판정이다. 다음은 해당 검토이고 전환 7 실제 평가는 별도 범위/호출 승인 후 진행한다. 아래 전환 5 이후 미착수 설명은 당시 기록이다.

전환 5의 선택적 자료 검색·검색 조건 후보 연결/모의 검증을 완료했다(D-070). [전환 5 기록](./report-workflow/TRANSITION_05_SEARCH_IMPLEMENTATION.md)에 보고 소유 검색/선택·RP-12·새 검색 원문 계약·후보 검토·취소/실패 복구·호환과 한계를 기록했다. pytest466개·Vitest107개·기본 Chrome61개/별도 모의10개·정적 검사/빌드 통과이며 기본 실행에서 별도 설정23개 제외·실제 모델 호출0회다. [전환 4 결과](./report-workflow/TRANSITION_04_BASIC_FLOW_VERIFICATION.md)는 이전 고정 제품의 기본 보고 검증으로 보존한다. 다음 후보 전환 6은 별도 요청/승인 대상이다. 아래 화면 미구현·다음 전환 3 표현은 전환 2 당시 기록이다.

## 2026-11-02 요구사항·전환 설계 이력

아래 링크는 전환 설계와 초기 구현의 기록이다. 전환 3 화면 연결부터 전환 7 기본 보고 평가까지의 결과는 [인계 안내](./REPORT_WORKFLOW_TRANSITION_PLAN.md)의 전환 이력을 참조한다.

- [전환 2 백엔드 구현·계약 기록](./report-workflow/TRANSITION_02_BACKEND_IMPLEMENTATION.md): report-v1 주소·입력/상태·현재 참조·검토 수명·호환/교차 접근·검증과 화면/검색 후속 경계. 전체 pytest 431개(새 보고 55개 포함) 통과·기존 경고 2건, 실제 모델 호출 0회.
- [전환 1 상세 설계](./report-workflow/TRANSITION_01_DETAILED_DESIGN.md): 화면 계약·조건부 입력·RP 서식·예외/복귀·검토 수명·기존 API 호환 권고와 후속 인수 사례.
- [RP 항목과 기존 기능 대조](./report-workflow/EXISTING_FEATURE_COMPARISON.md): RP 12개별 실제 입력/계약/보고 지원·부족 내용, 간극 11개·변경 파일/담당 단계·기존 검사 한계.
- [보고 중심 화면 기록 V2](./phase-02-ux-design/records/REPORT_WORKFLOW_WIREFRAMES_V2.md): SC-01∼SC-07의 배치·문구·입력/행동/출력·예외/복귀/완료. 승인 V1 보존, V2는 설계 검토본.

2026-11-02의 D-064는 보고 항목 RP-01∼RP-12와 정보 성격·답변 상태를 확정했다. 이후 D-081에서 모델이 연결된 일반 보고의 첫 진입을 자연어 관찰로 바꿨다. 두 결정은 [보고 명세](./REPORT_DRAFT_SPEC.md)에 반영됐다.

## 이전 구현·평가 안내

아래 2026-10월 설명은 당시 구현·평가 이력이다. 현재 요구사항은 보고 명세와 D-081을 따른다.

현재 [8-4 해석 초안 확인·수정 화면과 연결 검증](./phase-08-llm-interpretation/FRONTEND_INTERPRETATION_IMPLEMENTATION.md)을 완료했습니다(D-058). backend299·frontend78·새Chrome12/기존33 통과, 새12건은 모의 추론+실제 API입니다. 추가 실제 모델 호출0회·잔여1회·전체누적 최대382/관리383회 유지. 다음8-5 전체 평가는 별도 요청/승인 대상이며 API/화면 검증을 품질 합격으로 계산하지 않습니다.

2026-10-08 사용자 요청으로 [8-5 실행 계획](./phase-08-llm-interpretation/PHASE_85_EXECUTION_PLAN.md)을 문서로 확장했습니다(D-059). 자료/정답/도구 준비와 실제 평가·새 예산은 미승인/미실행이며 모델 호출0회·기존 잔여1회를 유지합니다.

2026-10-12 사용자 요청으로 [8-5 전력·에너지 기준](./phase-08-llm-interpretation/PHASE_85_EXECUTION_PLAN.md)을 선택적 참고 항목으로 변경했다(D-061). 초기2kWh는 실행·합격·중단 조건에서 제외하며 전력 미측정만으로 평가를 보류하지 않는다. [부분 준비 결과](./phase-08-llm-interpretation/PHASE_85_PREPARATION_RESULTS.md)의 정답 검토·남은 실행기/브라우저 준비와 실제 M/T/E는 미완료이고, 품질·안전·시간·GPU/RAM·비보관 기준은 유지한다. 위 미승인/미작성 표현은10월8일 문서 작성 당시의 상태이며 최신 진행 상태는 D-060/D-061을 따른다.

문서는 다음 순서로 읽는다.

1. [프로젝트 기준서](./PROJECT_CHARTER.md): 목적, 사용자, 범위 및 제품 경계
2. [단계별 작업 계획](./PHASE_PLAN.md): 각 단계의 할 일, 결과물 및 승인 지점
3. [현재 진행 상태](./CURRENT_STATUS.md): 현재 단계, 완료·보류 항목 및 다음 작업 후보
4. [결정 기록](./DECISION_LOG.md): 확정된 결정과 아직 검토 중인 후보
5. [상황보고 초안 명세](./REPORT_DRAFT_SPEC.md): 현재 보고 항목·완료 조건·LLM 역할·구현 간극의 상세 기준
6. [다음 세션 안내와 보고 중심 전환 이력](./REPORT_WORKFLOW_TRANSITION_PLAN.md): 최신 구현 기준, 재현·검증 방법, 후속 승인 범위, 전환 1∼7 기록

## 세미나·성과보고 문서

- [최종 13장 V5 슬라이드별 발표 가이드](./reports/midterm/PRESENTATION_SPEAKING_GUIDE_13_SLIDES_V5_2026-10-27.md): 메인 화면 데모를 포함한 최종 순서에 맞춰 장별 핵심·발표 예시·화면을 짚는 순서·장 연결과 예상 질문 답변을 정리했다. 9번 개발 비교·11번 구현 검사·12번 미실행 평가 계획을 구분하며 PPT는 변경하지 않았다.
- [중간보고 발표자료 데모 추가본 V5 — 총13장](./reports/midterm/MAINTENANCE_PLATFORM_MIDTERM_13_SLIDES_2026-10-26_DEMO_V5.pptx): 최신 축약본 V4의 사용 흐름 설명 다음, 6번에 실제 로컬 메인 화면과 가상 입력 예시를 보여주는 데모 한 장을 추가했다. 상황 정리·지식 찾기 진입점과 가상 자료/안전 경계를 표시하고 목차·페이지 번호를 갱신했다. 기존 V4는 보존했다.
- [중간보고 발표자료 축약본 V4 — 표지·목차·마무리 포함 총12장](./reports/midterm/MAINTENANCE_PLATFORM_MIDTERM_12_SLIDES_2026-10-26_CONDENSED_V4.pptx): 목차를 추가한 V3의4·8·10·15번을 줄이고 이용자·자료 현황·정보 처리·모델 선정 기준·현재 한계와 다음 작업을 관련 장과 발표자 노트에 통합했다. 목차와 페이지 번호를 갱신하고 실제 지식 노출0건·전체 품질 평가 미완료 표시를 유지했다. 기존 V3와15장 설명 개요는 보존하며, 아래 설명 개요의 장 번호는 V2 기준이다.
- [15장 발표 설명 개요](./reports/midterm/PRESENTATION_SPEAKING_OUTLINE_15_SLIDES_2026-10-26.md): 시각화 V2의 장별 핵심 메시지·설명 순서·첫 문장·그림 활용·다음 장 연결과 예상 질문 답변. 발표 연습용 문서이며 PPT 자체는 변경하지 않았다.
- [중간보고 발표자료 시각화 개정본 V2 — 총15장](./reports/midterm/MAINTENANCE_PLATFORM_MIDTERM_15_SLIDES_2026-10-26_VISUAL_V2.pptx): 8번 LLM·서버·사용자 관계도와 추가3장(5번 사용 흐름 그림,6번 시스템 구성도,10번 편집 가능한 모델 비교 차트)을 시각화했다. 상세 내용은 노트에 보존하고 나머지11장과 아래 초판은 유지했다.
- [2026-10-29 중간보고 발표자료 — 표지·마무리 포함 총15장](./reports/midterm/MAINTENANCE_PLATFORM_MIDTERM_15_SLIDES_2026-10-26.pptx): 통합 보고서에서 이용자·범위·흐름·아키텍처·자료 정책·LLM 선정/역할·구현 화면·검증/잔여 과제를 추린 편집 가능한 PowerPoint. 발표자 노트에 상세 설명과 근거를 기록했으며 실제 전체 LLM 평가는 미실행 상태로 표시했다.
- [2026-10-26 프로젝트 통합 중간보고서](./reports/midterm/PROJECT_MIDTERM_REPORT_2026-10-26.md): PPT 제작 전 검토용 본문. 타겟 이용자·문제 정의·시스템 아키텍처·데이터/안전 정책·LLM 도입/선정·실제 구현/검증·한계/잔여 계획과 발표 구성안을 종합했다. `reports/midterm/`에 별도 분류했으며 최신 수행 기록은10월12일, 전체8-5 실제 평가는 미실행이다. 아래10월6일 초안은 과거 기록으로 보존한다.
- [2026-10-29 중간보고까지의 남은 작업과 권장 일정](./reports/MIDTERM_2026-10-29_WORK_PLAN.md): 8-5 신뢰성 평가·원인별 개선/회귀·발표자료 갱신 우선순위. 9단계 운영·배포 준비는 발표 이후로 연기(D-062). 아래 초안3개는10월6일 기준이므로 LLM 구현·평가·한계의 본문 갱신이 필요함
- [2026-10-29 세미나 상세 발표 초안](./reports/SEMINAR_2026-10-29_PRESENTATION_DETAILED_DRAFT.md): 설계·기술 역할·자료·안전 및 오류 처리·검증 성과를 풀어 쓴 10개 항목의 발표용 텍스트
- [2026-10-29 세미나 간략 발표 초안](./reports/SEMINAR_2026-10-29_PRESENTATION_DRAFT.md): 현재 성과를 6개 항목으로 압축한 발표용 텍스트. PowerPoint 파일은 미작성
- [2026-10-29 세미나 성과보고서 개요](./reports/SEMINAR_2026-10-29_REPORT_OUTLINE.md): 비전공자 대상 현재 설계·구현·검증 성과와 추후 LLM 추가 장 구성안. 보고서 본문·발표 슬라이드는 미작성

## 1단계 검토 문서

- [사용자 시나리오](./USER_SCENARIOS.md): AI 우선 보고, 항목별 직접 입력, 선택적 검색과 보류·종료 조건
- [상황 입력 항목표](./INTAKE_FIELDS.md): 필수·조건부 정보와 값의 품질 상태
- [후속 질문 규칙](./FOLLOWUP_RULES.md): 공통 질문 순서, 조건 분기 및 답변 보류 규칙
- [안전 응답 사례](./SAFETY_RESPONSES.md): 위험 상황, 조작 요청 및 범위 밖 요청에 대한 응답 경계

사용자 시나리오·입력 항목·후속 질문은 D-064의 보고 중심 요구사항으로 갱신했다. 안전 응답은 기존 제품 경계를 유지한다. 2단계 문서에는 현재 방향을 별도 절로 반영하고 기존 승인 화면·기록과 후속 구현을 구분한다.

## 2단계 검토 문서

- [2단계 문서 안내](./phase-02-ux-design/README.md): 화면 구조와 사용자 흐름 설계 산출물 목록
- [정보 구조](./phase-02-ux-design/INFORMATION_ARCHITECTURE.md): 사용자 과업, 화면 목록, 정보 계층 및 화면별 제품 경계
- [핵심 사용자 흐름](./phase-02-ux-design/USER_FLOW.md): 상황 정리, 지식 찾기, 근거 확인 및 보고 초안의 이동 조건
- [상태와 예외 흐름](./phase-02-ux-design/STATE_AND_EXCEPTION_FLOWS.md): 빈 상태, 정보 부족, 모순, 오류, 범위 밖 및 안전 보류 처리
- [저충실도 화면 기록 V1](./phase-02-ux-design/records/LOW_FIDELITY_WIREFRAMES_V1.md): 승인된 7개 데스크톱 화면과 상태별 배치 기록
- [화면 문구와 단계 검토](./phase-02-ux-design/SCREEN_COPY_AND_REVIEW.md): 화면별 문구, 상태 메시지, 접근성과 2단계 종합 검토

## 3단계 검토 문서

- [시스템 구조와 데이터 계약 설계 개요](./phase-03-system-design/README.md): 3-1부터 3-5까지의 진행 순서, 산출물 및 제외 범위
- [시스템 경계와 책임](./phase-03-system-design/SYSTEM_BOUNDARIES_AND_RESPONSIBILITIES.md): 논리적 구성요소, 책임 경계, 안전 검사 위치 및 데이터 흐름 초안
- [데이터 범위와 보존 정책](./phase-03-system-design/DATA_SCOPE_AND_RETENTION_POLICY.md): 지속 보관·임시 사용·비수집 분류, 만료·삭제 및 실제 자료 반입 조건
- [핵심 데이터 계약](./phase-03-system-design/CORE_DATA_CONTRACTS.md): 세션·상황·관찰·근거·출처·보고 초안 객체와 참조·무효화 규칙
- [API·오류·안전 계약](./phase-03-system-design/API_ERROR_AND_SAFETY_CONTRACTS.md): 세션 연산, 상태 전환, 오류·보류 응답, 버전 충돌 및 재시도 규칙
- [기술 비교와 3단계 종합 검토](./phase-03-system-design/TECHNOLOGY_COMPARISON_AND_READINESS_REVIEW.md): 초기 구현 기술·의존성 후보, 단계별 도입 시점 및 구현 준비 상태
- [3단계 최종 정리](./phase-03-system-design/PHASE_03_FINAL_SUMMARY.md): 3-1∼3-5 수행 내용, 확정 결정, 검증 결과, 구현 간극 및 Git 인계사항

## 4단계 구현

- [4단계 프런트엔드 구현 기록](./phase-04-frontend/README.md): 구현 범위, 주요 파일, 모의 데이터 경계, 검증 결과 및 후속 단계 인계
- [프런트엔드 실행 안내](../frontend/README.md): 로컬 실행·검증 명령과 현재 제외 범위

## 5단계 구현

- [백엔드 구현 기록](./phase-05-backend/README.md): 5-1∼5-6 구현 범위, 하위 단계별 검증 결과와 다음 승인 경계
- [5-6 계약 종합 검증 기록](./phase-05-backend/FINAL_VERIFICATION.md): 14개 계약 사례, OpenAPI·오류·데이터 노출 점검과 알려진 한계

## 6단계 지식 모델과 자료 연결

- [6단계 문서 안내](./phase-06-knowledge/README.md): 6-1∼6-5 진행안, 공통 범위와 승인 지점
- [6-1 대표 질문·자료 범위·검토 책임](./phase-06-knowledge/KNOWLEDGE_QUESTIONS_SOURCE_SCOPE_AND_REVIEW.md): 역량질문, 자료 포함·제외 조건, 초기 표본 규모와 사용자 노출 검토 게이트
- [6-2 최소 지식 모델과 관계 설계](./phase-06-knowledge/MINIMUM_KNOWLEDGE_MODEL.md): 출처·근거 구간·주장·검토 관계, 통제어휘, 관련성·상태 규칙과 11개 질문 추적표
- [6-3 실제 자료 표본과 근거 카드](./phase-06-knowledge/REAL_SOURCE_SAMPLE_REVIEW.md): 내부 원문 대조 표본과 카드 초안으로 연결되는 검토 기록
- [6-3 후속 검토·권리 확인 자리표](./phase-06-knowledge/REVIEW_AND_RIGHTS_PLACEHOLDERS.md): 아직 수행하지 않은 검토와 판단의 빈 기록란
- [6-4 로컬 저장·검색 구현](./phase-06-knowledge/STORAGE_AND_SEARCH_IMPLEMENTATION.md): 가상 카탈로그의 선택적 SQLite 연결과 실제 자료 노출 보류 경계
- [자료 출처 후보 등록부](./SOURCE_REGISTER.md): 실제 자료 반입 전에 조사할 공식 사고자료·제조사·일반 참고자료 후보

## 7단계 통합과 사용자 검증

- [7단계 문서 안내](./phase-07-integration/README.md): 7-1∼7-5 산출물과 후속 하위 단계 승인 경계
- [7-1 통합 설계](./phase-07-integration/INTEGRATION_DESIGN.md): 화면·API 매핑, 입력·검색·보고·복구, 응답 보완 후보와 검증 계획
- [7-2 API 연결 기반 구현](./phase-07-integration/API_FOUNDATION_IMPLEMENTATION.md): 로컬 세션 연결, 현재 객체 동기화·허용 행동 보완과 검증 결과
- [7-3 상황 입력·질문·요약 연결](./phase-07-integration/SITUATION_INTEGRATION_IMPLEMENTATION.md): 실제 접수·서버 질문·품질별 요약·수정과 검증 결과
- [7-4 가상 검색·선택·보고 연결](./phase-07-integration/KNOWLEDGE_REPORT_INTEGRATION_IMPLEMENTATION.md): 같은 버전 카드 표시·명시적 선택·현재 참조 보고·무효화와 검증 결과
- [7-5 종단 예외·안전 검증](./phase-07-integration/END_TO_END_EXCEPTION_AND_SAFETY_VERIFICATION.md): 14개 설계 사례의 실행 근거·실패 주입 구분·SQLite 종단과 미검증 범위

## 8단계 선택적 검색 보조 설계와 기존 해석 연구·구현 이력

- [8단계 안내](./phase-08-llm-interpretation/README.md): 역할·8-1∼8-5·승인 경계. EXAONE+원문 규칙 기준 지정·8-3/8-4 구현/연결 검증·8-5 실행 계획 문서 확장 완료, 전체 평가·품질 합격은 미판정이다.
- [8-1 해석 상세 설계](./phase-08-llm-interpretation/INTERPRETATION_DESIGN.md): 원문·후보·확인 계약, 사용자 확인, 안전·수명·실패·수동 복귀, 기존 계약·API 보완 후보와 후속 평가 사례. 로컬 실행과 추가 학습 없이 시작하는 방향을 기록했다.
- [8-2 모델·실행·데이터 선정안](./phase-08-llm-interpretation/MODEL_RUNTIME_AND_DATA_PLAN.md): 초기 후보·정적 자산·최소 입력·비보관·자원·비용·중단 기준. 추가 예비 비교 후 최종 선정 보류
- [평가 기준과 8-5 연결](./phase-08-llm-interpretation/EVALUATION_PLAN.md): 기존 M/T·LI-01∼LI-12·합격 수치 제안과 최신 실행 계획 연결. 전체 평가 미실행
- [8-5 실행 계획](./phase-08-llm-interpretation/PHASE_85_EXECUTION_PLAN.md): 최신 책임별 채점·독립 M60×3·T24×2·실제 화면 E6×2·준비/실행·seed·새 최대240회 제안·중단/비보관/보고. 문서 작성만 완료
- [8-5 사람이 읽는 정답 검토본](./phase-08-llm-interpretation/PHASE_85_HUMAN_REVIEW.md): M60/P12의 원문·자연어 기대 해석·확인 사항·금지 해석과 빈 판단란. 기술 정답의 사람 검토를 돕는 보기이며 정답 승인/모델 성능 결과는 아님(D-063)
- [Qwen3·Qwen3.5 로컬 예비 비교](./phase-08-llm-interpretation/MODEL_COMPARISON.md): 두 4B Q4_K_M의 실제 실행·스키마 전달 수정·원문 충실성 중단, 시간/메모리·내용 없는 기록·잔여 한계
- [시험 결과 요약](./phase-08-llm-interpretation/TEST_RESULTS_SUMMARY.md): 기존 설정 오류·실제 채점·미실행을 구분한 비교표. 모델 우열·최종 선정은 보류
- [Qwen3 모델별 결과](./phase-08-llm-interpretation/model-reports/QWEN3_4B.md)·[Qwen3.5 모델별 결과](./phase-08-llm-interpretation/model-reports/QWEN35_4B.md): 실행한 버전·문항·중단 이유·시간/자원과 미검증 범위
- [시험 설정·채점 설계 v2](./phase-08-llm-interpretation/TEST_PROTOCOL_V2.md): 사전 확인·36개 실패/경계 검사·타입별 값·독립 채점·즉시 중단·호출 원장. 2026-10-07 v2.1 독립 도구에 구현·재시험 수행
- [2026-10-07 두 모델 재시험](./phase-08-llm-interpretation/RETEST_2026-10-07.md): G0 199개·G1·G2 통과 후 본2/48에서 근거/맥락 실패로 중단. 새 생성6회·누적최대63회·잔여177회·최종 선정 보류
- [2026-10-07 근거 ID·원문 복사 결과](./phase-08-llm-interpretation/CITATION_ID_RESULTS_2026-10-07.md): 최신36회·복사53/53·선택 양 모델6/8·결합0/8 및2/8·해석 반복 오류·추가 prompt만으로 안정화 어려움·누적최대239회/잔여1회. [사전 기준](./phase-08-llm-interpretation/CITATION_ID_PROTOCOL_2026-10-07.md)을 따른다.
- [2026-10-07 파트별 진단 결과](./phase-08-llm-interpretation/DIAGNOSTIC_RESULTS_2026-10-07.md): 직전140회·부분 prompt 개선·맥락/근거/통합 오류 잔존. [초기 고정 설계](./phase-08-llm-interpretation/DIAGNOSTIC_PROTOCOL_2026-10-07.md)와 [역할 채점 수정](./phase-08-llm-interpretation/ROLE_DIAGNOSTIC_CORRECTION_2026-10-07.md), 초기 역할24회 제외·새24회 검증·당시 누적최대203회/잔여37회
- [시험 결과 보고 양식](./phase-08-llm-interpretation/TEST_REPORT_TEMPLATE.md): 요약 → 모델별 기록 → 내용 없는 원장의 보고 구조와 숫자/분모 일관성 확인
- [평가기준 재검토](./phase-08-llm-interpretation/TEST_DESIGN_REVIEW.md): 2026-10-06 재시험 보류 당시의 반복/의미 합격 수·p95·분모/호출·준비 상태 대조와 v2.1 보완. 후속 실행은 10월7일 재시험 기록을 따름
- [Qwen 외의 후보 조사](./phase-08-llm-interpretation/ALTERNATIVE_MODEL_REVIEW.md): Ministral·Gemma·Phi·조건부 EXAONE의 공식 자료/배포·자원·허용 용도 비교. 미실행/선정 보류
- 7-6 실제 사용자 관찰은 사용자가 다시 언급하기 전까지 계속 보류한다. 자동 재개·재개 권유·참여자 확보 요청을 하지 않는다. 별도 승인한 8단계 과업과 실제 사용자 관찰의 완료 여부를 구분한다.
- LLM 보고서 초안 문장 작성은 현재 8-1에 포함하지 않았으며 [8단계 안내](./phase-08-llm-interpretation/README.md)에 추가 요구·설계 보완 후보로 기록했다. 현재 8-2는 질문 해석만 대상으로 작성했다.

## 9단계 배포와 운영 준비

기존 8단계를 9단계로 조정했다. [단계별 작업 계획](./PHASE_PLAN.md)의 별도 승인 범위를 따르며 아직 착수하지 않았다. 과거 문서의 당시 배포 단계 번호와 승인 기록은 현재 번호를 병기해 보존한다.

2026-10-12 사용자 요청으로 착수를2026-10-29 중간보고 발표 이후로 연기했다(D-062). 구체적 착수일·배포일은 미정이며 발표 전에는8-5 신뢰성 검증/개선과 중간보고 자료 정리를 우선한다.

프로젝트 작업 규칙은 저장소 루트의 `AGENTS.md`에 있다.
