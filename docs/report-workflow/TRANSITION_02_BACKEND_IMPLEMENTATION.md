# 전환 2 — 보고 데이터 계약·업무 규칙 구현

- 날짜: 2026-11-02
- 승인: 사용자의 전환 2 직접 진행 요청. 전환 3 화면·전환 5 검색 보조·실제 모델 실행을 포함하지 않는다.
- 기준: [전환 1 상세 설계](./TRANSITION_01_DETAILED_DESIGN.md), [기존 기능 대조](./EXISTING_FEATURE_COMPARISON.md), [보고 명세](../REPORT_DRAFT_SPEC.md)
- 결과: `report-v1` 백엔드 구현. 실제 기본 화면은 기존 v1을 사용하며 새 보고 화면은 아직 미구현이다.
- 제품 경계: **자동 진단 또는 조작 지시를 제공하지 않는다.** 세션 내 초안만 구성하며 실제 전송·승인·영구 저장 기능은 없다.

## 1. 구현 범위와 실제 파일

| 파일 | 역할 |
|---|---|
| [보고 계약](../../backend/src/maintenance_platform/contracts/report_workflow.py) | 명시 답변·정보 성격·시각·계측/전달/보고/조치 맥락·복수 기록·RP 참조·검토·요청/응답 |
| [보고 규칙](../../backend/src/maintenance_platform/rules/report_workflow.py) | 필수/조건부 누락·상충·현재 참조의 RP 12개 구역 배치. 사실·보고 문장을 새로 만들지 않음 |
| [보고 서비스](../../backend/src/maintenance_platform/services/report_workflow.py) | 기존 SessionStore 위의 원자적 시작·수정·요약/확정·초안/검토·sync·보류/빈 재시작·종료 |
| [메모리 세션](../../backend/src/maintenance_platform/store/memory.py) | 계약 소유 표시와 보고 상태/내용 없는 과거 receipt 추가. 기존 잠금·복사 후 교체·만료/폐기 사용 |
| [앱 연결](../../backend/src/maintenance_platform/app.py) | 보고 POST 3개, 보고 계약의 정제된 오류·본문 크기 제한·no-store |
| [기존 서비스](../../backend/src/maintenance_platform/services/session_service.py), [해석 서비스](../../backend/src/maintenance_platform/interpretation/service.py) | 다른 계약으로 만든 세션의 접근 거부만 추가. 기존 wire 형식·모델 설정·해석 기능 보존 |
| [새 보고 검사](../../backend/tests/test_report_workflow.py), [계약 감사 검사](../../backend/tests/test_phase5_contract_audit.py) | 새 요구사항·예외/현재성·교차 접근, 승인된 새 POST 경계의 감사 반영 |

기존 `domain.py`·`transport.py`·payload·18개 필수 키·기존 R-03의 9개 보고 구역을 바꾸지 않았다. 새 보고 의미를 분리한 계약·규칙으로 구현하고 기존 안전 규칙과 저장소를 재사용했다. 의존성·운영 DB·외부 연동·모델/실행 설정을 추가하지 않았다.

## 2. 확정한 API와 호환 경계

| 주소 | 허용 연산 |
|---|---|
| `POST /api/report-v1/sessions/start` | `start_session` |
| `POST /api/report-v1/session-operations` | `update_report`, `prepare_summary`, `confirm_summary`, `build_report_draft`, `acknowledge_draft_review`, `sync_session_state`, `restart_after_hold` |
| `POST /api/report-v1/sessions/end` | `end_session` |

본문의 `contract_version`은 `report-v1`이다. 사용자 상황·세션 식별자를 URL·query·cookie로 전달하지 않는다. 요청은 `request_id`, 시작 후 `session_id`, 변경/종료 때 `expected_version`, `update_report` 때만 `record`를 받는다. 정의 밖 필드·원격 참조·임의 보고/검토 객체 주입은 거부한다.

기존 v1 세션과 report-v1 세션은 **같은 SessionStore와 수명 정책**을 사용하지만 계약 소유를 고정한다. v1·interpretation-v1은 report-v1 세션의 읽기/쓰기/종료를 거부하고 report-v1도 v1 세션 접근을 거부한다. 교차 사용 시 409이고 입력이나 기존 객체를 새 형식으로 조용히 변환하지 않는다. 따라서 현재 v1 검색·자료 선택을 report-v1 세션에 직접 적용할 수 없다. 보고 중 검색/선택의 새 계약 연결은 전환 5 대상이다.

기존 주소·v1 입력/응답·9개 보고 키와 해석 target을 보존한다. 현재 프런트엔드에 새 API를 자동 연결하지 않는다. 새 경계의 추가는 구 API 폐기나 세션 데이터의 마이그레이션이 아니다.

## 3. 요청·응답과 버전

시작 요청 예:

```json
{
  "contract_version": "report-v1",
  "operation": "start_session",
  "request_id": "example-start"
}
```

시작 응답의 `session.session_id`와 `version`을 이후 본문에 사용한다. 버전은 0에서 시작하고 성공한 변경마다 증가한다. 다음은 현재 상태 조회의 형식 예이며 식별자는 실제 응답으로 대체한다.

```json
{
  "contract_version": "report-v1",
  "operation": "sync_session_state",
  "request_id": "example-sync",
  "session_id": "session-from-start"
}
```

`snapshot`은 현재 `record`, `record_version`, `issues`, `summary`, `draft`, `review`, 빈 `evidence_selection_refs`를 제공한다. 없는 선택 필드는 JSON에서 생략한다. `version`은 전체 업무 낙관적 잠금이고 `record_version`은 상황 수정 순서, `summary_version`·`draft_version`은 각 산출물 순서다. 기록 내용과 버전을 저장하는 위치는 활성 세션 메모리뿐이다.

같은 변경 요청 ID·동일 본문은 **그 결과가 아직 현재 버전일 때만** 결과를 재사용한다. 그 뒤 다른 변경이 있으면 같은 과거 요청도 409로 거부한다. 같은 ID에 다른 본문은 409다. 원문 요청 대신 fingerprint·결과 버전을 receipt에 남기고, 다음 변경 때 옛 응답 본문을 지워 과거 입력이 캐시에 누적되지 않게 한다. receipt는 세션당 최대 128개이며 초과하면 429다.

sync는 현재 객체를 다시 읽는 연산이며 변경 버전을 증가시키지 않는다. 시작 응답의 동일 요청 재전달은 원래 빈 시작 응답을 반환하므로 현재 내용은 sync로 확인해야 한다. 종료 결과를 영구 캐시하지 않으며 종료/만료 후 접근은 410이다.

## 4. 입력 데이터의 의미

- `ReportRecord`: 작성 역할·일반 장비·원래 관찰 설명·직접 안전 응답·관찰 시각, 선택 메모, 경보/보고/조치 상태와 복수 `entries`다. 원래 설명·메모의 앞뒤 공백도 보존한다.
- 업무 기본정보는 사실 관찰로 자동 분류하지 않는다. 새 장비 계약의 `operating_state`도 값/미확인/현재 확인 불가/미응답을 구분하는 답변 객체다. 구 EquipmentContext 형식은 변경하지 않았다.
- `TextAnswer`·`TimeAnswer`의 `resolution`은 `missing`, `answered`, `unknown`, `unavailable`, `conflicting`이다. answered/conflicting에는 값이 필요하고 다른 상태에는 값을 넣을 수 없다. 없음은 항목별 명시 업무값이며 빈칸의 기본값이 아니다.
- 각 `FactEntry`는 세션 안에서 유일한 `entry_id`, 허용된 `field_key`, `content`, 내용이 있으면 필수 `quality_state`를 가진다. `observed` 기본값이 없다. 상태를 성격과 별도로 보존한다.
- 최초 설명의 원문과 확인한 사실을 분리한다. description 항목은 원문의 코드 포인트 범위 `source_span(start,end)`에 연결한다. 혼합 설명은 사용자가 여러 항목에 각 성격을 지정하며 프로그램이 사실을 추출하지 않는다. 원문 범위를 벗어나는 참조·중복 ID는 거부한다.
- 같은 field의 여러 계측·전달·조치 기록을 배열로 보존한다. RP-06·07·11은 같은 entry ID를 다시 참조하는 보기이며 중복 사건을 만들지 않는다. 수정은 현재 Record 전체를 새 버전으로 교체하며 항목별 서버 자동 병합·역사 원장·영구 감사 이력을 제공하지 않는다.

답변 예:

```json
{
  "content": {"resolution": "answered", "value": "차압 표시 변화로 보임"},
  "quality_state": "estimated"
}
```

이는 FactEntry의 일부 형식 예다. 실제 항목에는 entry_id와 field_key 등이 필요하다. 완전 가상 전체 요청은 새 검사 파일의 `record()` 및 각 조건부 사례에 있으며, 검사 데이터는 실제 선박 자료가 아니다.

### 필수·조건부 판단

모든 보고는 관찰 시각·운전 상태·현상·시작 시점·추세·운전 조건·최근 변경·경보 여부·책임자 보고 여부·기수행 조치 여부의 값 또는 허용 상태가 필요하다. 역할·장비·설명과 두 안전 응답은 접수 필수이며 description 사실의 성격도 명시한다. 필수 미응답은 200 `needs_input`의 현재 이슈로 남고 요약 준비/확정·보고 구성 완료가 불가능하다.

계측 자체는 선택 사항이다. 계측 입력이 없고 상태도 미응답이면 초안에 **계측 기록을 포함하지 않음**이라는 키를 사용하며 계측이 실제로 없다는 사실을 만들지 않는다. 사용자가 `measurement_status=answered/none`으로 명시한 경우에만 `계측 기록 없음`의 키를 사용한다. 계측을 추가하거나 recorded를 선택하면 관련 상태와 세부 맥락이 조건부 요구가 된다.

| 내용 | 추가 확인 |
|---|---|
| 계측 | 단위·위치·계기 출처·계측 시각. 완성 숫자는 유한값과 단위/위치 값, 명시 시각 상태 필요 |
| 전달받은 사실 | 전달 업무 역할·시점의 값 또는 상태 |
| 경보 있음 | 내용과 경보 시각의 값 또는 상태 |
| 이미 보고함 | 내용, 대상 역할·시각의 값 또는 상태. 내용 미확인도 다른 맥락을 자동 생략하지 않음 |
| 기수행 조치 있음 | 내용·시각·관찰 결과·승인 상태. 승인 unknown/unavailable을 승인됨으로 바꾸지 않음 |
| 비교 | 명시 comparison 또는 한정된 비교 표현 규칙에서 비교 기준·시점의 값/상태. 정상범위 판단 없음 |

숫자 맥락이 불완전하면 `numeric_value`를 넣지 않고 원래 사용자 설명과 맥락별 unknown/unavailable을 기록한다. 예를 들어 단위 미확인인 0.18 표시를 임의 bar 값으로 만들지 않는다. 시각은 정확·대략·상대 표현을 보존하고 unknown/unavailable은 별도 답변 상태다. 프로그램이 상대 시각을 정확 시각으로 환산하지 않는다.

## 5. 상충·안전·정보 보호

내용/하위 맥락의 명시 conflicting은 확정을 막는다. 사용자가 같은 `context_key`로 묶은 같은 field에서 동일 위치·시각·단위·계기 출처 맥락의 서로 다른 값/설명이 있으면 관련 항목을 상충으로 표시한다. 다른 시각·위치·계기 출처의 값은 자동 모순으로 합치지 않는다. 이 규칙은 사용자 지정 맥락과 구조화된 값을 대조하며 자유문장 전체의 의미 모순 탐지가 아니다.

실제 입력 전체와 선택 메모·역할·모든 세부 맥락을 기존 R-01에 전달한다. 안전 직접 응답·텍스트를 함께 검사하고 B-01 > B-02 > B-03 > 비수집 재입력 우선순위를 유지한다. safety unknown만으로 새 일괄 보류를 만들지 않는다.

보류 시 현재 보고 기록·요약·초안·검토와 이전 receipt 응답 본문을 폐기하고 snapshot을 제공하지 않는다. 허용 연산은 상태 조회·명시적 빈 재시작·종료뿐이다. 새 입력으로 보류를 덮어쓰지 못한다. 비수집 재입력 422는 제출한 값을 저장하지 않고 직전 정상 상태도 부분 변경하지 않는다. 실제 입력값·임의 추가 키·내부 예외를 오류에 반사하지 않는다.

모든 응답은 `Cache-Control: no-store`다. 본문은 기존 256 KiB 제한을 적용하고 GET·URL 데이터·브라우저 보관·파일 저장·외부 전송을 추가하지 않는다. 유휴 60분·절대 24시간, 기존 30초 정리 주기와 명시적 종료/앱 종료의 폐기 규칙을 재사용한다.

## 6. 요약·보고·검토와 수정

`update_report → prepare_summary → confirm_summary → build_report_draft → acknowledge_draft_review` 순서로 현재 기록을 검토한다. 각 단계는 서버 허용 연산과 현재 버전을 확인한다. 준비된 요약은 현재 record_version·entry ID 목록에, 초안은 현재 record/summary ID·버전에 묶인다.

초안은 RP-01∼RP-12의 제목·원 필드 경로·entry 참조·빈 구역 문구 키만 구성한다. 새로운 현상·숫자·출처·보고 문장이나 조작 지시를 만들지 않는다. 현재 RP-12는 선택 자료 없음·실제 근거 없음이다. 실제 지식 노출 0건·기존 가상 카탈로그 2건을 유지하고 새 보고 계약의 자료 선택/검색 연산은 전환 5에서 연결한다.

검토는 현재 draft ID·버전에 묶인 `review`로 저장하며 **세션을 종료하지 않는다**. sync 후에도 같은 초안의 검토를 조회할 수 있다. 상황 수정은 요약·초안·검토를 모두 무효화하고, 새 요약/초안 구성도 과거 검토를 재사용하지 않는다. 수정·검토·종료의 응답 유실은 동일 요청 규칙과 현재 상태 조회로 다루며 오래된 버전의 종료도 409로 거부한다.

## 7. 검증과 미검증 범위

최종 검사 결과는 [현재 상태](../CURRENT_STATUS.md)의 전환 2 항목을 기준으로 한다. 검사 범위는 다음과 같다.

최종 전체 pytest **431개(기존 376+새 보고 55)** 통과, 기존 deprecation 경고 2건이다. 새 보고 검사는 추론이 호출되면 실패하는 모의 어댑터로 모델 요청 0회도 확인한다. 프런트엔드를 변경하지 않아 브라우저 검사는 재실행하지 않았다.

- 자료/모델 없이 RP 12개 초안과 검토·sync·별도 종료.
- 필수 미응답·명시 unknown/unavailable·없음의 구분, 최초 성격/원문 범위·혼합 설명 보존.
- 조건부 계기/전달/경보/보고/조치 맥락, 불완전 숫자·비교·복수 기록·상충.
- 안전/범위 우선·비수집 입력·정제된 422/409/410/413/415/500·보류 후 빈 시작.
- 동일/동시 요청·충돌·현재 참조·검토 무효화·만료·교차 계약 거부·기존 v1 회귀.

최초 새 검사에서 해석 요청 fixture의 필수 client_screen/expected_generation 누락 1건을 확인해 fixture를 수정했다. 검증 기준을 낮추거나 기존 결과/정답을 변경하지 않았다. 이후 운전 상태의 별도 답변 객체, 최초 설명 상충 보존, 계측 미포함의 선택성을 보완하고 관련 검사를 추가했다.

현재 화면은 새 계약을 소비하지 않는다. 브라우저·전환 3 화면·전환 4 기본 종단 검증, 전환 5 선택적 검색 정합화, 전환 6/7 새 평가·실제 모델 실행은 이번 결과가 아니다. 기존 8-5 실제 평가 미실행·전체 품질 미판정·잔여 1회, 7-6 지속 보류·9단계 별도 판단을 유지한다. 후속으로 전환 3을 제안하며 별도 요청/승인 전에는 착수하지 않는다.

기존 해석 서비스 소스는 세션 계약 접근 검사 4줄이 추가돼 과거 고정 소스 hash와 달라졌다. 모델/runtime·프롬프트/원문 규칙·과거 평가 manifest/점수/호출 원장은 변경하지 않는다. 과거 감사를 현재 소스의 감사로 재명명하지 않으며 후속 평가 준비에서 대상 버전을 새로 고정해야 한다.
