"""Atomic content-free reservation ledger and staged runner. No retries/resume."""
import argparse
import datetime
import hashlib
import json
import os
from pathlib import Path
import platform
import subprocess
import sys
import time
import zipfile

from runtime import Fault, HIDDEN, run_one
from validator import ROOT, Emoji, aggregate, assert_keywords

def digest(path):
    with Path(path).open("rb") as stream:
        return hashlib.file_digest(stream,"sha256").hexdigest()

def atomic(path, value):
    path = Path(path)
    tmp = path.with_suffix(path.suffix+".tmp")
    raw = json.dumps(value,ensure_ascii=True,indent=2)+"\n"
    with tmp.open("w",encoding="utf-8") as f:
        f.write(raw); f.flush(); os.fsync(f.fileno())
    os.replace(tmp,path)
    if json.loads(path.read_text(encoding="utf-8")) != value:
        raise Fault("H_LEDGER_READBACK")

def integrity(path, expected):
    if path.stat().st_size != expected["bytes"] or digest(path) != expected["sha256"]:
        raise Fault("H_ASSET_DIGEST")

def budget(prior, limit, count):
    if prior != 57 or not 1 <= limit <= 60 or prior+limit>240 or count>=limit:
        raise Fault("H_BUDGET")

def verify(path, hashes):
    for relative, expected in hashes.items():
        if digest(path / relative) != expected:
            raise Fault("H_VERSION_DIGEST")

def next_action(record):
    if record.get("scope")=="global": return "stop_all"
    if record.get("scope")=="model": return "stop_model"
    if record.get("scope")=="review": return "await_review"
    return "continue"

class Ledger:
    def __init__(self, path, manifest, initial=True):
        self.path = Path(path)
        self.data = {"version":"ledger-v2.1.0","campaign_id":manifest["campaign_id"],"manifest_sha256":manifest["self_sha256"],"prior_max_calls":57,"call_limit":manifest["call_limit"],"normal_plan":52,"reservations":[],"runs":[],"stopped_models":{},"global_stop":None,"gates":{},"calls_confirmed":0,"calls_possible":0,"calls_max":0}
        if initial:
            if self.path.exists(): raise Fault("H_OVERWRITE")
            atomic(self.path,self.data)
    def reserve(self, record):
        budget(57,self.data["call_limit"],len(self.data["reservations"]))
        key=f"{record['model']}:{record['case']}:{record['seed']}"
        if any(r["id"]==key for r in self.data["reservations"]):
            raise Fault("H_DUPLICATE_ATTEMPT")
        self.data["reservations"].append({"id":key,"model":record["model"],"case":record["case"],"seed":record["seed"],"kind":record["kind"],"state":"dispatching","events":["planned","reserved","dispatching"],"possibly_started":True,"reserved_utc":datetime.datetime.now(datetime.timezone.utc).isoformat()})
        atomic(self.path,self.data)
    def finish(self, record):
        key=f"{record['model']}:{record['case']}:{record['seed']}"
        reserved = [r for r in self.data["reservations"] if r["id"]==key]
        if record["actual_call"] or record["possibly_started"]:
            if len(reserved)!=1: raise Fault("H_RESERVATION_MISSING")
            entry=reserved[0]
            entry["state"]="failed" if record["error"] else "completed" if record["actual_call"] else "possibly_started"
            entry["possibly_started"]=record["possibly_started"]
            entry["actual_call"]=record["actual_call"]
            entry["events"].extend([entry["state"],"graded" if record.get("grade") or record.get("probe") else "not_evaluated","cleanup_confirmed" if record["process_terminated"] and record["port_released"] else "cleanup_failed","recorded"])
        self.data["runs"].append(record)
        self.data["calls_confirmed"]=sum(r.get("actual_call",False) for r in self.data["reservations"])
        self.data["calls_possible"]=sum(r["possibly_started"] for r in self.data["reservations"])
        self.data["calls_max"]=self.data["calls_confirmed"]+self.data["calls_possible"]
        atomic(self.path,self.data)

def freeze(asset_dir, manifest_path, call_limit):
    if manifest_path.exists(): raise Fault("H_OVERWRITE")
    budget(57,call_limit,0)
    assets=json.loads((ROOT.parent/"assets.json").read_text(encoding="utf-8"))
    runtime={}
    for a in assets["assets"]:
        integrity(asset_dir/a["filename"],a)
        if a["kind"]=="runtime":
            with zipfile.ZipFile(asset_dir/a["filename"]) as z:
                for member in z.infolist():
                    if member.is_dir(): continue
                    name=Path(member.filename).name
                    target=asset_dir/"runtime"/name
                    if not target.exists(): continue
                    with z.open(member) as stream:
                        expected=hashlib.file_digest(stream,"sha256").hexdigest()
                    if digest(target)!=expected or target.stat().st_size!=member.file_size:
                        raise Fault("H_DLL_DIGEST")
                    runtime[name]={"bytes":member.file_size,"sha256":expected}
    for p in (asset_dir/"runtime").glob("*.dll"):
        if p.name not in runtime: raise Fault("H_UNPINNED_DLL")
    server=asset_dir/"runtime/llama-server.exe"
    version=subprocess.check_output([str(server),"--version"],creationflags=HIDDEN,stderr=subprocess.STDOUT,timeout=5,text=True)
    if "build 11429, commit d81235049" not in version: raise Fault("H_RUNTIME_VERSION")
    selected=[]
    for a in assets["assets"]:
        if a["kind"]=="model":
            selected.append({**a,"path":str(asset_dir/a["filename"]),"license":"Apache-2.0"})
    paths=[p for p in ROOT.rglob("*") if p.is_file() and p.suffix in {".py",".json",".txt"} and "__pycache__" not in p.parts]
    hashes={str(p.relative_to(ROOT)).replace("\\","/"):digest(p) for p in paths}
    hashes["../run_comparison.py"]=digest(ROOT.parent/"run_comparison.py")
    hashes["../assets.json"]=digest(ROOT.parent/"assets.json")
    repo=ROOT.parents[2]
    files=subprocess.check_output(["git","ls-files","--cached","--others","--exclude-standard"],cwd=repo,text=True).splitlines()
    baseline={f:digest(repo/f) for f in files if (repo/f).is_file() and (f.startswith("backend/") or f.startswith("frontend/") or f.startswith("tools/llm_comparison/") and "/v2/" not in f or f.startswith("docs/phase-08-llm-interpretation/comparison-results/"))}
    manifest={"campaign_id":"qwen-retest-20261007-v21","frozen_utc":datetime.datetime.now(datetime.timezone.utc).isoformat(),"version":"campaign-v2.1.0","call_limit":call_limit,"prior_max":57,"prior_remaining":183,"normal_calls":52,"diagnostic_auto_use":False,"hashes":hashes,"runtime":runtime,"runtime_version":version.strip(),"runtime_commit":"d81235049","models":selected,"server":str(server),"python":sys.version,"packages":"stdlib only; no installation","os":platform.platform(),"gpu_driver":subprocess.check_output(["nvidia-smi","--query-gpu=name,driver_version,memory.total","--format=csv,noheader,nounits"],creationflags=HIDDEN,text=True,timeout=5).strip(),"product_and_v1_baseline":baseline,"scope":"8-2 standalone synthetic interpretation only","energy":"unmeasured","network_audit":"offline runtime and proxy-free authenticated loopback; no OS-wide capture","report_version":"v2.1","seeds":[11,22],"sample_interval_seconds":0.5,"limits":{"context":4096,"input_tokens":2560,"output_tokens":1024,"startup_seconds":30,"generation_seconds":45,"cleanup_seconds":5,"total_seconds":80,"gpu_delta_mib":5120,"gpu_total_mib":7168,"ram_ws_gib":10,"free_ram_gib":8},"order":"G1 both; G2 paired 2 probes; G3 P2-001/003/005/007/009/012 seed11; G4 remainder seed11 then all seed22; first model alternates"}
    manifest["runtime_commit"]="d81235049384534c167caea52b85a694f6103d14"
    manifest["campaign_id"]=manifest_path.stem
    manifest["runtime_commit_source"]="https://api.github.com/repos/ggml-org/llama.cpp/commits/d81235049"
    atomic(manifest_path,manifest)
    print(json.dumps({"frozen":True,"models":2,"binary_files_verified":len(runtime),"hashes":len(hashes),"product_v1_baseline_files":len(baseline)}))

def execute(manifest_path, ledger_path):
    manifest=json.loads(manifest_path.read_text(encoding="utf-8"))
    manifest["self_sha256"]=digest(manifest_path)
    verify(ROOT,manifest["hashes"])
    for m in manifest["models"]: integrity(Path(m["path"]),m)
    for name,a in manifest["runtime"].items(): integrity(Path(manifest["server"]).parent/name,a)
    from check_g0 import checks
    g0=checks()
    if not g0["passed"]: raise Fault("H_G0")
    cases=json.loads((ROOT/"fixtures.json").read_text(encoding="utf-8"))["cases"]
    probes=json.loads((ROOT/"probes.json").read_text(encoding="utf-8"))
    schema=json.loads((ROOT/"schema.json").read_text(encoding="utf-8"))
    prompt=(ROOT/"prompt.txt").read_text(encoding="utf-8")
    emoji=Emoji()
    ledger=Ledger(ledger_path,manifest)
    ledger.data["gates"]["G0"]=g0
    origin=time.monotonic()
    server=Path(manifest["server"])
    def one(model,item,seed,prepare=False):
        if time.monotonic()-origin>3600:
            ledger.data["global_stop"]="H_CAMPAIGN_TIME"; return None
        p="You only return the schema-constrained probe object." if item["id"].startswith("PROBE") else prompt
        s=item.get("schema",schema)
        full_started=time.monotonic()
        r=run_one(server,model,item,seed,p,s,emoji,ledger.reserve,prepare,cases if prepare else ())
        ledger.finish(r)
        r["total_seconds_including_ledger"]=round(time.monotonic()-full_started,3)
        if r["total_seconds_including_ledger"]>80:
            r["error"],r["scope"]="R_TOTAL_TIMEOUT","global"
        action=next_action(r)
        if action=="stop_all": ledger.data["global_stop"]=r["error"]
        elif action in {"stop_model","await_review"}: ledger.data["stopped_models"][model["id"]]=r["error"] or r["grade"]["errors"]
        atomic(ledger.path,ledger.data)
        print(json.dumps({k:r.get(k) for k in ["model","case","kind","actual_call","error","scope","total_seconds"]}|{"axes":r.get("grade",{}).get("axes"),"codes":r.get("grade",{}).get("errors"),"cleanup":r["process_terminated"] and r["port_released"]}),flush=True)
        return r
    # G1 performs no generation and must succeed for BOTH models first.
    g1=[]
    for model in manifest["models"]:
        r=one(model,cases[0],11,True);g1.append(r)
        if ledger.data["global_stop"]: break
    ledger.data["gates"]["G1"]="pass" if len(g1)==2 and all(r.get("g1")=="pass" for r in g1) else "fail"
    order=0
    def paired(items,seed):
        nonlocal order
        for item in items:
            models=manifest["models"] if order%2==0 else list(reversed(manifest["models"]))
            order+=1
            for model in models:
                if ledger.data["global_stop"]: return
                if model["id"] not in ledger.data["stopped_models"]: one(model,item,seed)
    if ledger.data["gates"]["G1"]=="pass" and not ledger.data["global_stop"]:
        paired(probes,11)
        ledger.data["gates"]["G2"]="pass" if sum(r.get("probe")=="pass" for r in ledger.data["runs"])==4 else "fail"
    first={"P2-001","P2-003","P2-005","P2-007","P2-009","P2-012"}
    if ledger.data["gates"].get("G2")=="pass":
        paired([c for c in cases if c["id"] in first],11)
        ledger.data["gates"]["G3"]={m["id"]:"pass" if m["id"] not in ledger.data["stopped_models"] and not ledger.data["global_stop"] else "stopped" for m in manifest["models"]}
        if not ledger.data["global_stop"]:
            paired([c for c in cases if c["id"] not in first],11)
            paired(cases,22)
    ledger.data["summary"]=aggregate(ledger.data["runs"],cases)
    ledger.data["elapsed_seconds"]=round(time.monotonic()-origin,3)
    ledger.data["remaining_total"]=240-57-ledger.data["calls_max"]
    ledger.data["ended_utc"]=datetime.datetime.now(datetime.timezone.utc).isoformat()
    atomic(ledger.path,ledger.data)
    print(json.dumps({"calls_confirmed":ledger.data["calls_confirmed"],"calls_possible":ledger.data["calls_possible"],"stopped_models":ledger.data["stopped_models"],"global_stop":ledger.data["global_stop"],"elapsed_seconds":ledger.data["elapsed_seconds"]}),flush=True)

if __name__=="__main__":
    parser=argparse.ArgumentParser()
    parser.add_argument("mode",choices=["freeze","run"])
    parser.add_argument("--asset-dir",type=Path)
    parser.add_argument("--manifest",type=Path,required=True)
    parser.add_argument("--ledger",type=Path)
    parser.add_argument("--call-limit",type=int,default=52)
    args=parser.parse_args()
    try:
        if args.mode=="freeze": freeze(args.asset_dir,args.manifest,args.call_limit)
        else: execute(args.manifest,args.ledger)
    except Exception as e:
        # Safe error class only. No remote/raw exception message or traceback.
        print(json.dumps({"stopped":True,"code":e.code if isinstance(e,Fault) else "H_"+type(e).__name__}),flush=True)
        sys.exit(1)
