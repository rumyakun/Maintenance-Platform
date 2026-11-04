# 전환 6 평가 준비 자산 v1

현재 제품 `634ad0c`의 보고·선택적 검색 역할에 대한 에이전트 작성 가상 자료다. 실제 모델 출력은 사용하지 않았다. 구현을 알고 작성했으므로 독립/맹검 평가 자료라고 주장하지 않는다. **정답·판정 기준의 사람 검토는 대기 중이며 승인된 새 호출은 0회다.** 자동 진단 또는 조작 지시를 제공하지 않는다.

| 자료 | 범위 |
|---|---|
| report-cases.json | R12: RP 12구역·정보 성격/상태·계측·상충/보류·선택·재검토의 기대 결과 |
| search-cases.json | S24: 보고 중12/독립12, 원문 의미의 필수/추가 허용/금지 후보·인용/위치 |
| pilot-cases.json | P4: 사전 계약/설정/기록 점검. 본 평가에 합산하지 않음 |
| lifecycle-cases.json | L12×2: 실패·보류·유실·취소/종료/만료·카탈로그 변경. 실제 runtime 4종×2는 미실행 |
| paired-tasks.json | U8×2: S의 같은 질문을 재사용한 일반/보조 검색 비교. 별도 독립 문항으로 더하지 않음 |
| criteria.json | 분모·반복·판정 기준·호출/시간 제안·미승인/검토 상태 |

사람이 읽는 자료는 [검색/실패/비교 검토표](../../docs/report-workflow/evaluation-v1/preparation-r2/HUMAN_REVIEW.md), [전체 보고 입력 검토표](../../docs/report-workflow/evaluation-v1/REPORT_REVIEW.md), [판정·실행 규약](../../docs/report-workflow/evaluation-v1/PROTOCOL.md)을 따른다. 결과와 한계는 [준비 결과](../../docs/report-workflow/evaluation-v1/PREPARATION_RESULTS.md)에 있다.

실제 모델을 열거나 부르는 실행기는 포함하지 않는다. `scoring.py`는 제공된 제어 입력/결과를 대조하고, `prepare.py`는 구조·규칙/계약 한계·보고 서비스 제어 검사를 수행한다. 출력 지시 문자열을 실행하지 않는다. `review_reports.py`는 전체 보고 입력을 한국어로 펼친다. 모든 새 파일은 기존 파일을 자동 덮어쓰지 않는다.

```powershell
# 저장소 루트
backend/.venv/Scripts/python.exe -m pytest -q backend/tests/test_report_evaluation_preparation.py
backend/.venv/Scripts/python.exe tools/report_evaluation_v1/verify.py
```

초기 작성 명령 `author.py`는 여섯 JSON을 새로 만들 때만 사용한다. 새 준비 snapshot은 `prepare.py --revision N`으로 다른 경로에 만들고, 존재하는 검토표·audit·manifest는 보존한다. 현재 최종 준비 snapshot은 revision 2다. 최초 revision 1은 준비 도구의 초기 점검 이력이며 현재 실행 대상으로 사용하지 않는다. 자료·정답은 두 snapshot 사이에 변경하지 않았다. 새 정답/기준 변경은 사람의 근거를 기록한 별도 버전으로 고정한다.

무호출 제어 검사·모의 결과를 실제 모델 성능·실제 사용자 효과로 계산하지 않는다. 미실행·미측정은 품질/시간 `null`로 남긴다. 향후 호출 제안100회는 기존 잔여1회나 예전240회 제안의 사용 승인이 아니다. 전환 7의 범위/호출 승인을 받기 전에는 실행하지 않는다.
