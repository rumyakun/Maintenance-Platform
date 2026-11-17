"""Reconcile actual frozen sources, durable calls, both contracts and prior records."""
import collections
import hashlib
import json
from pathlib import Path
import re
import subprocess
import sys
REPO=Path(__file__).resolve().parents[2];DOC=REPO/"docs/phase-08-llm-interpretation";ROOT=REPO/"tools/llm_comparison/rules_trial";RESULT=DOC/"comparison-results"
def digest(p):
    with Path(p).open("rb") as f:return hashlib.file_digest(f,"sha256").hexdigest()
def audit():
    f=json.loads((ROOT/"fixtures.json").read_text(encoding="utf-8"));q=json.loads((RESULT/"rules-qwen-20261007-ledger.json").read_text());stages=["qwen"]+(["alternatives"] if q["alternative_trigger"] else [])
    sys.path.insert(0,str(ROOT));from campaign import summarize
    calls=possible=processes=0;hashcounts=[];protected=[];data=[]
    for stage in stages:
        mp=RESULT/f'rules-{stage}-20261007-frozen.json';lp=RESULT/f'rules-{stage}-20261007-ledger.json';m=json.loads(mp.read_text());d=json.loads(lp.read_text());data.append(d)
        assert digest(mp)==d["manifest_sha256"] and digest(m["dependency_path"])==m["dependency_sha256"]
        for n,sha in m["hashes"].items():assert digest(ROOT/n)==sha,n
        for n,sha in m["baseline"].items():assert digest(REPO/n)==sha,n
        for model in m["models"]:assert Path(model["path"]).stat().st_size==model["bytes"] and digest(model["path"])==model["sha256"]
        for n,a in m["runtime"].items():assert digest(Path(m["server"]).parent/n)==a["sha256"]
        assert "ended_utc" in d and not d["global_stop"] and d["calls_max"]<=68 and d["calls_max"]==d["calls_confirmed"]+d["calls_possible"]
        assert len(d["reservations"])==len({e["id"] for e in d["reservations"]})==d["calls_max"]
        assert all(e["actual_call"] and not e["possibly_started"] and e["events"][-2:]==["cleanup_confirmed","recorded"] for e in d["reservations"])
        assert all(r["process_terminated"] and r["port_released"] and r["total_seconds_including_ledger"]<=80 for r in d["runs"])
        assert d["gates"]["G0"]["checks"]==74 and d["gates"]["G0"]["passed"]
        assert sum(c["axes"]["draft"]=="pass" for c in d["gates"]["G0"]["rules_only_control"])==8
        mids=[model["id"] for model in m["models"]]
        assert summarize(d["runs"],mids)==d["summary"]
        planned=[(mid,p["case"],p["variant"],p["seed"]) for p in f["plan"] for mid in (mids[::-1] if p["reverse_models"] else mids)]
        actual=[(r["model"],r["case"],r["variant"],r["seed"]) for r in d["runs"] if r["kind"]=="main"]
        if not d["model_stops"]:assert actual==planned and d["calls_confirmed"]==68
        else:
            assert all(x in planned for x in actual)
            assert len(actual)==len(set(actual))
        assert d["cumulative_max"]==m["prior_max"]+d["calls_max"] and d["remaining_total"]==375-d["cumulative_max"]
        forbidden={"raw_text","source","content","messages","quote","lexeme","number","reasoning_content","number_value","value_text"}
        def safe(v):
            if isinstance(v,dict):
                assert not set(v)&forbidden
                if "tokens" in v:assert set(v["tokens"])<={"prompt_tokens","completion_tokens","total_tokens"} and all(isinstance(n,int) for n in v["tokens"].values())
                for item in v.values():safe(item)
            elif isinstance(v,list):
                for item in v:safe(item)
        safe(d);calls+=d["calls_confirmed"];possible+=d["calls_possible"];processes+=len(d["runs"]);hashcounts.append(len(m["hashes"]));protected.append(len(m["baseline"]))
    if len(data)==2:assert data[1]["prior_max"]==239+data[0]["calls_max"]
    expected_trigger=not any(s["hybrid"]["axes"].get("draft",{}).get("pass",0)==16 and s["hybrid"]["repeat_pass"]==8 and s["hybrid"]["rule_rejected"]==0 for s in q["summary"].values())
    assert q["alternative_trigger"]==expected_trigger
    files=[DOC/"RULES_AND_ALTERNATIVES_PROTOCOL_2026-10-07.md",DOC/"RULES_AND_ALTERNATIVES_RESULTS_2026-10-07.md",DOC/"TEST_RESULTS_SUMMARY.md",DOC/"model-reports/QWEN3_4B.md",DOC/"model-reports/QWEN35_4B.md",DOC/"README.md",REPO/"README.md",REPO/"docs/CURRENT_STATUS.md",REPO/"docs/DECISION_LOG.md",REPO/"docs/PHASE_PLAN.md",REPO/"docs/README.md",REPO/"tools/llm_comparison/README.md",ROOT/"README.md"]
    if len(data)==2:files.extend([DOC/"model-reports/GEMMA4_E2B.md",DOC/"model-reports/EXAONE35_24B.md"])
    links=0
    for p in files:
        t=p.read_text(encoding="utf-8");assert not re.search(r"[\u3040-\u30ff\u4e00-\u9fff]",t),p
        assert not any(line.rstrip()!=line for line in t.splitlines()),p
        for link in re.findall(r"\]\(([^)]+)\)",t):
            if re.match(r"\w+://",link):continue
            target=link.split("#")[0]
            if target:assert (p.parent/target).resolve().exists(),(p,target);links+=1
    assert (REPO/"docs/DECISION_LOG.md").read_text(encoding="utf-8").count("## D-055 ")==1
    count=subprocess.check_output(["powershell","-NoProfile","-Command","@(Get-Process -Name llama-server -ErrorAction SilentlyContinue).Count"],creationflags=subprocess.CREATE_NO_WINDOW,text=True,timeout=10).strip();assert count=="0"
    result={"passed":True,"stages":stages,"source_hash_counts":hashcounts,"protected_counts":protected,"calls_confirmed":calls,"calls_possible":possible,"prior_confirmed":238,"historical_uncertain":1,"cumulative_max":239+calls+possible,"remaining":375-239-calls-possible,"processes_cleaned":processes,"residual_runtime":0,"rules_only_control_pass":8,"alternative_trigger":q["alternative_trigger"],"content_free":True,"documents":len(files),"links":links}
    target=RESULT/"rules-20261007-audit.json"
    if target.exists():raise ValueError("audit already exists")
    target.write_text(json.dumps(result,indent=2)+"\n",encoding="utf-8");print(json.dumps(result))
if __name__=="__main__":audit()
