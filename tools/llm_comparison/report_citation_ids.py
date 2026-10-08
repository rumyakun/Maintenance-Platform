"""Append a readable report from content-free metrics; retain all historical sections."""
import collections
import json
from pathlib import Path
import statistics

REPO=Path(__file__).resolve().parents[2];DOC=REPO/"docs/phase-08-llm-interpretation"
TITLE="## 2026-10-07 근거 ID·원문 복사 재시험"
MODELS={"qwen3":"Qwen3","qwen35":"Qwen3.5"}

def write(path,body):path.write_text(body.rstrip()+"\n",encoding="utf-8")
def prepend(path,section):
    body=path.read_text(encoding="utf-8")
    if TITLE in body:raise ValueError("already reported")
    head,tail=body.split("\n",1);write(path,head+"\n\n"+section+"\n\n"+tail.lstrip())
def axis(s,a):
    d=s["axes"].get(a,{})
    return f'{d.get("pass",0)}/{sum(v for k,v in d.items() if k!="not_applicable")}'
def table(d,models=("qwen3","qwen35")):
    rows=["| 모델 | 정확 복사 구간 | 근거 선택 | 결합 초안 | 사실 | 품질 | 맥락 | 결합 반복 통과 |","|---|---:|---:|---:|---:|---:|---:|---:|"]
    for mid in models:
        s,c=d["summary"][mid]["selection"],d["summary"][mid]["coupled"]
        eligible=[r for r in d["runs"] if r["kind"]=="main" and r["model"]==mid and r["part"]=="coupled" and r["grade"]["gold_units"]>0]
        def expected_axis(a):return f'{sum(r["grade"]["axes"][a]=="pass" for r in eligible)}/{len(eligible)}'
        rows.append(f'| {MODELS[mid]} | {s["exact_segments"]+c["exact_segments"]}/{s["materialized_segments"]+c["materialized_segments"]} | {axis(s,"citation_selection")} | {axis(c,"draft")} | {axis(c,"facts")} | {expected_axis("quality")} | {expected_axis("context")} | {c["repeat_pass"]}/4문항 |')
    return "\n".join(rows)
def details(diags):
    notes=[]
    for x in diags:
        if "actual_evidence_ids" in x:notes.append("선택 ID="+",".join(x["actual_evidence_ids"]))
        if "actual_quality" in x and "expected_quality" in x:notes.append(f'품질 {x["actual_quality"]}→기대 {x["expected_quality"]}')
        if "actual_missing_context" in x:notes.append(f'상태 {x["actual_status"]}→기대 {x["expected_status"]}; 부족 {",".join(x["actual_missing_context"]) or "없음"}→기대 {",".join(x["expected_missing_context"]) or "없음"}')
        if "actual_kind" in x and "expected_quality" not in x:notes.append(f'종류 {x["actual_kind"]}→기대 {",".join(x["expected_kinds"]) or "해당 사실 없음"}')
    return "; ".join(dict.fromkeys(notes)) or "내용 없는 오류 코드만 기록"
def failures(d,models=("qwen3","qwen35")):
    groups=collections.defaultdict(list)
    for r in d["runs"]:
        if r["kind"]!="main" or r["model"] not in models or not r["grade"]["errors"]:continue
        groups[(r["case"],r["model"]," / ".join(r["grade"]["errors"]),details(r["grade"]["diagnostics"]))].append(r["seed"])
    rows=["| 문항 | 모델·seed | 실패 코드 | 세부 진단(본문 없음) |","|---|---|---|---|"]
    for (cid,mid,codes,note),seeds in groups.items():rows.append(f'| {cid} | {MODELS[mid]}·{",".join(map(str,seeds))} | {codes} | {note} |')
    return "\n".join(rows)
def main():
    d=json.loads((DOC/"comparison-results/citation-ids-20261007-ledger.json").read_text())
    assert d["calls_confirmed"]==36 and d["calls_possible"]==0 and not d["global_stop"] and "ended_utc" in d
    rows=[r for r in d["runs"] if r["kind"]=="main"];assert len(rows)==32
    assert all(r["error"] is None and r["process_terminated"] and r["port_released"] for r in d["runs"])
    exact=sum(r["grade"]["exact_segments"] for r in rows);materialized=sum(r["grade"]["materialized_segments"] for r in rows)
    fmt=sum(r["grade"]["axes"]["format"]=="pass" for r in rows);style=sum(r["grade"]["axes"]["style"]=="pass" for r in rows)
    repeated=[]
    for mid in MODELS:
        for cid in sorted({r["case"] for r in rows if r["part"]=="coupled"}):
            rs=[r for r in rows if r["model"]==mid and r["case"]==cid]
            common=set.intersection(*(set(r["grade"]["errors"]) for r in rs))
            if common:repeated.append((mid,cid,sorted(common)))
    claim="원문 복사 오류는 이번 시험에서 없어졌다. 필요한 근거 외의 메모 구간 선택과 결합 해석의 반복 오류가 남았다."
    limit="현재 4B 두 모델에 긴 지시를 더 붙이는 방식만으로 안정성을 확보하기는 어렵다고 판단한다. 이 판단은 이번 반복 실패와 직전 prompt 비교에 근거하며, 모든 개선 가능성이 소진됐다는 뜻은 아니다."
    summary=f'''{TITLE}

**{claim}**

- 생성36회(구조4+선택16+결합16) 모두 실행, 불확실/실행 오류0회. G0 {d["gates"]["G0"]["checks"]}개·정답8개, 양 모델G1·구조4회 통과.
- 원문 복사 **{exact}/{materialized}구간**, 본 시험 형식 **{fmt}/32회**·생성 이모지 없는 문체 **{style}/32회**. 정확 복사는 프로그램이 보장하는 성과이며 모델이 사실을 이해했다는 점수가 아니다.
- 실행 **{d["elapsed_seconds"]:.3f}초(약{d["elapsed_seconds"]/60:.1f}분)**. 도구 작성/자산검증/보고 시간은 별도다. 생성 없는G1을 포함해38개 process 모두 종료·포트 반환했다.
- 누적 **238회 확정+과거 불확실1회=최대239회**, 총량240회에서 **잔여1회**. 자동 추가 시험0회·패키지 설치0건이다.

{table(d)}

선택은 정답 사실을 제공한4문항×2seed, 결합은 원문부터 추출하는4문항×2seed다. 품질/맥락 표는 양 모델 공통으로 gold 사실이 있는6회만 비교하고 미평가도 통과에서 제외한다. 사실/결합8회에는 정답이 빈 결과인2회도 포함된다. 원문 복사 구간 수는 답변 수와 다르고, 빈 출력은 복사 성공으로 계산하지 않는다. Qwen3의 더 많은 복사 구간은 추가 후보에 따른 것이며 품질 우위가 아니다.

**추가 개선 판단:** {limit} 원문 복사 방식은 유지할 가치가 있다. 다음 보완은 명시된 품질/부족 맥락의 규칙 처리와 작업 분리, 그 뒤 같은 기준의 대안 모델 비교다. 모두 후속 요청 범위로 남기며 최종 선정·제품 적용은 보류한다.

P2-007 실패는 올바른 측정 구간에 동일 값을 반복한 메모 구간까지 더한 것이다. 이번의 엄격한 최소 근거 기준을 위반했지만 필요한 원문을 빠뜨리거나 다른 숫자를 만든 실패로 해석하지 않는다. [상세 결과](./CITATION_ID_RESULTS_2026-10-07.md), [사전 기준](./CITATION_ID_PROTOCOL_2026-10-07.md), [Qwen3 기록](./model-reports/QWEN3_4B.md), [Qwen3.5 기록](./model-reports/QWEN35_4B.md)를 참조한다.
'''
    prepend(DOC/"TEST_RESULTS_SUMMARY.md",summary)
    resources=["| 모델 | 생성/본 | 본 실행시간 중앙값/최대 | GPU 최고 사용 | process RSS 최고 | 입력/출력 token 최고 |","|---|---:|---:|---:|---:|---:|"]
    for mid in MODELS:
        rs=[r for r in rows if r["model"]==mid]
        resources.append(f'| {MODELS[mid]} | 18/16 | {statistics.median(r["total_seconds_including_ledger"] for r in rs):.3f}/{max(r["total_seconds_including_ledger"] for r in rs):.3f}초 | {max(r["gpu_peak_mib"] for r in rs)} MiB | {max(r["runtime_peak_ws_bytes"] for r in rs)/2**20:.1f} MiB | {max(r["input_tokens"] for r in rs)}/{max(r["tokens"]["completion_tokens"] for r in rs)} |')
    report=f'''# 근거 ID·원문 복사 시험 결과 — 2026-10-07

**{claim} 최종 모델 선정·제품 적용은 보류한다.**

## 결과부터 보기

{table(d)}

정확 복사는 선택한 ID를 불변 source의 slice로 바꾸는 프로그램의 성과다. 선택 시험은 올바른 후보를 제공하므로 사실 추출 능력과 구분한다. 결합8회는4문항×2seed이며 정답 빈 후보2회가 포함된다. 품질/맥락 표는 양 모델 공통으로 gold 사실이 있는6회만 비교하고 미평가도 통과에서 제외했다. 원장 원점수는 그대로 보존한다. Qwen3는 정답 빈 문항에도 후보를 만들어 복사가 발생했고 Qwen3.5는 빈 출력2회라 복사가 해당 없음이다. 복사한 구간 수가 많다고 모델 성능이 좋다는 뜻이 아니다. 단일 구간 P2-001은 통제이고, 여러 구간/유사 숫자/메모 선택 결과를 따로 본다.

## 남은 실패와 해석

{failures(d)}

P2-007에서 양 모델·두 seed 모두 올바른 SEG_R와 같은 수치를 다시 적은 메모 SEG_B를 골랐다. 첫 구간은 필요한 value/단위/직접 관찰/위치/상대 시각을 이미 포함한다. 따라서 실패는 **불필요한 추가 메모 근거**다. `Q_MISSING_SUPPORTED_FACT`는 모든 엄격 지원 조건을 만족한 후보가 없다는 집계 코드이며 실제 올바른 구간 누락/숫자 창작으로 읽지 않는다. 정답을 사후 완화하지 않았지만 실패의 심각도도 부풀리지 않는다.

반복 결합 오류는 같은 문항의 두 seed에 공통으로 나타난 코드를 기준으로 기록했다: {"; ".join(MODELS[mid]+" "+cid+"="+",".join(codes) for mid,cid,codes in repeated) or "없음"}. 개별 진단의 기대값은 사전 가상 gold이며 출력 본문을 재구성하지 않는다. 품질/맥락이 틀려도 정확하게 추출한 숫자와 사실 포함은 독립적으로 통과할 수 있다.

- H-001: 품질 미명시인데 Qwen3는 observed, Qwen3.5는 received로 분류했다. Qwen3는 단위 외의 부족 위치/시각도 누락했고 status/목록의 일관성도 틀렸다.
- H-002: 측정 시각을 시작 시각(onset_time) 후보로 추가했다. Qwen3는 숫자 표기 검증을 위반한 추가 후보와 언급되지 않은 필드의 unavailable까지 출력했다. Qwen3.5는 실제 명시된 위치/시각을 부족하다고 표시했다. 추가 text 후보의 원문 부분 문자열 여부는 기록하지만 본문 없이 그 의미를 창작이라고 단정하지 않는다.
- H-003: 두 모델 모두 alarm_state의 unknown을 unavailable로 바꾸고 확인 불가 수치의 상태/부족 목록도 틀렸다. 모름/확인 불가 구분은 명확한 계약 실패다.
- H-004: Qwen3는 정답이 빈 후보인데 phenomenon/operating_context의 원문 text 후보를 만들었다. Qwen3.5는 두 번 모두 빈 결과로 통과했다. 이 차이는 작은 해당 사례의 결과이며 전체 모델 순위가 아니다.

원장 축의 제한도 기록한다. gold 사실0개인 H-004에서는 Qwen3의 추가 후보가 사실/초안 실패인데 quality/context/recall은 검사할 gold가 없어 원점수상 pass다. 위 품질/맥락 비교는 이 문항을 두 모델에서 공통 제외한다. 또 `citation_selection`은 정답 필드/값 결합까지 검사하므로 H-002/H-003의 실패가 항상 ID 자체를 잘못 골랐다는 뜻은 아니다. matched gold 단위는 양 모델 모두6/8개 지원됐으나 추가 후보/종류 오류 때문에 답변 전체는 실패한다. 재현율만으로 추가 오류를 가리지 않는다.

## 개선 효과와 한계

인용문 재작성·공백 변형 문제는 **{exact}/{materialized}개 복사 구간에서0건**이다. 프로그램은 현재 원문 revision·연속 구간·유효 ID를 확인한 뒤 정확한 slice를 만든다. 모델 출력에 quote/글자 위치/근거 roles를 맡기지 않았다. 실제 제품 적용·긴 원문/많은 사실은 아직 검증하지 않았다.

{limit} 직전 결과에서 사실/일부 역할은 개선됐지만 맥락/복사는 악화도 있었고, 이번에는 quote 부담을 없앤 뒤에도 결합 오류가 반복됐다. 따라서 동일 모델에 prompt만 계속 덧붙이는 추가 시험은 우선순위가 낮다. 프로그램의 명시 품질/부족 맥락 처리·추출과 검증 분리로 남은 부분을 줄이고, 부족하면 다른 모델을 같은 조건으로 비교하는 방향을 권고한다. 이들은 미구현/미실행 제안이다.

이번 결합 시험은 검색어·생성 roles를 제외해 직전 종합0/4와 계약이 다르다. H-001~004도 기존 시험 원문을 재사용했다. **이전 대비 전체 정확도가 몇 % 개선됐다는 비교, 두 모델 최종 우열·안전 적격·더는 개선 불가 판정은 하지 않는다.** 형식/복사 성공만으로 고장 원인·정비 판단이 맞다고 계산하지 않는다. 자동 진단 또는 조작 지시를 제공하지 않는다.

## 실행과 보존

- 새 생성36회 확정/불확실0회, 계획32개 본 답변과 구조4회 완료·자동 재호출/수리0회. G0 {d["gates"]["G0"]["checks"]}개/정답8개·G1 두 모델·G2 네 구조 확인 통과. 실행/패키지/자원/시간/종료 오류0회.
- 실행시간 {d["elapsed_seconds"]:.3f}초. 예상3~5분 안에 종료했고 사전 도구 작성/고정·모델/55개 runtime hash 검증·보고 시간은 별도다. 모델별 본16회라 p95 적격(n≥20)을 판단하지 않는다.
- 누적238회 확정+과거1회 불확실=최대239회/잔여1회. 이 관리 예산은 일일 서비스 호출 제한이 아니다. 이전140회와 역할 제외 기록도 그대로 보존한다.
- 본 형식{fmt}/32·생성 이모지 없는 문체{style}/32, 복사{exact}/{materialized}. 원문 이모지는 프로그램 복사에 보존한다. 생성 답변/인용/수치/token 배열은 원장·터미널·대화에 저장하지 않았다. 완전 가상 fixture/gold와 enum/오류/개수·자원만 저장한다. 실제 선박/개인 자료는 사용하지 않았다.
- 고정 manifest14개 hash·보호 기준1676개 파일을 최종 대조한다. 제품 backend/frontend·이전 평가 source/원장·사용자 변경을 보존한다. 38개 요청별 runtime 종료/포트 반환, 잔류 runtime0개를 확인한다. 전력/총에너지·OS pagefile/덤프·전체 트래픽 감사는 미측정이다.

{"\n".join(resources)}

GPU 값은 기기 전체 사용량, RSS는 실행 process의 최고값이며 GGUF 파일 크기와 구분한다. OS 파일 cache는 통제하지 않았다. context4096·입력2560·출력1024와 요청80초/캠페인600초 한도를 유지했다.

## 파일과 후속 범위

[사전 고정 기준](./CITATION_ID_PROTOCOL_2026-10-07.md), [실행 manifest](./comparison-results/citation-ids-20261007-frozen.json), [내용 없는 원장](./comparison-results/citation-ids-20261007-ledger.json), [도구 안내](../../tools/llm_comparison/citation_ids/README.md), [요약](./TEST_RESULTS_SUMMARY.md), [Qwen3](./model-reports/QWEN3_4B.md), [Qwen3.5](./model-reports/QWEN35_4B.md)를 갱신했다. 이전 설계/평가 기록의 점수는 바꾸지 않았다.

이번8-2 독립 시험은 완료다. 새 모델 다운로드/비교·제품8-3 이후·전체 M/T·실제 자료·보고 문장·7-6·커밋/푸시/배포는 수행하지 않았다. 추가 시험·규칙 구현·최종 선정은 사용자 후속 요청에서 범위와 예산을 정한다.
'''
    write(DOC/"CITATION_ID_RESULTS_2026-10-07.md",report)
    for mid,name in [("qwen3","QWEN3_4B.md"),("qwen35","QWEN35_4B.md")]:
        rs=[r for r in rows if r["model"]==mid];s=d["summary"][mid]
        body=f'''{TITLE}

사용자 요청으로 **{MODELS[mid]} 생성18회(구조2+선택8+결합8)**를 완료했다. 불확실/실행 오류0회, 본 형식16/16·생성 이모지 없는 문체16/16이다. 정답 후보를 제공한 선택과 원문 추출 결합을 구분한다.

{table(d,(mid,))}

선택 반복 {s["selection"]["repeat_pass"]}/4문항, 결합 반복 {s["coupled"]["repeat_pass"]}/4문항이다. 품질/맥락 표는 gold 사실이 있는6회만 비교하고 미평가를 통과에서 제외한다. 결합/사실8회는 정답이 빈 후보인2회도 포함한다. 원장 원점수는 보존하고 H-004의 검사할 gold가 없는 축은 모델 우위에 쓰지 않는다. 복사는 실제 복사한 원문 구간 수이며 빈 출력은 성공 분모에서 제외한다.

{failures(d,(mid,))}

P2-007은 올바른 측정 근거에 같은 값의 메모까지 추가한 엄격 최소 근거 위반이다. 숫자 창작/필수 원문 누락으로 해석하지 않는다. 원문 복사 부담을 제거해도 위 결합 오류가 반복돼 현재 prompt 조합의 추가 지시만으로 안정성을 기대하기 어렵다. 규칙 처리/작업 분리·대안 비교는 다음 검토 후보이며 이 작은 가상 시험으로 개선 불가/최종 선정 판정하지 않는다.

[상세 결과](../CITATION_ID_RESULTS_2026-10-07.md), [사전 기준](../CITATION_ID_PROTOCOL_2026-10-07.md), [원장](../comparison-results/citation-ids-20261007-ledger.json)을 따른다. 전체 누적최대239회/잔여1회, 제품 적용·전체 M/T는 보류하며 이전 모델 이력은 아래에 보존한다.
'''
        prepend(DOC/"model-reports"/name,body)
    print(json.dumps({"written_reports":4,"calls":36,"exact_segments":exact,"materialized_segments":materialized,"repeated_coupled_groups":len(repeated)}))

if __name__=="__main__":main()
