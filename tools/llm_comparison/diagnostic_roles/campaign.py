"""Fresh correction campaign; original role outputs are not retained or regraded."""
import argparse
import datetime
import importlib.util
import json
from pathlib import Path
import sys
import time
from runtime import Fault, run_one
from validator import ROOT, Emoji

spec=importlib.util.spec_from_file_location("diagnostic_helpers",ROOT.parent/"diagnostic/campaign.py")
base=importlib.util.module_from_spec(spec);spec.loader.exec_module(base)
digest,atomic,integrity,verify=base.digest,base.atomic,base.integrity,base.verify
REPO=ROOT.parents[2];RESULT=REPO/"docs/phase-08-llm-interpretation/comparison-results"
ORIGINAL=RESULT/"diagnostic-20261007-frozen.json";ORIGINAL_LEDGER=RESULT/"diagnostic-20261007-ledger.json"

def freeze(path):
    if path.exists():raise Fault("H_OVERWRITE")
    original=json.loads(ORIGINAL.read_text());ledger=json.loads(ORIGINAL_LEDGER.read_text())
    if digest(ORIGINAL)!=ledger["manifest_sha256"] or ledger["calls_max"]!=116 or ledger["calls_possible"] or ledger["global_stop"] or "ended_utc" not in ledger:raise Fault("H_PRIOR_LEDGER")
    verify(ROOT.parent/"diagnostic",original["hashes"])
    for m in original["models"]:integrity(m["path"],m)
    for name,s in original["runtime"].items():integrity(Path(original["server"]).parent/name,s)
    data=json.loads((ROOT/"fixtures.json").read_text(encoding="utf-8"))
    if data["prior_max"]!=179 or data["call_limit"]!=24 or 179+24>240:raise Fault("H_BUDGET")
    hashes={str(p.relative_to(ROOT)).replace("\\","/"):digest(p) for p in ROOT.rglob("*") if p.is_file() and p.suffix in {".py",".json",".txt",".md"} and "__pycache__" not in p.parts}
    for n in ["../run_comparison.py","../assets.json","../diagnostic/campaign.py"]:hashes[n]=digest(ROOT/n)
    manifest={"campaign_id":path.stem,"version":"role-correction-v1.0.0","frozen_utc":datetime.datetime.now(datetime.timezone.utc).isoformat(),"prior_max":179,"call_limit":24,"total_budget":240,"hashes":hashes,"original_manifest_sha256":digest(ORIGINAL),"original_ledger_sha256":digest(ORIGINAL_LEDGER),"models":original["models"],"runtime":original["runtime"],"server":original["server"],"limits":original["limits"],"reason":data["reason"],"policy":data["policy"],"g2":"Reuse 4 passing probe calls for unchanged schema/API/runtime from immediately preceding campaign; 0 new probes"}
    atomic(path,manifest);print(json.dumps({"frozen":True,"call_limit":24,"hashes":len(hashes)}),flush=True)

class Ledger(base.Ledger):
    def __init__(self,path,manifest):
        super().__init__(path,manifest);self.data.update(prior_max=179,call_limit=24);atomic(self.path,self.data)
    def reserve(self,r):
        if len(self.data["reservations"])>=24:raise Fault("H_BUDGET")
        super().reserve(r)

def execute(path,ledger_path):
    manifest=json.loads(path.read_text());manifest["self_sha256"]=digest(path);verify(ROOT,manifest["hashes"])
    if digest(ORIGINAL)!=manifest["original_manifest_sha256"] or digest(ORIGINAL_LEDGER)!=manifest["original_ledger_sha256"]:raise Fault("H_PRIOR_CHANGED")
    for m in manifest["models"]:integrity(m["path"],m)
    for name,s in manifest["runtime"].items():integrity(Path(manifest["server"]).parent/name,s)
    from check_g0 import checks
    g0=checks()
    if not g0["passed"]:raise Fault("H_G0")
    data=json.loads((ROOT/"fixtures.json").read_text(encoding="utf-8"));emoji=Emoji();ledger=Ledger(ledger_path,manifest);ledger.data["gates"]["G0"]=g0
    origin=time.monotonic();cases={c["id"]:c for c in data["cases"]};prepared=[{**c,"system_prompt":data["prompts"][v]} for c in cases.values() for v in ["baseline","revised"]]
    def one(model,c,variant,seed,prepare=False):
        if ledger.data["global_stop"]:return None
        if time.monotonic()-origin>600:ledger.data["global_stop"]="H_CAMPAIGN_TIMEOUT";return None
        started=time.monotonic()
        r=run_one(Path(manifest["server"]),model,{**c,"variant":variant},seed,data["prompts"]["baseline" if prepare else variant],data["schema"],emoji,ledger.reserve,prepare,prepared if prepare else ())
        ledger.finish(r);r["total_seconds_including_ledger"]=round(time.monotonic()-started,3)
        if r["error"] or r["possibly_started"] or not r["process_terminated"] or not r["port_released"] or r["total_seconds_including_ledger"]>80:ledger.data["global_stop"]=r["error"] or "H_EXECUTION_INTEGRITY"
        atomic(ledger.path,ledger.data)
        print(json.dumps({k:r.get(k) for k in ["model","case","variant","seed","kind","error","total_seconds"]}|{"pass":r.get("grade",{}).get("axes",{}).get("draft"),"codes":r.get("grade",{}).get("errors")}),flush=True);return r
    first=next(iter(cases.values()));g1=[]
    for m in manifest["models"]:
        r=one(m,first,"setup",11,True)
        if r:g1.append(r)
    ledger.data["gates"]["G1"]="pass" if len(g1)==2 and all(r.get("g1")=="pass" for r in g1) else "fail"
    ledger.data["gates"]["G2"]="reused_prior_pass"
    if ledger.data["gates"]["G1"]=="pass":
        models={m["id"]:m for m in manifest["models"]}
        for p in data["plan"]:
            if ledger.data["global_stop"]:break
            for mid in p["model_order"]:one(models[mid],cases[p["case"]],p["variant"],p["seed"])
    ledger.data["summary"]={m:base.summarize(ledger.data["runs"])[m]["roles"] for m in ["qwen3","qwen35"]}
    ledger.data["elapsed_seconds"]=round(time.monotonic()-origin,3);ledger.data["remaining_total"]=240-179-ledger.data["calls_max"]
    ledger.data["ended_utc"]=datetime.datetime.now(datetime.timezone.utc).isoformat();atomic(ledger.path,ledger.data)
    print(json.dumps({k:ledger.data[k] for k in ["calls_confirmed","calls_possible","global_stop","elapsed_seconds","remaining_total"]}),flush=True)

if __name__=="__main__":
    p=argparse.ArgumentParser();p.add_argument("mode",choices=["freeze","run"]);p.add_argument("--manifest",type=Path,required=True);p.add_argument("--ledger",type=Path);a=p.parse_args()
    try:
        if a.mode=="freeze":freeze(a.manifest)
        else:execute(a.manifest,a.ledger)
    except Exception as e:
        print(json.dumps({"stopped":True,"code":e.code if isinstance(e,Fault) else "H_"+type(e).__name__}),flush=True);sys.exit(1)
