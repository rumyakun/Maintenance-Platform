# Maintenance Platform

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
