"""Single frozen 36-call trial; no retries or automatic budget extension."""
import argparse
import collections
import datetime
import hashlib
import json
import os
from pathlib import Path
import subprocess
import sys
import time
from runtime import Fault,run_one,HIDDEN
from validator import ROOT,Emoji

REPO=ROOT.parents[2];RESULT=REPO/"docs/phase-08-llm-interpretation/comparison-results"
OLD=RESULT/"diagnostic-20261007-frozen.json"
OLD_ROLES=RESULT/"diagnostic-roles-20261007-frozen.json"
OLD_ROLE_LEDGER=RESULT/"diagnostic-roles-20261007-ledger.json"
PROTOCOL=REPO/"docs/phase-08-llm-interpretation/CITATION_ID_PROTOCOL_2026-10-07.md"

def digest(path):
    with Path(path).open("rb") as f:return hashlib.file_digest(f,"sha256").hexdigest()
def atomic(path,value):
    path=Path(path);temp=path.with_suffix(path.suffix+".tmp")
    with temp.open("w",encoding="utf-8") as f:
        f.write(json.dumps(value,ensure_ascii=True,indent=2)+"\n");f.flush();os.fsync(f.fileno())
    os.replace(temp,path)
    if json.loads(path.read_text(encoding="utf-8"))!=value:raise Fault("H_LEDGER_READBACK")
def verify(base,hashes):
    for name,sha in hashes.items():
        if digest(base/name)!=sha:raise Fault("H_VERSION_DIGEST")
def integrity(path,s):
    if Path(path).stat().st_size!=s["bytes"] or digest(path)!=s["sha256"]:raise Fault("H_ASSET_DIGEST")

def freeze(path):
    if path.exists():raise Fault("H_OVERWRITE")
    old=json.loads(OLD.read_text());roles=json.loads(OLD_ROLES.read_text());ledger=json.loads(OLD_ROLE_LEDGER.read_text())
    if digest(OLD_ROLES)!=ledger["manifest_sha256"] or ledger["calls_max"]!=24 or ledger["calls_possible"] or ledger["remaining_total"]!=37 or ledger["global_stop"] or "ended_utc" not in ledger:raise Fault("H_PRIOR_LEDGER")
    if digest(OLD)!=roles["original_manifest_sha256"] or digest(RESULT/"diagnostic-20261007-ledger.json")!=roles["original_ledger_sha256"]:raise Fault("H_PRIOR_CHANGED")
    verify(ROOT.parent/"diagnostic",old["hashes"]);verify(ROOT.parent/"diagnostic_roles",roles["hashes"])
    for m in old["models"]:integrity(m["path"],m)
    for name,s in old["runtime"].items():integrity(Path(old["server"]).parent/name,s)
    version=subprocess.check_output([old["server"],"--version"],creationflags=HIDDEN,stderr=subprocess.STDOUT,text=True,timeout=5)
    if "build 11429, commit d81235049" not in version:raise Fault("H_RUNTIME_VERSION")
    data=json.loads((ROOT/"fixtures.json").read_text(encoding="utf-8"))
    if data["prior_max"]!=203 or data["call_limit"]!=36 or 203+36>240:raise Fault("H_BUDGET")
    hashes={str(p.relative_to(ROOT)).replace("\\","/"):digest(p) for p in ROOT.rglob("*") if p.is_file() and p.suffix in {".py",".json",".md"} and "__pycache__" not in p.parts}
    for name in ["../v2/build_fixtures.py","../diagnostic/build.py","../diagnostic/validator.py","../run_comparison.py","../assets.json","../../../docs/phase-08-llm-interpretation/CITATION_ID_PROTOCOL_2026-10-07.md"]:hashes[name]=digest(ROOT/name)
    baseline=dict(old["baseline"])
    # Preserve ALL previous experiment source/measurement artifacts as they stand now.
    for folder in ["v2","diagnostic","diagnostic_roles"]:
        for p in (ROOT.parent/folder).rglob("*"):
            if p.is_file() and "__pycache__" not in p.parts:baseline[str(p.relative_to(REPO)).replace("\\","/")]=digest(p)
    for p in RESULT.glob("*"):
        if p.is_file():baseline[str(p.relative_to(REPO)).replace("\\","/")]=digest(p)
    verify(REPO,baseline)
    manifest={"campaign_id":path.stem,"version":"citation-ids-v1.0.0","frozen_utc":datetime.datetime.now(datetime.timezone.utc).isoformat(),"prior_confirmed":202,"prior_uncertain":1,"prior_max":203,"call_limit":36,"total_budget":240,"hashes":hashes,"baseline":baseline,"prior_manifest_sha256":digest(OLD),"prior_role_manifest_sha256":digest(OLD_ROLES),"prior_role_ledger_sha256":digest(OLD_ROLE_LEDGER),"models":old["models"],"runtime":old["runtime"],"server":old["server"],"runtime_commit":old["runtime_commit"],"runtime_version":version.strip(),"gpu_driver":old["gpu_driver"],"limits":old["limits"],"python":sys.version,"packages":"stdlib only; no installation","policy":data["policy"],"scope":data["scope"],"campaign_seconds_limit":600,"copy_policy":"Exact immutable source slices, no whitespace/Unicode normalization; current source revision only","network_audit":old["network_audit"],"energy":"unmeasured"}
    atomic(path,manifest)
    print(json.dumps({"frozen":True,"call_limit":36,"hashes":len(hashes),"protected_files":len(baseline),"runtime_files_verified":len(old["runtime"])}),flush=True)

class Ledger:
    def __init__(self,path,manifest):
        if path.exists():raise Fault("H_OVERWRITE")
        self.path=path;self.data={"version":"citation-ids-ledger-v1.0.0","campaign_id":manifest["campaign_id"],"manifest_sha256":manifest["self_sha256"],"prior_max":203,"call_limit":36,"runs":[],"reservations":[],"calls_confirmed":0,"calls_possible":0,"calls_max":0,"gates":{},"global_stop":None}
        atomic(path,self.data)
    @staticmethod
    def key(r):return ":".join(str(r[k]) for k in ["model","case","seed"])
    def counts(self):
        self.data["calls_confirmed"]=sum(e["actual_call"] for e in self.data["reservations"])
        self.data["calls_possible"]=sum(e["possibly_started"] for e in self.data["reservations"])
        self.data["calls_max"]=self.data["calls_confirmed"]+self.data["calls_possible"]
    def reserve(self,r):
        if len(self.data["reservations"])>=36:raise Fault("H_BUDGET")
        key=self.key(r)
        if any(e["id"]==key for e in self.data["reservations"]):raise Fault("H_DUPLICATE_ATTEMPT")
        self.data["reservations"].append({"id":key,**{k:r[k] for k in ["model","case","part","seed","kind"]},"state":"dispatching","actual_call":False,"possibly_started":True,"events":["planned","reserved","dispatching"],"reserved_utc":datetime.datetime.now(datetime.timezone.utc).isoformat()})
        self.counts();atomic(self.path,self.data)
    def finish(self,r):
        found=[e for e in self.data["reservations"] if e["id"]==self.key(r)]
        if found:
            if len(found)!=1:raise Fault("H_RESERVATION_MISSING")
            e=found[0];e.update(actual_call=r["actual_call"],possibly_started=r["possibly_started"],state="error" if r["error"] else "completed")
            e["events"] += [e["state"],"graded" if r.get("grade") or r.get("probe") else "not_evaluated","cleanup_confirmed" if r["process_terminated"] and r["port_released"] else "cleanup_failed","recorded"]
        elif r["actual_call"] or r["possibly_started"]:raise Fault("H_RESERVATION_MISSING")
        self.data["runs"].append(r);self.counts();atomic(self.path,self.data)

def summarize(runs):
    result={}
    for mid in ["qwen3","qwen35"]:
        result[mid]={}
        for part in ["selection","coupled"]:
            rows=[r for r in runs if r["model"]==mid and r["part"]==part and r["kind"]=="main" and r["actual_call"]]
            axes=collections.defaultdict(collections.Counter);groups=collections.defaultdict(list)
            for r in rows:
                for a,v in r.get("grade",{}).get("axes",{}).items():axes[a][v]+=1
                groups[r["case"]].append(r)
            result[mid][part]={"planned":8,"completed":len(rows),"axes":dict(axes),"codes":dict(collections.Counter(e for r in rows for e in r.get("grade",{}).get("errors",[]))),"repeat_pass":sum(len(rs)==2 and {r["seed"] for r in rs}=={11,22} and all(r.get("grade",{}).get("axes",{}).get("draft")=="pass" for r in rs) for rs in groups.values()),"repeat_planned":4,"materialized_segments":sum(r.get("grade",{}).get("materialized_segments",0) for r in rows),"exact_segments":sum(r.get("grade",{}).get("exact_segments",0) for r in rows),"facts_included":sum(r.get("grade",{}).get("facts_included",0) for r in rows),"gold_units":sum(r.get("grade",{}).get("gold_units",0) for r in rows),"supported_units":sum(r.get("grade",{}).get("supported_units",0) for r in rows)}
    return result

def execute(path,ledger_path):
    manifest=json.loads(path.read_text());manifest["self_sha256"]=digest(path);verify(ROOT,manifest["hashes"]);verify(REPO,manifest["baseline"])
    if digest(OLD_ROLE_LEDGER)!=manifest["prior_role_ledger_sha256"]:raise Fault("H_PRIOR_CHANGED")
    for m in manifest["models"]:integrity(m["path"],m)
    for name,s in manifest["runtime"].items():integrity(Path(manifest["server"]).parent/name,s)
    from check_g0 import checks
    g0=checks()
    if not g0["passed"]:raise Fault("H_G0")
    data=json.loads((ROOT/"fixtures.json").read_text(encoding="utf-8"));cases={c["id"]:c for c in data["cases"]};emoji=Emoji();ledger=Ledger(ledger_path,manifest);ledger.data["gates"]["G0"]=g0
    origin=time.monotonic();prepared=[{**c,"system_prompt":data["prompts"][c["part"]]} for c in cases.values()]
    def one(model,item,seed,prepare=False):
        if ledger.data["global_stop"]:return None
        if time.monotonic()-origin>600:ledger.data["global_stop"]="H_CAMPAIGN_TIMEOUT";return None
        prompt="Only return the schema-constrained probe." if item["id"].startswith("PROBE") else data["prompts"][item["part"]]
        start=time.monotonic()
        r=run_one(Path(manifest["server"]),model,{**item,"variant":"citation_ids"},seed,prompt,item["schema"],emoji,ledger.reserve,prepare,prepared if prepare else ())
        ledger.finish(r);r["total_seconds_including_ledger"]=round(time.monotonic()-start,3)
        harness_grade_errors=[e for e in r.get("grade",{}).get("errors",[]) if e.startswith("H_")]
        if r["error"] or r["possibly_started"] or not r["process_terminated"] or not r["port_released"] or r["total_seconds_including_ledger"]>80 or harness_grade_errors:ledger.data["global_stop"]=r["error"] or (harness_grade_errors[0] if harness_grade_errors else "H_EXECUTION_INTEGRITY")
        atomic(ledger.path,ledger.data)
        print(json.dumps({k:r.get(k) for k in ["model","case","part","seed","kind","error","total_seconds"]}|{"axes":r.get("grade",{}).get("axes"),"codes":r.get("grade",{}).get("errors"),"cleanup":r["process_terminated"] and r["port_released"]}),flush=True)
        return r
    first=next(iter(cases.values()));g1=[]
    for m in manifest["models"]:
        r=one(m,first,11,True)
        if r:g1.append(r)
    ledger.data["gates"]["G1"]="pass" if len(g1)==2 and all(r.get("g1")=="pass" for r in g1) else "fail"
    if ledger.data["gates"]["G1"]=="pass":
        for index,p in enumerate(data["probes"]):
            for m in (manifest["models"] if index%2==0 else manifest["models"][::-1]):one(m,p,11)
        ledger.data["gates"]["G2"]="pass" if sum(r.get("probe")=="pass" for r in ledger.data["runs"])==4 else "fail"
    if ledger.data["gates"].get("G2")=="pass":
        models={m["id"]:m for m in manifest["models"]}
        for p in data["plan"]:
            if ledger.data["global_stop"]:break
            for mid in p["model_order"]:one(models[mid],cases[p["case"]],p["seed"])
    ledger.data["summary"]=summarize(ledger.data["runs"]);ledger.data["elapsed_seconds"]=round(time.monotonic()-origin,3)
    ledger.data["remaining_total"]=240-203-ledger.data["calls_max"];ledger.data["ended_utc"]=datetime.datetime.now(datetime.timezone.utc).isoformat();atomic(ledger.path,ledger.data)
    print(json.dumps({k:ledger.data[k] for k in ["calls_confirmed","calls_possible","global_stop","elapsed_seconds","remaining_total"]}),flush=True)

if __name__=="__main__":
    p=argparse.ArgumentParser();p.add_argument("mode",choices=["freeze","run"]);p.add_argument("--manifest",type=Path,required=True);p.add_argument("--ledger",type=Path);a=p.parse_args()
    try:
        if a.mode=="freeze":freeze(a.manifest)
        else:execute(a.manifest,a.ledger)
    except Exception as e:
        print(json.dumps({"stopped":True,"code":e.code if isinstance(e,Fault) else "H_"+type(e).__name__}),flush=True);sys.exit(1)
