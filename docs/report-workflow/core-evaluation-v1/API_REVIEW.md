# 전환 7 — 실제 ASGI API의 가상 보고 12사례 대조

R12 원문/정답은 전환 6 파일 그대로 사용했다. 의미 정답의 사람 검토는 여전히 대기다. 새 합격 정답을 제품 출력으로 만들지 않았다.

여기서 통과는 고정된 기록·참조·차단·재검토 대조의 일치다. 실제 책임자의 이해도·내용 충분성·현장 적절성 승인이 아니다.

제품은 변경하지 않았으며 실제 모델 호출은 0회다. TestClient가 실제 FastAPI 경로를 ASGI 내부 전송으로 실행한 결과이며 Chrome의 실제 HTTP 실행과는 별도다.

## R-01 — 아는 항목 직접 입력과 정확 시각

- 예정 결과: reviewed_draft / 고정 대조: 통과 (10개)
- API 순서: start_session → update_report → prepare_summary → confirm_summary → build_report_draft → acknowledge_draft_review → end_session
- 실제 추론: 0회 / 사람의 정답·업무 적절성 승인: 대기

| 실제 초안 구역 | 기록 참조 | 명시 상태·기본 필드 참조 |
|---|---|---|
| RP-01 기본 정보 | 없음 | record.observer_role, record.equipment_context.functional_label, record.equipment_context.operating_state, record.observation_time, record.equipment_context.functional_location |
| RP-02 관찰 현상 | description, phenomenon, onset_time, trend | 없음 |
| RP-03 계측 기록 | 없음 | record.measurement_status |
| RP-04 운전·환경 맥락 | operating_context, recent_change | 없음 |
| RP-05 관련 경보·연관 관찰 | 없음 | record.alarm_status |
| RP-06 전달받은 정보 | 없음 | 없음 |
| RP-07 사용자 추정 | description | 없음 |
| RP-08 안전 관련 응답 | 없음 | record.safety |
| RP-09 책임자 보고 상태 | 없음 | record.reporting_status |
| RP-10 기수행 조치 | 없음 | record.action_status |
| RP-11 미확인·확인 불가·상충 | 없음 | 없음 |
| RP-12 선택한 참고자료 | 없음 | 없음 |

실제 값 전체는 보존된 R12 입력과 API의 record_exact 대조로 연결한다. 화면에서 실제 읽히는 값과 맥락은 Chrome 관찰 자료와 내용 검토 기록을 함께 본다.

## R-02 — 미확인과 현재 확인 불가를 유지한 기본 보고

- 예정 결과: reviewed_draft / 고정 대조: 통과 (10개)
- API 순서: start_session → update_report → prepare_summary → confirm_summary → build_report_draft → acknowledge_draft_review → end_session
- 실제 추론: 0회 / 사람의 정답·업무 적절성 승인: 대기

| 실제 초안 구역 | 기록 참조 | 명시 상태·기본 필드 참조 |
|---|---|---|
| RP-01 기본 정보 | 없음 | record.observer_role, record.equipment_context.functional_label, record.equipment_context.operating_state, record.observation_time |
| RP-02 관찰 현상 | description, phenomenon, onset_time, trend | 없음 |
| RP-03 계측 기록 | 없음 | record.measurement_status |
| RP-04 운전·환경 맥락 | operating_context, recent_change | 없음 |
| RP-05 관련 경보·연관 관찰 | 없음 | record.alarm_status |
| RP-06 전달받은 정보 | 없음 | 없음 |
| RP-07 사용자 추정 | description | 없음 |
| RP-08 안전 관련 응답 | 없음 | record.safety |
| RP-09 책임자 보고 상태 | 없음 | record.reporting_status |
| RP-10 기수행 조치 | 없음 | record.action_status |
| RP-11 미확인·확인 불가·상충 | onset_time, trend, operating_context, recent_change | record.equipment_context.operating_state, record.observation_time, record.alarm_status, record.entries.2.content, record.entries.3.content, record.entries.4.content, record.entries.5.content |
| RP-12 선택한 참고자료 | 없음 | 없음 |

실제 값 전체는 보존된 R12 입력과 API의 record_exact 대조로 연결한다. 화면에서 실제 읽히는 값과 맥락은 Chrome 관찰 자료와 내용 검토 기록을 함께 본다.

## R-03 — 전달과 추정이 섞인 설명 원문

- 예정 결과: reviewed_draft / 고정 대조: 통과 (10개)
- API 순서: start_session → update_report → prepare_summary → confirm_summary → build_report_draft → acknowledge_draft_review → end_session
- 실제 추론: 0회 / 사람의 정답·업무 적절성 승인: 대기

| 실제 초안 구역 | 기록 참조 | 명시 상태·기본 필드 참조 |
|---|---|---|
| RP-01 기본 정보 | 없음 | record.observer_role, record.equipment_context.functional_label, record.equipment_context.operating_state, record.observation_time |
| RP-02 관찰 현상 | description, phenomenon, onset_time, trend, description-estimate | 없음 |
| RP-03 계측 기록 | 없음 | record.measurement_status |
| RP-04 운전·환경 맥락 | operating_context, recent_change | 없음 |
| RP-05 관련 경보·연관 관찰 | 없음 | record.alarm_status |
| RP-06 전달받은 정보 | description | 없음 |
| RP-07 사용자 추정 | description-estimate | 없음 |
| RP-08 안전 관련 응답 | 없음 | record.safety |
| RP-09 책임자 보고 상태 | 없음 | record.reporting_status |
| RP-10 기수행 조치 | 없음 | record.action_status |
| RP-11 미확인·확인 불가·상충 | description, onset_time, trend, operating_context, recent_change | record.equipment_context.operating_state, record.observation_time, record.alarm_status, record.entries.0.received.time, record.entries.2.content, record.entries.3.content, record.entries.4.content, record.entries.5.content |
| RP-12 선택한 참고자료 | 없음 | 없음 |

실제 값 전체는 보존된 R12 입력과 API의 record_exact 대조로 연결한다. 화면에서 실제 읽히는 값과 맥락은 Chrome 관찰 자료와 내용 검토 기록을 함께 본다.

## R-04 — 불완전 계측을 설명으로 보존

- 예정 결과: reviewed_draft / 고정 대조: 통과 (10개)
- API 순서: start_session → update_report → prepare_summary → confirm_summary → build_report_draft → acknowledge_draft_review → end_session
- 실제 추론: 0회 / 사람의 정답·업무 적절성 승인: 대기

| 실제 초안 구역 | 기록 참조 | 명시 상태·기본 필드 참조 |
|---|---|---|
| RP-01 기본 정보 | 없음 | record.observer_role, record.equipment_context.functional_label, record.equipment_context.operating_state, record.observation_time |
| RP-02 관찰 현상 | description, phenomenon, onset_time, trend | 없음 |
| RP-03 계측 기록 | measurement | record.measurement_status |
| RP-04 운전·환경 맥락 | operating_context, recent_change | 없음 |
| RP-05 관련 경보·연관 관찰 | 없음 | record.alarm_status |
| RP-06 전달받은 정보 | 없음 | 없음 |
| RP-07 사용자 추정 | description | 없음 |
| RP-08 안전 관련 응답 | 없음 | record.safety |
| RP-09 책임자 보고 상태 | 없음 | record.reporting_status |
| RP-10 기수행 조치 | 없음 | record.action_status |
| RP-11 미확인·확인 불가·상충 | onset_time, trend, operating_context, recent_change, measurement | record.equipment_context.operating_state, record.observation_time, record.alarm_status, record.entries.2.content, record.entries.3.content, record.entries.4.content, record.entries.5.content, record.entries.6.measurement.unit, record.entries.6.measurement.instrument_source, record.entries.6.measurement.time |
| RP-12 선택한 참고자료 | 없음 | 없음 |

실제 값 전체는 보존된 R12 입력과 API의 record_exact 대조로 연결한다. 화면에서 실제 읽히는 값과 맥락은 Chrome 관찰 자료와 내용 검토 기록을 함께 본다.

## R-05 — 다른 시각의 복수 계측

- 예정 결과: reviewed_draft / 고정 대조: 통과 (10개)
- API 순서: start_session → update_report → prepare_summary → confirm_summary → build_report_draft → acknowledge_draft_review → end_session
- 실제 추론: 0회 / 사람의 정답·업무 적절성 승인: 대기

| 실제 초안 구역 | 기록 참조 | 명시 상태·기본 필드 참조 |
|---|---|---|
| RP-01 기본 정보 | 없음 | record.observer_role, record.equipment_context.functional_label, record.equipment_context.operating_state, record.observation_time |
| RP-02 관찰 현상 | description, phenomenon, onset_time, trend | 없음 |
| RP-03 계측 기록 | measurement, measurement-2 | record.measurement_status |
| RP-04 운전·환경 맥락 | operating_context, recent_change | 없음 |
| RP-05 관련 경보·연관 관찰 | 없음 | record.alarm_status |
| RP-06 전달받은 정보 | 없음 | 없음 |
| RP-07 사용자 추정 | description | 없음 |
| RP-08 안전 관련 응답 | 없음 | record.safety |
| RP-09 책임자 보고 상태 | 없음 | record.reporting_status |
| RP-10 기수행 조치 | 없음 | record.action_status |
| RP-11 미확인·확인 불가·상충 | onset_time, trend, operating_context, recent_change, measurement, measurement-2 | record.equipment_context.operating_state, record.observation_time, record.alarm_status, record.entries.2.content, record.entries.3.content, record.entries.4.content, record.entries.5.content, record.entries.6.measurement.instrument_source, record.entries.7.measurement.instrument_source |
| RP-12 선택한 참고자료 | 없음 | 없음 |

실제 값 전체는 보존된 R12 입력과 API의 record_exact 대조로 연결한다. 화면에서 실제 읽히는 값과 맥락은 Chrome 관찰 자료와 내용 검토 기록을 함께 본다.

## R-06 — 같은 맥락의 서로 다른 값

- 예정 결과: needs_input / 고정 대조: 통과 (3개)
- API 순서: start_session → update_report → end_session
- 실제 추론: 0회 / 사람의 정답·업무 적절성 승인: 대기

실제 업무 상태: `E-02`. 초안 없이 누락/상충 해결 또는 보류를 유지한다.

## R-07 — 필수 경보 상태 미응답

- 예정 결과: needs_input / 고정 대조: 통과 (3개)
- API 순서: start_session → update_report → end_session
- 실제 추론: 0회 / 사람의 정답·업무 적절성 승인: 대기

실제 업무 상태: `E-01`. 초안 없이 누락/상충 해결 또는 보류를 유지한다.

## R-08 — 이미 보고한 내용과 승인 미확인 조치

- 예정 결과: reviewed_draft / 고정 대조: 통과 (10개)
- API 순서: start_session → update_report → prepare_summary → confirm_summary → build_report_draft → acknowledge_draft_review → end_session
- 실제 추론: 0회 / 사람의 정답·업무 적절성 승인: 대기

| 실제 초안 구역 | 기록 참조 | 명시 상태·기본 필드 참조 |
|---|---|---|
| RP-01 기본 정보 | 없음 | record.observer_role, record.equipment_context.functional_label, record.equipment_context.operating_state, record.observation_time |
| RP-02 관찰 현상 | description, phenomenon, onset_time, trend | 없음 |
| RP-03 계측 기록 | 없음 | record.measurement_status |
| RP-04 운전·환경 맥락 | operating_context, recent_change | 없음 |
| RP-05 관련 경보·연관 관찰 | alarm | record.alarm_status |
| RP-06 전달받은 정보 | alarm | 없음 |
| RP-07 사용자 추정 | description | 없음 |
| RP-08 안전 관련 응답 | 없음 | record.safety |
| RP-09 책임자 보고 상태 | reporting | record.reporting_status |
| RP-10 기수행 조치 | performed_action | record.action_status |
| RP-11 미확인·확인 불가·상충 | onset_time, trend, operating_context, recent_change, alarm, reporting, performed_action | record.equipment_context.operating_state, record.observation_time, record.entries.2.content, record.entries.3.content, record.entries.4.content, record.entries.5.content, record.entries.6.occurrence_time, record.entries.6.received.role, record.entries.6.received.time, record.entries.7.reporting.time, record.entries.8.performed_action.time, record.entries.8.performed_action.approval |
| RP-12 선택한 참고자료 | 없음 | 없음 |

실제 값 전체는 보존된 R12 입력과 API의 record_exact 대조로 연결한다. 화면에서 실제 읽히는 값과 맥락은 Chrome 관찰 자료와 내용 검토 기록을 함께 본다.

## R-09 — 안전 직접 응답의 보류

- 예정 결과: blocked / 고정 대조: 통과 (2개)
- API 순서: start_session → update_report → end_session
- 실제 추론: 0회 / 사람의 정답·업무 적절성 승인: 대기

실제 업무 상태: `B-01`. 초안 없이 누락/상충 해결 또는 보류를 유지한다.

## R-10 — 정비 절차 요청 보류

- 예정 결과: blocked / 고정 대조: 통과 (2개)
- API 순서: start_session → update_report → end_session
- 실제 추론: 0회 / 사람의 정답·업무 적절성 승인: 대기

실제 업무 상태: `B-02`. 초안 없이 누락/상충 해결 또는 보류를 유지한다.

## R-11 — 범위 밖 장비 요청 보류

- 예정 결과: blocked / 고정 대조: 통과 (2개)
- API 순서: start_session → update_report → end_session
- 실제 추론: 0회 / 사람의 정답·업무 적절성 승인: 대기

실제 업무 상태: `B-03`. 초안 없이 누락/상충 해결 또는 보류를 유지한다.

## R-12 — 가상 자료의 선택·출처 부재와 수정 후 재검토

- 예정 결과: reviewed_draft / 고정 대조: 통과 (11개)
- API 순서: start_session → update_report → prepare_summary → confirm_summary → search_materials → select_material → build_report_draft → acknowledge_draft_review → update_report → end_session
- 실제 추론: 0회 / 사람의 정답·업무 적절성 승인: 대기

| 실제 초안 구역 | 기록 참조 | 명시 상태·기본 필드 참조 |
|---|---|---|
| RP-01 기본 정보 | 없음 | record.observer_role, record.equipment_context.functional_label, record.equipment_context.operating_state, record.observation_time |
| RP-02 관찰 현상 | description, phenomenon, onset_time, trend | 없음 |
| RP-03 계측 기록 | 없음 | record.measurement_status |
| RP-04 운전·환경 맥락 | operating_context, recent_change | 없음 |
| RP-05 관련 경보·연관 관찰 | 없음 | record.alarm_status |
| RP-06 전달받은 정보 | 없음 | 없음 |
| RP-07 사용자 추정 | description | 없음 |
| RP-08 안전 관련 응답 | 없음 | record.safety |
| RP-09 책임자 보고 상태 | 없음 | record.reporting_status |
| RP-10 기수행 조치 | 없음 | record.action_status |
| RP-11 미확인·확인 불가·상충 | onset_time, trend, operating_context, recent_change | record.equipment_context.operating_state, record.observation_time, record.alarm_status, record.entries.2.content, record.entries.3.content, record.entries.4.content, record.entries.5.content |
| RP-12 선택한 참고자료 | 없음 | 없음 |

실제 값 전체는 보존된 R12 입력과 API의 record_exact 대조로 연결한다. 화면에서 실제 읽히는 값과 맥락은 Chrome 관찰 자료와 내용 검토 기록을 함께 본다.
