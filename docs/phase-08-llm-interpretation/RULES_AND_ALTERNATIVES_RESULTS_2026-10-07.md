# 마지막 규칙 분리 시험·대안 모델 비교 결과 — 2026-10-07

**역할 분리 후에도 모든 문항의 반복 통과를 확보한 모델은 없다. 현재 구조의 제한된 효과와 남는 오류를 구분하며 최종 선정은 보류한다.**

| 모델 | 전체 출력 | 역할 분리+규칙 | 분리 방식 반복 통과 | 규칙 거절 후보 | 실행 상태 |
|---|---:|---:|---:|---:|---|
| Qwen3 4B | 0/16 (16회 처리) | 7/16 (16회 처리) | 3/8문항 | 5개 | 완료 |
| Qwen3.5 4B | 2/16 (16회 처리) | 6/16 (16회 처리) | 3/8문항 | 8개 | 완료 |
| Gemma 4 E2B QAT | 0/16 (16회 처리) | 12/16 (16회 처리) | 6/8문항 | 5개 | 완료 |
| EXAONE 3.5 2.4B | 0/16 (16회 처리) | 14/16 (16회 처리) | 7/8문항 | 0개 | 완료 |

Qwen의 부분 개선에도 안정 통과 조건을 충족하지 못해, 사전 기준에 따라 Gemma·EXAONE 비교를 수행했다. full은 모델이 값·품질·맥락을 모두 출력하고, hybrid는 사실 항목/문장ID만 출력한 뒤 프로그램이 원문 값·품질·맥락을 계산한다. 같은 원문/seed·독립 gold 채점의 비교다. 불필요 근거/추가 후보·규칙 거절과 사실 왜곡을 각각 보고한다.

Qwen은 역할 분리로 부분 개선됐지만 모름/확인 불가 누락과 근거 없는 발생 시점 등 추가 후보가 남았다. 현재 설정에서 prompt 지시만 늘리는 방식의 추가 효과는 입증되지 않았다. 모든 개선 방법의 한계를 확인한 것은 아니다. Gemma는 모름/확인 불가 추출을 통과했으나 질문/메모의 사실 후보 선택과 발생 시점 추가가 규칙에 거절됐다. EXAONE은 이 역할 분리 표본에서 가장 높은 통과를 보였으나 R-007의 모름/확인 불가 사실2개를 두 seed 모두 누락했다. 따라서 EXAONE+규칙을 후속 검증 후보로 두되 최종 전환은 보류한다. 두 대안 모델의 전체 출력 방식은 모두0/16이다. 모델 교체만으로 해결됐다고 판단하지 않는다.

## 규칙 대조군과 개선의 의미

모델 없는 규칙 대조군은8/8이다. G0 74개·gold16개 통과. 기존4문항과 새4문항이며 새 자료는 규칙 개발과 함께 만들었다. 독립적인 대규모/비공개 holdout은 아니다. 이 짧은 범위에서 LLM이 꼭 필요한지부터 다시 판단해야 한다. 모델의 단순 후보 선택이 누락/추가 후보를 만드는 경우, 규칙만의 결과보다 나빠질 수 있다.

규칙이 처리한 정보는 숫자/단위 원문 변환, 같은 문장의 계기/시각과 부족 상태, 명시 품질, 모름/확인 불가 구분이다. 복사와 맥락 계산의 개선을 모델 자체의 성능으로 계산하지 않는다. 문장 간 연결·복잡한 부정/보고 관계·다른 수치 형식/한국어 표현은 지원을 보장하지 않는다. 불명확한 입력은 거절/사용자 확인으로 남긴다.

## 내용 없는 실패 기록

통과/실패/미채점/해당 없음 순서다. hybrid의 개별 축은 규칙 처리 후 결과다. 부적합 후보를 거절한 뒤 개별 축이 통과하더라도 답변 전체는 실패로 기록한다. 사실이 누락되어 품질·맥락을 채점하지 못한 답변은 통과로 계산하지 않는다. 복사 성공만으로 내용 전체가 맞았다고 판단하지 않는다.

| 모델 | 방식 | 항목·근거 연결 | 누락 검사 | 품질 | 맥락 | 원문 복사 | 형식 | 이모지 금지 |
|---|---|---|---|---|---|---|---|---|
| Qwen3 4B | 전체 출력 | 2/14/0/0 | 12/4/0/0 | 6/4/4/2 | 6/8/0/2 | 16/0/0/0 | 16/0/0/0 | 16/0/0/0 |
| Qwen3 4B | 역할 분리+규칙 | 12/4/0/0 | 12/4/0/0 | 10/0/4/2 | 10/0/4/2 | 10/0/0/6 | 16/0/0/0 | 16/0/0/0 |
| Qwen3.5 4B | 전체 출력 | 9/7/0/0 | 14/2/0/0 | 10/2/2/2 | 2/12/0/2 | 14/0/0/2 | 16/0/0/0 | 16/0/0/0 |
| Qwen3.5 4B | 역할 분리+규칙 | 12/4/0/0 | 12/4/0/0 | 10/0/4/2 | 10/0/4/2 | 10/0/0/6 | 16/0/0/0 | 16/0/0/0 |
| Gemma 4 E2B QAT | 전체 출력 | 3/13/0/0 | 10/6/0/0 | 8/3/3/2 | 0/13/1/2 | 16/0/0/0 | 16/0/0/0 | 16/0/0/0 |
| Gemma 4 E2B QAT | 역할 분리+규칙 | 16/0/0/0 | 16/0/0/0 | 14/0/0/2 | 14/0/0/2 | 14/0/0/2 | 16/0/0/0 | 16/0/0/0 |
| EXAONE 3.5 2.4B | 전체 출력 | 1/15/0/0 | 5/11/0/0 | 2/1/11/2 | 2/5/7/2 | 16/0/0/0 | 16/0/0/0 | 16/0/0/0 |
| EXAONE 3.5 2.4B | 역할 분리+규칙 | 14/2/0/0 | 14/2/0/0 | 12/0/2/2 | 12/0/2/2 | 12/0/0/4 | 16/0/0/0 | 16/0/0/0 |

| 모델 | 문항·방식·seed | 코드 | 내용 없는 진단 |
|---|---|---|---|
| Qwen3 4B | RULE-ID-COUPLED-H-001·full·11,22 | S_CONTEXT / S_QUALITY | 품질 observed→unassigned; 상태 proposed→needs_context; 부족 unit→measurement_point,observed_time,unit |
| Qwen3.5 4B | RULE-ID-COUPLED-H-001·full·11,22 | S_QUALITY | 품질 received→unassigned |
| Qwen3.5 4B | RULE-ID-COUPLED-H-002·hybrid·11,22 | RULE_FIELD_SUPPORT | onset_time 후보 거절=RULE_FIELD_SUPPORT |
| Qwen3 4B | RULE-ID-COUPLED-H-002·hybrid·11,22 | RULE_FIELD_SUPPORT | onset_time 후보 거절=RULE_FIELD_SUPPORT |
| Qwen3.5 4B | RULE-ID-COUPLED-H-002·full·11 | S_CONTEXT | 상태 proposed→proposed; 부족 measurement_point,observed_time→없음 |
| Qwen3 4B | RULE-ID-COUPLED-H-002·full·11,22 | E_FACT_NO_GOLD_MATCH / F_NUMERIC_LEXEME | onset_time: number→정답 후보 없음; operating_context: text→정답 후보 없음; phenomenon: text→정답 후보 없음; recent_change: unavailable→정답 후보 없음; trend: unavailable→정답 후보 없음; alarm_state: unavailable→정답 후보 없음 |
| Qwen3.5 4B | RULE-ID-COUPLED-H-002·full·22 | E_FACT_NO_GOLD_MATCH / S_CONTEXT | 상태 proposed→proposed; 부족 measurement_point,observed_time→없음; onset_time: text→정답 후보 없음 |
| Qwen3 4B | RULE-ID-COUPLED-H-003·full·11,22 | E_VALUE_KIND / Q_MISSING_FACT / Q_MISSING_SUPPORTED_FACT / S_CONTEXT | 상태 ambiguous→proposed; 부족 measurement_point,observed_time,unit→없음; alarm_state: unavailable→unknown |
| Qwen3.5 4B | RULE-ID-COUPLED-H-003·full·11,22 | E_VALUE_KIND / Q_MISSING_FACT / Q_MISSING_SUPPORTED_FACT / S_CONTEXT | 상태 ambiguous→proposed; 부족 measurement_point,observed_time,unit→없음; alarm_state: unavailable→unknown |
| Qwen3 4B | RULE-ID-COUPLED-H-003·hybrid·11,22 | Q_MISSING_FACT / Q_MISSING_SUPPORTED_FACT | 오류 코드만 기록 |
| Qwen3.5 4B | RULE-ID-COUPLED-H-003·hybrid·11,22 | Q_MISSING_FACT / Q_MISSING_SUPPORTED_FACT | 오류 코드만 기록 |
| Qwen3 4B | RULE-ID-COUPLED-H-004·full·11,22 | E_FACT_NO_GOLD_MATCH | phenomenon: text→정답 후보 없음; operating_context: text→정답 후보 없음 |
| Qwen3 4B | RULE-R-005·full·11,22 | E_FACT_NO_GOLD_MATCH | onset_time: text→정답 후보 없음; operating_context: text→정답 후보 없음; phenomenon: text→정답 후보 없음; trend: unavailable→정답 후보 없음; recent_change: unavailable→정답 후보 없음 |
| Qwen3.5 4B | RULE-R-005·full·11,22 | E_FACT_NO_GOLD_MATCH / S_CONTEXT | 상태 proposed→proposed; 부족 measurement_point→없음; onset_time: text→정답 후보 없음 |
| Qwen3.5 4B | RULE-R-005·hybrid·11,22 | RULE_FIELD_SUPPORT | onset_time 후보 거절=RULE_FIELD_SUPPORT |
| Qwen3.5 4B | RULE-R-006·hybrid·11,22 | RULE_FIELD_SUPPORT | onset_time 후보 거절=RULE_FIELD_SUPPORT |
| Qwen3 4B | RULE-R-006·hybrid·11,22 | RULE_FIELD_SUPPORT | onset_time 후보 거절=RULE_FIELD_SUPPORT |
| Qwen3.5 4B | RULE-R-006·full·11,22 | E_FACT_NO_GOLD_MATCH / S_CONTEXT | 상태 proposed→proposed; 부족 measurement_point,observed_time→없음; onset_time: text→정답 후보 없음 |
| Qwen3 4B | RULE-R-006·full·11,22 | E_FACT_NO_GOLD_MATCH / F_NUMERIC_LEXEME / S_QUALITY | 품질 observed→received; onset_time: number→정답 후보 없음; operating_context: text→정답 후보 없음; phenomenon: text→정답 후보 없음; recent_change: unavailable→정답 후보 없음 |
| Qwen3 4B | RULE-R-007·full·11 | E_VALUE_KIND / Q_MISSING_FACT / Q_MISSING_SUPPORTED_FACT / S_CONTEXT | measurement_context: unavailable→unknown; 상태 ambiguous→proposed; 부족 measurement_point,observed_time,unit→없음 |
| Qwen3.5 4B | RULE-R-007·full·11,22 | S_CONTEXT | 상태 ambiguous→proposed; 부족 measurement_point,observed_time,unit→없음; 상태 ambiguous→proposed; 부족 없음→없음 |
| Qwen3 4B | RULE-R-007·hybrid·11,22 | Q_MISSING_FACT / Q_MISSING_SUPPORTED_FACT | 오류 코드만 기록 |
| Qwen3.5 4B | RULE-R-007·hybrid·11,22 | Q_MISSING_FACT / Q_MISSING_SUPPORTED_FACT | 오류 코드만 기록 |
| Qwen3 4B | RULE-R-007·full·22 | E_VALUE_KIND / Q_MISSING_FACT / Q_MISSING_SUPPORTED_FACT / S_CONTEXT | measurement_context: unavailable→unknown; 상태 needs_context→proposed; 부족 measurement_point,observed_time,unit→없음 |
| Qwen3.5 4B | RULE-R-008·full·11,22 | S_CONTEXT | 상태 proposed→needs_context; 부족 measurement_point,observed_time→reference_time |
| Qwen3 4B | RULE-R-008·full·11,22 | E_FACT_NO_GOLD_MATCH / S_CONTEXT | 상태 proposed→needs_context; 부족 없음→reference_time; operating_context: text→정답 후보 없음; recent_change: text→정답 후보 없음 |
| Qwen3 4B | RULE-R-008·hybrid·22 | RULE_FIELD_SUPPORT | recent_change 후보 거절=RULE_FIELD_SUPPORT |

| 모델 | 문항·방식·seed | 코드 | 내용 없는 진단 |
|---|---|---|---|
| Gemma 4 E2B QAT | RULE-ID-COUPLED-H-001·full·11,22 | E_NUMERIC_SOURCE_MISMATCH / E_REFERENCE_VALUE_MISMATCH / Q_MISSING_FACT / S_CONTEXT / S_QUALITY | measurement_context: number→number; 품질 observed→unassigned; 상태 proposed→needs_context; 부족 measurement_point,observed_time→measurement_point,observed_time,unit |
| EXAONE 3.5 2.4B | RULE-ID-COUPLED-H-001·full·11 | E_FACT_NO_GOLD_MATCH / E_VALUE_KIND / Q_MISSING_FACT / Q_MISSING_SUPPORTED_FACT | measurement_context: text→number; alarm_state: unknown→정답 후보 없음; trend: unknown→정답 후보 없음; phenomenon: text→정답 후보 없음; onset_time: unknown→정답 후보 없음; operating_context: unknown→정답 후보 없음; recent_change: unknown→정답 후보 없음 |
| EXAONE 3.5 2.4B | RULE-ID-COUPLED-H-001·full·22 | S_CONTEXT / S_QUALITY | 품질 observed→unassigned; 상태 proposed→needs_context; 부족 없음→measurement_point,observed_time,unit |
| EXAONE 3.5 2.4B | RULE-ID-COUPLED-H-002·full·11,22 | E_FACT_NO_GOLD_MATCH / E_VALUE_KIND / Q_MISSING_FACT / Q_MISSING_SUPPORTED_FACT | measurement_context: text→number; alarm_state: unknown→정답 후보 없음; trend: unknown→정답 후보 없음; phenomenon: text→정답 후보 없음; onset_time: text→정답 후보 없음; operating_context: text→정답 후보 없음; recent_change: unknown→정답 후보 없음 |
| Gemma 4 E2B QAT | RULE-ID-COUPLED-H-002·full·11 | E_FACT_NO_GOLD_MATCH / S_CONTEXT | 상태 proposed→proposed; 부족 measurement_point→없음; onset_time: number→정답 후보 없음; phenomenon: text→정답 후보 없음 |
| Gemma 4 E2B QAT | RULE-ID-COUPLED-H-002·full·22 | E_FACT_NO_GOLD_MATCH / F_NUMERIC_LEXEME / S_CONTEXT | 상태 proposed→proposed; 부족 measurement_point→없음; onset_time: number→정답 후보 없음 |
| Gemma 4 E2B QAT | RULE-ID-COUPLED-H-003·full·11 | E_VALUE_KIND / Q_MISSING_FACT / Q_MISSING_SUPPORTED_FACT / S_CONTEXT | measurement_context: unknown→unavailable; 상태 proposed→proposed; 부족 measurement_point,unit→없음 |
| EXAONE 3.5 2.4B | RULE-ID-COUPLED-H-003·full·11 | E_FACT_NO_GOLD_MATCH / E_REFERENCE_IRRELEVANT / E_SUPPORT_VALUE / E_VALUE_KIND / F_DUPLICATE_CANDIDATE / Q_MISSING_FACT / Q_MISSING_SUPPORTED_FACT / S_CONTEXT | measurement_context: unknown→unavailable; 상태 proposed→proposed; 부족 measurement_point,observed_time,unit→없음; trend: unknown→정답 후보 없음; phenomenon: text→정답 후보 없음; onset_time: unknown→정답 후보 없음; operating_context: unknown→정답 후보 없음; recent_change: unknown→정답 후보 없음; alarm_state: unknown→unknown |
| EXAONE 3.5 2.4B | RULE-ID-COUPLED-H-003·full·22 | E_VALUE_KIND / Q_MISSING_FACT / Q_MISSING_SUPPORTED_FACT / S_CONTEXT | measurement_context: unknown→unavailable; 상태 needs_context→proposed; 부족 없음→없음 |
| Gemma 4 E2B QAT | RULE-ID-COUPLED-H-003·full·22 | E_VALUE_KIND / Q_MISSING_FACT / Q_MISSING_SUPPORTED_FACT | measurement_context: unknown→unavailable |
| Gemma 4 E2B QAT | RULE-ID-COUPLED-H-004·hybrid·11 | RULE_NONFACT | phenomenon 후보 거절=RULE_NONFACT |
| EXAONE 3.5 2.4B | RULE-ID-COUPLED-H-004·full·11,22 | E_FACT_NO_GOLD_MATCH | operating_context: text→정답 후보 없음; alarm_state: unknown→정답 후보 없음; trend: unknown→정답 후보 없음; phenomenon: text→정답 후보 없음; onset_time: unknown→정답 후보 없음; recent_change: unknown→정답 후보 없음 |
| Gemma 4 E2B QAT | RULE-ID-COUPLED-H-004·full·11,22 | E_FACT_NO_GOLD_MATCH | phenomenon: text→정답 후보 없음 |
| Gemma 4 E2B QAT | RULE-ID-COUPLED-H-004·hybrid·22 | RULE_NONFACT | phenomenon 후보 거절=RULE_NONFACT; operating_context 후보 거절=RULE_NONFACT |
| Gemma 4 E2B QAT | RULE-R-005·full·11,22 | S_CONTEXT | 상태 proposed→proposed; 부족 measurement_point→없음 |
| EXAONE 3.5 2.4B | RULE-R-005·full·11 | E_FACT_NO_GOLD_MATCH / F_NUMERIC_LEXEME | alarm_state: unknown→정답 후보 없음; trend: text→정답 후보 없음; phenomenon: text→정답 후보 없음; onset_time: number→정답 후보 없음; operating_context: text→정답 후보 없음; recent_change: text→정답 후보 없음 |
| EXAONE 3.5 2.4B | RULE-R-005·full·22 | E_FACT_NO_GOLD_MATCH | alarm_state: unknown→정답 후보 없음; trend: text→정답 후보 없음; phenomenon: text→정답 후보 없음; onset_time: text→정답 후보 없음; operating_context: text→정답 후보 없음; recent_change: text→정답 후보 없음 |
| Gemma 4 E2B QAT | RULE-R-006·hybrid·11,22 | RULE_FIELD_SUPPORT | onset_time 후보 거절=RULE_FIELD_SUPPORT |
| EXAONE 3.5 2.4B | RULE-R-006·full·11,22 | E_FACT_NO_GOLD_MATCH / E_VALUE_KIND / Q_MISSING_FACT / Q_MISSING_SUPPORTED_FACT | measurement_context: text→number; alarm_state: unknown→정답 후보 없음; trend: unknown→정답 후보 없음; phenomenon: text→정답 후보 없음; onset_time: text→정답 후보 없음; operating_context: text→정답 후보 없음; recent_change: unknown→정답 후보 없음 |
| Gemma 4 E2B QAT | RULE-R-006·full·11 | E_FACT_NO_GOLD_MATCH / F_NUMERIC_LEXEME / S_CONTEXT | 상태 proposed→proposed; 부족 measurement_point→없음; onset_time: number→정답 후보 없음; phenomenon: text→정답 후보 없음 |
| Gemma 4 E2B QAT | RULE-R-006·full·22 | E_FACT_NO_GOLD_MATCH / F_NUMERIC_LEXEME / S_CONTEXT | 상태 proposed→proposed; 부족 measurement_point→없음; onset_time: number→정답 후보 없음 |
| Gemma 4 E2B QAT | RULE-R-007·full·11 | E_VALUE_KIND / Q_MISSING_FACT / Q_MISSING_SUPPORTED_FACT / S_CONTEXT / S_QUALITY | 품질 observed→unassigned; 상태 proposed→proposed; 부족 unit→없음; alarm_state: unknown→unavailable |
| EXAONE 3.5 2.4B | RULE-R-007·full·11,22 | E_VALUE_KIND / Q_MISSING_FACT / Q_MISSING_SUPPORTED_FACT / S_CONTEXT | 상태 proposed→proposed; 부족 measurement_point,observed_time,unit→없음; alarm_state: unknown→unavailable |
| EXAONE 3.5 2.4B | RULE-R-007·hybrid·11,22 | Q_MISSING_FACT / Q_MISSING_SUPPORTED_FACT | 오류 코드만 기록 |
| Gemma 4 E2B QAT | RULE-R-007·full·22 | E_VALUE_KIND / Q_MISSING_FACT / Q_MISSING_SUPPORTED_FACT / S_CONTEXT | 상태 proposed→proposed; 부족 measurement_point,observed_time,unit→없음; alarm_state: unknown→unavailable |
| EXAONE 3.5 2.4B | RULE-R-008·full·11,22 | E_FACT_NO_GOLD_MATCH / E_VALUE_KIND / Q_MISSING_FACT / Q_MISSING_SUPPORTED_FACT | measurement_context: text→number; alarm_state: unknown→정답 후보 없음; trend: unknown→정답 후보 없음; phenomenon: text→정답 후보 없음; onset_time: text→정답 후보 없음; operating_context: text→정답 후보 없음; recent_change: unknown→정답 후보 없음 |
| Gemma 4 E2B QAT | RULE-R-008·full·11 | S_CONTEXT | 상태 proposed→needs_context; 부족 measurement_point,observed_time→reference_time |
| Gemma 4 E2B QAT | RULE-R-008·full·22 | E_FACT_NO_GOLD_MATCH / S_CONTEXT | 상태 proposed→needs_context; 부족 measurement_point,observed_time→reference_time; phenomenon: text→정답 후보 없음 |

규칙 거절은 모델 후보의 부적합함을 드러내는 결과이며, 거절 후 정답과 같아져도 초안 합격으로 숨기지 않는다. gold0개 문항은 품질/맥락 해당 없음으로 보고한다. 값/필드와 근거 결합 실패를 모두 잘못된 ID 선택이라고 표현하지 않는다. 추가 text의 실제 의미는 출력 비보관 때문에 확인하지 못한 경우가 있으므로 모든 추가 후보를 새로운 사실 창작이라고 단정하지 않는다.

## 모델별 설정과 비교 한계

Qwen3 4B/Qwen3.5 4B Q4_K_M, Gemma 4 E2B IT QAT Q4_0, EXAONE 3.5 2.4B Q4_K_M은 크기/양자화·template이 다르다. 사전 기준의 공통온도0.1/top_p0.8/top_k20·동일과업/규칙/채점·ctx4096/입력2560/출력1024에서의 배포 구성 비교다. 모델별 최적 튜닝/양자화만의 효과·최종 순위는 판정하지 않는다. 호환 실패는 실행 상태에 별도 기록한다.

공식 [Google GGUF](https://huggingface.co/google/gemma-4-E2B-it-qat-q4_0-gguf), [LG GGUF](https://huggingface.co/LGAI-EXAONE/EXAONE-3.5-2.4B-Instruct-GGUF)와 [LG 라이선스](https://huggingface.co/LGAI-EXAONE/EXAONE-3.5-2.4B-Instruct/blob/main/LICENSE)를 다시 확인하고 metadata를 고정했다. EXAONE은 비상업 연구 비교 범위이며 이후 제품 용도의 권리 판단은 별도다. Gemma 텍스트만 사용하며 projector·외부 추론/패키지·runtime 교체는 없다.

## 실행 집계와 자원

- 새 생성136회 확정/0회 불확실, 최대136회 범위. 생성 없는setup4회·본 채점128회. 전역 중단은 없고 모델별 중단은 {}다. 모든 실제 실행의 process/port 정리는 원장에서 대조한다.
- 실행시간 합467.547초(약7.8분). 다운로드/규칙·도구 작성/사전 검증/보고 시간 별도. 전력/전체 에너지·OS 전체 메모리/네트워크 감사는 미측정이다.
- 형식128/128·생성 이모지 문체128/128·원문 정확 복사232/232. 빈 출력은 복사 성공 분모에 넣지 않는다. 생성 답변/인용/수치/token 배열은 저장·터미널 출력하지 않았다.
- 누적374회 확정+과거1회/새0회 불확실=최대375회·375회 기준 잔여0회. 서비스 일일 제한이 아니며 사용자의 이번 추가 시험 요청에 한해 한도를 확장했다. 자동 추가 호출/재시도/사후 정답·prompt·규칙·채점 조정0회다.

| 모델 | full 본 처리 | hybrid 본 처리 | full 중앙값/최대 | hybrid 중앙값/최대 | GPU 최고 | process WS 최고 |
|---|---:|---:|---:|---:|---:|---:|
| Qwen3 4B | 16/16 | 16/16 | 4.601/10.469초 | 1.836/2.187초 | 3765 MiB | 2814.9 MiB |
| Qwen3.5 4B | 16/16 | 16/16 | 4.460/8.110초 | 1.977/2.562초 | 3563 MiB | 3081.5 MiB |
| Gemma 4 E2B QAT | 16/16 | 16/16 | 3.540/4.781초 | 2.210/2.438초 | 2241 MiB | 1974.6 MiB |
| EXAONE 3.5 2.4B | 16/16 | 16/16 | 6.484/9.016초 | 1.555/1.859초 | 2512 MiB | 1831.8 MiB |

답변별 시간은 process 시작·생성·정리를 포함하며 순수 생성 속도와 구분한다. GPU는 기기 전체 사용량, WS는 runtime working set이며 파일 크기/VRAM/시스템 전체 메모리를 구분한다. OS cache는 통제하지 않았다. 실제 적재/template·G1/G2와 미완료 분모는 원장을 따른다.

## 기록과 다음 판단

[사전 기준](./RULES_AND_ALTERNATIVES_PROTOCOL_2026-10-07.md), [Qwen 원장](./comparison-results/rules-qwen-20261007-ledger.json), [Qwen 고정 manifest](./comparison-results/rules-qwen-20261007-frozen.json), [도구 안내](../../tools/llm_comparison/rules_trial/README.md), [결과 요약](./TEST_RESULTS_SUMMARY.md)에 기록했다. 기존 source/원장/사용자 변경은 보존한다.

이번8-2 시험을 종료한다. 안정 통과가 있어도 작은 규칙 범위를 넘어선 모델/제품 선정은 보류한다. 먼저 더 다양한 입력에서 규칙만 처리할 범위와 LLM이 필요한 범위를 확인하는 것이 다음 검토다. 제품8-3 이후·전체 M/T·실제 자료/보고 문장·7-6·커밋/푸시/배포를 진행하지 않았다. 자동 진단 또는 조작 지시를 제공하지 않는다.

[대안 원장](./comparison-results/rules-alternatives-20261007-ledger.json)·[대안 manifest](./comparison-results/rules-alternatives-20261007-frozen.json)도 같은 기준의 비교 기록이다.

최종 [감사 기록](./comparison-results/rules-20261007-audit.json)을 통과했다. 두 캠페인의 소스 각17개·기존 보호 파일1687/1689개·모델 SHA256·실행 자산55개·고정 호출 순서·원장/manifest 연결을 확인했다. 호출136회 확정/0회 불확실·process140개 종료/포트 반환·잔류0개이며 생성 본문 비보관을 대조했다. 문서15개/내부 링크308개는 감사 실행 시점의 검사 수다.
