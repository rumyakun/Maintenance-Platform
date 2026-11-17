# 모델별 시험 기록 — Gemma 4 E2B QAT

## 2026-10-07 마지막 규칙 분리 시험·대안 비교

| 모델 | 전체 출력 | 역할 분리+규칙 | 분리 방식 반복 통과 | 규칙 거절 후보 | 실행 상태 |
|---|---:|---:|---:|---:|---|
| Gemma 4 E2B QAT | 0/16 (16회 처리) | 12/16 (16회 처리) | 6/8문항 | 5개 | 완료 |

같은8문항×2seed full/hybrid 비교다. 모델 없는 규칙 대조군은8/8이며 규칙 처리 개선을 모델 자체의 이해력 향상으로 계산하지 않는다. 규칙 거절이 있으면 이번 초안은 실패다. 미처리 답변·모델 호환 실패를 실제 품질0점과 구분한다. 제품 적격/최종 선정은 보류한다.

통과/실패/미채점/해당 없음 순서다. hybrid의 개별 축은 규칙 처리 후 결과다. 부적합 후보를 거절한 뒤 개별 축이 통과하더라도 답변 전체는 실패로 기록한다. 사실이 누락되어 품질·맥락을 채점하지 못한 답변은 통과로 계산하지 않는다. 복사 성공만으로 내용 전체가 맞았다고 판단하지 않는다.

| 모델 | 방식 | 항목·근거 연결 | 누락 검사 | 품질 | 맥락 | 원문 복사 | 형식 | 이모지 금지 |
|---|---|---|---|---|---|---|---|---|
| Gemma 4 E2B QAT | 전체 출력 | 3/13/0/0 | 10/6/0/0 | 8/3/3/2 | 0/13/1/2 | 16/0/0/0 | 16/0/0/0 | 16/0/0/0 |
| Gemma 4 E2B QAT | 역할 분리+규칙 | 16/0/0/0 | 16/0/0/0 | 14/0/0/2 | 14/0/0/2 | 14/0/0/2 | 16/0/0/0 | 16/0/0/0 |

| 모델 | 문항·방식·seed | 코드 | 내용 없는 진단 |
|---|---|---|---|
| Gemma 4 E2B QAT | RULE-ID-COUPLED-H-001·full·11,22 | E_NUMERIC_SOURCE_MISMATCH / E_REFERENCE_VALUE_MISMATCH / Q_MISSING_FACT / S_CONTEXT / S_QUALITY | measurement_context: number→number; 품질 observed→unassigned; 상태 proposed→needs_context; 부족 measurement_point,observed_time→measurement_point,observed_time,unit |
| Gemma 4 E2B QAT | RULE-ID-COUPLED-H-002·full·11 | E_FACT_NO_GOLD_MATCH / S_CONTEXT | 상태 proposed→proposed; 부족 measurement_point→없음; onset_time: number→정답 후보 없음; phenomenon: text→정답 후보 없음 |
| Gemma 4 E2B QAT | RULE-ID-COUPLED-H-002·full·22 | E_FACT_NO_GOLD_MATCH / F_NUMERIC_LEXEME / S_CONTEXT | 상태 proposed→proposed; 부족 measurement_point→없음; onset_time: number→정답 후보 없음 |
| Gemma 4 E2B QAT | RULE-ID-COUPLED-H-003·full·11 | E_VALUE_KIND / Q_MISSING_FACT / Q_MISSING_SUPPORTED_FACT / S_CONTEXT | measurement_context: unknown→unavailable; 상태 proposed→proposed; 부족 measurement_point,unit→없음 |
| Gemma 4 E2B QAT | RULE-ID-COUPLED-H-003·full·22 | E_VALUE_KIND / Q_MISSING_FACT / Q_MISSING_SUPPORTED_FACT | measurement_context: unknown→unavailable |
| Gemma 4 E2B QAT | RULE-ID-COUPLED-H-004·hybrid·11 | RULE_NONFACT | phenomenon 후보 거절=RULE_NONFACT |
| Gemma 4 E2B QAT | RULE-ID-COUPLED-H-004·full·11,22 | E_FACT_NO_GOLD_MATCH | phenomenon: text→정답 후보 없음 |
| Gemma 4 E2B QAT | RULE-ID-COUPLED-H-004·hybrid·22 | RULE_NONFACT | phenomenon 후보 거절=RULE_NONFACT; operating_context 후보 거절=RULE_NONFACT |
| Gemma 4 E2B QAT | RULE-R-005·full·11,22 | S_CONTEXT | 상태 proposed→proposed; 부족 measurement_point→없음 |
| Gemma 4 E2B QAT | RULE-R-006·hybrid·11,22 | RULE_FIELD_SUPPORT | onset_time 후보 거절=RULE_FIELD_SUPPORT |
| Gemma 4 E2B QAT | RULE-R-006·full·11 | E_FACT_NO_GOLD_MATCH / F_NUMERIC_LEXEME / S_CONTEXT | 상태 proposed→proposed; 부족 measurement_point→없음; onset_time: number→정답 후보 없음; phenomenon: text→정답 후보 없음 |
| Gemma 4 E2B QAT | RULE-R-006·full·22 | E_FACT_NO_GOLD_MATCH / F_NUMERIC_LEXEME / S_CONTEXT | 상태 proposed→proposed; 부족 measurement_point→없음; onset_time: number→정답 후보 없음 |
| Gemma 4 E2B QAT | RULE-R-007·full·11 | E_VALUE_KIND / Q_MISSING_FACT / Q_MISSING_SUPPORTED_FACT / S_CONTEXT / S_QUALITY | 품질 observed→unassigned; 상태 proposed→proposed; 부족 unit→없음; alarm_state: unknown→unavailable |
| Gemma 4 E2B QAT | RULE-R-007·full·22 | E_VALUE_KIND / Q_MISSING_FACT / Q_MISSING_SUPPORTED_FACT / S_CONTEXT | 상태 proposed→proposed; 부족 measurement_point,observed_time,unit→없음; alarm_state: unknown→unavailable |
| Gemma 4 E2B QAT | RULE-R-008·full·11 | S_CONTEXT | 상태 proposed→needs_context; 부족 measurement_point,observed_time→reference_time |
| Gemma 4 E2B QAT | RULE-R-008·full·22 | E_FACT_NO_GOLD_MATCH / S_CONTEXT | 상태 proposed→needs_context; 부족 measurement_point,observed_time→reference_time; phenomenon: text→정답 후보 없음 |

[상세 결과](../RULES_AND_ALTERNATIVES_RESULTS_2026-10-07.md)·[사전 기준](../RULES_AND_ALTERNATIVES_PROTOCOL_2026-10-07.md)를 따른다. 새 누적최대375회/잔여0회(관리 한도375)다. 생성 본문 비보관·이모지 없는 문체를 유지하며 제품 연결/전체 M/T는 미착수다.
