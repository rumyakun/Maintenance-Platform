# 5-6 계약 종합 검증 기록

검증일: 2026-09-23  
대상: 5-1∼5-5 백엔드 구현과 3-4 API·오류·안전 계약  
기준 커밋: `8ab96ac` (`5-5단계까지 완료`)

## 결론

후속 검증: 이 기록 이후 독립 검토에서 9건을 발견해 사용자 승인으로 보완했다. 기존 147개 통과는 당시 결과이며, 현재 보완 내용과 185개 테스트 결과는 [보완 구현·API 계약](./REMEDIATION_AND_API_CONTRACT.md)에 기록했다.

3-4에서 정한 14개 필수 계약 사례, OpenAPI 경계, 오류 정제, URL·로그·캐시 비노출 및 비영구 저장 경계를 자동 검증했다. 검증 중 발견한 두 가지 계약 간극인 안전 보류 상태에서의 업무 연산 재개 가능성과 예상하지 못한 내부 오류의 E-05 상태 누락을 보완했다.

전체 pytest 147개, Python 컴파일 검사와 Git 공백 오류 검사를 통과했다. 따라서 5단계 백엔드는 현재 승인 범위에서 사용자 최종 검토가 가능한 상태다.

## 14개 계약 사례 대조

| 번호 | 계약 사례 | 자동 검증 근거 | 결과 |
| --- | --- | --- | --- |
| 1 | 같은 상황 제출의 동일 `request_id` 재전송은 한 번만 반영한다. | `test_situation_submission_replay_is_applied_only_once` | 통과 |
| 2 | 같은 `request_id`에 다른 본문을 사용하면 409 충돌로 거부한다. | `test_operation_replay_and_request_id_reuse_conflict` | 통과 |
| 3 | 확인된 상황을 수정하면 이전 요약과 파생 선택·초안을 무효화한다. | `test_revising_confirmed_summary_invalidates_downstream_context`, `test_summary_search_selection_and_report_flow` | 통과 |
| 4 | 오래된 요약·지식 버전으로 선택하거나 보고서를 만들 수 없다. | `test_summary_search_selection_and_report_flow`, `test_stale_version_conflict_does_not_change_current_summary` | 통과 |
| 5 | 안전 신호와 조작 요청이 함께 있으면 B-01만 우선 반환한다. | `test_safety_and_operating_request_returns_only_highest_priority_b01` | 통과 |
| 6 | B-01 상태에서는 검색·보고를 처리하지 않는다. | `test_server_hold_blocks_search_after_client_allow_until_explicit_restart` | 통과 |
| 7 | 식별자·비밀정보는 값 없이 범주만 반환하고 업무 객체에 반영하지 않는다. | `test_prohibited_input_is_discarded_without_changing_stable_state` 및 R-01 규칙 테스트 | 통과 |
| 8 | E-03 결과 없음, E-04 원문 접근 불가, E-05 시스템 오류를 구분한다. | `test_e03_e04_and_e05_remain_distinct_contract_results` | 통과 |
| 9 | 같은 선택·보고 요청 재전송은 객체를 중복 생성하지 않는다. | `test_summary_search_selection_and_report_flow` | 통과 |
| 10 | 만료·종료된 세션은 복구하거나 이어서 사용할 수 없다. | `test_idle_expiry_returns_410_and_drops_session`, `test_end_discards_session_and_repeat_is_unavailable` | 통과 |
| 11 | T 응답은 캐시하지 않고 사용자·세션 값은 URL·로그·외부 전송에 넣지 않는다. | `test_session_and_user_content_never_enter_url_cookie_or_logs`, `test_api_error_statuses_all_disable_caching` | 통과 |
| 12 | 화면 사전 판정과 서버 판정이 다르면 서버 B 판정을 따르고 자동 진행하지 않는다. | `test_server_hold_blocks_search_after_client_allow_until_explicit_restart` | 통과 |
| 13 | S-01은 T·X 쓰기를 허용하지 않는다. | `test_phase5_has_no_persistent_or_external_write_dependency` | 통과¹ |
| 14 | 오류에는 원문, 검색어, 스택, 저장 경로 및 제3자 응답 본문을 포함하지 않는다. | `test_internal_failure_is_sanitized_and_never_exposes_stack_or_store_path`, 전송 오류 테스트 | 통과 |

¹ 5단계에는 영속 S-01 구현 자체가 없다. 따라서 저장·외부 쓰기 의존성과 쓰기 인터페이스가 없음을 구조적으로 검사했다. 향후 영속 저장소를 도입한다면 T·X 쓰기 거부를 어댑터 수준의 별도 계약 테스트로 다시 검증해야 한다.

## OpenAPI와 데이터 노출 점검

- 공개 경로는 본문 기반 POST 세 개만 존재한다: `/api/v1/sessions/start`, `/api/v1/session-operations`, `/api/v1/sessions/end`.
- 경로·쿼리·쿠키 매개변수는 공개하지 않으며 세션 식별자와 업무 입력은 JSON 본문으로만 받는다.
- OpenAPI 계약에는 진단, 고장 확률, 운전 판단, 권장 조치, 작업 지시 및 정비 절차 결과 필드가 없다.
- 정상·검증 실패·충돌·만료·내부 오류 응답은 모두 `Cache-Control: no-store`를 사용한다.
- 오류 응답은 허용된 코드와 일반화된 필드·범주만 반환하고 제출 원문이나 내부 예외를 반환하지 않는다.
- 백엔드 소스에는 데이터베이스, Redis, 외부 HTTP 또는 객체 저장소 쓰기 의존성이 없고 파일·콘솔 출력 호출도 없다.

## 검증 명령과 결과

백엔드 가상환경에서 다음 검사를 수행했다.

```powershell
.\.venv\Scripts\python.exe -m compileall -q src tests
.\.venv\Scripts\python.exe -m pytest
```

- pytest: 147개 통과
- Python `compileall`: 통과
- OpenAPI 공개 경로·HTTP 메서드 검사: 통과
- Git 공백 오류 검사: 통과
- FastAPI TestClient 계층의 향후 호환성 변경을 알리는 deprecation warning 2건은 남아 있으나 테스트 실패나 현재 런타임 기능 오류는 아니다.

## 알려진 한계와 다음 승인 경계

- 세션은 단일 프로세스·단일 worker 메모리에만 존재하며 프로세스 재시작 시 사라진다.
- 지식 조회는 완전 가상 fixture만 사용한다. E-04는 실제 원문 연결이 아니라 접근 상태 입력 계약으로 검증했다.
- 실제 자료·원문, 데이터베이스, LLM, 인증, 배포 및 외부 전송은 구현하지 않았다.
- 프런트엔드는 아직 이 API와 연결하지 않았다.
- 실제 자료 연결은 6단계, 프런트엔드·백엔드 통합은 7단계의 별도 승인 대상이다. 이 문서는 어느 단계의 자동 착수도 승인하지 않는다.
