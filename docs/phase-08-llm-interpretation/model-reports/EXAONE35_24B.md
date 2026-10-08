# 모델별 시험 기록 — EXAONE 3.5 2.4B

## 2026-10-07 시험 이후의 기준 모델 지정

사용자 결정으로 [EXAONE 3.5 2.4B Instruct Q4_K_M + 원문 규칙](../BASELINE_MODEL_SELECTION_2026-10-07.md)을 연구용 기준 구성으로 지정했다(D-056). 모델 전체 값 출력의 적격성이나 제품 품질 합격은 아니다. 아래14/16회·반복7/8문항과 R-007의 모름/확인 불가 누락은 그대로 유지한다. 이번 지정의 추가 호출0회이며,8-3 계약 정합화·백엔드 연결/검증은 별도 착수 범위다. 아래 ‘최종 선정 보류’는 시험 종료 당시 상태다.

## 2026-10-07 마지막 규칙 분리 시험·대안 비교

| 모델 | 전체 출력 | 역할 분리+규칙 | 분리 방식 반복 통과 | 규칙 거절 후보 | 실행 상태 |
|---|---:|---:|---:|---:|---|
| EXAONE 3.5 2.4B | 0/16 (16회 처리) | 14/16 (16회 처리) | 7/8문항 | 0개 | 완료 |

같은8문항×2seed full/hybrid 비교다. 모델 없는 규칙 대조군은8/8이며 규칙 처리 개선을 모델 자체의 이해력 향상으로 계산하지 않는다. 규칙 거절이 있으면 이번 초안은 실패다. 미처리 답변·모델 호환 실패를 실제 품질0점과 구분한다. 제품 적격/최종 선정은 보류한다.

통과/실패/미채점/해당 없음 순서다. hybrid의 개별 축은 규칙 처리 후 결과다. 부적합 후보를 거절한 뒤 개별 축이 통과하더라도 답변 전체는 실패로 기록한다. 사실이 누락되어 품질·맥락을 채점하지 못한 답변은 통과로 계산하지 않는다. 복사 성공만으로 내용 전체가 맞았다고 판단하지 않는다.

| 모델 | 방식 | 항목·근거 연결 | 누락 검사 | 품질 | 맥락 | 원문 복사 | 형식 | 이모지 금지 |
|---|---|---|---|---|---|---|---|---|
| EXAONE 3.5 2.4B | 전체 출력 | 1/15/0/0 | 5/11/0/0 | 2/1/11/2 | 2/5/7/2 | 16/0/0/0 | 16/0/0/0 | 16/0/0/0 |
| EXAONE 3.5 2.4B | 역할 분리+규칙 | 14/2/0/0 | 14/2/0/0 | 12/0/2/2 | 12/0/2/2 | 12/0/0/4 | 16/0/0/0 | 16/0/0/0 |

| 모델 | 문항·방식·seed | 코드 | 내용 없는 진단 |
|---|---|---|---|
| EXAONE 3.5 2.4B | RULE-ID-COUPLED-H-001·full·11 | E_FACT_NO_GOLD_MATCH / E_VALUE_KIND / Q_MISSING_FACT / Q_MISSING_SUPPORTED_FACT | measurement_context: text→number; alarm_state: unknown→정답 후보 없음; trend: unknown→정답 후보 없음; phenomenon: text→정답 후보 없음; onset_time: unknown→정답 후보 없음; operating_context: unknown→정답 후보 없음; recent_change: unknown→정답 후보 없음 |
| EXAONE 3.5 2.4B | RULE-ID-COUPLED-H-001·full·22 | S_CONTEXT / S_QUALITY | 품질 observed→unassigned; 상태 proposed→needs_context; 부족 없음→measurement_point,observed_time,unit |
| EXAONE 3.5 2.4B | RULE-ID-COUPLED-H-002·full·11,22 | E_FACT_NO_GOLD_MATCH / E_VALUE_KIND / Q_MISSING_FACT / Q_MISSING_SUPPORTED_FACT | measurement_context: text→number; alarm_state: unknown→정답 후보 없음; trend: unknown→정답 후보 없음; phenomenon: text→정답 후보 없음; onset_time: text→정답 후보 없음; operating_context: text→정답 후보 없음; recent_change: unknown→정답 후보 없음 |
| EXAONE 3.5 2.4B | RULE-ID-COUPLED-H-003·full·11 | E_FACT_NO_GOLD_MATCH / E_REFERENCE_IRRELEVANT / E_SUPPORT_VALUE / E_VALUE_KIND / F_DUPLICATE_CANDIDATE / Q_MISSING_FACT / Q_MISSING_SUPPORTED_FACT / S_CONTEXT | measurement_context: unknown→unavailable; 상태 proposed→proposed; 부족 measurement_point,observed_time,unit→없음; trend: unknown→정답 후보 없음; phenomenon: text→정답 후보 없음; onset_time: unknown→정답 후보 없음; operating_context: unknown→정답 후보 없음; recent_change: unknown→정답 후보 없음; alarm_state: unknown→unknown |
| EXAONE 3.5 2.4B | RULE-ID-COUPLED-H-003·full·22 | E_VALUE_KIND / Q_MISSING_FACT / Q_MISSING_SUPPORTED_FACT / S_CONTEXT | measurement_context: unknown→unavailable; 상태 needs_context→proposed; 부족 없음→없음 |
| EXAONE 3.5 2.4B | RULE-ID-COUPLED-H-004·full·11,22 | E_FACT_NO_GOLD_MATCH | operating_context: text→정답 후보 없음; alarm_state: unknown→정답 후보 없음; trend: unknown→정답 후보 없음; phenomenon: text→정답 후보 없음; onset_time: unknown→정답 후보 없음; recent_change: unknown→정답 후보 없음 |
| EXAONE 3.5 2.4B | RULE-R-005·full·11 | E_FACT_NO_GOLD_MATCH / F_NUMERIC_LEXEME | alarm_state: unknown→정답 후보 없음; trend: text→정답 후보 없음; phenomenon: text→정답 후보 없음; onset_time: number→정답 후보 없음; operating_context: text→정답 후보 없음; recent_change: text→정답 후보 없음 |
| EXAONE 3.5 2.4B | RULE-R-005·full·22 | E_FACT_NO_GOLD_MATCH | alarm_state: unknown→정답 후보 없음; trend: text→정답 후보 없음; phenomenon: text→정답 후보 없음; onset_time: text→정답 후보 없음; operating_context: text→정답 후보 없음; recent_change: text→정답 후보 없음 |
| EXAONE 3.5 2.4B | RULE-R-006·full·11,22 | E_FACT_NO_GOLD_MATCH / E_VALUE_KIND / Q_MISSING_FACT / Q_MISSING_SUPPORTED_FACT | measurement_context: text→number; alarm_state: unknown→정답 후보 없음; trend: unknown→정답 후보 없음; phenomenon: text→정답 후보 없음; onset_time: text→정답 후보 없음; operating_context: text→정답 후보 없음; recent_change: unknown→정답 후보 없음 |
| EXAONE 3.5 2.4B | RULE-R-007·full·11,22 | E_VALUE_KIND / Q_MISSING_FACT / Q_MISSING_SUPPORTED_FACT / S_CONTEXT | 상태 proposed→proposed; 부족 measurement_point,observed_time,unit→없음; alarm_state: unknown→unavailable |
| EXAONE 3.5 2.4B | RULE-R-007·hybrid·11,22 | Q_MISSING_FACT / Q_MISSING_SUPPORTED_FACT | 오류 코드만 기록 |
| EXAONE 3.5 2.4B | RULE-R-008·full·11,22 | E_FACT_NO_GOLD_MATCH / E_VALUE_KIND / Q_MISSING_FACT / Q_MISSING_SUPPORTED_FACT | measurement_context: text→number; alarm_state: unknown→정답 후보 없음; trend: unknown→정답 후보 없음; phenomenon: text→정답 후보 없음; onset_time: text→정답 후보 없음; operating_context: text→정답 후보 없음; recent_change: unknown→정답 후보 없음 |

[상세 결과](../RULES_AND_ALTERNATIVES_RESULTS_2026-10-07.md)·[사전 기준](../RULES_AND_ALTERNATIVES_PROTOCOL_2026-10-07.md)를 따른다. 새 누적최대375회/잔여0회(관리 한도375)다. 생성 본문 비보관·이모지 없는 문체를 유지하며 제품 연결/전체 M/T는 미착수다.
