# 6-4 로컬 저장·검색 연결

작성일: 2026-09-29  
상태: **가상 카탈로그의 로컬 저장·검색 연결 완료 — 실제 자료 연결 보류**

## 목적과 선택

6-3의 실제 자료 5건·근거 카드 5개는 여전히 내부 초안이다. 독립·전문가 검토 방식과 자료별 이용 권리 판단이 비어 있어 제품 검색에 넣을 수 없다. 따라서 6-4에서 실제 자료를 승인된 지식처럼 등록하지 않고, 5단계에서 승인된 완전 가상 fixture 2건을 **로컬 SQLite 파일에 한 번 생성**해 기존 K-01 결정론적 검색에 연결했다.

| 후보 | 이번 판단 |
|---|---|
| 기존 메모리 fixture | 데이터베이스 연결·재시작 후 카탈로그 읽기를 검증할 수 없다. 기본 실행 경로로는 유지한다. |
| SQLite 로컬 파일 | 현재 2건의 고정 가상 자료와 단일 프로세스 개발 환경에서 저장·조회 경계를 실제로 검증할 수 있다. Python 표준 라이브러리 외 의존성이 없고 파일을 읽기 전용으로 열 수 있어 **이번 6-4 구현에 선택**했다. |
| PostgreSQL·전문검색 | 다중 사용자 운영, 실제 검토 자료의 수명주기 관리, 검색 규모·성능 평가가 가능해질 때 우선 재검토한다. 지금 설치·운영하거나 한국어 검색 품질을 검증했다고 주장하지 않는다. |

이 선택은 운영 데이터베이스 확정이 아니다. 통제어휘·일반화 질의어 기반 K-01 검색을 그대로 사용하며 SQLite FTS, 임베딩, pgvector, LLM 또는 온톨로지 추론을 추가하지 않는다.

## 구현 경계

- `create_synthetic_catalog(path)`는 새 파일에 고정 가상 fixture와 카탈로그 버전을 기록한다. 기존 파일은 덮어쓰지 않는다.
- `SqliteSyntheticKnowledgeRepository`는 기존 `KnowledgeRepository` 읽기 계약의 `catalog_version`, `list_active()`를 구현한다. 실행 중 SQLite 연결은 읽기 전용이며 쓰기 API가 없다.
- 테이블은 `catalog_meta`와 `synthetic_knowledge` 두 개다. 출처·근거 구간·검토 기록·세션·사용자 상황 테이블을 만들지 않는다. 원문과 6-3 카드 문안도 저장하지 않는다.
- 서버는 `MAINTENANCE_SYNTHETIC_CATALOG_DB`를 설정한 경우에만 이 어댑터를 사용한다. 설정하지 않으면 기존 메모리 fixture를 유지한다. 잘못된 경로나 카탈로그 버전은 시작 시 실패한다.
- 검색의 장비·유형·현상·맥락·질의어 필터, 안정적 순서, E-03 근거 없음, 카탈로그 버전 충돌은 기존 K-01 계약을 따른다. API의 지식 상세와 보고 참조도 계속 `synthetic_only`로 표시한다.

개발 환경에서 백엔드 패키지를 설치한 뒤 한 번만 생성할 수 있다.

```powershell
cd backend
.\.venv\Scripts\python.exe -m maintenance_platform.knowledge.create_catalog .\local-catalog.sqlite3
$env:MAINTENANCE_SYNTHETIC_CATALOG_DB = (Resolve-Path .\local-catalog.sqlite3).Path
.\.venv\Scripts\python.exe -m uvicorn maintenance_platform.app:app --app-dir src --host 127.0.0.1 --port 8000
```

`.sqlite3` 파일은 Git에서 제외한다. 기존 파일을 바꾸려면 명시적으로 별도 새 파일을 생성하고 서버를 재시작해야 한다. 이것은 사용자 상황의 영속 저장 절차가 아니다.

## 확인과 남은 일

새 카탈로그와 기존 fixture의 검색 결과가 같고, 근거 없음·버전 충돌·읽기 전용·기존 파일 덮어쓰기 거부·변조된 카탈로그 시작 실패·API 검색 연결을 자동 검증했다. 전체 백엔드 pytest **189개 통과**, 기존 라이브러리 경고 2건 유지. Python 컴파일과 Git 공백 오류 검사도 통과했다. 실제 자료 5건을 등록하거나 `expert_reviewed`로 승격시키는 경로는 없다.

실제 자료를 다루는 저장 구조에는 [6-2 모델](./MINIMUM_KNOWLEDGE_MODEL.md)의 출처별 비식별 표시, 주장별 원문 구간·복수 근거, 배제된 가설의 극성, 관계별 승인, 권리·접근·철회 상태가 필요하다. [후속 검토·권리 확인 자리표](./REVIEW_AND_RIGHTS_PLACEHOLDERS.md)가 비어 있는 동안 이 자료의 사용자 검색·보고 노출은 0건으로 유지한다. 실제 지식 수집·승인 흐름과 운영 DB 채택은 별도 결정이 필요하다. 이후 사용자 요청으로 수행한 6-5 결과는 [품질·검색 평가 기록](./QUALITY_AND_SEARCH_EVALUATION.md)에 남겼다.
