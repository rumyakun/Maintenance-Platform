# 규칙 처리·작업 분리와 조건부 대안 모델 시험

사용자가 요청한 마지막 Qwen 시험과 조건부 Gemma/EXAONE 비교를 같은8-2 독립 가상 평가로 수행한다. [사전 기준](../../../docs/phase-08-llm-interpretation/RULES_AND_ALTERNATIVES_PROTOCOL_2026-10-07.md)을 따른다. 제품 연결·최종 선정 승인이 아니다.

`build.py`는 같은8문항의 full/hybrid 입력·schema·gold·seed/실행 순서를 만든다. `rules.py`는 원문만 받아 제한된 숫자·단위·품질·맥락을 계산하며 gold/fixture를 읽지 않는다. `validator.py`는 보존된 독립 ID 채점기를 사용한다. 거절된 모델 후보를 숨겨 성공으로 처리하지 않고 원장에 거절 코드와 실패를 남긴다. `check_g0.py`는 gold/경계와 모델 없는 규칙 대조군을 확인한다.

`campaign.py freeze --stage qwen` 후 같은manifest로 `run`한다. Qwen에서 안정 통과 기준을 못 채우면 `prepare_alternatives.py download`, `campaign.py freeze --stage alternatives`와 `run`을 수행한다. 새manifest/원장 경로만 허용한다. 모델 출력 이후 rule/prompt/schema/gold/채점 변경·재시도0회다.

stage별 최대68회, 합계136회. 사용자 추가 시험 요청의 관리 총량은375회(기존최대239+이번136)로 별도 기록한다. metadata 조회와 모델 준비는 생성 호출이 아니다. 로컬 b11429를 유지하고 Gemma는 텍스트 GGUF만 사용한다. EXAONE은 공식 비상업 연구 라이선스 범위의 비교이며 제품 사용 승인은 아니다.

생성 답변/quote/수치/token 열은 메모리에서만 처리한다. enum/ID/오류/집계와 자원 측정만 보관한다. 짧은8문항의 규칙 대조군 통과를 한국어 전체 지원이나 모델 성능으로 해석하지 않는다.
