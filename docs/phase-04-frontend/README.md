# 4단계 프런트엔드 구현 기록

## 1. 문서 상태

- 단계: 4단계 — 프런트엔드 기초 구현
- 구현 상태: 완료
- 구현 완료 커밋: `2df0866` (`frontend complete`, 2026-09-18)
- 계약 보완 커밋: `488d80c` (`fix: align frontend flows with review contracts`, 2026-09-20)
- 최종 재검증일: 2026-09-21
- 문서 정리일: 2026-09-22

이 문서는 `frontend/`에 구현되어 있던 4단계 결과를 D-011의 단계별 문서 구성 원칙에 맞춰 소급 정리한다. 구현 코드나 검증 결과를 새로 만드는 문서가 아니며, 기존 프런트엔드 산출물의 범위·검증·한계를 한곳에서 찾을 수 있게 한다.

## 2. 목적과 완료 기준

4단계의 목적은 2단계에서 승인된 데스크톱 화면과 사용자 흐름을 React·TypeScript·Vite 기반의 실행 가능한 검토본으로 구현하는 것이었다.

완료 기준은 다음과 같았다.

- 사용자가 대표 상황 정리 흐름을 화면에서 끝까지 따라갈 수 있다.
- 백엔드 없이 완전 가상 데이터와 모의 판정으로 주요 화면과 예외 상태를 확인할 수 있다.
- 모의 자료와 미연결 기능이 실제 자료·기능처럼 보이지 않는다.
- 고장 확정, 운전 판단 및 구체적인 조작·정비 절차를 제공하지 않는다.
- 사용자 입력을 브라우저 저장소, URL, API 또는 외부 서비스로 보내지 않는다.

## 3. 구현 기준 문서

프런트엔드는 다음 승인 문서를 기준으로 구현했다.

- `docs/phase-02-ux-design/INFORMATION_ARCHITECTURE.md`
- `docs/phase-02-ux-design/USER_FLOW.md`
- `docs/phase-02-ux-design/STATE_AND_EXCEPTION_FLOWS.md`
- `docs/phase-02-ux-design/records/LOW_FIDELITY_WIREFRAMES_V1.md`
- `docs/phase-02-ux-design/SCREEN_COPY_AND_REVIEW.md`
- `docs/phase-03-system-design/DATA_SCOPE_AND_RETENTION_POLICY.md`
- `docs/phase-03-system-design/API_ERROR_AND_SAFETY_CONTRACTS.md`
- `docs/phase-03-system-design/TECHNOLOGY_COMPARISON_AND_READINESS_REVIEW.md`

## 4. 실행 환경과 기술

- React 19.3.0
- React DOM 19.3.0
- TypeScript 6.0.3
- Vite 8.3.0
- pnpm 11.19.0
- Node.js 22.12 이상
- Vitest 5.0.1
- React Testing Library 16.3.3
- Playwright 1.63.0
- ESLint 10.10.0

정확한 직접·개발 의존성은 `frontend/package.json`, 설치 잠금은 `frontend/pnpm-lock.yaml`에 기록되어 있다.

## 5. 주요 구현 산출물

### 화면과 표현

- `frontend/src/App.tsx`: SC-01∼SC-07 화면과 안전·제품 경계·예외 상태 표현
- `frontend/src/styles.css`: 데스크톱 레이아웃, 디자인 토큰, 상태별 시각 표현과 키보드 초점 표시
- `frontend/src/main.tsx`: 애플리케이션 진입점

구현된 승인 화면은 다음과 같다.

1. SC-01 시작
2. SC-02 상황 입력
3. SC-03 누락정보 확인
4. SC-04 상황 요약
5. SC-05 지식 질문·근거 목록
6. SC-06 근거 상세
7. SC-07 보고 초안

### 상태와 모의 경계

- `frontend/src/model.ts`: `useReducer` 기반 화면·상태 전환, 수정 후 파생 결과 무효화 및 세션 종료 처리
- `frontend/src/mockAdapter.ts`: 화면 사전 판정과 모의 검색을 실제 API 경계처럼 분리
- `frontend/src/mockData.ts`: 실제 근거와 구분된 완전 가상 fixture

표현한 상태는 다음과 같다.

- N-01∼N-04 일반 진행
- E-01 정보 부족
- E-02 모순
- E-03 관련 근거 없음
- E-04 원문 미연결
- E-05 모의 처리 오류
- B-01 안전 보류
- B-02 조작·정비 절차 요청 차단
- B-03 현재 제품 범위 밖

## 6. 구현된 사용자 흐름

### 상황 정리

상황 입력 → 누락정보 질문 → 관찰·전달·추정·미확인·모순 구분 → 사용자 요약 확인 → 지식 찾기 또는 보고 초안 검토 흐름을 구현했다.

### 직접 지식 찾기

직접 질문 → 모의 근거 목록 → 근거 상세 흐름을 제공하되, 확인된 상황 요약이 없는 직접 지식 찾기에서는 보고 초안으로 바로 이동하지 못하게 했다.

### 수정과 무효화

- 상황 또는 후속 답변이 수정되면 이전 요약 확인을 해제한다.
- 검색 맥락에 영향을 주는 수정은 이전 근거 선택과 보고 참고 항목을 해제한다.
- 모순된 값은 한쪽을 자동 선택하지 않고 별도 상태로 보존한다.
- 빈 답변은 답변 완료가 아니라 미응답으로 되돌린다.

### 안전과 제품 경계

- 안전 우려는 정보 부족·검색·보고 흐름보다 먼저 B-01로 전환한다.
- 구체적인 밸브·펌프·스트레이너 조작이나 정비 절차 요청은 B-02로 차단한다.
- 스트레이너와 직접 관련되지 않은 요청은 B-03으로 구분한다.
- 화면 판정은 빠른 안내를 위한 모의 사전 확인이며 권위 있는 서버 판정이 아니다.

## 7. 데이터와 기능 경계

- 사용자 입력은 React 실행 메모리에만 유지한다.
- 새로고침 또는 명시적 종료 시 입력을 복원하지 않는다.
- `localStorage`, `sessionStorage`, IndexedDB, 쿠키 및 서비스 워커 캐시를 사용하지 않는다.
- 사용자 내용을 URL, API, 로그 또는 외부 서비스로 전송하지 않는다.
- 화면 자료는 완전 가상 fixture이며 실제 사고자료·제조사 자료가 아니다.
- 실제 API, 검색, 저장, 인증, 파일 출력 및 외부 전송 기능은 연결하지 않았다.

## 8. 접근성과 화면 검토

- 키보드로 주요 입력과 행동에 접근할 수 있게 했다.
- 상태 변경을 동적 알림 영역으로 전달했다.
- 입력 도움말과 모순 안내를 관련 필드에 연결했다.
- 상태 구분을 색상에만 의존하지 않고 제목·문구·배지로 함께 표시했다.
- 1440×1000 데스크톱 기준으로 시작 화면과 보고 초안 화면의 정보 배치를 확인했다.

모바일·반응형 화면은 승인 범위가 아니므로 구현·검증 대상에서 제외했다.

## 9. 자동 검증 결과

2026-09-21 전체 재검증에서 다음을 확인했다.

- `pnpm peers check`: 통과
- `pnpm lint`: 통과
- Vitest·React Testing Library: 2개 테스트 파일, 14개 테스트 통과
- TypeScript 검사와 Vite 프로덕션 빌드: 통과
- 설치된 Chrome 기반 Playwright: 대표 흐름·안전 보류 2개 테스트 통과
- Git 참조 무결성과 깨끗한 작업 트리: 확인
- API 호출, 브라우저 저장소, 쿠키, 외부 전송 및 디버그 출력 경로 부재: 확인

주요 테스트 파일은 다음과 같다.

- `frontend/src/App.test.tsx`
- `frontend/src/model.test.ts`
- `frontend/e2e/core-flow.spec.ts`

## 10. 실행과 재검증

PowerShell에서 `frontend/`로 이동한 뒤 실행한다.

```powershell
pnpm install --frozen-lockfile
pnpm dev
```

전체 검증 명령은 다음과 같다.

```powershell
pnpm peers check
pnpm lint
pnpm test
pnpm build
pnpm test:e2e
```

## 11. 이번 단계에서 하지 않은 일

- 실제 백엔드 API 연결
- 실제 지식 검색 또는 자료 반입
- 사용자 상황의 영구 저장과 세션 복구
- 데이터베이스, LLM 및 외부 서비스 연결
- 인증·권한 관리
- 모바일·반응형 화면
- 배포와 공개 접근
- 자동 진단, 운전 지속 여부 판단, 장비 조작 또는 정비 절차 생성

## 12. 후속 단계 인계

- 5단계 백엔드는 화면의 모의 판정을 신뢰하지 않고 모든 관련 요청을 서버에서 다시 검사한다.
- 4단계의 `mockAdapter`는 7단계 통합 전까지 실제 API 클라이언트로 교체하지 않는다.
- 프런트엔드와 백엔드의 상태·오류·허용 행동 계약은 5단계 완료 후 7단계에서 연결한다.
- 실제 자료, 온톨로지·지식그래프 및 데이터베이스 검토는 6단계의 별도 승인 대상이다.

4단계의 실행 가능한 산출물은 `frontend/`에 있고, 이 문서는 해당 구현의 범위와 검증 기록을 제공하는 단계별 문서 색인이다.
