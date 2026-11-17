# v2.1 독립 가상 재시험 도구

2026-10-07 사용자 직접 요청으로 만든 8-2 시험 도구다. 제품 backend/frontend·API/화면에 연결하지 않는다. [결과](../../../docs/phase-08-llm-interpretation/RETEST_2026-10-07.md), [설계](../../../docs/phase-08-llm-interpretation/TEST_PROTOCOL_V2.md)를 따른다. 두 모델은 첫 본 문항에서 중단했으며 **추가 생성·resume·재시도를 자동 실행하지 않는다.**

- `build_fixtures.py`: 실행 전에 P2 원문/정답·주장 ID/역할 구간·허용 표현/검색어군·schema·prompt·probe를 고정. 원본 v1은 보존한다.
- `prepare_unicode.py`, `unicode/`: 공식 Unicode/Emoji17.0 공개 규격3개·라이선스·URL/크기/SHA256. 모델 입력/응답을 전송하지 않는다.
- `validator.py`: JSON/타입/엄격 숫자/원문·역할/의미/검색어/문체의 독립 판정과 분모. 미판정은 자동 통과/수리하지 않는다.
- `runtime.py`: 기존 v1의 Windows Job·측정 API만 재사용, 새 요청 인코더·generation prefix 검사·실제 tokenizer·deadline·소유 listener/인증·필수 측정·종료. stdout/stderr/원문/응답 비보관.
- `campaign.py`: 자산/DLL/버전/hash 고정·원자적 POST 전 예약·G0∼G4 순차/교대·model/global/review 중단·내용 없는 원장. overwrite/resume를 거부한다.
- `check_g0.py`: 36항목군의 199세부 긍정/부정/경계·모의 lifecycle 검사와 정답12개. 실제 추론0회. 일부 실제 loopback/Windows Job 동작도 포함하며 운영 감사를 대체하지 않는다.

새 도구는 Python stdlib만 사용한다. 현재 번들 Python3.12.14를 `-X utf8`로 실행했다. 패키지 설치가 없으며 v1 실행기/prompt/schema/fixtures/assets와 측정 원장은 변경하지 않았다.

## 추론 없는 확인

```powershell
python -X utf8 tools/llm_comparison/v2/check_g0.py
```

자료 생성·규격 수집은 준비용이다. 이미 고정한 실행의 파일을 다시 생성하거나 hash를 바꾸면 당시 명세 검증에 실패하며 모델을 호출하지 않는다. 정상 구조 확인에서도 원문/출력은 기록하지 않고 schema의 예상값만 사전 고정한다.

## 실행/명세의 경계

실제 실행은 `retest-20261007-r3-frozen` campaign의 고정 명세/원장이다. 최초 잘못된 template 검사로 중단한 준비 기록은 생성0회이며 수정한 명세와 섞지 않는다. 최종 소스 SHA는 r3 명세와 일치한다. 실험 계획은 정상52회, 실제6회, 진단0회다.

이 도구의 `prior=57` 예산은 **이번 한 campaign의 이전 사용량**이다. 종료 후 누적최대63회/잔여177회이므로 다음 요청에서 이를 갱신하지 않은 새 명세를 그대로 실행하면 안 된다. 새 승인 범위·campaign·누적 원장·예산을 먼저 정한다. 모델/양자화·prompt/schema·자료/정답·채점 변경은 새 hash/campaign을 요구한다.

미판정 응답을 검토하는 별도 UI는 없다. 응답은 도구 메모리에서만 사용한 뒤 폐기하고 미판정을 유지한다. 생성 문자열/인용을 터미널·대화·클립보드/파일로 출력하지 않는다. OS pagefile/덤프/물리 소거·OS 전체 트래픽 감사는 미검증이다. 진단/조작·보고 문장 생성·실제 자료·제품8-3·배포를 수행하지 않는다.
