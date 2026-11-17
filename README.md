# Maintenance Platform

기관사의 **해수 냉각 스트레이너 이상 상황보고 초안 작성·검토**를 지원합니다. **자동 진단 또는 조작 지시를 제공하지 않습니다.**

## 현재 작업과 다음 세션 안내

일반 앱의 ‘보고 초안 작성’을 누르면 상급자 보고 안내가 먼저 열립니다(D-082). ‘보고 작성 계속’을 누르면 로컬 모델이 연결된 경우 자연어 관찰로 시작합니다. AI가 원문을 검토하면 사용자가 필요한 정보를 한 화면에서 답하고, 가상 근거 후보를 채택하거나 폐기합니다. 채택한 자료만 초안에 포함됩니다. 모델 미설정·실패 시 직접 입력을 이용합니다(D-081, 구현 `a5e287c`). 실제 EXAONE 품질과 응답 시간은 확인 대기입니다.

다음 세션에서는 `AGENTS.md`에 지정된 필수 문서를 먼저 읽고 [다음 세션 안내](./docs/REPORT_WORKFLOW_TRANSITION_PLAN.md)와 [현재 진행 상태](./docs/CURRENT_STATUS.md)를 확인하세요.

- 일반 실행은 `Start-Demo.cmd`입니다. 기존 로컬 EXAONE 구성과 승인된 호출 한도를 사용할 때는 `Start-Demo.cmd --live-llm`로 실행합니다. [로컬 데모 안내](./docs/phase-09-deployment/LOCAL_DEMO_GUIDE.md)
- 발표용 실행은 `Start-Presentation-Demo.cmd`입니다. 차압 사례와 선택적 검색 보조를 시연합니다. [발표용 데모 안내](./docs/phase-09-deployment/PRESENTATION_DEMO_GUIDE.md)

## 이전 구현·평가 이력

2026-11-16 **발표용 데모**는 `Start-Presentation-Demo.cmd`로 실행하고 `http://127.0.0.1:8082/`에서 엽니다. 차압 표시 변화 사례 하나로 보고 작성과 LLM 검색 보조의 역할을 시연하며, MAIB와 제조사의 공개 원문 참고자료 5건을 보여 줍니다. 기본 실행은 모의 추론입니다. [발표 순서와 실제 EXAONE 실행 옵션](./docs/phase-09-deployment/PRESENTATION_DEMO_GUIDE.md)을 참조하세요.

2026-11-06 **9-1 이 PC의 데모 서버 준비**: `Start-Demo.cmd`로 Docker 없이 화면과 API를 `http://127.0.0.1:8080/`에서 함께 실행합니다. 네트워크 모드와 회사 밖 접속에 필요한 VPN/전산팀 설정은 [로컬 데모 안내](./docs/phase-09-deployment/LOCAL_DEMO_GUIDE.md)를 따릅니다. 준비·로컬 검증 범위이며 회사 밖 접속 완료는 아닙니다. LLM은 데모에서 비활성화하고 가상 자료 2건을 유지합니다. 아래는 이전 단계의 완료·보류 이력입니다.

2026-11-04 **전환 7 기본 보고 중심 평가 완료**. [평가 결과](./docs/report-workflow/TRANSITION_07_CORE_REPORT_EVALUATION.md)와 [내용·읽기 검토](./docs/report-workflow/core-evaluation-v1/CONTENT_REVIEW.md)를 참조하세요. 보고12사례/83항목·관련 서버90/화면29·Chrome30과 빌드/새 검사 정적 검증이 통과했습니다. 읽기 개선 권고3건을 남겼으며 업무 내용 충분성·현장 적합성은 미판정입니다. LLM 평가는 후순위로 두고 실제 호출0회를 유지했습니다. 다음 기본 보고 표시 개선은 별도 요청/승인 대상입니다. 아래 전환 6 이후 대기 설명은 당시 기록입니다.

2026-11-04 **전환 6 평가 자료·판정안 작성/무호출 검증 완료**. [준비 자료와 검토 안내](./docs/report-workflow/TRANSITION_06_EVALUATION_PREPARATION.md)에 보고12·검색24·사전 점검4·실패/수명12·비교 과업8 및 판정 기준을 정리했습니다. 준비 검사72개·보고12개 대조를 통과했으며 사람 정답/기준 검토와 계약 간극13개 처리 판단은 대기입니다. 실제 모델 호출0회·새 승인0회이며 품질 합격은 판정하지 않았습니다. 전환 7 실제 평가는 검토와 별도 범위/호출 승인 뒤에 진행합니다. 아래 전환 5 이후 미착수 설명은 당시 기록입니다.

2026-11-04 **전환 5 선택적 자료 검색·검색 조건 후보 연결/모의 검증 완료**. [구현·계약·검증 기록](./docs/report-workflow/TRANSITION_05_SEARCH_IMPLEMENTATION.md)을 참조하세요. 현재 요약에 연결한 일반 검색·가상 자료 선택·RP-12와 명시적 후보 요청/확인·실패 복귀를 제공합니다. pytest466개·Vitest107개·기본 Chrome61개/별도 모의10개·정적 검사/빌드 통과이며 실제 모델 호출0회입니다. 새 역할의 실제 모델 품질/효과는 미검증이고 다음 전환 6 평가 준비는 별도 요청/승인 대상입니다. 아래 화면 미구현 설명은 전환 2까지의 이력입니다.

2026-11-02에 목적·사용자·보고 항목을 확정했습니다(D-064). 당시에는 LLM을 선택적 검색 조건 제안에 사용하도록 결정했습니다. 현재 제품 방향과 보고 항목은 [프로젝트 기준서](./docs/PROJECT_CHARTER.md)와 [상황보고 초안 명세](./docs/REPORT_DRAFT_SPEC.md)를 따릅니다.

이후 전환 1 설계와 [전환 2 보고 전용 백엔드](./docs/report-workflow/TRANSITION_02_BACKEND_IMPLEMENTATION.md)를 완료했습니다. report-v1의 항목/상태·누락/상충·요약/보고/검토 수명을 구현하고 전체 pytest 431개를 통과했습니다. 새 화면 연결은 전환 3의 별도 요청/승인 범위이며 기존 v1 화면·해석 이력은 보존합니다. 실제 모델 호출은 0회입니다. 위 문서 설계 설명은 앞선 요구사항 확정 시점의 기록입니다.

## 2026-10-27까지의 구현·평가 이력

아래는 당시의 연결·모델 연구·추가 요구 기록입니다. 최신 제품 결정은 D-081과 상황보고 초안 명세를 따릅니다.

사용자 요청으로 [8-4 해석 초안 확인·수정 화면과 세 진입점 연결](./docs/phase-08-llm-interpretation/FRONTEND_INTERPRETATION_IMPLEMENTATION.md)을 완료했습니다. EXAONE+원문 규칙의 후보를 원문과 대조하고 항목별로 확인한 뒤 기존 접수·검색 검증에 적용합니다. backend299개·frontend78개·새Chrome12/기존33건이 통과했습니다. 새12건은 모의 추론과 실제 API의 화면 검사이며 추가 실제 모델 호출0회·잔여1회·전체누적 최대382회입니다. 전체 품질 합격은 미판정이고 다음8-5 전체 평가는 별도 요청/승인 대상입니다.

선박기관 고장 상황의 구조화, 정보 탐색 및 보고 작성을 지원하는 프로젝트입니다.

현재 7-4까지 실제 로컬 API 상황 정리·가상 검색·근거 선택·참조 보고 검토가 연결되어 있으며 7-5의 종단 예외·안전 자동 검증을 완료했습니다. [실행·직접 확인 안내](./docs/phase-07-integration/KNOWLEDGE_REPORT_INTEGRATION_IMPLEMENTATION.md)와 [7-5 검증 근거·한계](./docs/phase-07-integration/END_TO_END_EXCEPTION_AND_SAFETY_VERIFICATION.md)를 참고하세요. **7-6 실제 사용자 관찰은 사용자가 다시 언급하기 전까지 계속 보류합니다.** 자동 재개·재개 권유·참여자 확보 요청을 하지 않으며, 이후에도 명시적 재개 요청 또는 승인과 참여 여건을 확인한 뒤 진행합니다. 임의 가상 시나리오로 실제 사용자 관찰을 대체하지 않습니다. 가상 카탈로그 2건과 선택적 로컬 저장·검색을 유지하며 실제 사고자료 카드는 검토·권리 확인 전 내부 초안으로만 유지합니다. 실제 지식 제품 노출은 0건이며 기존 모의 화면은 테스트용으로 보존합니다.

LLM 질문 해석의 [8-1 상세 설계](./docs/phase-08-llm-interpretation/INTERPRETATION_DESIGN.md)와 [8-2 모델·실행·데이터 선정안](./docs/phase-08-llm-interpretation/MODEL_RUNTIME_AND_DATA_PLAN.md)·[평가 계획](./docs/phase-08-llm-interpretation/EVALUATION_PLAN.md)을 작성했습니다. Qwen3·Qwen3.5의 예비 시험과 [v2.1 재시험](./docs/phase-08-llm-interpretation/RETEST_2026-10-07.md)은 당시의 이력이며 두 모델의 최종 선정은 보류했습니다. 이후 EXAONE 기준으로8-3 백엔드와8-4 확인 화면을 구현했습니다. [시험 결과 요약](./docs/phase-08-llm-interpretation/TEST_RESULTS_SUMMARY.md)은 이전 품질 시험이며 API/화면 검증과 구분합니다. 원문 근거 검증·이모지 없는 생성 표시·사용자 확인 후 기존 검증을 유지합니다. [8단계 계획](./docs/phase-08-llm-interpretation/README.md)의8-5 평가와9단계 배포는 별도 범위입니다.

보고서의 LLM 문장 작성은 현재 8-1 설계에 포함하지 않았습니다. 이번 8-2는 현재 설계에 맞춰 질문 해석만 대상으로 작성했고, 보고 역할은 [8단계 안내](./docs/phase-08-llm-interpretation/README.md)의 추가 요구·보완 후보로 유지합니다. 포함 요청 시 해당 역할의 상세 설계와 모델 평가 범위를 보완합니다. 현재 보고서는 규칙 기반 참조 구성입니다.

10월7일 앞선 [근거 ID·원문 복사 재시험](./docs/phase-08-llm-interpretation/CITATION_ID_RESULTS_2026-10-07.md)은36회 모두 실행했습니다. 복사53/53구간·선택 양 모델6/8이지만 원문 추출 결합은 Qwen3 0/8·Qwen3.5 2/8이며 해석 오류가 반복됐습니다. 당시 누적최대239회/잔여1회·최종 선정 보류였고 추가 프롬프트만으로 안정화를 기대하기 어렵다고 판단했습니다. [파트별 진단140회](./docs/phase-08-llm-interpretation/DIAGNOSTIC_RESULTS_2026-10-07.md)와 [역할 수정 기록](./docs/phase-08-llm-interpretation/ROLE_DIAGNOSTIC_CORRECTION_2026-10-07.md)은 보존했습니다. 이후 Gemma/EXAONE 비교와 연구용 기준 지정은 위 최신 기록을 따릅니다.

## 기본 구조

```text
.
├─ frontend/   # React·TypeScript·Vite 기반 프런트엔드 검토본
├─ backend/    # FastAPI·결정론적 규칙·가상 지식 카탈로그
├─ docs/       # 범위, 단계, 상태 및 결정 기록
├─ AGENTS.md   # 저장소 작업 규칙
└─ README.md
```

작업을 시작하기 전 `AGENTS.md`와 `docs/README.md`를 확인하세요.
