# Backend

5-1의 데이터·전송 계약, 5-2의 결정론적 R-01 안전·제품 경계 규칙과 5-3의 R-02 상황·세션 규칙을 구현한 Python 백엔드 기반입니다. 실제 HTTP 엔드포인트와 저장소는 아직 없습니다.

## 실행 환경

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

## 구조

```text
src/maintenance_platform/contracts/
├─ base.py       # 공통 엄격 검증과 기본 타입
├─ enums.py      # 승인된 상태·행동·오류 코드
├─ domain.py     # 15개 핵심 업무 객체
└─ transport.py  # 공통 요청·응답·오류 봉투
src/maintenance_platform/rules/
├─ policy.py     # 순수 R-01 안전·범위·금지정보 판정
└─ session.py    # 순수 R-02 완성도·상태·버전·멱등성 계획
tests/           # 환경, 계약 불변조건 및 규칙 테스트
```

계약 계층과 규칙 계층은 FastAPI를 import하지 않습니다. 규칙 판정은 시간·난수·저장소에 의존하지 않으며 입력 원문을 결과에 포함하지 않습니다. R-02는 상태 변경을 직접 적용하지 않고 불변 계획만 반환합니다. HTTP 상태, 시간·식별자 생성과 계획의 원자적 반영은 5-5 API·메모리 저장소 경계의 책임입니다.

## 현재 제외 범위

- K-01 지식 fixture·조회 및 R-03 보고 구성
- FastAPI 애플리케이션과 실제 엔드포인트
- 메모리 세션 저장소
- 프런트엔드 연결, 데이터베이스, 외부 서비스, 인증 및 배포
