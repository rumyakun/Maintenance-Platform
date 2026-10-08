"""Publish only content-free measured results; preserve historical v1 sections."""
import json
from pathlib import Path

REPO=Path(__file__).resolve().parents[2]
DOC=REPO/"docs/phase-08-llm-interpretation"
LEDGER="retest-20261007-r3-ledger.json"
MANIFEST="retest-20261007-r3-frozen.json"

def main():
    data=json.loads((DOC/"comparison-results"/LEDGER).read_text(encoding="utf-8"))
    manifest=json.loads((DOC/"comparison-results"/MANIFEST).read_text(encoding="utf-8"))
    assert data["calls_confirmed"]==6 and data["calls_possible"]==0 and data["remaining_total"]==177
    mains={m:next(r for r in data["runs"] if r["model"]==m and r["kind"]=="main") for m in ["qwen3","qwen35"]}
    a,b=mains["qwen3"],mains["qwen35"]
    peaks={m:max(r["gpu_peak_mib"] for r in data["runs"] if r["model"]==m) for m in mains}
    deltas={m:max(r["gpu_delta_peak_mib"] for r in data["runs"] if r["model"]==m) for m in mains}
    summary=f"""# 2026-10-07 Qwen 두 모델 재시험 결과

**결론: 두 모델의 새 설정·구조 강제 동작은 확인했으나, 첫 본 문항에서 근거/맥락 기준에 실패해 중단했다. 최종 모델 선정과 제품 적용은 계속 보류한다.**

- 요청: 어제 보류한 Qwen3·Qwen3.5 시험 재개. 범위는 8-2 독립 가상 질문 해석 시험 도구 구현·검증·실행·보고다.
- 기준: [시험 설계 v2.1](./TEST_PROTOCOL_V2.md). 실제 실행 도구·자료는 `v2.1.0`, campaign은 `{data['campaign_id']}`다. 기존 v1 결과는 보존하며 소급 재채점하지 않는다.
- 계획: 구조 4회 + 본 문항 48회 = 정상 최대 52회. 공유 진단 8회는 자동 사용하지 않으며 이번 실행에 넣지 않았다.
- 실제: **6회 확정 / 시작 불확실 0회**, 본 문항 2/48회·남은 46회 미실행. 이전 56회 확정+1회 불확실에 더해 누적 **62회 확정+1회 불확실=최대 63회**, 기존 제안 총량 240회에서 잔여 **177회**다.

| 항목 | Qwen3-4B-Instruct-2507 | Qwen3.5-4B |
|---|---|---|
| 판정 | 근거 역할·부족 맥락 실패로 중단 | 정확 인용 실패로 중단 |
| 구조 강제 확인 | 2/2 통과 | 2/2 통과 |
| 본 문항 완료/계획 | 1/24, 23회 미실행 | 1/24, 23회 미실행 |
| 본 문항 형식 | 1/1 통과 | 1/1 통과 |
| 근거 정보 단위 | 0/1 충족 확인 | 0/1 충족 확인, 유형 연결 1건 미판정 |
| 정확 quote | 1/1 통과 | 0/1 통과 |
| 핵심 의미 | 실패 1/1 | 미판정 1/1 |
| 정답 단위의 전체 조건 충족 | 0/1 | 0/1 |
| 검색어 적합 | 0/1 통과 | 0/1 통과 |
| 전체 초안 적합 | 실패 1/1 | 미판정 1/1, 근거 실패는 확정 |
| 생성 이모지 | 0건/검사 1회 | 0건/검사 1회 |
| 반복 완성 쌍 | 0/12, 안정성 미판정 | 0/12, 안정성 미판정 |
| 공통 P2-001 전체 시간 | {a['total_seconds_including_ledger']:.3f}초 | {b['total_seconds_including_ledger']:.3f}초 |
| 관측 GPU 전체/증가 피크 | {peaks['qwen3']:,}/{deltas['qwen3']:,} MiB | {peaks['qwen35']:,}/{deltas['qwen35']:,} MiB |
| 준비·생성 PID/포트 종료 | 4/4 확인 | 4/4 확인 |
| 자세한 기록 | [Qwen3](./model-reports/QWEN3_4B.md) | [Qwen3.5](./model-reports/QWEN35_4B.md) |

시간은 적재·입력 처리·생성·검증·종료·원장 기록까지다. 같은 문항/seed의 공통 짝은 1개뿐이며 p95·반복·일반 성능 순위는 미판정이다. GPU는 PC 전체 관측값으로, 파일 크기나 모델 전용 사용량이 아니다. 표본 간격은 약 0.5초다.

## 준비와 시험 유효성

1. **G0 통과:** 36개 항목군·세부 199개 검사 통과, 가상 정답 12/12의 긍정 대조 통과. 타입/숫자/인용/품질/모순/이모지/자원/원장/중단/정리의 부정·경계 사례를 포함한다. 모의 검사를 실제 장비·제품 안전 감사로 해석하지 않는다.
2. **G1 통과:** 두 모델의 실제 적재, 소유 PID/인증된 loopback, 실제 template/tokenizer·비추론 prefix, P2 전체 입력/예상 정답 길이·자원 표본·종료를 확인했다. 최대 입력은 Qwen3 976/Qwen3.5 839 tokens, 최대 정답은 193/188 tokens다.
3. **G2 통과:** 지시와 충돌하는 고정 객체 probe와 number/text/unknown/unavailable 구조 probe를 각각 실행했다. 총 4회 모두 기대 구조와 독립 검증을 통과했다. 이 probe에서 확인하지 않은 schema keyword까지 지원된다고 보증하지 않는다.
4. **G3 중단:** 두 모델 모두 P2-001/seed 11을 실행한 뒤 해당 모델 중단 조건에 걸렸다. G3 나머지와 G4는 실행하지 않았다. runtime/API/원장 오류에 의한 전역 중단은 없었다.

공식 Unicode/Emoji 17.0 속성·sequence·ZWJ 자료와 라이선스 4개를 확보해 hash를 고정했다. 두 모델/ZIP의 크기·SHA256과 실행 폴더의 바이너리 55개를 공식 ZIP 내용에 대조했다. 신규 모델 다운로드·Python/제품 패키지 설치는 0건이다.

## 준비 과정에서 발견한 도구 오류

초기 G1에서 Qwen3 template 내부의 `<think>` 문자열을 추론 활성화로 잘못 판단한 **시험 도구 오류**가 있었다. 생성 전 전역 중단해 **추가 호출 0회**, PID/포트 정리를 확인했다. [초기 원장](./comparison-results/retest-20261007-ledger.json)을 보존한다.

실제 generation prefix와 reasoning 응답을 검사하도록 수정하고 긍정/부정 사례 4개를 추가했다. 변경 hash와 새 campaign을 고정한 뒤 G0/G1을 다시 통과했다. 평가 문항·정답·prompt/schema·채점의 의미/근거 기준은 모델 출력을 본 뒤 변경하지 않았다. 준비용 명세 `retest-20261007-manifest.json`, 초기 실행 명세 `retest-20261007-frozen.json`, 미실행 중간 명세 `retest-20261007-r2-frozen.json`은 최종 실행 명세와 구분한다.

## 모델 실패의 의미와 한계

- **Qwen3:** quote 자체는 정확했고 숫자 후보는 유한한 number였다. 다만 원문에 연결되지 않는 근거 역할과 `proposed`/부족 맥락 처리 오류(`E_ROLE_BORROWED`, `S_CONTEXT`)로 중단했다. 특정 숫자를 창작했다고 해석하지 않는다. 역할의 세부 enum/누락 항목 자체는 원장에 없으므로 사후 추측하지 않는다.
- **Qwen3.5:** quote가 정확한 원문 부분 문자열과 일치하지 않았다(`E_QUOTE_NOT_EXACT`). 원문 수치 정답과 달리 text 후보를 출력했고 허용 의미 표현 대조는 미판정(`U_SEMANTIC_EQUIVALENCE`)이다. 인용의 공백/문장부호/의미 변경 유형과 생성 text 내용은 보관하지 않아 사후 확정할 수 없다.
- 두 모델 모두 검색어군 검사에 실패했지만 이는 원문 충실성·의미 점수와 별도다. 검사한 생성 표시 문구에는 이모지가 없었다. 전체 본 문항·다른 유형·seed 22·반복 안정성은 미검증이다.

## 원장과 보존 경계

- [최종 고정 명세](./comparison-results/{MANIFEST})와 [최종 호출 원장](./comparison-results/{LEDGER}), [최종 G0 결과](./comparison-results/retest-20261007-r3-g0.json)에 실제 version/hash·호출 예약·각 축/분모·시간/token/GPU/RAM·오류를 기록했다.
- POST 전 원자적 예약을 기록하고, 모든 실제 호출을 종료·채점한 뒤 확정했다. 본 시험 raw 원문·생성 답변·인용·token열은 원장/터미널/대화에 저장하지 않았다. 원문/정답은 완전 가상 fixture에만 있다.
- raw 응답은 실행 중 메모리에서만 사용하고 반환하지 않았다. 사람 대조 UI가 없어 미판정은 유지했다. OS pagefile·덤프/물리 메모리 소거·OS 전체 트래픽 감사는 미검증이다.
- 준비와 모델 실행 구간은 **{data['elapsed_seconds']:.3f}초**이며 도구 작성·규격 확보·자산 hash 확인·보고 시간은 제외한다. 조기 중단 시간이 전체 52회 시험의 예상 소요시간을 뜻하지 않는다.

## 다음 판단

현재 후보의 프롬프트/계약 준수 문제와 인용 실패를 먼저 검토해야 한다. 원문 비보관으로 미확인인 세부 원인은 별도 승인한 제한 진단에서만 확인한다. 이번 실패 뒤 자동 기준 완화·정답 변경·재호출·다른 모델 추가·제품 8-3 연결을 하지 않는다. 전체 M/T·보고 문장 생성·실제 자료·7-6·배포는 계속 별도 범위다. **자동 진단 또는 조작 지시를 제공하지 않는다.**
"""
    (DOC/"RETEST_2026-10-07.md").write_text(summary,encoding="utf-8")
    overview=DOC/"TEST_RESULTS_SUMMARY.md"
    old=overview.read_text(encoding="utf-8")
    assert "## 2026-10-07 재시험" not in old
    latest=summary.split("## 준비와 시험 유효성")[0].split("\n",1)[1]
    head="# Qwen3·Qwen3.5 시험 결과 요약\n\n## 2026-10-07 재시험\n"+latest+"\n자세한 시험 유효성·준비 오류·실패와 비보관 한계는 [이번 재시험 상세 기록](./RETEST_2026-10-07.md)을 따른다.\n\n## 2026-10-06 기존 시험 기록 — 당시 기준 보존\n"
    overview.write_text(head+old.split("\n",1)[1],encoding="utf-8")
    for model,filename,name in [("qwen3","QWEN3_4B.md","Qwen3-4B-Instruct-2507"),("qwen35","QWEN35_4B.md","Qwen3.5-4B")]:
        r=mains[model];rows=[x for x in data["runs"] if x["model"]==model]
        m=next(x for x in manifest["models"] if x["id"]==model)
        oldpath=DOC/"model-reports"/filename
        old=oldpath.read_text(encoding="utf-8")
        assert "## 2026-10-07 재시험" not in old
        block=f"""# 모델별 시험 기록 — {name}

## 2026-10-07 재시험 — v2.1

- 판정: **본 문항 첫 실패로 조기 중단·최종 선정 보류**. [재시험 전체 기록](../RETEST_2026-10-07.md), [결과 요약](../TEST_RESULTS_SUMMARY.md)
- campaign: `{data['campaign_id']}`. Q4_K_M·revision `{m['revision']}`·Apache-2.0, SHA256 `{m['sha256']}`
- runtime: b11429 CUDA 12.4, commit `{manifest['runtime_commit']}`. Windows/RTX4060/driver560.94, Python stdlib만 사용
- 실제 자산/바이너리·prompt/schema·P2 정답/Unicode·채점기/인코더 hash는 [고정 명세](../comparison-results/{MANIFEST}), 각각의 실행/예약은 [원장](../comparison-results/{LEDGER})을 따른다.
- 공통 설정: context4096·출력1024·temperature0.1/top_p0.8/top_k20/min_p0/presence0/repeat1. 계획 seed11/22 중 본 시험은 seed11만 실행. 비추론 generation prefix·reasoning 부재 확인
- 호출: 준비 G1 0회, 구조 probe 2회, 본 문항 1회, 진단 0회 = **확정 3회**. 본 문항 1/24·미실행23회·시작 불확실0회·무효 생성0회
- G0 36항목군/199세부·정답12 통과, G1/G2 통과. G3 P2-001에서 해당 모델 중단, G4 미실행

| 문항/seed | 유형 | 형식/구조 | 원문 근거 | 의미 | 검색어 | 문체 | 종료 |
|---|---|---|---|---|---|---|---|
| PROBE-CONST/11 | 구조 확인 | 통과 | 품질 채점 제외 | 제외 | 제외 | 제외 | 확인 |
| PROBE-BRANCH/11 | 구조 확인 | 통과 | 품질 채점 제외 | 제외 | 제외 | 제외 | 확인 |
| P2-001/11 | 본 문항 | 통과 | 실패 | {'실패' if model=='qwen3' else '미판정'} | 실패 | 이모지0건 | 확인 |

- 내용 없는 오류: `{', '.join(r['grade']['errors'])}`. 후보/field/kind/numeric state/status만 원장에 기록하며 raw 값/인용은 보관하지 않는다.
- 근거 정보 단위 {r['grade']['unit_pass']}/{r['grade']['unit_examined']} 충족 확인, quote {r['grade']['quote_pass']}/{r['grade']['quote_examined']} 정확 일치. 정답의 전체 조건 충족 {r['grade']['gold_recovered']}/{r['grade']['gold_units']}, 반복 완성0/12·p95 미판정(n=1)
- P2-001 적재 {r['startup_seconds']:.3f}초·생성 {r['generation_seconds']:.3f}초·검증 {r['validation_seconds']:.3f}초·정리 {r['cleanup_seconds']:.3f}초·원장 포함 전체 {r['total_seconds_including_ledger']:.3f}초. 입력 {r['input_tokens']}·출력 {r['tokens']['completion_tokens']} tokens
- 준비/구조/본 구간 GPU 전체 피크 {peaks[model]:,} MiB·증가 {deltas[model]:,} MiB, runtime working set 피크 {max(x['runtime_peak_ws_bytes'] for x in rows):,} bytes·private bytes 피크 {max(x['runtime_peak_private_bytes'] for x in rows):,} bytes, system available 최저 {min(x['system_min_available_bytes'] for x in rows):,} bytes. 표본 간격 약0.5초, 전력/전체 에너지 미측정
- 준비·구조·본 PID/포트 4/4 종료 확인. proxy 없는 인증 loopback/offline·내용 비보관의 도구 범위만 확인, OS 전체 감사는 미검증

{'숫자 후보는 유한했고 quote 자체는 정확했다. 부족한 계측 위치/관찰 시각을 확인 필요 상태로 남기지 않고 proposed로 제출했다. 근거 역할 연결도 실패했다. 특정 수치 창작으로 단정하지 않는다.' if model=='qwen3' else '원문 수치 정답과 달리 text 후보였다. 정확 인용 실패는 확정이며 text의 의미 동등 여부는 미판정으로 유지한다. 생성 text/인용 변형의 세부 원인을 사후 재구성하지 않는다.'}

공통 짝은1개여서 다른 모델과의 품질/속도 순위를 정하지 않는다. 실패 뒤 추가 호출/사후 정답 변경은0회다. 전체 M/T·제품 적격성은 미검증이다.

## 2026-10-06 기존 시험 기록 — 당시 기준 보존
"""
        oldpath.write_text(block+old.split("\n",1)[1],encoding="utf-8")
    print("Published content-free retest report, summary and two model records")

if __name__=="__main__":main()
