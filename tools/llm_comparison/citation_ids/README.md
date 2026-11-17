# 근거 ID 선택·원문 복사 독립 시험

8-2에서 승인된 가상 자료 평가다. 제품 기능과 연결하지 않는다. [사전 고정 기준](../../../docs/phase-08-llm-interpretation/CITATION_ID_PROTOCOL_2026-10-07.md)을 따른다.

- `build.py`/`fixtures.json`: 기존 선택 3문항·새 유사값 1문항·기존 통합 H 4문항, 정답/고정 prompt/schema/순서.
- `citations.py`: 원문 구간 생성·revision 확인·ID 해석·정확 slice. 원문 공백/Unicode를 정규화하지 않는다.
- `validator.py`: 복사·선택·사실·품질·맥락·포함·문체를 독립 평가한다. 합성 정답의 anchor 검사는 제품용 의미 검증기가 아니다.
- `check_g0.py`: 생성 없는 정답/회귀/예약·미완료 호출/내용 비보관 검사.
- `runtime.py`: 보존된 진단 실행기를 복제한 새 버전. 고정 로컬 자산·loopback·매회 종료·본문 비보관.
- `campaign.py`: 새 manifest·보존 기준·내구성 있는 원장, G0/G1/G2 후 고정 32회 본 시험. 최대36회·자동 재시도0회.

실행은 제공된 Python에 `-X utf8`을 사용한다. 먼저 `build.py`, `check_g0.py`, 이후 `campaign.py freeze --manifest 새경로`, `campaign.py run --manifest 고정경로 --ledger 새경로` 순서다. freeze/run은 기존 파일 덮어쓰기를 거절한다. 모델 생성 시작 후 이 폴더와 사전 기준을 변경하지 않는다.

원문과 gold는 완전 가상 자료다. 생성 답변/인용/수치/lexeme/token 열은 저장하거나 출력하지 않는다. 선택 ID·enum·오류 코드·개수·시간/자원만 남긴다. 형식 강제는 올바른 근거 선택을 보장하지 않는다. 검색어/생성 근거 역할/보고 문장·전체 M/T·제품 적격은 이번 점수 범위 밖이다.
