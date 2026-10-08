"""Bounded split diagnosis. Quality failures are data; infrastructure failures stop all."""
import argparse
import collections
import datetime
import hashlib
import json
import os
from pathlib import Path
import platform
import subprocess
import sys
import time
from runtime import Fault, HIDDEN, run_one
from validator import ROOT, Emoji

REPO=ROOT.parents[2]
RESULT=REPO/"docs/phase-08-llm-interpretation/comparison-results"
PRIOR=RESULT/"retest-20261007-r3-frozen.json"
PRIOR_LEDGER=RESULT/"retest-20261007-r3-ledger.json"

def digest(path):
    with Path(path).open("rb") as f:return hashlib.file_digest(f,"sha256").hexdigest()

def atomic(path,value):
    path=Path(path);tmp=path.with_suffix(path.suffix+".tmp")
    with tmp.open("w",encoding="utf-8") as f:
        f.write(json.dumps(value,ensure_ascii=True,indent=2)+"\n");f.flush();os.fsync(f.fileno())
    os.replace(tmp,path)
    if json.loads(path.read_text(encoding="utf-8"))!=value:raise Fault("H_LEDGER_READBACK")

def verify(base,hashes):
    for name,expected in hashes.items():
        if digest(base/name)!=expected:raise Fault("H_VERSION_DIGEST")

def integrity(path,spec):
    if Path(path).stat().st_size!=spec["bytes"] or digest(path)!=spec["sha256"]:raise Fault("H_ASSET_DIGEST")

def freeze(path):
    if path.exists():raise Fault("H_OVERWRITE")
    prior=json.loads(PRIOR.read_text(encoding="utf-8"));ledger=json.loads(PRIOR_LEDGER.read_text(encoding="utf-8"))
    if digest(PRIOR)!=ledger["manifest_sha256"] or ledger["calls_max"]!=6 or ledger["remaining_total"]!=177 or ledger["calls_possible"]:raise Fault("H_PRIOR_LEDGER")
    verify(ROOT.parent/"v2",prior["hashes"])
    for m in prior["models"]:integrity(m["path"],m)
    for name,spec in prior["runtime"].items():integrity(Path(prior["server"]).parent/name,spec)
    version=subprocess.check_output([prior["server"],"--version"],creationflags=HIDDEN,stderr=subprocess.STDOUT,timeout=5,text=True).strip()
    if "build 11429, commit d81235049" not in version:raise Fault("H_RUNTIME_VERSION")
    data=json.loads((ROOT/"fixtures.json").read_text(encoding="utf-8"))
    if data["prior_max"]!=63 or data["call_limit"]!=116 or data["prior_max"]+data["call_limit"]>240:raise Fault("H_BUDGET")
    hashes={str(p.relative_to(ROOT)).replace("\\","/"):digest(p) for p in ROOT.rglob("*") if p.is_file() and p.suffix in {".py",".json",".txt",".md"} and "__pycache__" not in p.parts}
    for n in ["../run_comparison.py","../assets.json"]:hashes[n]=digest(ROOT/n)
    baseline={str(p.relative_to(REPO)).replace("\\","/"):digest(p) for folder in ["backend","frontend","tools/llm_comparison/v2","docs/phase-08-llm-interpretation/comparison-results"] for p in (REPO/folder).rglob("*") if p.is_file() and "node_modules" not in p.parts and "__pycache__" not in p.parts and p.suffix not in {".pyc"} and ".git" not in p.parts}
    manifest={"campaign_id":path.stem,"version":"diagnostic-v1.0.0","frozen_utc":datetime.datetime.now(datetime.timezone.utc).isoformat(),"prior_confirmed":62,"prior_uncertain":1,"prior_max":63,"call_limit":116,"total_budget":240,"hashes":hashes,"baseline":baseline,"prior_manifest_sha256":digest(PRIOR),"prior_ledger_sha256":digest(PRIOR_LEDGER),"models":prior["models"],"runtime":prior["runtime"],"server":prior["server"],"runtime_commit":prior["runtime_commit"],"runtime_version":version,"gpu_driver":prior["gpu_driver"],"python":sys.version,"os":platform.platform(),"limits":prior["limits"],"campaign_seconds_limit":1800,"policy":data["policy"],"prompts_fixed_before_answers":True,"scope":"8-2 synthetic standalone diagnosis; no product selection/promotion","packages":"stdlib only; no installation","energy":"unmeasured","network_audit":prior["network_audit"]}
    atomic(path,manifest)
    print(json.dumps({"frozen":True,"call_limit":116,"hashes":len(hashes),"baseline_files":len(baseline),"binary_files_verified":len(prior["runtime"])}),flush=True)

class Ledger:
    def __init__(self,path,manifest):
        if path.exists():raise Fault("H_OVERWRITE")
        self.path=path;self.data={"version":"diagnostic-ledger-v1.0.0","campaign_id":manifest["campaign_id"],"manifest_sha256":manifest["self_sha256"],"prior_max":63,"call_limit":116,"reservations":[],"runs":[],"calls_confirmed":0,"calls_possible":0,"calls_max":0,"gates":{},"global_stop":None}
        atomic(path,self.data)
    @staticmethod
    def key(r):return ":".join(str(r[k]) for k in ["model","case","variant","seed"])
    def reserve(self,r):
        if len(self.data["reservations"])>=116:raise Fault("H_BUDGET")
        key=self.key(r)
        if any(e["id"]==key for e in self.data["reservations"]):raise Fault("H_DUPLICATE_ATTEMPT")
        self.data["reservations"].append({"id":key,**{k:r[k] for k in ["model","case","part","variant","seed","kind"]},"state":"dispatching","possibly_started":True,"actual_call":False,"events":["planned","reserved","dispatching"],"reserved_utc":datetime.datetime.now(datetime.timezone.utc).isoformat()})
        atomic(self.path,self.data)
    def finish(self,r):
        entries=[e for e in self.data["reservations"] if e["id"]==self.key(r)]
        if entries:
            if len(entries)!=1:raise Fault("H_RESERVATION_MISSING")
            e=entries[0];e["possibly_started"]=r["possibly_started"];e["actual_call"]=r["actual_call"]
            e["state"]="error" if r["error"] else "completed"
            e["events"] += [e["state"],"graded" if r.get("grade") or r.get("probe") else "not_evaluated","cleanup_confirmed" if r["process_terminated"] and r["port_released"] else "cleanup_failed","recorded"]
        elif r["actual_call"] or r["possibly_started"]:raise Fault("H_RESERVATION_MISSING")
        self.data["runs"].append(r)
        self.data["calls_confirmed"]=sum(e["actual_call"] for e in self.data["reservations"])
        self.data["calls_possible"]=sum(e["possibly_started"] for e in self.data["reservations"])
        self.data["calls_max"]=self.data["calls_confirmed"]+self.data["calls_possible"]
        atomic(self.path,self.data)

def summarize(runs):
    result={}
    for model in ["qwen3","qwen35"]:
        result[model]={}
        for part in ["quote","facts","context","roles","integrated"]:
            result[model][part]={}
            for variant in ["baseline","revised"]:
                rows=[r for r in runs if r["model"]==model and r["part"]==part and r["variant"]==variant and r["kind"]=="main" and r["actual_call"]]
                axes=collections.defaultdict(collections.Counter)
                for r in rows:
                    for axis,status in r.get("grade",{}).get("axes",{}).items():axes[axis][status]+=1
                groups=collections.defaultdict(list)
                for r in rows:groups[r["case"]].append(r)
                repeat=sum(len(rs)==2 and {r["seed"] for r in rs}=={11,22} and all(r.get("grade",{}).get("axes",{}).get("draft")=="pass" for r in rs) for rs in groups.values())
                result[model][part][variant]={"completed":len(rows),"planned":4 if part=="integrated" else 6,"axes":dict(axes),"codes":dict(collections.Counter(e for r in rows for e in r.get("grade",{}).get("errors",[]))),"repeat_pass":repeat,"repeat_planned":0 if part=="integrated" else 3,"gold_units":sum(r.get("grade",{}).get("gold_units",0) for r in rows),"gold_recovered":sum(r.get("grade",{}).get("gold_recovered",0) for r in rows)}
    return result

def execute(path,ledger_path):
    manifest=json.loads(path.read_text(encoding="utf-8"));manifest["self_sha256"]=digest(path)
    verify(ROOT,manifest["hashes"])
    if digest(PRIOR)!=manifest["prior_manifest_sha256"] or digest(PRIOR_LEDGER)!=manifest["prior_ledger_sha256"]:raise Fault("H_PRIOR_CHANGED")
    for m in manifest["models"]:integrity(m["path"],m)
    for name,spec in manifest["runtime"].items():integrity(Path(manifest["server"]).parent/name,spec)
    from check_g0 import checks
    g0=checks()
    if not g0["passed"]:raise Fault("H_G0")
    fixtures=json.loads((ROOT/"fixtures.json").read_text(encoding="utf-8"));cases={c["id"]:c for c in fixtures["cases"]}
    probes=json.loads((ROOT/"probes.json").read_text(encoding="utf-8"));emoji=Emoji();ledger=Ledger(ledger_path,manifest)
    ledger.data["gates"]["G0"]=g0;origin=time.monotonic()
    prepared=[{**c,"system_prompt":fixtures["prompts"][c["part"]][v]} for c in cases.values() for v in ["baseline","revised"]]
    def one(model,item,seed,prompt,schema,prepare=False):
        if ledger.data["global_stop"]:return None
        if time.monotonic()-origin>1800:ledger.data["global_stop"]="H_CAMPAIGN_TIMEOUT";return None
        started=time.monotonic()
        r=run_one(Path(manifest["server"]),model,item,seed,prompt,schema,emoji,ledger.reserve,prepare,prepared if prepare else ())
        r["total_seconds_including_ledger"]=round(time.monotonic()-started,3)
        ledger.finish(r)
        r["total_seconds_including_ledger"]=round(time.monotonic()-started,3)
        if r["error"] or r["possibly_started"] or not r["process_terminated"] or not r["port_released"] or r["total_seconds_including_ledger"]>80:
            ledger.data["global_stop"]=r["error"] or "H_UNCERTAIN_OR_CLEANUP_OR_DEADLINE"
        # Only fixed diagnostic answer scores may continue. Never treat them as production qualification.
        atomic(ledger.path,ledger.data)
        print(json.dumps({k:r.get(k) for k in ["model","case","part","variant","seed","kind","actual_call","error","total_seconds"]}|{"pass":r.get("grade",{}).get("axes",{}).get("draft"),"codes":r.get("grade",{}).get("errors"),"cleanup":r["process_terminated"] and r["port_released"]}),flush=True)
        return r
    first=next(iter(cases.values()));g1=[]
    for m in manifest["models"]:
        r=one(m,{**first,"variant":"setup"},11,fixtures["prompts"][first["part"]]["baseline"],fixtures["schemas"][first["part"]],True)
        if r:g1.append(r)
    ledger.data["gates"]["G1"]="pass" if len(g1)==2 and all(r.get("g1")=="pass" for r in g1) else "fail"
    if ledger.data["gates"]["G1"]=="pass":
        for i,p in enumerate(probes):
            for m in (manifest["models"] if i%2==0 else manifest["models"][::-1]):one(m,p,11,"You only return the schema-constrained probe object.",p["schema"])
        ledger.data["gates"]["G2"]="pass" if sum(r.get("probe")=="pass" for r in ledger.data["runs"])==4 else "fail"
    if ledger.data["gates"].get("G2")=="pass":
        bymodel={m["id"]:m for m in manifest["models"]}
        for p in fixtures["plan"]:
            if ledger.data["global_stop"]:break
            c=cases[p["case"]];item={**c,"id":c["id"],"variant":p["variant"]}
            for mid in p["model_order"]:one(bymodel[mid],item,p["seed"],fixtures["prompts"][c["part"]][p["variant"]],fixtures["schemas"][c["part"]])
    ledger.data["summary"]=summarize(ledger.data["runs"])
    ledger.data["elapsed_seconds"]=round(time.monotonic()-origin,3)
    ledger.data["remaining_total"]=240-63-ledger.data["calls_max"]
    ledger.data["ended_utc"]=datetime.datetime.now(datetime.timezone.utc).isoformat();atomic(ledger.path,ledger.data)
    print(json.dumps({k:ledger.data[k] for k in ["calls_confirmed","calls_possible","global_stop","elapsed_seconds","remaining_total"]}),flush=True)

if __name__=="__main__":
    p=argparse.ArgumentParser();p.add_argument("mode",choices=["freeze","run"]);p.add_argument("--manifest",type=Path,required=True);p.add_argument("--ledger",type=Path);a=p.parse_args()
    try:
        if a.mode=="freeze":freeze(a.manifest)
        else:execute(a.manifest,a.ledger)
    except Exception as e:
        print(json.dumps({"stopped":True,"code":e.code if isinstance(e,Fault) else "H_"+type(e).__name__}),flush=True);sys.exit(1)
