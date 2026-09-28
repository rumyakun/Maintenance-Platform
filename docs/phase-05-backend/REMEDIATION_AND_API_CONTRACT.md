# 5단계 독립 검토 보완과 API 입력 계약

작성일: 2026-09-23  
범위: 사용자가 승인한 R1∼R9 보완 구현. 외부 서비스·영속 저장·프런트엔드 연결은 포함하지 않는다.

## 보완 결과

| 항목 | 구현한 보완 | 회귀 검증 |
| --- | --- | --- |
| R1 검사 우회 | 서버가 검증된 실제 업무 payload의 문자열을 수집해 검사한다. 클라이언트 검사 사본은 추가 입력일 뿐 실제 값을 대체하지 못한다. | 정상 사본과 금지정보·위험·조작 질문 조합, 원문·관찰·장비 표현·시각 표현 검사 |
| R2 요약 수정 | invalidated 요약 재확정을 거부하고 수정된 관찰에서 새 draft 버전을 만든다. | v1 수정 → 후속 답변 → v1 확정 거부 → v2 준비·확정 → 검색·보고 |
| R3 객체 미연결 | SituationIntake·ObservationItem·FollowupExchange를 서버 ID로 만들고 현재 관찰 참조를 서버에서 배열한다. | 값 없는 answered, 가짜·다른 세션 참조, 숫자 맥락 누락 거부, 미확인 답변 보존 |
| R4 만료 | 요청 경계의 만료 검사와 앱 lifespan의 주기적 물리 삭제를 함께 수행한다. 종료·만료 후 복구 기록을 보관하지 않는다. | 재요청 없는 세션·시작 캐시 삭제, 만료 시작 응답 재전달 차단, 앱 종료 폐기 |
| R5 선행조건 | 연산별 필수 상태·버전을 검사하고 생략·불일치를 거부한다. 선택 집합과 초안 버전도 재사용하지 않는다. | 요약·지식·선택·초안 버전 누락, 재검색 전 선택 버전 거부 |
| R6 보류 유지 | 새 판정은 기존 보류를 강화할 수 있지만 명시적 복귀 없이 낮추지 못한다. | B-01·B-02·B-03과 낮은 보류·allow 및 높은 보류 조합 |
| R7 오류 정제 | 공통 정제 함수가 스키마에 정의된 경로만 반환한다. 임의 키·union 내부 표식은 노출하지 않는다. | 최상위·중첩 임의 JSON 키 비노출 |
| R8 동시 시작 | 시작 조회·만료 확인·지문 비교·생성을 저장소의 같은 잠금 안에서 처리한다. | 8개 동시 동일 요청의 단일 세션, 동일 ID·다른 본문의 충돌 |
| R9 검색 오류 | 요약이 없거나 draft·invalidated이면 검색 규칙 생성 전에 요약 충돌로 반환한다. | 세 상태 모두 409·new_request이며 500·same_request가 아님 |

## 상황 접수와 관찰 입력

공통 봉투와 세 POST 경로는 유지한다. 아래 변경은 아직 통합·배포하지 않은 v1 개발 계약의 보완이다. 종전의 값 없는 `field_states`와 클라이언트가 직접 작성한 요약 참조 목록은 더 이상 허용하지 않는다.

`submit_situation`의 최초 정상 접수에는 다음 `intake`가 필요하다. 위험·금지정보 입력은 업무 객체 생성에 앞서 보류·폐기한다.

```json
{
  "intake": {
    "original_narrative": "해수 스트레이너 차압 변화 관찰",
    "observer_role": "당직 기관사",
    "equipment_context": {
      "system_scope": "sea_water_cooling",
      "equipment_type": "strainer",
      "operating_state": "running",
      "functional_label": "해수 스트레이너"
    },
    "observation_time": {
      "time_kind": "exact",
      "timestamp": "2026-09-23T09:00:00+09:00"
    }
  },
  "field_states": [
    {
      "field_key": "phenomenon",
      "resolution": "answered",
      "value_kind": "text",
      "value": "차압 변화",
      "quality_state": "observed"
    },
    {
      "field_key": "measurement_context",
      "resolution": "unknown"
    }
  ],
  "policy": {
    "safety_concern": "unknown",
    "immediate_risk_concern": false
  }
}
```

이 예시는 합성 입력이며 제품은 자동 진단 또는 조작 지시를 제공하지 않는다.

- 접수의 원문·역할·계통·장비·운전 상태·시각과 구조화된 안전 응답에서 해당 관찰을 만든다. 이 일곱 항목은 `field_states`로 덮어쓸 수 없고 `intake` 입력으로 수정한다.
- 안전 응답을 생략하면 `unknown`으로 기록하며, 안전하다고 채우지 않는다. 즉각 위험 우려나 위험 문장이 있으면 별도로 B-01을 적용한다.
- 나머지 허용 항목은 `phenomenon`, `onset_time`, `trend`, `measurement_context`, `alarm_state`, `impact_scope`, `operating_context`, `recent_change`, `reporting_status`, `performed_actions`, `unknown_items`다.
- `answered`·`conflicting`에는 실제 값이 필요하다. `unknown`·`unavailable`에는 값을 넣을 수 없다. 아직 입력하지 않은 필드는 목록에서 생략한다.
- `quality_state`는 `observed`, `received`, `estimated`를 구분한다. 미확인·확인 불가와 모순의 품질은 resolution에 맞춰 서버가 설정한다.
- 숫자는 유한한 숫자, 단위, 계측 위치, 관찰 시각 표현이 필요하다. 시각을 모르면 `{"time_kind":"unknown"}`으로 명시한다. 현재 엄격 계약은 불완전한 숫자를 성공한 관찰로 접수하지 않으며 422로 보완 입력을 요구한다.
- `value_kind`는 `text`, `number`, `choice`, `boolean`, `time`이고 값의 실제 타입을 검사한다.
- 입력 원문을 자동으로 이해하거나 관찰값을 추측하는 기능은 추가하지 않았다. 명시적으로 받은 구조화 값과 사용자 품질 표시를 검증한다.

## 후속 질문과 답변

서버는 누락·모순 항목의 `FollowupExchange`를 생성하고 `question_id`, `target_field_key`, `template_key`, `priority`, `response_state`를 반환한다. 접수 메타데이터는 접수 입력으로 수정하고, 관찰 항목은 질문 ID에 연결해 답한다.

`answer_followup`의 관찰에는 현재 세션에서 발급한 해당 필드의 pending `question_id`가 필요하다. 서버는 실제 답변·시각·새 관찰 참조를 질문 객체에 반영한다. 가짜·다른 세션·다른 필드의 질문 ID는 거부한다. `unknown`·`unavailable` 답변도 값 없이 완료 기록을 남긴다.

수정 흐름에서는 기존 관찰을 편집할 수 있도록 질문을 준비하며, 변경하지 않은 필드의 재답변은 강제하지 않는다. 현재 관찰의 권위 있는 참조는 `current_observation_ids`다. 이전 답변과 관찰이 세션 안에 남아 있더라도 최신 요약은 현재 관찰만 참조한다.

## 요약과 보고

- `prepare_summary.payload`는 현재 세션에서 받은 `intake_id`만 받는다. 관찰·전달·추정·미확인·보고·기수행 조치 참조는 서버가 생성한다. 외부에서 준 `observed_refs` 같은 목록은 422로 거부한다.
- 최초 준비는 필수 항목이 채워진 N-03에서 가능하다. 수정은 `revise_situation` → 답변 또는 접수 수정 → 새 요약 준비 → 새 요약 확인 순서다.
- `confirm_summary`는 현재 상태 N-03, 현재 요약 버전, `confirmation_state=draft`를 모두 검사한다. invalidated·confirmed 객체를 다른 새 요청으로 재확정할 수 없다. 동일 요청 재전달은 기존 멱등성 규칙을 따른다.
- 요약 버전은 세션 내에서 증가하며 보류 후 N-01로 재시작해도 번호를 되돌리지 않는다. `session_id`와 `summary_version`이 같은 세션의 요약을 유일하게 식별하며, 서버가 발급한 `summary_id`는 응답에서 제공한다.
- 요약 준비·보고 응답은 요약과 참조를 해석할 접수·관찰·질문 데이터를 함께 제공한다. 보고의 `rendered_sections`는 계속 고정 문구 키와 참조 배열이며 진단·운전 판단·조작 지시 문장을 생성하지 않는다.
- 현재 API는 모순을 E-02에서 재입력으로 해결하도록 요구한다. 순수 규칙의 모순 보존 옵션을 공개 API 연산으로 추가하는 것은 이번 9건 보완 범위에 포함하지 않았다.

## 상태·버전 선행조건

상태 동기화를 제외한 일반 업무 연산은 `expected_state_code`가 필요하다. 안전 검사는 선행조건보다 먼저 수행하므로 오래된 화면의 위험 입력도 보류할 수 있다. 세션 시작·종료는 기존 별도 경계를 유지한다.

| 연산 | 필수 예상 버전 |
| --- | --- |
| 요약이 있는 상황 입력·답변·요약 준비 | 현재 `summary_version` |
| 요약 확인·수정 | 현재 `summary_version` |
| 상황 기반 검색 | confirmed인 현재 `summary_version` |
| 직접 검색·재검색 | 요약·근거·선택·초안이 이미 있으면 해당 `summary_version`·`knowledge_version`·`selection_version`·`draft_version`. 기존 파생 객체를 무효화할 때 필요 |
| 근거 상세 | `knowledge_version` |
| 근거 선택 | `summary_version`, `knowledge_version`, 선택 집합 버전이 있으면 `selection_version` |
| 근거 제거 | `summary_version`, 현재 `selection_version` |
| 보고 생성·검토 확인 | `summary_version`, 선택 집합 버전이 있으면 `selection_version`, 선택 근거가 있으면 `knowledge_version`, 기존 초안이 있으면 `draft_version` |

선택을 한 적 없는 최초 빈 집합에는 선택 버전이 없다. 한 번 생긴 선택 집합 버전은 제거·재검색·무효화 후에도 증가시켜 재사용하지 않는다. 초안도 삭제 후 재생성 시 버전을 재사용하지 않는다. 연산 응답의 `data.current_versions` 또는 상태 동기화에서 현재 버전을 읽는다. 값이 제공된 정책·카탈로그 등 추가 예상 버전도 기존 비교를 수행한다.

버전을 생략하거나 오래된 값을 보내면 409이며, 입력·객체·캐시를 부분 반영하지 않는다. 같은 요청의 정상 재전달은 원래 요청 기준을 유지한다.

## 만료와 원자성

- API 요청 시 만료를 검사해 만료 시각부터 접근을 거부한다. 앱 lifespan 작업은 기본 30초 간격으로 재접속하지 않는 만료 세션과 관련 캐시를 물리적으로 제거한다. 정상 실행에서 삭제 지연은 다음 정리 주기까지이며, 스케줄링과 진행 중 트랜잭션의 지연은 더해질 수 있다.
- 만료 사실을 요청 중 확인하면 410 `SESSION_EXPIRED`, 이미 정리된 세션 ID면 410 `SESSION_UNAVAILABLE`이다. 무한히 늘어나는 만료 ID 기록은 보관하지 않는다.
- 시작 캐시도 만료 검사 대상이다. 캐시가 이미 삭제된 뒤 새 시작 요청이 오면 빈 새 세션을 만들 수 있으나 `replayed=false`이고 이전 session_id·업무 내용은 복원하지 않는다.
- 같은 활성 시작 요청의 조회·충돌 검사·생성은 같은 저장소 잠금 안에서 처리한다. 동일 요청은 같은 세션, 동일 ID의 다른 본문은 409다.
- 앱 종료 시 정리 작업을 종료하고 모든 세션·캐시를 비운다. TestClient에서 lifespan을 검증하려면 `with TestClient(...)`를 사용한다. 서비스 단독 호출에서는 명시적으로 `sweep_expired`를 호출해야 한다.

## 검증과 한계

- 기존 테스트를 실제 접수·관찰 입력 계약에 맞게 갱신하고 `test_review_regressions.py`에 독립 검토 회귀 테스트 38개를 추가했다.
- 전체 pytest: **185개 통과**, 기존 deprecation warning 2건 유지.
- Python compileall과 Git 공백 오류 검사도 최종 검증한다.
- 단일 프로세스 메모리, 가상 지식자료, 제한된 결정론적 문자열 검사라는 기존 한계는 유지한다. 프런트엔드 통합·실제 자료·DB·LLM·인증·배포는 수행하지 않았다.
