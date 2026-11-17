# 8-5 평가 준비 도구

2026-10-12 권한 오류로 중단된 작업을 재개했다. 제품 기능을 변경하지 않고, 모델 호출 없는 자료·정답·채점·seed/원장 검사부터 복구한 상태다. **실제 평가 실행기 전체와 브라우저 평가는 아직 완료되지 않았으며 모델 품질 합격을 주장하지 않는다.**

## 파일과 역할

- `cases-intake.json`, `cases-direct.json`, `cases-summary.json`: M 60문항. 유형별 10개·진입점별 20개. 필수/허용 쌍과 원문 구간·후보 기대값을 포함한다.
- `pilots.json`: M과 성적을 섞지 않는 사전 점검 12문항. 이전 명시 미확인 회귀는 이 자료에만 포함한다.
- `dataset.json`: 자료 버전·seed·검토 상태. 정답의 사람 검토는 `pending`이다.
- `scenarios.json`: T24/E6의 반복·실제/모의 구분과 화면 행동 후보. 세부 실행 구현/검증은 별도다.
- `prepare_assets.py`: 실제 출력 이전의 가상 정답을 작성한다. 제품 infer/모델 출력에서 정답을 만들지 않는다. 실제 평가 시작 후 실행하거나 정답을 변경하지 않는다.
- `scorer.py`: 모델 원선택과 서버 초안을 메모리에서 별도 채점한다. 필요한 쌍을 모델이 놓쳐도 서버 보완이 모델 점수를 높이지 않는다. 서버의 출력 거절은 원선택 JSON 형식 실패와 구분한다. 미실행 분모·빈 선택·중복 회차를 숨기지 않는다.
- `runtime_probe.py`: 제품 코드를 변경하지 않는 시험용 seed 경계와 원자적 호출 원장. 기존 단일 GPU gate·오프라인 실행·proxy/redirect 차단·한도·종료를 상속한다. 중단 시 호출 예약과 runtime 80초 보수적 예약을 유지하며, 완료된 실제 시간으로만 대체한다. 실제 GPU에서의 검증은 미실행이다.
- `prepare.py`: 자료·정책·제어 입력·근접 중복·고정 자산을 읽고 준비 manifest와 사람 검토본을 만든다. D-061의 `energy_policy`에서 전력/에너지를 선택적 참고값으로 표시하며 실행·합격·중단에 영향을 주지 않는다. 모델 프로세스나 생성 POST를 시작하지 않는다. 기존 manifest가 있으면 덮어쓰지 않는다.
- `../../backend/tests/test_phase85_preparation.py`: 독립 정답의 오류 검출·분모·seed·원장/중단과 T18×2의 **백엔드 범위** 검사. 실제 GPU·Chrome 결과로 계산하지 않는다.

## 재현

프로젝트 루트에서 기존 backend 가상환경을 사용한다. 새 패키지를 설치할 필요가 없다.

```powershell
& 'backend/.venv/Scripts/python.exe' -B -m pytest backend/tests/test_phase85_preparation.py backend/tests/test_interpretation.py backend/tests/test_interpretation_runtime.py backend/tests/test_phase84_search_source.py -q -p no:cacheprovider -o pythonpath=backend/src
& 'backend/.venv/Scripts/python.exe' -B tools/phase85_evaluation/prepare.py --name phase85-YYYYMMDD-preparation-vN
```

`--name`에는 실제 날짜와 새 버전을 넣는다. 첫 모델 출력 이후에는 자료 작성기를 재실행하지 않는다. 준비 snapshot은 실행 승인 또는 최종 평가 manifest가 아니다. 과거 원장과 잔여 1회는 새 평가에 합치지 않는다.

## 남은 실행 조건

M-008/M-016의 부정·가정 상태 기대와 기존 규칙의 차이, 근접 문항 M-012/M-014, 검색 문항의 의미 다양성 및 모든 가상 정답을 사람이 검토해야 한다. 정답·남은 필수 준비를 확인한 후 최종 자산을 고정한다.

전력/에너지는 D-061에 따라 선택적 참고 지표다. 초기2kWh는 실행·합격·중단 조건에서 제외하며 N/A/미측정/선택 측정 실패는 `unmeasured`로 기록한다. 이를 이유로 실행을 차단하거나 추가 확인/승인·전력계 구매·설정 변경을 요구하지 않는다. GPU 전력(W)·GPU 추정 에너지(Wh/kWh)·PC 전체 에너지의 수단/범위/구간을 구분한다. 필수 호출·runtime 누계4시간·응답 시간·GPU/RAM·OOM·종료·안전·비보관 기준은 유지한다. 기존 v1/v2 준비 snapshot과 감사의 전력 대기 표시는 당시 이력이며, 이후 새 manifest에서 `energy_policy`와 전력 조건이 없는 `execution_blockers`를 사용한다.

브라우저를 포함한 B의 필수 항목, 실제 평가 실행기·T의 실제 runtime·E 화면 검사와 내용 없는 실패 기록 설정은 남은 작업이다. 이 준비 결과로 A/B 전체 완료나 M/T/E 통과를 표시하지 않는다. 자동 진단 또는 조작 지시를 제공하지 않는다.
