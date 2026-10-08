"""Read-only final reconciliation. No loading or generation."""
import collections
import hashlib
import json
from pathlib import Path
import re
import subprocess
import sys

REPO=Path(__file__).resolve().parents[2]
DOC=REPO/"docs/phase-08-llm-interpretation"
ROOT=REPO/"tools/llm_comparison/diagnostic"

def digest(path):
    with Path(path).open("rb") as f:return hashlib.file_digest(f,"sha256").hexdigest()

def audit():
    mp=DOC/"comparison-results/diagnostic-20261007-frozen.json";lp=DOC/"comparison-results/diagnostic-20261007-ledger.json"
    m=json.loads(mp.read_text());d=json.loads(lp.read_text());fixtures=json.loads((ROOT/"fixtures.json").read_text(encoding="utf-8"))
    assert digest(mp)==d["manifest_sha256"]
    for n,sha in m["hashes"].items():assert digest(ROOT/n)==sha,n
    for n,sha in m["baseline"].items():assert digest(REPO/n)==sha,n
    assert "ended_utc" in d and not d["global_stop"]
    assert d["calls_confirmed"]==116 and d["calls_possible"]==0 and d["calls_max"]==116 and d["remaining_total"]==61
    assert len(d["reservations"])==116 and len({e["id"] for e in d["reservations"]})==116
    assert collections.Counter(r["kind"] for r in d["runs"])=={"setup":2,"canary":4,"main":112}
    assert all(r["error"] is None and r["process_terminated"] and r["port_released"] and r["total_seconds_including_ledger"]<=80 for r in d["runs"])
    assert all(not e["possibly_started"] and e["actual_call"] and e["events"][-2:]==["cleanup_confirmed","recorded"] for e in d["reservations"])
    assert d["gates"]["G0"]["passed"] and d["gates"]["G0"]["checks"]==93 and d["gates"]["G1"]==d["gates"]["G2"]=="pass"
    plan={(mid,p["case"],p["variant"],p["seed"]) for p in fixtures["plan"] for mid in p["model_order"]}
    actual={(r["model"],r["case"],r["variant"],r["seed"]) for r in d["runs"] if r["kind"]=="main"}
    assert actual==plan
    sys.path.insert(0,str(ROOT))
    from campaign import summarize
    assert summarize(d["runs"])==d["summary"]
    rmp=DOC/"comparison-results/diagnostic-roles-20261007-frozen.json";rlp=DOC/"comparison-results/diagnostic-roles-20261007-ledger.json"
    rm=json.loads(rmp.read_text());rd=json.loads(rlp.read_text())
    assert digest(rmp)==rd["manifest_sha256"] and digest(mp)==rm["original_manifest_sha256"] and digest(lp)==rm["original_ledger_sha256"]
    for n,sha in rm["hashes"].items():assert digest(ROOT.parent/"diagnostic_roles"/n)==sha,n
    assert rd["calls_confirmed"]==rd["calls_max"]==24 and rd["calls_possible"]==0 and rd["remaining_total"]==37 and not rd["global_stop"] and "ended_utc" in rd
    assert len(rd["reservations"])==24 and len({e["id"] for e in rd["reservations"]})==24
    assert collections.Counter(r["kind"] for r in rd["runs"])=={"setup":2,"main":24}
    assert all(r["error"] is None and r["process_terminated"] and r["port_released"] and r["total_seconds_including_ledger"]<=80 for r in rd["runs"])
    assert all(e["actual_call"] and not e["possibly_started"] and e["events"][-2:]==["cleanup_confirmed","recorded"] for e in rd["reservations"])
    assert rd["gates"]["G0"]["checks"]==26 and rd["gates"]["G1"]=="pass" and rd["gates"]["G2"]=="reused_prior_pass"
    assert {mid:s["roles"] for mid,s in summarize(rd["runs"]).items()}==rd["summary"]
    role_fixtures=json.loads((ROOT.parent/"diagnostic_roles/fixtures.json").read_text(encoding="utf-8"))
    assert role_fixtures["schema"]==fixtures["schemas"]["roles"]
    role_plan={(mid,p["case"],p["variant"],p["seed"]) for p in role_fixtures["plan"] for mid in p["model_order"]}
    assert role_plan=={(r["model"],r["case"],r["variant"],r["seed"]) for r in rd["runs"] if r["kind"]=="main"}
    forbidden={"raw_text","source","content","messages","quote","lexeme","reasoning_content","value_text","number_value"}
    def content_free(v,path=()):
        if isinstance(v,dict):
            blocked=set(v)&forbidden
            if "quote" in v and path in {("summary","qwen3"),("summary","qwen35")}:
                # 'quote' here names the component metrics, never an answer string.
                blocked.discard("quote")
                assert isinstance(v.get("quote"),dict)
            assert not blocked,path
            for k,item in v.items():content_free(item,path+(k,))
        elif isinstance(v,list):
            for index,item in enumerate(v):content_free(item,path+(str(index),))
    content_free(d)
    content_free(rd)
    files=[DOC/"DIAGNOSTIC_PROTOCOL_2026-10-07.md",DOC/"DIAGNOSTIC_RESULTS_2026-10-07.md",DOC/"ROLE_DIAGNOSTIC_CORRECTION_2026-10-07.md",DOC/"TEST_RESULTS_SUMMARY.md",DOC/"model-reports/QWEN3_4B.md",DOC/"model-reports/QWEN35_4B.md",DOC/"README.md",REPO/"README.md",REPO/"docs/CURRENT_STATUS.md",REPO/"docs/DECISION_LOG.md",REPO/"docs/PHASE_PLAN.md",REPO/"docs/README.md",REPO/"tools/llm_comparison/README.md",ROOT/"README.md",ROOT.parent/"diagnostic_roles/README.md"]
    links=0
    for p in files:
        body=p.read_text(encoding="utf-8")
        assert not re.search(r"[\u3040-\u30ff\u4e00-\u9fff]",body),p
        assert not any(line.rstrip()!=line for line in body.splitlines()),p
        for link in re.findall(r"\]\(([^)]+)\)",body):
            if re.match(r"\w+://",link):continue
            target=link.split("#")[0]
            if target:assert (p.parent/target).resolve().exists(),(p,target);links+=1
    assert (REPO/"docs/DECISION_LOG.md").read_text(encoding="utf-8").count("## D-053 ")==1
    latest=(DOC/"TEST_RESULTS_SUMMARY.md").read_text(encoding="utf-8").split("## 2026-10-07 재시험")[0]
    assert "140회" in latest and "203회" in latest and "37회" in latest and "역할24회" in latest
    output={"frozen_hashes_initial":len(m["hashes"]),"frozen_hashes_correction":len(rm["hashes"]),"protected_baseline_unchanged":len(m["baseline"]),"actual_calls":140,"uncertain_calls":0,"excluded_role_attempts":24,"planned_pairs_complete":True,"remaining":37,"runtime_instances_cleaned":144,"content_free":True,"documents":len(files),"links":links}
    print(json.dumps(output));return output

if __name__=="__main__":audit()
