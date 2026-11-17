# 로컬 모델 독립 예비 비교 도구

최신 [규칙 분리·조건부 대안 비교](../../docs/phase-08-llm-interpretation/RULES_AND_ALTERNATIVES_RESULTS_2026-10-07.md)와 [사전 기준](../../docs/phase-08-llm-interpretation/RULES_AND_ALTERNATIVES_PROTOCOL_2026-10-07.md)을 따릅니다. 새136회·누적최대375회/관리375회 잔여0회, 규칙 대조군8/8·제품 미구현·최종 선정 보류입니다. 아래 이전 시험은 당시의 이력입니다.

8-2의 사용자 직접 비교 요청으로 만든 완전 가상 시험 도구다. 제품 backend/frontend에 연결되지 않는다. 모델 출력은 업무 정보로 반영하지 않으며 자동 진단 또는 조작 지시를 제공하지 않는다.

2026-10-07 최신 [근거 ID 도구](./citation_ids/README.md)는 독립 버전이다. [결과](../../docs/phase-08-llm-interpretation/CITATION_ID_RESULTS_2026-10-07.md)·[사전 기준](../../docs/phase-08-llm-interpretation/CITATION_ID_PROTOCOL_2026-10-07.md)을 따른다.36회 완료·복사53/53·해석 반복 오류·누적최대239회/잔여1회이며 추가 호출을 자동 진행하지 않는다. 기존 v1/v2/진단 source·고정 원장은 보존했다.

앞선 [파트별 진단](./diagnostic/README.md)·[역할 수정](./diagnostic_roles/README.md)의 [보고](../../docs/phase-08-llm-interpretation/DIAGNOSTIC_RESULTS_2026-10-07.md)는140회·초기 역할24회 점수 제외/별도24회 검증·당시 누적최대203회/잔여37회다.

결과·호출 예산·중단·한계는 [비교 기록](../../docs/phase-08-llm-interpretation/MODEL_COMPARISON.md)을 따른다. 현재 두 모델 모두 원문 충실성 중단 기준에 걸렸으므로 추가 추론을 자동 실행하지 않는다. 정답을 출력에 맞춰 바꾸거나 실패를 자동 재호출하지 않는다.

사용자 후속 요청으로 [시험 설계 v2](../../docs/phase-08-llm-interpretation/TEST_PROTOCOL_V2.md)·[결과 요약](../../docs/phase-08-llm-interpretation/TEST_RESULTS_SUMMARY.md)·[모델별 기록](../../docs/phase-08-llm-interpretation/model-reports/QWEN3_4B.md)을 작성했다. **이 폴더 바로 아래 실행기/schema/prompt/fixtures는 당시 v1 그대로다.** 2026-10-07 재개 요청으로 별도 [v2 도구](./v2/README.md)를 구현해 재시험했다. 아래 v1 명령을 v2 시험으로 간주하지 않는다. [새 실행 기록](../../docs/phase-08-llm-interpretation/RETEST_2026-10-07.md)의 중단과 잔여177회를 따르며 추가 호출을 자동 진행하지 않는다.

## 파일

- `assets.json`: 모델 immutable revision·SHA256·크기와 고정 runtime/DLL
- `prepare_assets.py`: 승인 다운로드, 크기/hash와 ZIP 경로·용량 검증. 자산은 저장소 밖 전용 폴더에 보관
- `fixtures.json`, `make_fixtures.py`: 실행 전에 고정한 가상 입력·정답. 실제 자료가 아님
- `prompt.txt`, `schema.json`: 제한된 비교용 후보 계약. 8-1의 전체 신규 API 계약이나 제품 구현이 아님
- `run_comparison.py`: 요청별 숨김 프로세스·Windows Job Object, loopback POST·인용/수치/품질/문체 검사·내용 없는 측정 기록
- `check_validator.py`: 원문에 없는 수치/단위/인용, 관찰 품질 승격, 부가 키, 비유한 수, 이모지/원문·기술 표기 분리의 모의 검사

## 추론 없는 확인

```powershell
python tools/llm_comparison/run_comparison.py --check
python tools/llm_comparison/check_validator.py
```

현재 PC에서는 WindowsApps의 Python alias 대신 Codex의 준비된 Python 3.12를 사용했다. 신규 패키지를 설치하지 않는다. 실행기는 Windows 전용이다.

## 다음 승인 시험의 실행 형식

```powershell
python tools/llm_comparison/run_comparison.py --asset-dir <고정된_자산_폴더> --metrics <새_측정_JSON_경로> --seeds 11 --case-ids P-001,P-003 --call-limit 4
```

위 명령은 실행 예시이며 다음 호출의 승인이나 자동 재시도가 아니다. 새로운 시험을 수행할 때 기존 누적 호출을 차감하고, 새 측정 경로·선택 문항·seed·호출 수를 명시해야 한다. 기본 최대 72회를 이전 사용량과 별개로 더 허용하지 않는다. 파일 덮어쓰기·자동 resume는 거부한다.

## 한계

수치·정확 인용과 제한 정답의 결정론적 대조다. 일반적인 의미 동등 표현을 완전히 판정하거나 안전 정책·실제 제품 API/세션/화면을 검증하지 않는다. 정답의 표시 문자열/검색어 허용 목록은 좁으므로 불일치는 곧 도메인 오류를 뜻하지 않는다. 다만 원문에 없는 수치와 정확하지 않은 근거 인용은 별도 중단한다.

이모지 검사는 예비 시험용 보수적 Unicode 범위·결합 문자 검사다. 전체 Unicode 속성/시퀀스·모든 기술 기호의 오차단 검증은 8-3의 별도 구현 대상이다. 원문과 인용은 검사 제외 영역으로 보존하고 생성 값/단위/검색어만 검사한다. `°C`·`ΔP`의 유지와 대표 단일·국기·keycap·ZWJ·피부색 시퀀스는 모의 확인한다.

GPU 전체 사용량은 약 0.5초 간격으로 조회하고 RAM은 Windows API로 확인한다. 전력은 해당 드라이버의 `[N/A]` 때문에 미측정이다. 같은 모델이라도 첫 적재·OS 파일 캐시·표본 수 차이로 시간이 달라진다. 일부 메모리 측정은 공유/매핑 페이지를 포함하며 private bytes와 working set을 구분해 기록한다.
