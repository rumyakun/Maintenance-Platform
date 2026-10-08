"""Read-only reconciliation of executed artifacts and reports. No model loading."""
import collections
import hashlib
import json
from pathlib import Path
import re

REPO=Path(__file__).resolve().parents[2]
DOC=REPO/"docs/phase-08-llm-interpretation"
TOOL=REPO/"tools/llm_comparison/v2"

def sha(path):
    with path.open("rb") as f:return hashlib.file_digest(f,"sha256").hexdigest()

def main():
    manifestpath=DOC/"comparison-results/retest-20261007-r3-frozen.json"
    ledgerpath=DOC/"comparison-results/retest-20261007-r3-ledger.json"
    manifest=json.loads(manifestpath.read_text(encoding="utf-8"))
    ledger=json.loads(ledgerpath.read_text(encoding="utf-8"))
    assert sha(manifestpath)==ledger["manifest_sha256"]
    for path,digest in manifest["hashes"].items():assert sha(TOOL/path)==digest,path
    assert ledger["calls_confirmed"]==6 and ledger["calls_possible"]==0 and ledger["calls_max"]==6
    assert 240-57-6==ledger["remaining_total"]==177
    assert sum(r["actual_call"] for r in ledger["runs"])==6
    assert len(ledger["reservations"])==6 and all(not r["possibly_started"] and r["events"][-2:]==["cleanup_confirmed","recorded"] for r in ledger["reservations"])
    assert len({r["id"] for r in ledger["reservations"]})==6
    assert collections.Counter(r["kind"] for r in ledger["runs"])=={"setup":2,"canary":4,"main":2}
    assert ledger["gates"]["G0"]["passed"] and ledger["gates"]["G0"]["subcases"]==199
    assert len({g["id"] for g in ledger["gates"]["G0"]["groups"]})==36
    assert ledger["gates"]["G1"]==ledger["gates"]["G2"]=="pass" and not ledger["global_stop"]
    assert all(r["process_terminated"] and r["port_released"] and r["total_seconds_including_ledger"]<=80 for r in ledger["runs"])
    for model,s in ledger["summary"].items():
        assert s["completed"]==1 and s["not_run"]==23 and s["completed"]+s["not_run"]==s["planned"]
        assert all(sum(axis.values())==1 for axis in s["axes"].values())
    forbidden={"raw_text","source","content","messages","quote","value_text","number_value","lexeme","reasoning_content"}
    def no_content(value):
        if isinstance(value,dict):
            assert not set(value)&forbidden
            for v in value.values():no_content(v)
        elif isinstance(value,list):
            for v in value:no_content(v)
    for path in (DOC/"comparison-results").glob("retest-20261007*ledger.json"):
        no_content(json.loads(path.read_text(encoding="utf-8")))
    changed=[]
    for name,digest in manifest["product_and_v1_baseline"].items():
        if sha(REPO/name)!=digest:changed.append(name)
    assert changed==["tools/llm_comparison/README.md"],changed
    files=[REPO/"README.md",REPO/"docs/CURRENT_STATUS.md",REPO/"docs/PHASE_PLAN.md",REPO/"docs/DECISION_LOG.md",REPO/"docs/README.md",DOC/"README.md",DOC/"TEST_PROTOCOL_V2.md",DOC/"TEST_DESIGN_REVIEW.md",DOC/"RETEST_2026-10-07.md",DOC/"TEST_RESULTS_SUMMARY.md",DOC/"model-reports/QWEN3_4B.md",DOC/"model-reports/QWEN35_4B.md",REPO/"tools/llm_comparison/README.md",TOOL/"README.md"]
    links=0
    for p in files:
        text=p.read_text(encoding="utf-8")
        assert not re.search(r"[\u3040-\u30ff\u4e00-\u9fff]",text),p
        for link in re.findall(r"\]\(([^)]+)\)",text):
            if re.match(r"\w+://",link):continue
            target=link.split("#")[0]
            if target:
                assert (p.parent/target).resolve().exists(),(p,target)
                links+=1
    decisions=(REPO/"docs/DECISION_LOG.md").read_text(encoding="utf-8")
    assert decisions.count("## D-052 ")==1
    latest=(DOC/"TEST_RESULTS_SUMMARY.md").read_text(encoding="utf-8").split("## 2026-10-06")[0]
    assert "177회" in latest and "46회" in latest and "6회 확정" in latest
    print(json.dumps({"artifact_hashes_verified":len(manifest["hashes"]),"manifest_ledger_match":True,"calls":6,"remaining":177,"baseline_files":len(manifest["product_and_v1_baseline"]),"baseline_unchanged":len(manifest["product_and_v1_baseline"])-len(changed),"intentional_readme_updates":changed,"documents":len(files),"local_links":links,"content_free_ledgers":True}))

if __name__=="__main__":main()
