# Maintenance Platform

선박기관 고장 상황의 구조화, 정보 탐색 및 보고 작성을 지원하는 프로젝트입니다.

현재 7-4까지 실제 로컬 API 상황 정리·가상 검색·근거 선택·참조 보고 검토가 연결되어 있습니다. [7-4 구현·직접 확인 안내](./docs/phase-07-integration/KNOWLEDGE_REPORT_INTEGRATION_IMPLEMENTATION.md)를 참고하세요. 7-5 전체 예외 검증과 7-6 사용자 관찰은 승인 대기입니다. 6-4의 가상 카탈로그 2건과 선택적 로컬 저장·검색을 유지하며 실제 사고자료 카드는 검토·권리 확인 전 내부 초안으로만 유지합니다. 실제 지식 제품 노출은 0건이며 기존 모의 화면은 테스트용으로 보존합니다.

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
