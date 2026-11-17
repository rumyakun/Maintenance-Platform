# 기술 비교와 3단계 종합 검토

## 1. 문서 상태

- 단계: 3-5 — 기술 비교와 종합 검토
- 상태: 사용자 승인 완료
- 작성일: 2026-09-17
- 선행 문서: `SYSTEM_BOUNDARIES_AND_RESPONSIBILITIES.md`, `DATA_SCOPE_AND_RETENTION_POLICY.md`, `CORE_DATA_CONTRACTS.md`, `API_ERROR_AND_SAFETY_CONTRACTS.md`
- 구현 여부: 기술 설치, 제품 코드, 데이터베이스, 외부 연동 및 배포는 아직 수행하지 않음

이 문서는 3-1∼3-4의 책임·데이터·API 계약을 구현할 기술 후보를 비교하고, 4단계 프런트엔드와 5단계 백엔드가 시작될 수 있는지 종합 점검한다. 추천은 현재 범위의 최소 구현을 위한 것이며 인증, 실제 자료, 온톨로지, LLM, 공개 배포까지 미리 확정하지 않는다.

## 2. 결론 요약

### 권고 조합

| 영역 | 1차 권고 | 적용 시점 | 상태 |
|---|---|---|---|
| 프런트엔드 | React + TypeScript + Vite | 4단계 | 승인 완료 |
| 화면 상태 | React `useReducer` 기반 명시적 상태 전환 | 4단계 | 승인 완료 |
| 프런트 단위·컴포넌트 테스트 | Vitest + React Testing Library | 4단계 | 승인 완료 |
| 브라우저 흐름 테스트 | Playwright, 완전한 가상자료만 사용 | 4단계 | 승인 완료 |
| API | FastAPI + Pydantic | 5단계 | 승인 완료 |
| 백엔드 구조 | 한 FastAPI 애플리케이션 안의 모듈식 단일 구조 | 5단계 | 승인 완료 |
| T 세션 | 단일 프로세스 메모리 저장소와 만료 작업 | 5단계 검증용 | 승인 완료·운영 전 재검토 |
| 백엔드 테스트 | pytest + FastAPI TestClient/HTTPX | 5단계 | 승인 완료 |
| P 지식자료 | 승인된 가상 fixture의 읽기 전용 어댑터 | 5단계 | 승인 완료 |
| P 영구 저장 | PostgreSQL | 6단계 자료 연결 시 재승인 | 우선 후보 |
| 초기 검색 | 명시적 필터와 결정론적 텍스트 일치 | 5단계 | 승인 완료 |
| 전문검색 | PostgreSQL Full Text Search | 6단계 | 우선 후보 |
| 벡터 검색 | pgvector | 6단계 이후 필요성 검증 시 | 보류 |

### 핵심 판단

1. 현재 제품은 데스크톱 단일 흐름이며 SEO·서버 렌더링·콘텐츠 사이트 기능이 필요하지 않다.
2. T 데이터는 브라우저 실행 메모리와 백엔드 세션 메모리에서만 다뤄야 하므로, 정적 자산 중심 Vite SPA가 Next.js의 서버·클라이언트·캐시 경계를 추가하지 않고 요구를 충족한다.
3. FastAPI와 Pydantic은 요청 모델 검증과 OpenAPI 생성을 지원해 3-3·3-4 계약을 기계적으로 확인하기 좋다.
4. 프로세스 메모리 세션은 다중 worker와 공유되지 않으므로 5단계 로컬·단일 프로세스 검증에만 허용하고 배포 준비 상태로 오해하지 않는다.
5. PostgreSQL과 pgvector는 현재 필요하지 않다. P 실제 자료와 검색 평가 기준이 정해지기 전에 도입하면 저장·검색 범위가 설계보다 앞서간다.

## 3. 평가 기준

후보는 다음 기준으로 비교한다.

| 기준 | 확인 질문 |
|---|---|
| 계약 적합성 | 15개 핵심 객체, 12개 상태, 세 API 경계와 버전·멱등 규칙을 표현할 수 있는가? |
| 데이터 최소화 | T·X 데이터가 URL, 로그, 캐시, 디스크, 테스트 산출물에 남지 않게 할 수 있는가? |
| 안전 결정성 | R-01 우선순위와 허용 상태 전환을 생성 모델 없이 반복 검증할 수 있는가? |
| 테스트 가능성 | 화면, 업무 규칙, API, 세션 만료 및 오류 정제를 자동 검증할 수 있는가? |
| 의존성 최소화 | 현재 필요하지 않은 서버·DB·검색·상태관리 도구를 추가하지 않아도 되는가? |
| 운영 복잡도 | 초기 검증에 필요한 프로세스와 설정이 과도하지 않은가? |
| 확장 가능성 | 이후 P 저장소·검색·인증을 경계 뒤에서 교체할 수 있는가? |
| 기술 종속성 | 업무 계약이 프레임워크 고유 형식으로 변질되지 않는가? |

성능 수치 자체는 현재 비교의 우선순위가 아니다. 실제 자료 규모, 동시 사용자 및 배포 목표가 정해지지 않았기 때문이다.

## 4. 프런트엔드 후보 비교

| 항목 | React + TypeScript + Vite | Next.js + TypeScript | 현재 판단 |
|---|---|---|---|
| 7개 화면의 대화형 흐름 | 클라이언트 상태로 직접 구현 | Client Component로 구현 가능 | 둘 다 가능 |
| SEO·SSR | 별도 구성이 필요하지만 현재 불필요 | 기본 제공 범위가 넓음 | Next.js 장점이 현재 필요 없음 |
| T 데이터 메모리 한정 | SPA 실행 메모리로 경계가 단순 | Server/Client Component, RSC payload, prefetch·cache 경계를 추가 점검해야 함 | Vite 우세 |
| 별도 FastAPI와 결합 | 정적 UI와 API 경계가 명확 | 외부 API 또는 BFF 중 하나를 선택해야 함 | Vite 우세 |
| 라우팅 | 내부 SC 상태로 충분, 추가 router 불필요 | 파일 라우팅 내장 | 현재는 동률 |
| 단위 테스트 | Vitest와 동일 도구 계열 | Vitest 가능하나 async Server Component는 E2E 권고 | Vite 우세 |
| 빌드·운영 | 정적 자산 산출 가능 | Next 서버 또는 정적 내보내기 결정 필요 | Vite 우세 |
| 향후 공개 콘텐츠 | 별도 설계 필요 | 강점 | 현재 범위 밖 |

### 권고

- 4단계는 React + TypeScript + Vite로 시작한다.
- SC-01∼SC-07은 URL 경로가 아니라 통제된 `screen_code`와 reducer 상태로 전환한다.
- 상황 원문, 질문, 요약 및 보고 초안은 React 실행 메모리에만 두고 브라우저 저장소와 URL에 넣지 않는다.
- 외부 상태관리 라이브러리, 라우터, 데이터 캐시 라이브러리는 초기 범위에 추가하지 않는다.
- 정적 레이아웃과 디자인 토큰은 일반 컴포넌트로, 대화형 흐름은 타입이 있는 reducer로 구성한다.
- Next.js는 향후 서버 렌더링·BFF·공개 콘텐츠 요구가 생길 때 다시 비교한다.

### 판단 근거와 주의점

- Vite 공식 문서는 개발 서버와 최적화된 정적 자산 빌드를 핵심 범위로 설명하고 React·TypeScript 템플릿을 제공한다.
- Next.js는 기본적으로 Server Component와 Client Component 경계를 사용하고 이후 탐색에서 RSC payload를 미리 가져오고 캐시할 수 있다. 이 기능을 안전하게 통제할 수는 있지만 현재 T 데이터 흐름에는 불필요한 검토 표면이다.
- Next.js의 공식 Vitest 가이드는 동기 Server/Client Component 테스트는 가능하지만 async Server Component는 현재 E2E 테스트를 권고한다.

## 5. 프런트엔드 상태와 API 호출

### 상태 모델

- `useReducer`의 상태는 `screen_code`, `state_code`, 계약 객체 참조, 입력 draft 및 허용 행동으로 구성한다.
- reducer action은 3-4 `operation`·`allowed_actions`와 이름을 맞추되 네트워크 결과를 임의로 재해석하지 않는다.
- 불가능한 상태 조합은 TypeScript 구분 유니온과 단위 테스트로 차단한다.
- reducer는 진단, 안전 판단 또는 검색 결과를 생성하지 않고 서버·모의 어댑터의 통제된 결과만 반영한다.

### 초기 호출 방식

- 4단계에는 실제 API를 연결하지 않고 승인된 완전 가상 응답 어댑터를 사용한다.
- 7단계 통합 시 기본 브라우저 `fetch`를 감싼 작은 API 클라이언트를 사용한다.
- 클라이언트는 자동 재요청·응답 캐시를 제공하는 데이터 라이브러리를 초기에는 사용하지 않는다. 멱등 재시도 방식을 명시적으로 확인하기 위해서다.
- T 요청과 응답을 개발자 콘솔, 네트워크 디버그 저장 파일 또는 오류 리포터로 복제하지 않는다.

## 6. API·업무 규칙 후보 비교

| 항목 | FastAPI + Pydantic | Next.js Route Handler/Server Action | 경량 Python API를 수동 조합 | 현재 판단 |
|---|---|---|---|---|
| OpenAPI·JSON Schema | 자동 생성 지원 | 별도 계약 도구 필요 | 별도 도구 필요 | FastAPI 우세 |
| Pydantic 객체 검증 | 직접 지원 | TypeScript 런타임 검증 별도 필요 | 선택한 라이브러리에 따라 다름 | FastAPI 우세 |
| R-01∼R-03 Python 모듈 분리 | 자연스러움 | UI 프레임워크 서버 기능에 결합 | 가능 | FastAPI 우세 |
| API 테스트 | TestClient/HTTPX와 pytest | JS 테스트 조합 필요 | 별도 조합 | FastAPI 우세 |
| 프런트와 언어 통일 | 불가 | 가능 | 불가 | Next.js 우세지만 우선순위 낮음 |
| 안전 오류 정제 | 사용자 정의 handler 필요 | 사용자 정의 처리 필요 | 사용자 정의 처리 필요 | 모두 구현 필요 |
| 초기 복잡도 | 두 런타임 관리 | 한 런타임 가능 | 계약 도구를 직접 조합 | FastAPI 수용 가능 |

### 권고

- 5단계 API는 FastAPI와 Pydantic을 사용한다.
- A-01, R-01, R-02, K-01, R-03 및 S-01을 독립 서비스로 나누지 않고 한 애플리케이션 안의 모듈 경계로 유지한다.
- FastAPI route는 3-4의 세 논리 엔드포인트만 얇게 연결하고 상태 전환·안전 판정은 프레임워크 밖 순수 업무 모듈에 둔다.
- OpenAPI는 전송 계약의 기계 판독 기준으로 사용하되 3-3 의미 계약과 3-4 상태 규칙을 대체하지 않는다.
- 7단계 통합 전 OpenAPI에서 TypeScript API 타입을 생성하는 절차를 확정한다. 생성된 타입은 수동 편집하지 않는다.

### Pydantic 오류 정제 필수 조건

Pydantic 공식 문서의 `ValidationError` 예시는 거부된 `input_value`를 포함한다. 따라서 기본 검증 오류를 그대로 응답·로그에 보내면 3-2·3-4 정책과 충돌할 수 있다.

- FastAPI 기본 422 응답을 그대로 사용하지 않고 안전 오류 변환기를 둔다.
- 오류 위치는 승인된 필드 키로, 문제는 일반화된 코드로만 반환한다.
- `input`, `input_value`, 원문 메시지 및 모델 표현을 응답과 지속 로그에서 제거한다.
- 예외 handler 자체도 사용자 본문을 로깅하지 않는지 가상 금지정보 사례로 검증한다.

## 7. T 세션 저장 후보 비교

| 항목 | 프로세스 메모리 | Redis 무영속 구성 | PostgreSQL 세션 테이블 |
|---|---|---|---|
| 재시작 후 복구 없음 | 자연스럽게 충족 | 무영속·복제·백업 설정 검증 필요 | 별도 삭제로 구현해야 함 |
| 60분·24시간 만료 | 애플리케이션 만료 작업 필요 | TTL 지원 가능 | 만료 작업 필요 |
| 단일 프로세스 | 적합 | 과도함 | 과도함 |
| 다중 worker·인스턴스 | 공유 불가 | 공유 가능 | 공유 가능 |
| 디스크 복제 위험 | 낮음 | RDB/AOF 설정 오류 위험 | 기본적으로 지속 저장 |
| 운영 의존성 | 없음 | Redis 운영 필요 | DB 운영 필요 |
| 현재 적합성 | 가장 높음 | 배포 전 후보 | 정책상 부적합 |

### 권고

- 5단계의 로컬·계약 검증은 단일 FastAPI 프로세스와 프로세스 메모리 `SessionStore`로 제한한다.
- `SessionStore` 인터페이스 뒤에 세션, `request_id` 지문, 완료 결과 및 만료 시각을 둔다.
- 명시적 종료, 60분 유휴 만료, 24시간 절대 만료 및 애플리케이션 종료 시 전체 폐기를 테스트한다.
- 다중 worker, 수평 확장, 무중단 재시작을 지원한다고 표현하지 않는다.
- 배포 전에 공유 세션이 필요하면 Redis 무영속 구성 등을 별도 승인하고 RDB, AOF, 복제, 백업, 관리 도구가 T 데이터를 남기지 않는지 검증한다.

FastAPI 공식 문서는 여러 worker가 별도 프로세스와 PID로 실행된다고 설명한다. 여기서 프로세스 메모리 세션은 worker 사이에 공유되지 않는다고 추론할 수 있으므로 초기 구성은 단일 worker로 고정한다.

## 8. P 지식 저장 후보 비교

| 항목 | 버전 관리 가상 fixture | PostgreSQL | 문서·그래프 전용 저장소 |
|---|---|---|---|
| 5단계 결정론적 검증 | 충분 | 과도함 | 과도함 |
| 실제 자료 등록·철회 | 수동·제한적 | 관계·버전·상태 관리에 적합 | 별도 모델 필요 |
| 출처·검토 관계 | 작은 표본은 가능 | 관계형 제약으로 표현 가능 | 도구별 차이 큼 |
| 변경 이력·동시성 | Git 기록 수준 | 트랜잭션·제약 사용 가능 | 도구별 차이 큼 |
| 검색 확장 | 작은 표본만 가능 | 전문검색과 확장 사용 가능 | 제품별 기능에 종속 |
| 현재 적합성 | 가장 높음 | 6단계 우선 후보 | 보류 |

### 권고

- 5단계에는 완전한 가상 `SourceRecord`, `KnowledgeRecord`, `ReviewRecord` fixture만 읽기 전용으로 사용한다.
- fixture는 실제 세션에서 캡처하거나 실제 문서를 변환하지 않고 처음부터 가상으로 작성한다.
- 저장소 접근은 `KnowledgeRepository` 인터페이스 뒤에 두어 이후 PostgreSQL 어댑터로 바꿀 수 있게 한다.
- 실제 PostgreSQL 스키마, 마이그레이션, ORM 및 연결 풀은 6단계 자료 범위 승인 전에는 추가하지 않는다.

PostgreSQL은 관계형 필드와 제한된 `jsonb`를 함께 사용할 수 있고, `jsonb`는 처리와 색인을 지원한다. 다만 핵심 식별자·버전·상태·참조는 관계형 제약으로 두고 가변 적용조건만 제한적으로 `jsonb` 후보로 삼는다.

## 9. 검색 후보 비교

| 방식 | 장점 | 위험·한계 | 결정 |
|---|---|---|---|
| 명시적 코드·필터 일치 | 결정론적, 설명 가능, 가상 표본에 충분 | 표현 변형 대응이 제한적 | 5단계 권고 |
| PostgreSQL Full Text Search | 색인, 질의 파싱, 순위 기능 제공 | 언어·사전·순위 평가 필요 | 6단계 우선 후보 |
| pgvector exact search | 벡터 거리 기반 유사도 | 임베딩 생성·평가·보존 승인 필요 | 보류 |
| pgvector approximate index | 대규모에서 속도·회수율 조정 가능 | recall 손실과 튜닝 부담 | 현재 불필요 |
| 외부 검색·LLM | 표현 확장 가능 | 외부 전송, 비결정성, 출처·범위 위험 | 승인 전 금지 |

### 권고

- 5단계는 장비·현상·자료 유형·검토 상태·적용조건 코드의 결정론적 필터만 구현한다.
- 결과 순서는 진단 가능성 순위가 아니라 통제된 관련성·자료 유형·안정된 식별자 순서로 만든다.
- 6단계에 실제 역량질문과 P 자료 표본이 생기면 PostgreSQL 전문검색을 먼저 비교한다.
- pgvector는 의미 검색이 키워드 검색보다 유의미하게 개선된다는 평가와 임베딩 생성·보존 승인이 있을 때만 검토한다.
- pgvector 공식 문서상 approximate index는 속도와 recall을 교환하므로 안전 관련 결과에 도입하려면 누락·순위 변동 검증이 별도로 필요하다.

## 10. 테스트 도구와 검증 층

| 층 | 도구 후보 | 검증 범위 |
|---|---|---|
| TypeScript 정적 검사 | TypeScript compiler | 상태·행동·화면·객체 타입 |
| 프런트 단위·컴포넌트 | Vitest + React Testing Library | reducer, 조건부 문구, 허용 행동, 접근 가능한 요소 |
| 브라우저 흐름 | Playwright | 7개 화면, 12개 상태, 수정·복귀·안전 보류 |
| Python 단위 | pytest | R-01 우선순위, R-02 상태 전환, 무효화, 만료 |
| API 계약 | pytest + FastAPI TestClient/HTTPX | 상태 코드, 오류 정제, no-store, 멱등 재시도 |
| 계약 교차 | OpenAPI snapshot·가상 사례 | 3-3 모델과 TypeScript 전송 타입 일치 |

### 최소 필수 사례

- 3-4의 14개 검증 사례를 백엔드 parameterized test로 변환한다.
- B-01 > B-02 > B-03 우선순위를 모든 복합 입력 조합에서 확인한다.
- Pydantic 오류 응답·로그에 거부 입력값이 없는지 확인한다.
- 같은 `request_id` 재시도와 다른 본문 재사용 충돌을 확인한다.
- 60분 유휴·24시간 절대 만료는 실제 대기 없이 주입 가능한 시계로 테스트한다.
- Playwright trace·스크린샷·영상에는 완전한 가상 자료만 사용하고 기본 저장 여부를 명시적으로 정한다.
- 실제 세션의 네트워크 기록과 화면 캡처를 회귀 fixture로 만들지 않는다.

Vitest는 Vite 기반 테스트 프레임워크이고, Playwright는 Chromium·WebKit·Firefox에서 격리·병렬 실행을 지원한다. pytest는 fixture와 parameterization을 제공하며 FastAPI는 TestClient를 통해 pytest에서 직접 API를 검증할 수 있다.

## 11. 권고 구현 구조

이 구조는 승인 후 4·5단계에서 생성할 후보이며 이번 단계에서는 만들지 않는다.

```text
frontend/
├─ src/
│  ├─ app/               # 화면 조합과 최상위 reducer
│  ├─ screens/           # SC-01∼SC-07
│  ├─ components/        # 공통 표시·입력·상태 구성요소
│  ├─ contracts/         # 화면용 TypeScript 계약과 상태 코드
│  ├─ adapters/          # 4단계 mock, 이후 API client
│  └─ test-fixtures/     # 완전한 가상 자료
└─ tests/                # 단위·컴포넌트·E2E

backend/
├─ app/
│  ├─ api/               # 세 논리 엔드포인트와 안전 오류 변환
│  ├─ contracts/         # Pydantic 요청·응답·업무 객체
│  ├─ rules/             # R-01, R-02, R-03 결정론적 규칙
│  ├─ services/          # A-01 흐름 조정과 K-01
│  ├─ repositories/      # SessionStore, KnowledgeRepository 경계
│  └─ main.py
└─ tests/                # 단위·API·계약 사례
```

### 구조 제한

- 논리 구성요소별 마이크로서비스를 만들지 않는다.
- 프런트엔드가 지식 fixture나 저장소를 직접 읽지 않는다.
- route handler 안에 안전 규칙·검색·보고 조합을 한꺼번에 구현하지 않는다.
- 계약 모델을 ORM 모델이나 화면 상태 모델과 동일 객체로 강제하지 않는다.
- 테스트 fixture를 제품 자료 저장소처럼 노출하지 않는다.

## 12. 3-1∼3-4 종합 일관성 점검

| 기준 | 점검 결과 | 남은 조건 |
|---|---|---|
| 3-1 책임 경계 | UI, 요청 조정, 규칙, 조회, 초안, 저장 경계를 모듈로 매핑 가능 | 물리적 서비스 분리는 하지 않음 |
| R-01 서버 우선 | FastAPI의 첫 업무 의존성·서비스 호출로 적용 가능 | 화면 사전 검사와 공통 가상 사례 필요 |
| 3-2 T 비영구 저장 | React 메모리 + 단일 프로세스 SessionStore로 검증 가능 | 다중 worker·배포 전 공유 세션 재설계 필요 |
| 3-2 X 차단 | 요청 전처리와 안전 오류 변환 위치가 있음 | 자동 탐지의 범위·오탐 기준은 5단계에서 사례화 |
| 3-3 15개 객체 | TypeScript 화면 모델과 Pydantic API 모델로 표현 가능 | wire projection과 의미 모델을 분리 |
| P→T 역참조 금지 | fixture·향후 DB repository 반환형으로 차단 가능 | 저장소 테스트 필요 |
| 3-4 세 API 경계 | FastAPI POST endpoint로 직접 매핑 가능 | 실제 경로 코드는 5단계 승인 후 생성 |
| 상태·버전 선행조건 | reducer와 업무 서비스 양쪽에서 표현 가능 | 서버 결과가 항상 권위 있음 |
| 멱등성 | 세션 메모리 request cache로 검증 가능 | 프로세스 재시작 후 보장하지 않음 |
| 캐시·로그 금지 | 명시적 response header·오류 변환 테스트 가능 | 프록시·CDN 검증은 9단계(작성 당시 8단계, 2026-10-02 번호 조정) |
| E-03·E-04·E-05 | repository·service·API 오류 계층으로 분리 가능 | 실제 외부 원문 접근은 미연결 |
| 진단·조작 제외 | 모델·연산·허용 행동에 해당 필드가 없음 | 회귀 금지어·상태 테스트 유지 |

### 발견한 충돌

현재 승인 문서 사이에 구현을 막는 직접 충돌은 발견되지 않았다.

### 구현 전 주의가 필요한 간극

1. 프로세스 메모리 세션은 다중 worker와 함께 사용할 수 없다.
2. Pydantic 기본 오류에는 거부된 값이 포함될 수 있어 그대로 노출할 수 없다.
3. 프런트엔드와 FastAPI의 실제 동일 출처·CORS·프록시 방식은 배포 범위가 정해질 때 결정해야 한다.
4. OpenAPI에서 TypeScript 타입을 생성할 도구와 버전 고정 방식은 5단계·7단계에서 확정해야 한다.
5. 금지 정보 자동 탐지는 완전하지 않으므로 사용자 안내와 결정론적 형식 검사를 함께 사용해야 한다.
6. 실제 근거자료와 원문 접근이 없으므로 현재 E-04는 가상 repository 상태로만 검증한다.

## 13. 단계별 의존성 도입 순서

### 4단계 — 프런트엔드 기초 구현

도입 후보:

- React, TypeScript, Vite
- Vitest, React Testing Library
- Playwright

도입하지 않음:

- 실제 API client 생성기
- 전역 상태관리·데이터 캐시 라이브러리
- 인증, 분석, 오류 추적, 세션 재생 SDK
- 데이터베이스·LLM·벡터 검색 클라이언트

### 5단계 — 백엔드와 결정론적 규칙

도입 후보:

- FastAPI, Pydantic
- Uvicorn 단일 worker 실행
- pytest, HTTPX/TestClient

도입하지 않음:

- PostgreSQL·ORM·마이그레이션 도구
- Redis·메시지 큐·백그라운드 worker
- pgvector·임베딩 모델·LLM SDK
- 인증·관측·외부 오류수집 SDK

### 6단계 이후

- P 실제 자료 범위 승인 후 PostgreSQL과 전문검색 재검토
- 역량질문과 평가 집합 승인 후에만 pgvector 필요성 검토
- 인증·공유 세션·배포 기술은 각각 관련 단계에서 별도 승인

정확한 패키지 버전과 런타임 버전은 각 구현 단계 시작 시 공식 지원 범위를 다시 확인해 lockfile로 고정한다. 3-5 문서에는 시간이 지나면 낡을 수 있는 버전 번호를 설계 결정으로 고정하지 않는다.

## 14. 구현 준비 판정

### 4단계 준비 상태

**조건부 준비 완료**

- 7개 화면, 문구, 상태·예외 및 저충실도 배치가 승인됐다.
- 모의 데이터 경계와 데스크톱 범위가 명확하다.
- React·TypeScript·Vite 후보가 현재 요구를 충족한다.
- 사용자 승인 후 프런트엔드 구조와 의존성을 생성할 수 있다.

### 5단계 준비 상태

**설계 준비 완료, 구현 승인은 아직 아님**

- 데이터 객체와 API·오류·안전 계약은 정의됐다.
- FastAPI·Pydantic과 단일 프로세스 세션으로 계약 검증이 가능하다.
- 5단계는 4단계 화면 검토 후 별도 승인 지점을 따른다.

### 6·당시 8단계 준비 상태(배포는 현재 9단계)

**미준비·보류**

- 실제 자료, 전문가 검토 책임, 검색 평가 집합, 배포 대상, 동시 사용자 및 운영 책임이 정해지지 않았다.
- PostgreSQL, Redis, pgvector, 인증 및 배포는 지금 설치하거나 연결하지 않는다.

## 15. 승인된 결정

### D-018 — 초기 구현 스택과 모듈식 단일 구조

- 프런트엔드는 React + TypeScript + Vite를 사용한다.
- 백엔드는 FastAPI + Pydantic을 사용한다.
- 백엔드 논리 구성요소는 한 애플리케이션 안의 모듈로 유지한다.
- Vitest·React Testing Library·Playwright와 pytest·TestClient를 검증 도구로 사용한다.

### D-019 — 초기 저장·검색 최소화

- T 세션은 5단계에서 단일 프로세스 메모리로만 처리한다.
- P 지식은 승인된 완전 가상 fixture의 읽기 전용 어댑터로 검증한다.
- PostgreSQL은 6단계 우선 후보로 유지하고 Redis·pgvector·LLM은 별도 필요성과 데이터 범위 승인 전까지 도입하지 않는다.

## 16. 공식 문서 근거

확인일: 2026-09-17

- [Vite Getting Started](https://vite.dev/guide/): 개발 서버, 정적 빌드 및 React·TypeScript 템플릿
- [React TypeScript guide](https://react.dev/learn/typescript): 컴포넌트·상태·reducer 타입 표현
- [Next.js Server and Client Components](https://nextjs.org/docs/app/getting-started/server-and-client-components): 서버·클라이언트 경계와 RSC 탐색 동작
- [Next.js Vitest guide](https://nextjs.org/docs/app/guides/testing/vitest): Vitest 설정과 async Server Component 테스트 제한
- [Next.js data security guide](https://nextjs.org/docs/app/guides/data-security): 최소 DTO, 클라이언트 경계 및 입력 검증 원칙
- [FastAPI features](https://fastapi.tiangolo.com/features/): OpenAPI, JSON Schema와 Pydantic 검증
- [FastAPI testing](https://fastapi.tiangolo.com/tutorial/testing/): pytest와 TestClient/HTTPX 조합
- [FastAPI worker deployment](https://fastapi.tiangolo.com/deployment/server-workers/): 다중 worker 프로세스 구조
- [Pydantic models](https://pydantic.dev/docs/validation/latest/concepts/models/): 모델 검증·JSON Schema 및 검증 오류 특성
- [Redis persistence](https://redis.io/docs/latest/operate/oss_and_stack/management/persistence/): RDB, AOF와 무영속 선택지
- [PostgreSQL full text search](https://www.postgresql.org/docs/current/textsearch.html): 전문검색·색인·순위 기능
- [PostgreSQL JSON types](https://www.postgresql.org/docs/current/datatype-json.html): `jsonb` 처리·색인과 설계 고려사항
- [pgvector](https://github.com/pgvector/pgvector): exact·approximate 벡터 검색과 recall·속도 절충
- [Vitest guide](https://vitest.dev/guide/): Vite 기반 단위 테스트
- [Playwright introduction](https://playwright.dev/docs/intro): 브라우저 E2E, 격리·병렬 실행과 지원 브라우저
- [pytest documentation](https://docs.pytest.org/en/stable/): fixture, parameterization과 기능 테스트

이 비교는 공식 문서의 기능을 현재 프로젝트 계약에 적용한 설계 판단이다. 특정 기술의 보안·적합성을 공식 문서가 보증한다는 뜻은 아니다.

## 17. 3-5 완료 판단 기준

- [x] 프런트엔드, API, 세션, P 저장, 검색 및 테스트 후보를 비교했다.
- [x] 각 후보를 데이터 최소화·안전 결정성·테스트 가능성·운영 복잡도로 평가했다.
- [x] 4단계와 5단계에 필요한 최소 기술·의존성 후보를 제안했다.
- [x] PostgreSQL, Redis, pgvector, LLM, 인증 및 배포의 보류 경계를 명시했다.
- [x] 3-1∼3-4 책임·데이터·객체·상태·오류 계약의 일관성을 점검했다.
- [x] 직접 충돌은 없고 구현 전 주의할 간극 6개를 기록했다.
- [x] 4단계 조건부 준비, 5단계 설계 준비, 6·당시 8단계(현재 9단계 배포) 보류 상태를 구분했다.
- [x] 실제 기술 설치, 제품 코드, 데이터베이스 및 외부 연동을 수행하지 않았다.

사용자가 3-5와 D-018·D-019를 승인해 3단계 설계를 완료했다. `main` 병합과 4단계 구현은 각각 별도의 검토·승인 지점으로 유지한다.
