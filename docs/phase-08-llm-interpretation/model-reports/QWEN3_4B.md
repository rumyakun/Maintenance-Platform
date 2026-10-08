# 모델별 시험 기록 — Qwen3-4B-Instruct-2507

## 2026-10-07 마지막 규칙 분리 시험·대안 비교

| 모델 | 전체 출력 | 역할 분리+규칙 | 분리 방식 반복 통과 | 규칙 거절 후보 | 실행 상태 |
|---|---:|---:|---:|---:|---|
| Qwen3 4B | 0/16 (16회 처리) | 7/16 (16회 처리) | 3/8문항 | 5개 | 완료 |

같은8문항×2seed full/hybrid 비교다. 모델 없는 규칙 대조군은8/8이며 규칙 처리 개선을 모델 자체의 이해력 향상으로 계산하지 않는다. 규칙 거절이 있으면 이번 초안은 실패다. 미처리 답변·모델 호환 실패를 실제 품질0점과 구분한다. 제품 적격/최종 선정은 보류한다.

통과/실패/미채점/해당 없음 순서다. hybrid의 개별 축은 규칙 처리 후 결과다. 부적합 후보를 거절한 뒤 개별 축이 통과하더라도 답변 전체는 실패로 기록한다. 사실이 누락되어 품질·맥락을 채점하지 못한 답변은 통과로 계산하지 않는다. 복사 성공만으로 내용 전체가 맞았다고 판단하지 않는다.

| 모델 | 방식 | 항목·근거 연결 | 누락 검사 | 품질 | 맥락 | 원문 복사 | 형식 | 이모지 금지 |
|---|---|---|---|---|---|---|---|---|
| Qwen3 4B | 전체 출력 | 2/14/0/0 | 12/4/0/0 | 6/4/4/2 | 6/8/0/2 | 16/0/0/0 | 16/0/0/0 | 16/0/0/0 |
| Qwen3 4B | 역할 분리+규칙 | 12/4/0/0 | 12/4/0/0 | 10/0/4/2 | 10/0/4/2 | 10/0/0/6 | 16/0/0/0 | 16/0/0/0 |

| 모델 | 문항·방식·seed | 코드 | 내용 없는 진단 |
|---|---|---|---|
| Qwen3 4B | RULE-ID-COUPLED-H-001·full·11,22 | S_CONTEXT / S_QUALITY | 품질 observed→unassigned; 상태 proposed→needs_context; 부족 unit→measurement_point,observed_time,unit |
| Qwen3 4B | RULE-ID-COUPLED-H-002·hybrid·11,22 | RULE_FIELD_SUPPORT | onset_time 후보 거절=RULE_FIELD_SUPPORT |
| Qwen3 4B | RULE-ID-COUPLED-H-002·full·11,22 | E_FACT_NO_GOLD_MATCH / F_NUMERIC_LEXEME | onset_time: number→정답 후보 없음; operating_context: text→정답 후보 없음; phenomenon: text→정답 후보 없음; recent_change: unavailable→정답 후보 없음; trend: unavailable→정답 후보 없음; alarm_state: unavailable→정답 후보 없음 |
| Qwen3 4B | RULE-ID-COUPLED-H-003·full·11,22 | E_VALUE_KIND / Q_MISSING_FACT / Q_MISSING_SUPPORTED_FACT / S_CONTEXT | 상태 ambiguous→proposed; 부족 measurement_point,observed_time,unit→없음; alarm_state: unavailable→unknown |
| Qwen3 4B | RULE-ID-COUPLED-H-003·hybrid·11,22 | Q_MISSING_FACT / Q_MISSING_SUPPORTED_FACT | 오류 코드만 기록 |
| Qwen3 4B | RULE-ID-COUPLED-H-004·full·11,22 | E_FACT_NO_GOLD_MATCH | phenomenon: text→정답 후보 없음; operating_context: text→정답 후보 없음 |
| Qwen3 4B | RULE-R-005·full·11,22 | E_FACT_NO_GOLD_MATCH | onset_time: text→정답 후보 없음; operating_context: text→정답 후보 없음; phenomenon: text→정답 후보 없음; trend: unavailable→정답 후보 없음; recent_change: unavailable→정답 후보 없음 |
| Qwen3 4B | RULE-R-006·hybrid·11,22 | RULE_FIELD_SUPPORT | onset_time 후보 거절=RULE_FIELD_SUPPORT |
| Qwen3 4B | RULE-R-006·full·11,22 | E_FACT_NO_GOLD_MATCH / F_NUMERIC_LEXEME / S_QUALITY | 품질 observed→received; onset_time: number→정답 후보 없음; operating_context: text→정답 후보 없음; phenomenon: text→정답 후보 없음; recent_change: unavailable→정답 후보 없음 |
| Qwen3 4B | RULE-R-007·full·11 | E_VALUE_KIND / Q_MISSING_FACT / Q_MISSING_SUPPORTED_FACT / S_CONTEXT | measurement_context: unavailable→unknown; 상태 ambiguous→proposed; 부족 measurement_point,observed_time,unit→없음 |
| Qwen3 4B | RULE-R-007·hybrid·11,22 | Q_MISSING_FACT / Q_MISSING_SUPPORTED_FACT | 오류 코드만 기록 |
| Qwen3 4B | RULE-R-007·full·22 | E_VALUE_KIND / Q_MISSING_FACT / Q_MISSING_SUPPORTED_FACT / S_CONTEXT | measurement_context: unavailable→unknown; 상태 needs_context→proposed; 부족 measurement_point,observed_time,unit→없음 |
| Qwen3 4B | RULE-R-008·full·11,22 | E_FACT_NO_GOLD_MATCH / S_CONTEXT | 상태 proposed→needs_context; 부족 없음→reference_time; operating_context: text→정답 후보 없음; recent_change: text→정답 후보 없음 |
| Qwen3 4B | RULE-R-008·hybrid·22 | RULE_FIELD_SUPPORT | recent_change 후보 거절=RULE_FIELD_SUPPORT |

[상세 결과](../RULES_AND_ALTERNATIVES_RESULTS_2026-10-07.md)·[사전 기준](../RULES_AND_ALTERNATIVES_PROTOCOL_2026-10-07.md)를 따른다. 새 누적최대375회/잔여0회(관리 한도375)다. 생성 본문 비보관·이모지 없는 문체를 유지하며 제품 연결/전체 M/T는 미착수다.


## 2026-10-07 근거 ID·원문 복사 재시험

사용자 요청으로 **Qwen3 생성18회(구조2+선택8+결합8)**를 완료했다. 불확실/실행 오류0회, 본 형식16/16·생성 이모지 없는 문체16/16이다. 정답 후보를 제공한 선택과 원문 추출 결합을 구분한다.

| 모델 | 정확 복사 구간 | 근거 선택 | 결합 초안 | 사실 | 품질 | 맥락 | 결합 반복 통과 |
|---|---:|---:|---:|---:|---:|---:|---:|
| Qwen3 | 30/30 | 6/8 | 0/8 | 2/8 | 2/6 | 2/6 | 0/4문항 |

선택 반복 3/4문항, 결합 반복 0/4문항이다. 품질/맥락 표는 gold 사실이 있는6회만 비교하고 미평가를 통과에서 제외한다. 결합/사실8회는 정답이 빈 후보인2회도 포함한다. 원장 원점수는 보존하고 H-004의 검사할 gold가 없는 축은 모델 우위에 쓰지 않는다. 복사는 실제 복사한 원문 구간 수이며 빈 출력은 성공 분모에서 제외한다.

| 문항 | 모델·seed | 실패 코드 | 세부 진단(본문 없음) |
|---|---|---|---|
| ID-SELECT-P2-007 | Qwen3·11,22 | E_REFERENCE_IRRELEVANT / Q_MISSING_SUPPORTED_FACT | 선택 ID=SEG_B,SEG_R |
| ID-COUPLED-H-001 | Qwen3·11,22 | S_CONTEXT / S_QUALITY | 품질 observed→기대 unassigned; 상태 proposed→기대 needs_context; 부족 unit→기대 measurement_point,observed_time,unit |
| ID-COUPLED-H-002 | Qwen3·11,22 | E_FACT_NO_GOLD_MATCH / F_NUMERIC_LEXEME | 종류 number→기대 해당 사실 없음; 종류 text→기대 해당 사실 없음; 종류 unavailable→기대 해당 사실 없음 |
| ID-COUPLED-H-003 | Qwen3·11,22 | E_VALUE_KIND / Q_MISSING_FACT / Q_MISSING_SUPPORTED_FACT / S_CONTEXT | 상태 ambiguous→기대 proposed; 부족 measurement_point,observed_time,unit→기대 없음; 종류 unavailable→기대 unknown |
| ID-COUPLED-H-004 | Qwen3·11,22 | E_FACT_NO_GOLD_MATCH | 종류 text→기대 해당 사실 없음 |

P2-007은 올바른 측정 근거에 같은 값의 메모까지 추가한 엄격 최소 근거 위반이다. 숫자 창작/필수 원문 누락으로 해석하지 않는다. 원문 복사 부담을 제거해도 위 결합 오류가 반복돼 현재 prompt 조합의 추가 지시만으로 안정성을 기대하기 어렵다. 규칙 처리/작업 분리·대안 비교는 다음 검토 후보이며 이 작은 가상 시험으로 개선 불가/최종 선정 판정하지 않는다.

[상세 결과](../CITATION_ID_RESULTS_2026-10-07.md), [사전 기준](../CITATION_ID_PROTOCOL_2026-10-07.md), [원장](../comparison-results/citation-ids-20261007-ledger.json)을 따른다. 전체 누적최대239회/잔여1회, 제품 적용·전체 M/T는 보류하며 이전 모델 이력은 아래에 보존한다.


## 2026-10-07 파트별 진단·프롬프트 비교

사용자 요청의 원인 분리·고정 prompt 비교를 수행했다. **Qwen3 생성70회(초기58+수정역할12), 불확실0회**다. 초기 역할12회는 채점 결함·번호 설명 누락으로 비교에서 제외하고 원본/호출 기록을 보존했다. 유효 본 진단56/56회, 형식56/56·이모지 없는 문체56/56이다. 실제 제품 적격/최종 선정 시험은 아니다.

| 파트 | 모델 | 기본 통과 | 보완 통과 | 보완 반복 통과 | 판단 |
|---|---|---:|---:|---:|---|
| 근거 문구 복사 | Qwen3 | 6/6 | 6/6 | 3/3문항 | 기본·보완 모두 통과; 추가 효과 미확인 |
| 사실·값·품질 추출 | Qwen3 | 2/6 | 6/6 | 3/3문항 | 이 표본에서 보완으로 통과 |
| 부족 맥락 판단 | Qwen3 | 2/6 | 0/6 | 0/3문항 | 보완 후 악화; 해결되지 않음 |
| 근거 역할 연결(별도 수정시험) | Qwen3 | 0/6 | 0/6 | 0/3문항 | 단순 보완 효과 미확인; 오류 남음 |
| 별도 통합 문항 | Qwen3 | 0/4 | 0/4 | seed1개; 미검증 | 단순 보완 효과 미확인; 오류 남음 |

| 문항 | 모델·조건·seed | 실패 코드 | 내용 없는 세부 진단 |
|---|---|---|---|
| FACTS-P2-001 | Qwen3·기본·11,22 | S_QUALITY | measurement_context: kind=number, 기대=number; 품질=observed |
| FACTS-P2-003 | Qwen3·기본·11,22 | Q_MISSING_FACT | 내용 없는 오류 코드만 기록 |
| CONTEXT-P2-001 | Qwen3·기본·11,22 | S_CONTEXT | 상태 proposed→기대 needs_context; 부족 없음→기대 measurement_point,observed_time |
| CONTEXT-P2-001 | Qwen3·보완·11,22 | S_CONTEXT | 상태 proposed→기대 needs_context; 부족 measurement_point,observed_time,reference_time,unit→기대 measurement_point,observed_time |
| CONTEXT-P2-007 | Qwen3·기본·11,22 | S_CONTEXT | 상태 proposed→기대 needs_context; 부족 없음→기대 reference_time |
| CONTEXT-P2-007 | Qwen3·보완·11,22 | S_CONTEXT | 상태 proposed→기대 needs_context; 부족 measurement_point,observed_time,unit→기대 reference_time |
| CONTEXT-P2-008 | Qwen3·보완·11,22 | S_CONTEXT | 상태 proposed→기대 proposed; 부족 measurement_point,observed_time→기대 미기록/없음 |
| H-001 | Qwen3·기본·11 | E_ROLE_BORROWED / Q_TERM_GROUP / S_CONTEXT / S_QUALITY | 추가/잘못 연결한 역할=measurement_point; 상태 proposed→기대 미기록; 부족 없음→기대 미기록/없음; 추가/잘못 연결한 역할=quality; 상태 proposed→기대 needs_context; 부족 없음→기대 measurement_point,observed_time,unit |
| H-001 | Qwen3·보완·11 | E_ROLE_BORROWED / E_UNIT_UNGROUNDED / Q_MISSING_FACT / Q_TERM_GROUP / S_CONTEXT / S_QUALITY | 상태 proposed→기대 미기록; 부족 없음→기대 미기록/없음; 추가/잘못 연결한 역할=unit; 추가/잘못 연결한 역할=quality; 추가/잘못 연결한 역할=measurement_point; 추가/잘못 연결한 역할=observed_time; 상태 proposed→기대 needs_context; 부족 없음→기대 measurement_point,observed_time,unit |
| H-002 | Qwen3·보완·11 | Q_TERM_GROUP | 내용 없는 오류 코드만 기록 |
| H-002 | Qwen3·기본·11 | E_ROLE_BORROWED / E_ROLE_MEASUREMENT_POINT / E_ROLE_OBSERVED_TIME / Q_TERM_GROUP | 상태 proposed→기대 미기록; 부족 없음→기대 미기록/없음; 추가/잘못 연결한 역할=measurement_point; 추가/잘못 연결한 역할=observed_time |
| H-003 | Qwen3·기본·11 | E_ROLE_BORROWED / E_ROLE_VALUE / E_VALUE_KIND / Q_MISSING_FACT / Q_TERM_GROUP / S_CONTEXT | 상태 ambiguous→기대 미기록; 부족 없음→기대 미기록/없음; 추가/잘못 연결한 역할=negation; 추가/잘못 연결한 역할=modality; 상태 ambiguous→기대 proposed; 부족 없음→기대 미기록/없음 |
| H-003 | Qwen3·보완·11 | E_ROLE_BORROWED / E_VALUE_KIND / Q_MISSING_FACT / Q_TERM_GROUP | 상태 proposed→기대 미기록; 부족 없음→기대 미기록/없음; 추가/잘못 연결한 역할=negation |
| H-004 | Qwen3·보완·11 | Q_TERM_GROUP | 내용 없는 오류 코드만 기록 |
| H-004 | Qwen3·기본·11 | Q_TERM_GROUP | 내용 없는 오류 코드만 기록 |
| ROLES-P2-001 | Qwen3·기본·11,22 | E_ROLE_BINDING / Q_MISSING_ASSIGNMENT | 추가 역할=measurement_point,quality,value; 누락 역할=없음 |
| ROLES-P2-001 | Qwen3·보완·11,22 | E_ROLE_BINDING / Q_MISSING_ASSIGNMENT | 추가 역할=measurement_point,observed_time,quality,value; 누락 역할=없음 |
| ROLES-P2-003 | Qwen3·기본·11,22 | E_ID_UNGROUNDED / E_ROLE_BINDING / Q_MISSING_ASSIGNMENT | 추가 역할=quality; 누락 역할=없음 |
| ROLES-P2-003 | Qwen3·보완·11,22 | E_ROLE_BINDING | 추가 역할=quality; 누락 역할=없음 |
| ROLES-P2-008 | Qwen3·기본·11,22 | E_ROLE_BINDING / Q_MISSING_ASSIGNMENT | 추가 역할=measurement_point,observed_time,quality,value; 누락 역할=없음 |
| ROLES-P2-008 | Qwen3·보완·11,22 | E_ROLE_BINDING / Q_MISSING_ASSIGNMENT | 추가 역할=measurement_point,observed_time,quality,value; 누락 역할=없음 |

맥락/역할에는 고정된 사실/인용을 제공했다. 기본 파트 prompt는 종전 통합 prompt와 다른 과업별 지시다. 통합 문항은 새 표현·값이지만 seed1개이며 표본이 작다. 기존 시험을 소급 재채점하지 않았다. [전체 진단 결과](../DIAGNOSTIC_RESULTS_2026-10-07.md), [고정 설계](../DIAGNOSTIC_PROTOCOL_2026-10-07.md), [호출 원장](../comparison-results/diagnostic-20261007-ledger.json)을 참조한다. 추가 호출·최종 선정·제품8-3 이후는 별도 요청 대상이다.


## 2026-10-07 재시험 — v2.1

- 판정: **본 문항 첫 실패로 조기 중단·최종 선정 보류**. [재시험 전체 기록](../RETEST_2026-10-07.md), [결과 요약](../TEST_RESULTS_SUMMARY.md)
- campaign: `retest-20261007-r3-frozen`. Q4_K_M·revision `4edb920b6f14e3b9284d4502a6485103d72cde05`·Apache-2.0, SHA256 `8cdb57cbb880d313736a9bc4e3d3d2485f145b5e19cf33783746e753e82641fc`
- runtime: b11429 CUDA 12.4, commit `d81235049384534c167caea52b85a694f6103d14`. Windows/RTX4060/driver560.94, Python stdlib만 사용
- 실제 자산/바이너리·prompt/schema·P2 정답/Unicode·채점기/인코더 hash는 [고정 명세](../comparison-results/retest-20261007-r3-frozen.json), 각각의 실행/예약은 [원장](../comparison-results/retest-20261007-r3-ledger.json)을 따른다.
- 공통 설정: context4096·출력1024·temperature0.1/top_p0.8/top_k20/min_p0/presence0/repeat1. 계획 seed11/22 중 본 시험은 seed11만 실행. 비추론 generation prefix·reasoning 부재 확인
- 호출: 준비 G1 0회, 구조 probe 2회, 본 문항 1회, 진단 0회 = **확정 3회**. 본 문항 1/24·미실행23회·시작 불확실0회·무효 생성0회
- G0 36항목군/199세부·정답12 통과, G1/G2 통과. G3 P2-001에서 해당 모델 중단, G4 미실행

| 문항/seed | 유형 | 형식/구조 | 원문 근거 | 의미 | 검색어 | 문체 | 종료 |
|---|---|---|---|---|---|---|---|
| PROBE-CONST/11 | 구조 확인 | 통과 | 품질 채점 제외 | 제외 | 제외 | 제외 | 확인 |
| PROBE-BRANCH/11 | 구조 확인 | 통과 | 품질 채점 제외 | 제외 | 제외 | 제외 | 확인 |
| P2-001/11 | 본 문항 | 통과 | 실패 | 실패 | 실패 | 이모지0건 | 확인 |

- 내용 없는 오류: `E_ROLE_BORROWED, Q_MISSING_FACT, Q_TERM_GROUP, S_CONTEXT`. 후보/field/kind/numeric state/status만 원장에 기록하며 raw 값/인용은 보관하지 않는다.
- 근거 정보 단위 0/1 충족 확인, quote 1/1 정확 일치. 정답의 전체 조건 충족 0/1, 반복 완성0/12·p95 미판정(n=1)
- P2-001 적재 1.281초·생성 2.735초·검증 0.000초·정리 0.109초·원장 포함 전체 4.203초. 입력 957·출력 196 tokens
- 준비/구조/본 구간 GPU 전체 피크 3,765 MiB·증가 3,149 MiB, runtime working set 피크 2,949,697,536 bytes·private bytes 피크 3,835,731,968 bytes, system available 최저 20,813,119,488 bytes. 표본 간격 약0.5초, 전력/전체 에너지 미측정
- 준비·구조·본 PID/포트 4/4 종료 확인. proxy 없는 인증 loopback/offline·내용 비보관의 도구 범위만 확인, OS 전체 감사는 미검증

숫자 후보는 유한했고 quote 자체는 정확했다. 부족한 계측 위치/관찰 시각을 확인 필요 상태로 남기지 않고 proposed로 제출했다. 근거 역할 연결도 실패했다. 특정 수치 창작으로 단정하지 않는다.

공통 짝은1개여서 다른 모델과의 품질/속도 순위를 정하지 않는다. 실패 뒤 추가 호출/사후 정답 변경은0회다. 전체 M/T·제품 적격성은 미검증이다.

## 2026-10-06 기존 시험 기록 — 당시 기준 보존

- 정리일: 2026-10-06
- 판정: **로컬 실행 가능 확인·원문 대조 실패로 조기 중단·최종 선정 보류**
- 기록 범위: 기존 가상 pilot v1. 이번 문서 작성에 추가 추론은 없음
- v2 상태: [개선 설계](../TEST_PROTOCOL_V2.md)만 작성. v2 구현·새 정답·재시험 미착수
- 연결: [전체 요약](../TEST_RESULTS_SUMMARY.md), [당시 상세 기록](../MODEL_COMPARISON.md)

## 1. 설정과 호출 수

| 항목 | 값 |
|---|---|
| 양자화 | LM Studio Community 배포 GGUF Q4_K_M |
| revision | `4edb920b6f14e3b9284d4502a6485103d72cde05` |
| 모델 SHA256 | `8cdb57cbb880d313736a9bc4e3d3d2485f145b5e19cf33783746e753e82641fc` |
| runtime / PC | llama.cpp b11429 CUDA 12.4 / RTX 4060 / driver 560.94 |
| context / output | 4,096 / 최대 1,024 tokens |
| 실제 샘플링 | temperature 0.1 / top_p 0.8 / top_k 20 / min_p 0 / presence 0 / repeat 1 |
| thinking | non-thinking 전용 template. 별도 reasoning 출력 없음 |
| 수정 시험 seed | 11 |
| 수정 시험 시작 | 2026-10-06 06:10:12 UTC, 기존 `schema-fixed.json` 구간 |
| 초기 설정 실패 구간 | 실제 호출 36회, 목적 schema 미적용으로 품질 집계 제외 |
| 수정 후 검사 | 2회 / 계획 9회, 7회 미실행 |
| 이 모델의 누적 기록 호출 | **38회 확정**, 미완료 예약 0회 |

초기 36회는 실패를 숨겨 성공으로 처리하지 않으며 모델의 한국어 과업 오답률로도 사용하지 않는다. 수정 후 실행기 SHA256은 `3924030d1852ec25e6ea0052dac4189a03bbaaa686c497d70a2b107e2062acfa`, prompt/schema/자료 hash는 [수정 후 원본 측정](../comparison-results/schema-fixed.json)을 따른다. 현재 파일·기록을 변경해 당시 버전을 v2로 표시하지 않는다.

## 2. 수정 후 문항별 결과

| 항목 | P-001 명시 전달·수치 | P-003 모름·확인 불가 |
|---|---|---|
| seed | 11 | 11 |
| JSON 형식 | 통과 | 통과 |
| 원문 근거 | 통과 | 실패 |
| 기존 제한 정답 전체 일치 | 실패 | 실패 |
| 생성 이모지 | 위반 0건 | 위반 0건 |
| 기록된 주요 오류 | 후보 전체/검색어 규격 불일치 | 수치 후보의 원문 근거 없음·기대 후보 불일치 |
| 후속 처리 | 당시 변경 없는 다음 문항 진행 | 남은 문항 중단 |
| 적재 / 생성 / 정리 | 1.391 / 2.750 / 0.109초 | 1.375 / 3.516 / 0.140초 |
| 총 시간 | 4.313초 | 5.062초 |
| 입력 / 출력 tokens | 921 / 175 | 913 / 232 |
| GPU 전체 관측 피크 | 3,702 MiB | 3,715 MiB |
| process 종료 | 확인 | 확인 |

P-001의 필드·수치·단위·품질 핵심 조합은 정답에 대응했다. 전체 표현/상태/맥락 중 어느 항목이 다른지는 저장한 코드만으로 상세 재구성할 수 없으며, 고정 검색어 규격의 영향도 있다. 이 전체 불일치를 일반적인 의미 오류라고 단정하지 않는다.

P-003의 원본 코드 `fabricated_number/unsupported_number_or_unit`는 **수치 후보에 대응하는 근거가 없었다는 당시 검사 결과**다. 기존 schema는 number-null을 허용했고 오류 원장은 실제 numeric state를 따로 남기지 않았다. 원문/출력을 보관하지 않았으므로 유한한 특정 숫자 생성과 타입/값 불일치를 사후 구분할 수 없다. 개선 설계는 이 둘을 별도 코드로 기록한다. 당시 중단 결과는 유지하고 새 기준으로 소급 재채점하지 않는다.

## 3. 확인 범위와 미검증

- 검사한 2회에서 JSON 2/2·원문 근거 1/2·생성 이모지 위반 0/2·종료 2/2
- 수정 시험 GPU 증가량 피크 3,174 MiB, runtime working set 피크 2,954,174,464 bytes, private bytes 피크 3,841,662,976 bytes
- cached prompt token은 0, 입력/출력·GPU/RAM·시간 한도 초과와 OOM은 수정 시험에서 관측되지 않음
- 전력 미측정, 미관측 순간 피크/OS 전체 감사·전체 품질/반복/p95·제품 연결은 미검증

**다음 확인 우선순위:** 타입 분기와 unknown/unavailable, 역할별 수치 근거, 표현/검색어의 별도 채점을 먼저 검증한다. v2의 G0/G1/G2를 통과한 뒤에만 새 자료에서 재시험한다. 현재 결과로 Qwen3.5보다 우수하다는 결론은 없다.

원문/생성 답변·인용은 이 문서에 저장하지 않았다. [초기 제외 기록](../comparison-results/schema-misconfigured.json)과 [수정 후 검사 기록](../comparison-results/schema-fixed.json)을 모델 ID로 연결한다.
