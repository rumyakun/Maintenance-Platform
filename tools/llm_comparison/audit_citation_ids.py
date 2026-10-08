"""Final read-only reconciliation of frozen trial, preserved files and readable reports."""
import collections
import hashlib
import json
from pathlib import Path
import re
import subprocess
import sys

REPO=Path(__file__).resolve().parents[2];DOC=REPO/"docs/phase-08-llm-interpretation";ROOT=REPO/"tools/llm_comparison/citation_ids"
def digest(path):
    with Path(path).open("rb") as f:return hashlib.file_digest(f,"sha256").hexdigest()
def audit():
    mp=DOC/"comparison-results/citation-ids-20261007-frozen.json";lp=DOC/"comparison-results/citation-ids-20261007-ledger.json"
    m=json.loads(mp.read_text());d=json.loads(lp.read_text());f=json.loads((ROOT/"fixtures.json").read_text(encoding="utf-8"))
    assert digest(mp)==d["manifest_sha256"]
    for n,sha in m["hashes"].items():assert digest(ROOT/n)==sha,n
    for n,sha in m["baseline"].items():assert digest(REPO/n)==sha,n
    assert len(m["hashes"])==14 and len(m["baseline"])==1676
    prior=json.loads((DOC/"comparison-results/diagnostic-roles-20261007-ledger.json").read_text())
    assert digest(DOC/"comparison-results/diagnostic-roles-20261007-ledger.json")==m["prior_role_ledger_sha256"]
    assert prior["remaining_total"]==37 and prior["calls_max"]==24
    assert m["prior_confirmed"]==202 and m["prior_uncertain"]==1 and m["prior_max"]==203
    assert d["calls_confirmed"]==d["calls_max"]==36 and d["calls_possible"]==0 and d["remaining_total"]==1
    assert "ended_utc" in d and not d["global_stop"] and d["elapsed_seconds"]<=600
    assert len(d["reservations"])==len({e["id"] for e in d["reservations"]})==36
    assert collections.Counter(r["kind"] for r in d["runs"])=={"setup":2,"canary":4,"main":32}
    assert all(r["error"] is None and r["process_terminated"] and r["port_released"] and r["total_seconds_including_ledger"]<=80 and not r["possibly_started"] for r in d["runs"])
    assert all(e["actual_call"] and not e["possibly_started"] and e["state"]=="completed" and e["events"][-2:]==["cleanup_confirmed","recorded"] for e in d["reservations"])
    assert d["gates"]["G0"]["passed"] and d["gates"]["G0"]["checks"]==90 and d["gates"]["G1"]==d["gates"]["G2"]=="pass"
    assert all(r["probe"]=="pass" for r in d["runs"] if r["kind"]=="canary")
    assert all(r["g1"]=="pass" and r["max_input_tokens"]<=2560 and r["max_expected_output_tokens"]<=1024 for r in d["runs"] if r["kind"]=="setup")
    mainrows=[r for r in d["runs"] if r["kind"]=="main"]
    expected=[(mid,p["case"],p["seed"]) for p in f["plan"] for mid in p["model_order"]]
    assert [(r["model"],r["case"],r["seed"]) for r in mainrows]==expected
    expected_probes=[(mid,p["id"]) for i,p in enumerate(f["probes"]) for mid in (["qwen3","qwen35"] if i%2==0 else ["qwen35","qwen3"])]
    assert [(r["model"],r["case"]) for r in d["runs"] if r["kind"]=="canary"]==expected_probes
    sys.path.insert(0,str(ROOT));from campaign import summarize
    assert summarize(d["runs"])==d["summary"]
    exact=sum(r["grade"]["exact_segments"] for r in mainrows);materialized=sum(r["grade"]["materialized_segments"] for r in mainrows)
    assert exact==materialized==53
    assert all(r["grade"]["axes"]["format"]==r["grade"]["axes"]["style"]=="pass" and r["grade"]["generated_emoji"]==0 for r in mainrows)
    for mid in ["qwen3","qwen35"]:
        assert d["summary"][mid]["selection"]["axes"]["draft"]["pass"]==6 and d["summary"][mid]["selection"]["repeat_pass"]==3
        eligible=[r for r in mainrows if r["model"]==mid and r["part"]=="coupled" and r["grade"]["gold_units"]>0]
        assert len(eligible)==6 and all(sum(r["grade"]["axes"][a]=="pass" for r in eligible)==2 for a in ["quality","context"])
    assert d["summary"]["qwen3"]["coupled"]["axes"]["draft"].get("pass",0)==0 and d["summary"]["qwen35"]["coupled"]["axes"]["draft"]["pass"]==2
    forbidden={"source","raw_text","quote","content","messages","lexeme","number","reasoning_content","value_text","number_value"}
    def safe(v):
        if isinstance(v,dict):
            assert not set(v)&forbidden
            if "tokens" in v:assert set(v["tokens"])<={"prompt_tokens","completion_tokens","total_tokens"} and all(isinstance(n,int) for n in v["tokens"].values())
            if "actual_evidence_ids" in v:assert all(i in {"SEG_K","SEG_R","SEG_B","SEG_W","SEG_D","SEG_N","SEG_F","SEG_T"} for i in v["actual_evidence_ids"])
            for item in v.values():safe(item)
        elif isinstance(v,list):
            for item in v:safe(item)
    safe(d)
    files=[DOC/"CITATION_ID_PROTOCOL_2026-10-07.md",DOC/"CITATION_ID_RESULTS_2026-10-07.md",DOC/"TEST_RESULTS_SUMMARY.md",DOC/"model-reports/QWEN3_4B.md",DOC/"model-reports/QWEN35_4B.md",DOC/"README.md",REPO/"README.md",REPO/"docs/CURRENT_STATUS.md",REPO/"docs/DECISION_LOG.md",REPO/"docs/PHASE_PLAN.md",REPO/"docs/README.md",REPO/"tools/llm_comparison/README.md",ROOT/"README.md"]
    links=0
    for p in files:
        body=p.read_text(encoding="utf-8")
        assert not re.search(r"[\u3040-\u30ff\u4e00-\u9fff]",body),p
        assert not any(line.rstrip()!=line for line in body.splitlines()),p
        for link in re.findall(r"\]\(([^)]+)\)",body):
            if re.match(r"\w+://",link):continue
            target=link.split("#")[0]
            if target:assert (p.parent/target).resolve().exists(),(p,target);links+=1
    assert (REPO/"docs/DECISION_LOG.md").read_text(encoding="utf-8").count("## D-054 ")==1
    latest=(DOC/"TEST_RESULTS_SUMMARY.md").read_text(encoding="utf-8").split("## 2026-10-07 파트별 진단")[0]
    assert all(t in latest for t in ["36회","53/53","239회","잔여1회","0/8","2/8"])
    count=subprocess.check_output(["powershell","-NoProfile","-Command","@(Get-Process -Name llama-server -ErrorAction SilentlyContinue).Count"],creationflags=subprocess.CREATE_NO_WINDOW,text=True,timeout=10).strip()
    assert count=="0"
    result={"passed":True,"frozen_hashes":14,"protected_files_unchanged":1676,"actual_calls":36,"uncertain_calls":0,"prior_max":203,"cumulative_confirmed":238,"cumulative_uncertain":1,"cumulative_max":239,"remaining":1,"exact_segments":53,"materialized_segments":53,"planned_order_complete":True,"processes_cleaned":38,"residual_runtime":0,"content_free":True,"documents":len(files),"links":links,"report_axis_scope":"quality/context: six nonempty-gold answers per model; no regrading"}
    output=DOC/"comparison-results/citation-ids-20261007-audit.json"
    if output.exists():raise ValueError("audit exists")
    output.write_text(json.dumps(result,ensure_ascii=True,indent=2)+"\n",encoding="utf-8")
    print(json.dumps(result));return result
if __name__=="__main__":audit()
