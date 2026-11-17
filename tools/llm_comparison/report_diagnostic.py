"""Summarize only content-free ledger data. Historical reports remain intact."""
import collections
import json
from pathlib import Path

REPO=Path(__file__).resolve().parents[2]
DOC=REPO/"docs/phase-08-llm-interpretation"
LEDGER=DOC/"comparison-results/diagnostic-20261007-ledger.json"
TITLE="## 2026-10-07 파트별 진단·프롬프트 비교"
PARTS={"quote":"근거 문구 복사","facts":"사실·값·품질 추출","context":"부족 맥락 판단","roles":"근거 역할 연결(별도 수정시험)","integrated":"별도 통합 문항"}
MODELS={"qwen3":"Qwen3","qwen35":"Qwen3.5"}

def write(path,body):path.write_text(body.rstrip()+"\n",encoding="utf-8")
def prepend(path,section):
    body=path.read_text(encoding="utf-8")
    if TITLE in body:raise ValueError("already reported")
    head,tail=body.split("\n",1);write(path,head+"\n\n"+section+"\n\n"+tail.lstrip())

def passed(s):return s["axes"].get("draft",{}).get("pass",0)
def score(s):return f'{passed(s)}/{s["planned"]}'
def verdict(b,r):
    bp,rp=passed(b),passed(r)
    if rp==r["planned"]:return "이 표본에서 보완으로 통과" if rp>bp else "기본·보완 모두 통과; 추가 효과 미확인"
    if rp<bp:return "보완 후 악화; 해결되지 않음"
    if rp>bp:return "부분 개선; 오류 남음"
    return "단순 보완 효과 미확인; 오류 남음"

def table(d,models=("qwen3","qwen35")):
    rows=["| 파트 | 모델 | 기본 통과 | 보완 통과 | 보완 반복 통과 | 판단 |","|---|---|---:|---:|---:|---|"]
    for part,label in PARTS.items():
        for model in models:
            p=d["summary"][model][part];b,r=p["baseline"],p["revised"]
            rep="seed1개; 미검증" if part=="integrated" else f'{r["repeat_pass"]}/3문항'
            rows.append(f'| {label} | {MODELS[model]} | {score(b)} | {score(r)} | {rep} | {verdict(b,r)} |')
    return "\n".join(rows)

def details_text(diagnostics):
    notes=[]
    for x in diagnostics:
        if "quote_class" in x:notes.append(f'인용 분류={x["quote_class"]}, 길이 {x.get("expected_length","미기록")}→{x.get("actual_length",x.get("quote_length","미기록"))}')
        if "actual_role" in x:notes.append(f'추가/잘못 연결한 역할={x["actual_role"]}')
        if "extra_roles" in x or "missing_roles" in x:notes.append(f'추가 역할={",".join(x.get("extra_roles",[])) or "없음"}; 누락 역할={",".join(x.get("missing_roles",[])) or "없음"}')
        if "actual_missing_context" in x:notes.append(f'상태 {x.get("actual_status")}→기대 {x.get("expected_status","미기록")}; 부족 {",".join(x["actual_missing_context"]) or "없음"}→기대 {",".join(x.get("expected_missing_context",[])) or "미기록/없음"}')
        elif "actual_kind" in x:notes.append(f'{x.get("field")}: kind={x["actual_kind"]}, 기대={",".join(x.get("expected_kinds",[])) or "해당 후보 없음"}; 품질={x.get("actual_quality",x.get("actual_status"))}')
    return "; ".join(dict.fromkeys(notes)) or "내용 없는 오류 코드만 기록"

def failure_table(d,models=("qwen3","qwen35")):
    groups={}
    for r in d["runs"]:
        if r["kind"]!="main" or r["model"] not in models or not r.get("grade",{}).get("errors"):continue
        g=r["grade"];detail=details_text(g.get("diagnostics",[]));codes=" / ".join(g["errors"])
        key=(r["case"],r["model"],r["variant"],codes,detail)
        groups.setdefault(key,[]).append(r["seed"])
    rows=["| 문항 | 모델·조건·seed | 실패 코드 | 내용 없는 세부 진단 |","|---|---|---|---|"]
    for (case,model,variant,codes,detail),seeds in groups.items():rows.append(f'| {case} | {MODELS[model]}·{"기본" if variant=="baseline" else "보완"}·{",".join(map(str,seeds))} | {codes} | {detail} |')
    return "\n".join(rows)

def main():
    d=json.loads(LEDGER.read_text(encoding="utf-8"));assert d["calls_confirmed"]==116 and d["calls_possible"]==0 and d["global_stop"] is None and "ended_utc" in d
    correction=json.loads((DOC/"comparison-results/diagnostic-roles-20261007-ledger.json").read_text(encoding="utf-8"))
    assert correction["calls_confirmed"]==24 and correction["calls_possible"]==0 and not correction["global_stop"] and "ended_utc" in correction
    physical_runs=d["runs"]+correction["runs"]
    d["runs"]=[r for r in d["runs"] if r["part"]!="roles"]+[r for r in correction["runs"] if r["kind"]=="main"]
    for mid in MODELS:d["summary"][mid]["roles"]=correction["summary"][mid]
    runs=d["runs"];mainrows=[r for r in runs if r["kind"]=="main"]
    assert len(mainrows)==112 and len(physical_runs)==144
    elapsed=d["elapsed_seconds"]+correction["elapsed_seconds"];minutes=elapsed/60
    fmt=sum(r["grade"]["axes"]["format"]=="pass" for r in mainrows);style=sum(r["grade"]["axes"]["style"]=="pass" for r in mainrows)
    q3=d["summary"]["qwen3"];q35=d["summary"]["qwen35"]
    summary=f'''{TITLE}

**초기116회와 역할 수정24회, 총140회를 실행했다. 일부 실패는 프롬프트 보완으로 개선됐지만 맥락·근거·통합 오류가 남아 단순 prompt 수정만으로 전체 해결을 확인하지 못했다. 최종 선정·제품 적용은 보류한다.**

- 생성 **140회 확정 / 시작 불확실0회**: 초기116회(구조4+파트96+통합16), 별도 역할 수정24회. 생성 없는G1 실행4회를 포함해 프로세스144개 모두 종료·포트 반환했다.
- 초기 실행318.109초·수정 실행{correction["elapsed_seconds"]:.3f}초, **두 캠페인 실행시간 합계{elapsed:.3f}초(약{minutes:.1f}분)**. 도구 작성·자산 hash 검증·수정 준비·보고 정리는 별도다. 패키지/실행 오류는0회다.
- 제가 작성한 초기 역할 채점기의 유효 추가 역할 오차단과 인용 번호 설명 누락으로 **초기 역할24회는 모델 비교에서 제외**했다. 원본/호출 기록을 보존하고, 수정 조건을 새로 고정해 재시험했다. 나머지 비교와 분리한다.
- 유효 본 진단112회의 형식 **{fmt}/112회**, 생성 이모지 없는 문체 **{style}/112회**. 제외24회도 호출 예산에는 포함한다. 형식 통과를 사실·근거 통과로 계산하지 않는다.
- 누적 **202회 확정+과거 불확실1회=최대203회**, 제안 총량240회에서 잔여 **37회**. 초기116회 완료 시점의 최대179회/잔여61회에서 추가24회를 차감했다. 추가 호출은 자동 수행하지 않는다.

{table(d)}

숫자는 **조건별 통과한 답변/예정 답변**이다. 파트별6회는3문항×seed2개, 통합4회는새4문항×seed1개다. 맥락/역할 시험은 올바른 후보·인용을 제공하므로 원문부터의 추출 능력을 뜻하지 않는다. 기본 파트 prompt는 과업별로 분리한 지시이며 이전 v2.1의 종합 점수와 직접 비교하지 않는다.

채점기의 사실 누락 중복·다른 타입의 미판정·실패보다 미판정 우선 문제를 새 버전에서 수정했다. 기존 원장/점수는 보존했다. [상세 원인과 사례](./DIAGNOSTIC_RESULTS_2026-10-07.md), [실행 전 고정 설계](./DIAGNOSTIC_PROTOCOL_2026-10-07.md), [역할 수정 이유·별도 기준](./ROLE_DIAGNOSTIC_CORRECTION_2026-10-07.md), [Qwen3 기록](./model-reports/QWEN3_4B.md), [Qwen3.5 기록](./model-reports/QWEN35_4B.md)를 참조한다.
'''
    resources=[]
    for mid,label in MODELS.items():
        rs=[r for r in physical_runs if r["model"]==mid]
        setup=next(r for r in rs if r["kind"]=="setup")
        setups=[r for r in rs if r["kind"]=="setup"]
        resources.append(f'| {label} | {max(r["max_input_tokens"] for r in setups)} | {max(r["max_expected_output_tokens"] for r in setups)} | {max(r.get("gpu_peak_mib",0) for r in rs)} MiB | {max(r.get("gpu_delta_peak_mib",0) for r in rs)} MiB | {max(r["total_seconds_including_ledger"] for r in rs):.3f}초 |')
    core=["format","evidence","meaning","recall","style"]
    core_rows=[]
    for mid,label in MODELS.items():
        for variant in ["baseline","revised"]:
            rs=[r for r in mainrows if r["model"]==mid and r["part"]=="integrated" and r["variant"]==variant]
            passed_core=sum(all(r["grade"]["axes"][a] in {"pass","not_applicable"} for a in core) for r in rs)
            search=sum(r["grade"]["axes"]["search"]=="pass" for r in rs)
            core_rows.append(f'| {label} | {"기본" if variant=="baseline" else "보완"} | {passed_core}/4 | {search}/4 | {sum(r["grade"]["axes"]["draft"]=="pass" for r in rs)}/4 |')
    detailed=f'''# 2026-10-07 파트별 진단 결과

{summary}

## 원인 해석

기존 호출 실패와 새 답변 실패를 구분한다. 초기 G0 **93개**(새 정답16개·이전 정답12개 포함), 양 모델 G1, 구조 확인4회 모두 통과했고 실행·시간·자원·정리 오류0회다. 그러나 초기 역할 채점에서 유효한 추가 역할도 탈락시킨 도구 결함과0시작 번호 설명 누락을 발견했다. 해당24회 점수는 제외했다. 수정G0 **26개**는 최소 역할뿐 아니라 원문에 근거가 있는 모든 추가 역할을 통과시켜야 한다. 수정 캠페인은 양 모델G1을 재확인했으며 동일 schema/API의 직전G2 통과를 재사용했다. 패키지 누락은 이번 원인이 아니다.

Qwen3의 전달 수치 기본 추출은 올바른 사실을 포함했지만 품질을 observed로 올렸다. 구체적인 품질·타입 지시를 준 보완에서는 이 문항이 두 seed에서 통과했다. 모름/확인 불가 기본 추출의 누락도 보완에서 통과했다. 따라서 이 범위는 모델 교체 전에 명시적 계약 설명으로 개선할 수 있다.

Qwen3.5의 P2-001 문구 복사는 기본·보완 모두 원문42자→43자로 바뀌었으며 공백 제거 후 동일했다. 사실을 바꾸었다고 단정할 수 없지만 글자 그대로 인용해야 하는 계약에는 실패다. P2-007은 기본에서 통과하고 보완에서 실패해 길고 강한 지시가 오히려 악화된 사례도 확인했다. 정확 인용을 prompt만으로 안정화했다고 판단할 수 없다.

Qwen3.5의 P2-001 기본 사실 추출에는 number 대신 text, 정답 계약 밖의 추가 phenomenon/operating_context 후보, 숫자와 lexeme 관계 불일치가 있었다. 보완에서는 필요한 number·단위·품질 사실을 복구했지만 추가 phenomenon 후보가 남았다. 이를 원문 밖의 허위 사실이라고 확정하지 않고 **고정 정답 계약 밖의 후보**로 기록한다. 생성 본문을 보관하지 않으므로 해당 추가 text의 의미 동등성/중복 여부는 이 기록만으로 확정하지 못한다. P2-003의 unavailable을 text로 바꾸던 문제는 보완에서 통과했다.

아래 표의 부족 항목과 역할은 값/인용 본문을 저장하지 않고 비교한 결과다. 맥락·역할 보완의 효과와 잔여 오류를 확인하고, 통합에서 다시 실패하면 단순 작업 분리의 통과를 전체 해결로 간주하지 않는다. 틀린 맥락은 사실 포함률에서 중복 벌점 처리하지 않으며, 명확한 타입/근거 오류는 미판정에 가리지 않는다.

부족 맥락은 정답이 주어진 분리 조건에서도 오류가 남았다. Qwen3는 보완 P2-001에서 실제 존재하는 단위까지 부족 목록에 넣고 목록이 비어 있지 않은데 proposed를 출력했다. Qwen3.5는 그 문항이 개선됐지만 상대 시각과 모든 맥락이 명시된 문항에서 여전히 잘못된 부족 항목을 추가했다. 따라서 복사 실패만 해결하면 맥락 문제가 함께 사라진다고 판단할 수 없다.

## 통합 문항의 근거·의미와 검색 계약 분리

| 모델 | 조건 | 근거·의미·사실 포함·문체 통과 | 검색어 계약 통과 | 전체 초안 통과 |
|---|---|---:|---:|---:|
{chr(10).join(core_rows)}

Qwen3 보완 H-002는 근거·의미·사실 포함 검사를 통과하고 검색어 검사만 실패했다. H-004는 두 모델 모두 사실 후보를 생성하지 않는 핵심 판단이 통과했지만 검색어 계약에서 실패했다. 반면 H-001의 단위/품질/맥락·역할, H-003의 unavailable/unknown 구분에는 실제 핵심 실패가 남았다.

검색어는 정확 부분 문자열·장비/주제 그룹·고정 허용 목록을 검사한다. 새 H-002 허용 목록에는 원문에 존재하는 ‘온도계/출구 온도계’가 빠져 있어 정상적인 검색어도 탈락할 가능성이 있다. **검색 실패 전부를 잘못된 검색어라고 단정하지 않는다.** 생성 검색어 본문이 없어 어느 조건에 걸렸는지 소급 판정하지 않으며 검색 허용 규격은 후속 설계 보완 대상으로 기록한다. 현재 점수는 사후 완화하지 않는다. 근거·의미 축을 따로 보면 종합0/4가 모든 해석이 실패했다는 뜻은 아니다.

## 내용 없는 실패 기록

{failure_table(d)}

`E_QUOTE_NOT_EXACT`: 정확 인용 불일치. `E_VALUE_KIND`: 고정 사실 타입 불일치. `E_FACT_UNGROUNDED`/`E_CLAIM_UNGROUNDED`: 해당 필드·값에 고정 정답 대응 없음. `S_QUALITY`: 직접/전달/추정·미지정 품질 불일치. `S_CONTEXT`: 상태/부족 목록 불일치. `E_ROLE_*`: 인용 역할 누락·다른 근거 연결. `Q_MISSING_FACT`: 실제 필요한 사실이 포함되지 않음. `Q_TERM_GROUP`: 고정 검색어 계약 불일치. `U_SEMANTIC_EQUIVALENCE`: 해당 text 의미 동등은 미판정. 확인된 실패는 종합 실패를 우선한다.

## 실행·설정·보존 확인

| 모델 | G1 최대 입력 token | G1 최대 정답 token | GPU 전체 피크 | 기준 대비 증가 피크 | 가장 긴 요청(원장 예약·1차 기록 포함) |
|---|---:|---:|---:|---:|---:|
{chr(10).join(resources)}

GPU 전체 피크에는 바탕화면/다른 앱의 사용이 포함된다. 입력≤2560·출력≤1024, 요청80초·캠페인30분 한도 안에서 완료했다. 요청마다 새 프로세스·thinking 비활성·단일 동시 요청·seed11/22·temperature0.1/top_p0.8/top_k20/min_p0/presence0/repeat1이다. OS 파일 캐시는 통제하지 않았다. 전력·OS 전체 외부 통신·물리적 소거는 미검증이다.

- [실행 전 고정 설정](./comparison-results/diagnostic-20261007-frozen.json): 자료/정답/prompt/schema/실행 소스·Unicode hash17개, 기존 검증 자산55개, 제품·기존 v2/결과 보존 기준.
- [호출·측정·세부 채점 원장](./comparison-results/diagnostic-20261007-ledger.json): 중복 없는 예약116개, 확정116·불확실0, 생성 본문·인용·값 비보관.
- [역할 수정 고정 설정](./comparison-results/diagnostic-roles-20261007-frozen.json)·[별도 원장](./comparison-results/diagnostic-roles-20261007-ledger.json): 새hash16개·확정24회·불확실0회, 초기 역할24회 점수는 제외하고 소급 재채점하지 않음.
- [도구 안내](../../tools/llm_comparison/diagnostic/README.md): 실행 전 기준과 진단 실패 계속/도구 실패 중단 정책. 출력 후 prompt/정답/schema/채점 기준을 변경하지 않았다. 실패 답변 자동 수리·재호출0회.

## 보완 판단과 남은 범위

단순 prompt 보완이 도움이 되는 항목과 남는 항목은 위 표에서 구분된다. 정확 인용에는 서버가 분할한 근거 ID를 모델이 선택하고 서버가 원문을 복사하는 방식, 부족 맥락에는 명시 입력에 기반한 규칙 계산, 역할에는 고정 구간과 허용 역할 검증을 다음 대책으로 검토할 수 있다. **이번에 그 대책을 구현/시험한 것은 아니며 올바른 구간 선택 자체는 별도 검증 대상**이다. 추가 후보는 허용 field/중복 규격을 더 명확히 할 수 있으나 현재 정답을 사후 완화하지 않는다.

본 결과는 파트3문항×seed2개, 통합4문항×seed1개의 작은 합성 진단이다. 한국어 표현 전체·상충/부정의 사실 추출·장문·전체 M/T·제품 세션/안전·전문가/실제 사용자 평가를 대체하지 않는다. 파트별 사실 추출에는 상충 문항이 없고, 맥락·역할에는 올바른 입력을 제공했다. 기본/보완 간 개선을 한 문장 또는 모델 크기/양자화의 인과 효과로 확정하지 않는다.

같은8-2 안에서 제한적인 prompt 정리/고정 구간·규칙 대책의 별도 검증이 후속 후보다. 추가 시험/최종 선정·제품8-3 이후는 별도 요청에서 범위를 정한다. 제품 API·UI·보고 문장·실제 자료·7-6·커밋/푸시·배포를 진행하지 않았다. 자동 진단 또는 조작 지시를 제공하지 않는다.
'''
    write(DOC/"DIAGNOSTIC_RESULTS_2026-10-07.md",detailed)
    prepend(DOC/"TEST_RESULTS_SUMMARY.md",summary)
    for mid,name in [("qwen3","QWEN3_4B.md"),("qwen35","QWEN35_4B.md")]:
        rs=[r for r in mainrows if r["model"]==mid]
        section=f'''{TITLE}

사용자 요청의 원인 분리·고정 prompt 비교를 수행했다. **{MODELS[mid]} 생성70회(초기58+수정역할12), 불확실0회**다. 초기 역할12회는 채점 결함·번호 설명 누락으로 비교에서 제외하고 원본/호출 기록을 보존했다. 유효 본 진단56/56회, 형식{sum(r["grade"]["axes"]["format"]=="pass" for r in rs)}/56·이모지 없는 문체{sum(r["grade"]["axes"]["style"]=="pass" for r in rs)}/56이다. 실제 제품 적격/최종 선정 시험은 아니다.

{table(d,(mid,))}

{failure_table(d,(mid,))}

맥락/역할에는 고정된 사실/인용을 제공했다. 기본 파트 prompt는 종전 통합 prompt와 다른 과업별 지시다. 통합 문항은 새 표현·값이지만 seed1개이며 표본이 작다. 기존 시험을 소급 재채점하지 않았다. [전체 진단 결과](../DIAGNOSTIC_RESULTS_2026-10-07.md), [고정 설계](../DIAGNOSTIC_PROTOCOL_2026-10-07.md), [호출 원장](../comparison-results/diagnostic-20261007-ledger.json)을 참조한다. 추가 호출·최종 선정·제품8-3 이후는 별도 요청 대상이다.
'''
        prepend(DOC/"model-reports"/name,section)
    print(json.dumps({"reported":True,"files":4,"elapsed_seconds_initial":d["elapsed_seconds"],"elapsed_seconds_correction":correction["elapsed_seconds"],"elapsed_seconds_sum":elapsed},ensure_ascii=True))

if __name__=="__main__":main()
