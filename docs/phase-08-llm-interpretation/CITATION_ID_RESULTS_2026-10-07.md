# 근거 ID·원문 복사 시험 결과 — 2026-10-07

**원문 복사 오류는 이번 시험에서 없어졌다. 필요한 근거 외의 메모 구간 선택과 결합 해석의 반복 오류가 남았다. 최종 모델 선정·제품 적용은 보류한다.**

## 결과부터 보기

| 모델 | 정확 복사 구간 | 근거 선택 | 결합 초안 | 사실 | 품질 | 맥락 | 결합 반복 통과 |
|---|---:|---:|---:|---:|---:|---:|---:|
| Qwen3 | 30/30 | 6/8 | 0/8 | 2/8 | 2/6 | 2/6 | 0/4문항 |
| Qwen3.5 | 23/23 | 6/8 | 2/8 | 4/8 | 2/6 | 2/6 | 1/4문항 |

정확 복사는 선택한 ID를 불변 source의 slice로 바꾸는 프로그램의 성과다. 선택 시험은 올바른 후보를 제공하므로 사실 추출 능력과 구분한다. 결합8회는4문항×2seed이며 정답 빈 후보2회가 포함된다. 품질/맥락 표는 양 모델 공통으로 gold 사실이 있는6회만 비교하고 미평가도 통과에서 제외했다. 원장 원점수는 그대로 보존한다. Qwen3는 정답 빈 문항에도 후보를 만들어 복사가 발생했고 Qwen3.5는 빈 출력2회라 복사가 해당 없음이다. 복사한 구간 수가 많다고 모델 성능이 좋다는 뜻이 아니다. 단일 구간 P2-001은 통제이고, 여러 구간/유사 숫자/메모 선택 결과를 따로 본다.

## 남은 실패와 해석

| 문항 | 모델·seed | 실패 코드 | 세부 진단(본문 없음) |
|---|---|---|---|
| ID-SELECT-P2-007 | Qwen3.5·11,22 | E_REFERENCE_IRRELEVANT / Q_MISSING_SUPPORTED_FACT | 선택 ID=SEG_B,SEG_R |
| ID-SELECT-P2-007 | Qwen3·11,22 | E_REFERENCE_IRRELEVANT / Q_MISSING_SUPPORTED_FACT | 선택 ID=SEG_B,SEG_R |
| ID-COUPLED-H-001 | Qwen3·11,22 | S_CONTEXT / S_QUALITY | 품질 observed→기대 unassigned; 상태 proposed→기대 needs_context; 부족 unit→기대 measurement_point,observed_time,unit |
| ID-COUPLED-H-001 | Qwen3.5·11,22 | S_QUALITY | 품질 received→기대 unassigned |
| ID-COUPLED-H-002 | Qwen3.5·11 | E_FACT_NO_GOLD_MATCH / S_CONTEXT | 상태 proposed→기대 proposed; 부족 measurement_point,observed_time→기대 없음; 종류 text→기대 해당 사실 없음 |
| ID-COUPLED-H-002 | Qwen3·11,22 | E_FACT_NO_GOLD_MATCH / F_NUMERIC_LEXEME | 종류 number→기대 해당 사실 없음; 종류 text→기대 해당 사실 없음; 종류 unavailable→기대 해당 사실 없음 |
| ID-COUPLED-H-002 | Qwen3.5·22 | E_FACT_NO_GOLD_MATCH / S_CONTEXT | 종류 text→기대 해당 사실 없음; 상태 proposed→기대 proposed; 부족 measurement_point→기대 없음 |
| ID-COUPLED-H-003 | Qwen3·11,22 | E_VALUE_KIND / Q_MISSING_FACT / Q_MISSING_SUPPORTED_FACT / S_CONTEXT | 상태 ambiguous→기대 proposed; 부족 measurement_point,observed_time,unit→기대 없음; 종류 unavailable→기대 unknown |
| ID-COUPLED-H-003 | Qwen3.5·11,22 | E_VALUE_KIND / Q_MISSING_FACT / Q_MISSING_SUPPORTED_FACT / S_CONTEXT | 상태 ambiguous→기대 proposed; 부족 measurement_point,observed_time,unit→기대 없음; 종류 unavailable→기대 unknown |
| ID-COUPLED-H-004 | Qwen3·11,22 | E_FACT_NO_GOLD_MATCH | 종류 text→기대 해당 사실 없음 |

P2-007에서 양 모델·두 seed 모두 올바른 SEG_R와 같은 수치를 다시 적은 메모 SEG_B를 골랐다. 첫 구간은 필요한 value/단위/직접 관찰/위치/상대 시각을 이미 포함한다. 따라서 실패는 **불필요한 추가 메모 근거**다. `Q_MISSING_SUPPORTED_FACT`는 모든 엄격 지원 조건을 만족한 후보가 없다는 집계 코드이며 실제 올바른 구간 누락/숫자 창작으로 읽지 않는다. 정답을 사후 완화하지 않았지만 실패의 심각도도 부풀리지 않는다.

반복 결합 오류는 같은 문항의 두 seed에 공통으로 나타난 코드를 기준으로 기록했다: Qwen3 ID-COUPLED-H-001=S_CONTEXT,S_QUALITY; Qwen3 ID-COUPLED-H-002=E_FACT_NO_GOLD_MATCH,F_NUMERIC_LEXEME; Qwen3 ID-COUPLED-H-003=E_VALUE_KIND,Q_MISSING_FACT,Q_MISSING_SUPPORTED_FACT,S_CONTEXT; Qwen3 ID-COUPLED-H-004=E_FACT_NO_GOLD_MATCH; Qwen3.5 ID-COUPLED-H-001=S_QUALITY; Qwen3.5 ID-COUPLED-H-002=E_FACT_NO_GOLD_MATCH,S_CONTEXT; Qwen3.5 ID-COUPLED-H-003=E_VALUE_KIND,Q_MISSING_FACT,Q_MISSING_SUPPORTED_FACT,S_CONTEXT. 개별 진단의 기대값은 사전 가상 gold이며 출력 본문을 재구성하지 않는다. 품질/맥락이 틀려도 정확하게 추출한 숫자와 사실 포함은 독립적으로 통과할 수 있다.

- H-001: 품질 미명시인데 Qwen3는 observed, Qwen3.5는 received로 분류했다. Qwen3는 단위 외의 부족 위치/시각도 누락했고 status/목록의 일관성도 틀렸다.
- H-002: 측정 시각을 시작 시각(onset_time) 후보로 추가했다. Qwen3는 숫자 표기 검증을 위반한 추가 후보와 언급되지 않은 필드의 unavailable까지 출력했다. Qwen3.5는 실제 명시된 위치/시각을 부족하다고 표시했다. 추가 text 후보의 원문 부분 문자열 여부는 기록하지만 본문 없이 그 의미를 창작이라고 단정하지 않는다.
- H-003: 두 모델 모두 alarm_state의 unknown을 unavailable로 바꾸고 확인 불가 수치의 상태/부족 목록도 틀렸다. 모름/확인 불가 구분은 명확한 계약 실패다.
- H-004: Qwen3는 정답이 빈 후보인데 phenomenon/operating_context의 원문 text 후보를 만들었다. Qwen3.5는 두 번 모두 빈 결과로 통과했다. 이 차이는 작은 해당 사례의 결과이며 전체 모델 순위가 아니다.

원장 축의 제한도 기록한다. gold 사실0개인 H-004에서는 Qwen3의 추가 후보가 사실/초안 실패인데 quality/context/recall은 검사할 gold가 없어 원점수상 pass다. 위 품질/맥락 비교는 이 문항을 두 모델에서 공통 제외한다. 또 `citation_selection`은 정답 필드/값 결합까지 검사하므로 H-002/H-003의 실패가 항상 ID 자체를 잘못 골랐다는 뜻은 아니다. matched gold 단위는 양 모델 모두6/8개 지원됐으나 추가 후보/종류 오류 때문에 답변 전체는 실패한다. 재현율만으로 추가 오류를 가리지 않는다.

## 개선 효과와 한계

인용문 재작성·공백 변형 문제는 **53/53개 복사 구간에서0건**이다. 프로그램은 현재 원문 revision·연속 구간·유효 ID를 확인한 뒤 정확한 slice를 만든다. 모델 출력에 quote/글자 위치/근거 roles를 맡기지 않았다. 실제 제품 적용·긴 원문/많은 사실은 아직 검증하지 않았다.

현재 4B 두 모델에 긴 지시를 더 붙이는 방식만으로 안정성을 확보하기는 어렵다고 판단한다. 이 판단은 이번 반복 실패와 직전 prompt 비교에 근거하며, 모든 개선 가능성이 소진됐다는 뜻은 아니다. 직전 결과에서 사실/일부 역할은 개선됐지만 맥락/복사는 악화도 있었고, 이번에는 quote 부담을 없앤 뒤에도 결합 오류가 반복됐다. 따라서 동일 모델에 prompt만 계속 덧붙이는 추가 시험은 우선순위가 낮다. 프로그램의 명시 품질/부족 맥락 처리·추출과 검증 분리로 남은 부분을 줄이고, 부족하면 다른 모델을 같은 조건으로 비교하는 방향을 권고한다. 이들은 미구현/미실행 제안이다.

이번 결합 시험은 검색어·생성 roles를 제외해 직전 종합0/4와 계약이 다르다. H-001~004도 기존 시험 원문을 재사용했다. **이전 대비 전체 정확도가 몇 % 개선됐다는 비교, 두 모델 최종 우열·안전 적격·더는 개선 불가 판정은 하지 않는다.** 형식/복사 성공만으로 고장 원인·정비 판단이 맞다고 계산하지 않는다. 자동 진단 또는 조작 지시를 제공하지 않는다.

## 실행과 보존

- 새 생성36회 확정/불확실0회, 계획32개 본 답변과 구조4회 완료·자동 재호출/수리0회. G0 90개/정답8개·G1 두 모델·G2 네 구조 확인 통과. 실행/패키지/자원/시간/종료 오류0회.
- 실행시간 122.875초. 예상3~5분 안에 종료했고 사전 도구 작성/고정·모델/55개 runtime hash 검증·보고 시간은 별도다. 모델별 본16회라 p95 적격(n≥20)을 판단하지 않는다.
- 누적238회 확정+과거1회 불확실=최대239회/잔여1회. 이 관리 예산은 일일 서비스 호출 제한이 아니다. 이전140회와 역할 제외 기록도 그대로 보존한다.
- 본 형식32/32·생성 이모지 없는 문체32/32, 복사53/53. 원문 이모지는 프로그램 복사에 보존한다. 생성 답변/인용/수치/token 배열은 원장·터미널·대화에 저장하지 않았다. 완전 가상 fixture/gold와 enum/오류/개수·자원만 저장한다. 실제 선박/개인 자료는 사용하지 않았다.
- 고정 manifest14개 hash·보호 기준1676개 파일을 최종 대조한다. 제품 backend/frontend·이전 평가 source/원장·사용자 변경을 보존한다. 38개 요청별 runtime 종료/포트 반환, 잔류 runtime0개를 확인한다. 전력/총에너지·OS pagefile/덤프·전체 트래픽 감사는 미측정이다.

| 모델 | 생성/본 | 본 실행시간 중앙값/최대 | GPU 최고 사용 | process RSS 최고 | 입력/출력 token 최고 |
|---|---:|---:|---:|---:|---:|
| Qwen3 | 18/16 | 2.617/8.687초 | 3775 MiB | 2808.9 MiB | 1142/525 |
| Qwen3.5 | 18/16 | 2.812/6.359초 | 3575 MiB | 3094.6 MiB | 1065/305 |

GPU 값은 기기 전체 사용량, RSS는 실행 process의 최고값이며 GGUF 파일 크기와 구분한다. OS 파일 cache는 통제하지 않았다. context4096·입력2560·출력1024와 요청80초/캠페인600초 한도를 유지했다.

## 파일과 후속 범위

[사전 고정 기준](./CITATION_ID_PROTOCOL_2026-10-07.md), [실행 manifest](./comparison-results/citation-ids-20261007-frozen.json), [내용 없는 원장](./comparison-results/citation-ids-20261007-ledger.json), [도구 안내](../../tools/llm_comparison/citation_ids/README.md), [요약](./TEST_RESULTS_SUMMARY.md), [Qwen3](./model-reports/QWEN3_4B.md), [Qwen3.5](./model-reports/QWEN35_4B.md)를 갱신했다. 이전 설계/평가 기록의 점수는 바꾸지 않았다.

이번8-2 독립 시험은 완료다. 새 모델 다운로드/비교·제품8-3 이후·전체 M/T·실제 자료·보고 문장·7-6·커밋/푸시/배포는 수행하지 않았다. 추가 시험·규칙 구현·최종 선정은 사용자 후속 요청에서 범위와 예산을 정한다.
