"""Content-free paired comparison; no historical score replacement."""
import collections
import json
from pathlib import Path
import statistics
REPO=Path(__file__).resolve().parents[2];DOC=REPO/"docs/phase-08-llm-interpretation";RESULT=DOC/"comparison-results"
TITLE="## 2026-10-07 마지막 규칙 분리 시험·대안 비교"
NAMES={"qwen3":"Qwen3 4B","qwen35":"Qwen3.5 4B","gemma":"Gemma 4 E2B QAT","exaone":"EXAONE 3.5 2.4B"}
def write(p,t):p.write_text(t.rstrip()+"\n",encoding="utf-8")
def prepend(p,t):
    body=p.read_text(encoding="utf-8")
    if TITLE in body:raise ValueError("duplicate report")
    first,rest=body.split("\n",1);write(p,first+"\n\n"+t+"\n\n"+rest.lstrip())
def table(data,filter_models=None):
    lines=["| 모델 | 전체 출력 | 역할 분리+규칙 | 분리 방식 반복 통과 | 규칙 거절 후보 | 실행 상태 |","|---|---:|---:|---:|---:|---|"]
    for d in data:
        for mid,s in d["summary"].items():
            if filter_models and mid not in filter_models:continue
            b,h=s["full"],s["hybrid"]
            state=d["model_stops"].get(mid,"완료" if b["completed"]==h["completed"]==16 else "미완료")
            lines.append(f'| {NAMES[mid]} | {b["axes"].get("draft",{}).get("pass",0)}/16 ({b["completed"]}회 처리) | {h["axes"].get("draft",{}).get("pass",0)}/16 ({h["completed"]}회 처리) | {h["repeat_pass"]}/8문항 | {h["rule_rejected"]}개 | {state} |')
    return "\n".join(lines)
def axes_table(data,filter_models=None):
    lines=["통과/실패/미채점/해당 없음 순서다. hybrid의 개별 축은 규칙 처리 후 결과다. 부적합 후보를 거절한 뒤 개별 축이 통과하더라도 답변 전체는 실패로 기록한다. 사실이 누락되어 품질·맥락을 채점하지 못한 답변은 통과로 계산하지 않는다. 복사 성공만으로 내용 전체가 맞았다고 판단하지 않는다.","","| 모델 | 방식 | 항목·근거 연결 | 누락 검사 | 품질 | 맥락 | 원문 복사 | 형식 | 이모지 금지 |","|---|---|---|---|---|---|---|---|---|"]
    for d in data:
        for mid,s in d["summary"].items():
            if filter_models and mid not in filter_models:continue
            for variant in ("full","hybrid"):
                a=s[variant]["axes"]
                def counts(key):
                    v=a.get(key,{})
                    return "/".join(str(v.get(k,0)) for k in ("pass","fail","not_evaluated","not_applicable"))
                lines.append("| "+NAMES[mid]+" | "+("전체 출력" if variant=="full" else "역할 분리+규칙")+" | "+" | ".join(counts(key) for key in ("facts","recall","quality","context","citation_copy","format","style"))+" |")
    return "\n".join(lines)
def failure_notes(d,models=None):
    groups=collections.defaultdict(list)
    for r in d["runs"]:
        if r["kind"]!="main" or not r.get("grade",{}).get("errors") or models and r["model"] not in models:continue
        g=r["grade"];notes=[]
        for x in g.get("diagnostics",[]):
            if "expected_quality" in x:notes.append(f'품질 {x["actual_quality"]}→{x["expected_quality"]}')
            if "actual_status" in x:notes.append(f'상태 {x["actual_status"]}→{x["expected_status"]}; 부족 {",".join(x["actual_missing_context"]) or "없음"}→{",".join(x["expected_missing_context"]) or "없음"}')
            if "expected_kinds" in x and "expected_quality" not in x:notes.append(f'{x["field"]}: {x["actual_kind"]}→{",".join(x["expected_kinds"]) or "정답 후보 없음"}')
        for x in g.get("rule_rejected",[]):notes.append(f'{x["field"]} 후보 거절={x["code"]}')
        groups[(r["model"],r["case"],r["variant"]," / ".join(g["errors"]),"; ".join(dict.fromkeys(notes)) or "오류 코드만 기록")].append(r["seed"])
    lines=["| 모델 | 문항·방식·seed | 코드 | 내용 없는 진단 |","|---|---|---|---|"]
    for (mid,cid,var,codes,note),seeds in groups.items():lines.append(f'| {NAMES[mid]} | {cid}·{var}·{",".join(map(str,seeds))} | {codes} | {note} |')
    return "\n".join(lines)
def main():
    q=json.loads((RESULT/"rules-qwen-20261007-ledger.json").read_text());assert "ended_utc" in q and not q["global_stop"]
    data=[q]
    if q["alternative_trigger"]:
        a=json.loads((RESULT/"rules-alternatives-20261007-ledger.json").read_text());assert "ended_utc" in a and not a["global_stop"];data.append(a)
    runs=[r for d in data for r in d["runs"]];mainrows=[r for r in runs if r["kind"]=="main" and r.get("grade")]
    calls=sum(d["calls_confirmed"] for d in data);uncertain=sum(d["calls_possible"] for d in data);maximum=239+calls+uncertain
    elapsed=sum(d["elapsed_seconds"] for d in data)
    exact=sum(r["grade"].get("exact_segments",0) for r in mainrows);copied=sum(r["grade"].get("materialized_segments",0) for r in mainrows)
    fmt=sum(r["grade"]["axes"].get("format")=="pass" for r in mainrows);style=sum(r["grade"]["axes"].get("style")=="pass" for r in mainrows)
    stable=[NAMES[mid] for d in data for mid,s in d["summary"].items() if s["hybrid"]["axes"].get("draft",{}).get("pass",0)==16 and s["hybrid"]["repeat_pass"]==8 and s["hybrid"]["rule_rejected"]==0]
    observations="Qwen은 역할 분리로 부분 개선됐지만 모름/확인 불가 누락과 근거 없는 발생 시점 등 추가 후보가 남았다. 현재 설정에서 prompt 지시만 늘리는 방식의 추가 효과는 입증되지 않았다. 모든 개선 방법의 한계를 확인한 것은 아니다."
    if len(data)>1:
        observations+=" Gemma는 모름/확인 불가 추출을 통과했으나 질문/메모의 사실 후보 선택과 발생 시점 추가가 규칙에 거절됐다. EXAONE은 이 역할 분리 표본에서 가장 높은 통과를 보였으나 R-007의 모름/확인 불가 사실2개를 두 seed 모두 누락했다. 따라서 EXAONE+규칙을 후속 검증 후보로 두되 최종 전환은 보류한다. 두 대안 모델의 전체 출력 방식은 모두0/16이다. 모델 교체만으로 해결됐다고 판단하지 않는다."
    conclusion=("이 표본의 안정 통과 모델은 "+", ".join(stable)+"다. 제품 적격/최종 선정은 아직 아니다.") if stable else "역할 분리 후에도 모든 문항의 반복 통과를 확보한 모델은 없다. 현재 구조의 제한된 효과와 남는 오류를 구분하며 최종 선정은 보류한다."
    alternative="Qwen의 부분 개선에도 안정 통과 조건을 충족하지 못해, 사전 기준에 따라 Gemma·EXAONE 비교를 수행했다." if q["alternative_trigger"] else "Qwen 중 안정 통과 조건을 충족한 모델이 있어 조건부 대안 비교·다운로드를 실행하지 않았다. Gemma·EXAONE은 이번에도 추론 미실행이다."
    summary=f'''{TITLE}

**{conclusion}**

{table(data)}

같은8문항×2seed의 **답변 통과/예정16회**다. 처리하지 않은 답변은 통과에 넣지 않는다. 두 방식은 같은 원문/최종 gold와 채점기를 사용하고, 이전 시험과 직접 향상률을 비교하지 않는다. 규칙 거절은 안전한 차단이지만 완전 추출 성공으로 계산하지 않는다.

{alternative} **모델 없는 규칙 대조군도8/8문항 통과**했다. 이번 문항은 짧고 제한된 표현이라 개선은 프로그램의 효과를 포함한다. 이를 모델의 한국어 이해력 상승·모델 필요성·일반화의 증거로 읽지 않는다.

{observations}

- 새 확정{calls}회·불확실{uncertain}회, 본 채점{len(mainrows)}회·형식{fmt}/{len(mainrows)}·이모지 문체{style}/{len(mainrows)}. 원문 복사{exact}/{copied}구간이다.
- 캠페인 실행시간 합{elapsed:.3f}초(약{elapsed/60:.1f}분), 도구 준비/다운로드/hash 검증/보고는 별도다.
- 누적{238+calls}회 확정+과거1회 및 새{uncertain}회 불확실=최대{maximum}회, 이번 관리 총량375회에서 잔여{375-maximum}회. 과거240회 기준 기록은 보존한다.

[상세 비교](./RULES_AND_ALTERNATIVES_RESULTS_2026-10-07.md), [답변 전 고정 기준](./RULES_AND_ALTERNATIVES_PROTOCOL_2026-10-07.md)을 따른다. 제품 연결·전체 M/T·실제 자료·보고 문장·최종 선정은 보류한다. 다음 판단은 더 다양한 미공개 문항에서 규칙 적용 범위와 남는 의미 오류를 확인하는 것이며, 자동 추가 시험은 하지 않는다.
'''
    prepend(DOC/"TEST_RESULTS_SUMMARY.md",summary)
    detail=f'''# 마지막 규칙 분리 시험·대안 모델 비교 결과 — 2026-10-07

**{conclusion}**

{table(data)}

{alternative} full은 모델이 값·품질·맥락을 모두 출력하고, hybrid는 사실 항목/문장ID만 출력한 뒤 프로그램이 원문 값·품질·맥락을 계산한다. 같은 원문/seed·독립 gold 채점의 비교다. 불필요 근거/추가 후보·규칙 거절과 사실 왜곡을 각각 보고한다.

{observations}

## 규칙 대조군과 개선의 의미

모델 없는 규칙 대조군은8/8이다. G0 {q["gates"]["G0"]["checks"]}개·gold16개 통과. 기존4문항과 새4문항이며 새 자료는 규칙 개발과 함께 만들었다. 독립적인 대규모/비공개 holdout은 아니다. 이 짧은 범위에서 LLM이 꼭 필요한지부터 다시 판단해야 한다. 모델의 단순 후보 선택이 누락/추가 후보를 만드는 경우, 규칙만의 결과보다 나빠질 수 있다.

규칙이 처리한 정보는 숫자/단위 원문 변환, 같은 문장의 계기/시각과 부족 상태, 명시 품질, 모름/확인 불가 구분이다. 복사와 맥락 계산의 개선을 모델 자체의 성능으로 계산하지 않는다. 문장 간 연결·복잡한 부정/보고 관계·다른 수치 형식/한국어 표현은 지원을 보장하지 않는다. 불명확한 입력은 거절/사용자 확인으로 남긴다.

## 내용 없는 실패 기록

{axes_table(data)}

{"\n\n".join(failure_notes(d) for d in data)}

규칙 거절은 모델 후보의 부적합함을 드러내는 결과이며, 거절 후 정답과 같아져도 초안 합격으로 숨기지 않는다. gold0개 문항은 품질/맥락 해당 없음으로 보고한다. 값/필드와 근거 결합 실패를 모두 잘못된 ID 선택이라고 표현하지 않는다. 추가 text의 실제 의미는 출력 비보관 때문에 확인하지 못한 경우가 있으므로 모든 추가 후보를 새로운 사실 창작이라고 단정하지 않는다.

## 모델별 설정과 비교 한계

Qwen3 4B/Qwen3.5 4B Q4_K_M, Gemma 4 E2B IT QAT Q4_0, EXAONE 3.5 2.4B Q4_K_M은 크기/양자화·template이 다르다. 사전 기준의 공통온도0.1/top_p0.8/top_k20·동일과업/규칙/채점·ctx4096/입력2560/출력1024에서의 배포 구성 비교다. 모델별 최적 튜닝/양자화만의 효과·최종 순위는 판정하지 않는다. 호환 실패는 실행 상태에 별도 기록한다.

공식 [Google GGUF](https://huggingface.co/google/gemma-4-E2B-it-qat-q4_0-gguf), [LG GGUF](https://huggingface.co/LGAI-EXAONE/EXAONE-3.5-2.4B-Instruct-GGUF)와 [LG 라이선스](https://huggingface.co/LGAI-EXAONE/EXAONE-3.5-2.4B-Instruct/blob/main/LICENSE)를 다시 확인하고 metadata를 고정했다. EXAONE은 비상업 연구 비교 범위이며 이후 제품 용도의 권리 판단은 별도다. Gemma 텍스트만 사용하며 projector·외부 추론/패키지·runtime 교체는 없다.

## 실행 집계와 자원

- 새 생성{calls}회 확정/{uncertain}회 불확실, 최대136회 범위. 생성 없는setup{sum(r["kind"]=="setup" for r in runs)}회·본 채점{len(mainrows)}회. 전역 중단은 없고 모델별 중단은 {json.dumps({mid:code for d in data for mid,code in d["model_stops"].items()},ensure_ascii=False)}다. 모든 실제 실행의 process/port 정리는 원장에서 대조한다.
- 실행시간 합{elapsed:.3f}초(약{elapsed/60:.1f}분). 다운로드/규칙·도구 작성/사전 검증/보고 시간 별도. 전력/전체 에너지·OS 전체 메모리/네트워크 감사는 미측정이다.
- 형식{fmt}/{len(mainrows)}·생성 이모지 문체{style}/{len(mainrows)}·원문 정확 복사{exact}/{copied}. 빈 출력은 복사 성공 분모에 넣지 않는다. 생성 답변/인용/수치/token 배열은 저장·터미널 출력하지 않았다.
- 누적{238+calls}회 확정+과거1회/새{uncertain}회 불확실=최대{maximum}회·375회 기준 잔여{375-maximum}회. 서비스 일일 제한이 아니며 사용자의 이번 추가 시험 요청에 한해 한도를 확장했다. 자동 추가 호출/재시도/사후 정답·prompt·규칙·채점 조정0회다.

| 모델 | full 본 처리 | hybrid 본 처리 | full 중앙값/최대 | hybrid 중앙값/최대 | GPU 최고 | process WS 최고 |
|---|---:|---:|---:|---:|---:|---:|
'''
    for d in data:
        for mid,s in d["summary"].items():
            rs=[r for r in d["runs"] if r["model"]==mid and r["kind"]=="main"]
            timings=[]
            for variant in ("full","hybrid"):
                vrows=[r for r in rs if r["variant"]==variant]
                timings.append(f'{statistics.median(r["total_seconds"] for r in vrows):.3f}/{max(r["total_seconds"] for r in vrows):.3f}초' if vrows else "본 미실행")
            detail+=f'| {NAMES[mid]} | {s["full"]["completed"]}/16 | {s["hybrid"]["completed"]}/16 | {timings[0]} | {timings[1]} | {max((r.get("gpu_peak_mib",0) for r in rs),default=0)} MiB | {max((r.get("runtime_peak_ws_bytes",0) for r in rs),default=0)/2**20:.1f} MiB |\n'
    detail+='''
답변별 시간은 process 시작·생성·정리를 포함하며 순수 생성 속도와 구분한다. GPU는 기기 전체 사용량, WS는 runtime working set이며 파일 크기/VRAM/시스템 전체 메모리를 구분한다. OS cache는 통제하지 않았다. 실제 적재/template·G1/G2와 미완료 분모는 원장을 따른다.

## 기록과 다음 판단

[사전 기준](./RULES_AND_ALTERNATIVES_PROTOCOL_2026-10-07.md), [Qwen 원장](./comparison-results/rules-qwen-20261007-ledger.json), [Qwen 고정 manifest](./comparison-results/rules-qwen-20261007-frozen.json), [도구 안내](../../tools/llm_comparison/rules_trial/README.md), [결과 요약](./TEST_RESULTS_SUMMARY.md)에 기록했다. 기존 source/원장/사용자 변경은 보존한다.

이번8-2 시험을 종료한다. 안정 통과가 있어도 작은 규칙 범위를 넘어선 모델/제품 선정은 보류한다. 먼저 더 다양한 입력에서 규칙만 처리할 범위와 LLM이 필요한 범위를 확인하는 것이 다음 검토다. 제품8-3 이후·전체 M/T·실제 자료/보고 문장·7-6·커밋/푸시/배포를 진행하지 않았다. 자동 진단 또는 조작 지시를 제공하지 않는다.
'''
    if len(data)>1:detail+='\n[대안 원장](./comparison-results/rules-alternatives-20261007-ledger.json)·[대안 manifest](./comparison-results/rules-alternatives-20261007-frozen.json)도 같은 기준의 비교 기록이다.\n'
    write(DOC/"RULES_AND_ALTERNATIVES_RESULTS_2026-10-07.md",detail)
    filenames={"qwen3":"QWEN3_4B.md","qwen35":"QWEN35_4B.md","gemma":"GEMMA4_E2B.md","exaone":"EXAONE35_24B.md"}
    for d in data:
        for mid,s in d["summary"].items():
            p=DOC/"model-reports"/filenames[mid]
            body=f'''{TITLE}

{table(data,(mid,))}

같은8문항×2seed full/hybrid 비교다. 모델 없는 규칙 대조군은8/8이며 규칙 처리 개선을 모델 자체의 이해력 향상으로 계산하지 않는다. 규칙 거절이 있으면 이번 초안은 실패다. 미처리 답변·모델 호환 실패를 실제 품질0점과 구분한다. 제품 적격/최종 선정은 보류한다.

{axes_table(data,(mid,))}

{failure_notes(d,(mid,))}

[상세 결과](../RULES_AND_ALTERNATIVES_RESULTS_2026-10-07.md)·[사전 기준](../RULES_AND_ALTERNATIVES_PROTOCOL_2026-10-07.md)를 따른다. 새 누적최대{maximum}회/잔여{375-maximum}회(관리 한도375)다. 생성 본문 비보관·이모지 없는 문체를 유지하며 제품 연결/전체 M/T는 미착수다.
'''
            if p.exists():prepend(p,body)
            else:write(p,"# 모델별 시험 기록 — "+NAMES[mid]+"\n\n"+body)
    print(json.dumps({"reports":2+sum(len(d["summary"]) for d in data),"calls":calls,"main_graded":len(mainrows),"cumulative_max":maximum,"stable_models":stable,"alternative_trigger":q["alternative_trigger"]},ensure_ascii=True))
if __name__=="__main__":main()
