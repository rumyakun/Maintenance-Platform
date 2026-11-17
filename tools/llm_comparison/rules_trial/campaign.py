"""Paired fixed-contract trial. Qwen first, alternatives only after registered trigger."""
import argparse
import collections
import datetime
import hashlib
import importlib.util
import json
from pathlib import Path
import subprocess
import sys
import time
from runtime import run_one,Fault,HIDDEN
from validator import ROOT,Emoji
REPO=ROOT.parents[2];RESULT=REPO/"docs/phase-08-llm-interpretation/comparison-results"
PROTOCOL=REPO/"docs/phase-08-llm-interpretation/RULES_AND_ALTERNATIVES_PROTOCOL_2026-10-07.md"
spec=importlib.util.spec_from_file_location("prior_id_campaign",ROOT.parent/"citation_ids/campaign.py");prior=importlib.util.module_from_spec(spec);spec.loader.exec_module(prior)
digest,atomic,verify,integrity=prior.digest,prior.atomic,prior.verify,prior.integrity

class Ledger(prior.Ledger):
    def __init__(self,path,manifest):
        if path.exists():raise Fault("H_OVERWRITE")
        self.path=path;self.cap=68;self.data={"version":"rules-ledger-v1","campaign_id":manifest["campaign_id"],"stage":manifest["stage"],"manifest_sha256":manifest["self_sha256"],"prior_max":manifest["prior_max"],"call_limit":68,"runs":[],"reservations":[],"calls_confirmed":0,"calls_possible":0,"calls_max":0,"gates":{},"model_stops":{},"global_stop":None}
        atomic(path,self.data)
    @staticmethod
    def key(r):return ":".join(str(r[k]) for k in ["model","case","variant","seed"])
    def reserve(self,r):
        if len(self.data["reservations"])>=self.cap:raise Fault("H_BUDGET")
        key=self.key(r)
        if any(e["id"]==key for e in self.data["reservations"]):raise Fault("H_DUPLICATE_ATTEMPT")
        self.data["reservations"].append({"id":key,**{k:r[k] for k in ["model","case","variant","seed","kind"]},"state":"dispatching","actual_call":False,"possibly_started":True,"events":["planned","reserved","dispatching"],"reserved_utc":datetime.datetime.now(datetime.timezone.utc).isoformat()})
        self.counts();atomic(self.path,self.data)

def summarize(runs,models):
    out={}
    for mid in models:
        out[mid]={}
        for variant in ["full","hybrid"]:
            rows=[r for r in runs if r["model"]==mid and r["variant"]==variant and r["kind"]=="main"]
            axes=collections.defaultdict(collections.Counter);groups=collections.defaultdict(list)
            for r in rows:
                groups[r["case"]].append(r)
                for a,v in r.get("grade",{}).get("axes",{}).items():axes[a][v]+=1
            out[mid][variant]={"planned":16,"completed":len(rows),"axes":dict(axes),"repeat_pass":sum(len(rs)==2 and {r["seed"] for r in rs}=={11,22} and all(r.get("grade",{}).get("axes",{}).get("draft")=="pass" for r in rs) for rs in groups.values()),"repeat_planned":8,"codes":dict(collections.Counter(e for r in rows for e in r.get("grade",{}).get("errors",[]))),"exact_segments":sum(r.get("grade",{}).get("exact_segments",0) for r in rows),"materialized_segments":sum(r.get("grade",{}).get("materialized_segments",0) for r in rows),"rule_rejected":sum(len(r.get("grade",{}).get("rule_rejected",[])) for r in rows)}
    return out

def freeze(stage,path):
    if path.exists():raise Fault("H_OVERWRITE")
    basepath=RESULT/"citation-ids-20261007-frozen.json";base=json.loads(basepath.read_text());oldledgerpath=RESULT/"citation-ids-20261007-ledger.json";oldledger=json.loads(oldledgerpath.read_text())
    if digest(basepath)!=oldledger["manifest_sha256"] or oldledger["calls_confirmed"]!=36 or oldledger["remaining_total"]!=1 or oldledger["global_stop"]:raise Fault("H_PRIOR_LEDGER")
    verify(ROOT.parent/"citation_ids",base["hashes"])
    if stage=="qwen":models=base["models"];prior_max=239;dependency=oldledgerpath
    else:
        dependency=RESULT/"rules-qwen-20261007-ledger.json";q=json.loads(dependency.read_text())
        if not q["alternative_trigger"] or q["global_stop"] or q["calls_possible"] or "ended_utc" not in q:raise Fault("H_TRIGGER")
        qp=RESULT/"rules-qwen-20261007-frozen.json";qm=json.loads(qp.read_text());verify(ROOT,qm["hashes"])
        if digest(qp)!=q["manifest_sha256"]:raise Fault("H_PRIOR_CHANGED")
        models=json.loads((ROOT/"alternatives.json").read_text())["models"];prior_max=239+q["calls_max"]
    for m in models:integrity(m["path"],m)
    for name,s in base["runtime"].items():integrity(Path(base["server"]).parent/name,s)
    baseline=dict(base["baseline"])
    for p in (ROOT.parent/"citation_ids").rglob("*"):
        if p.is_file() and "__pycache__" not in p.parts:baseline[str(p.relative_to(REPO)).replace("\\","/")]=digest(p)
    for p in RESULT.iterdir():
        if p.is_file():baseline[str(p.relative_to(REPO)).replace("\\","/")]=digest(p)
    verify(REPO,baseline)
    hashes={str(p.relative_to(ROOT)).replace("\\","/"):digest(p) for p in ROOT.rglob("*") if p.is_file() and p.suffix in {".py",".json",".md"} and "__pycache__" not in p.parts}
    for n in ["../citation_ids/validator.py","../citation_ids/campaign.py","../diagnostic/validator.py","../v2/build_fixtures.py","../run_comparison.py","../../../docs/phase-08-llm-interpretation/RULES_AND_ALTERNATIVES_PROTOCOL_2026-10-07.md"]:hashes[n]=digest(ROOT/n)
    m={"campaign_id":path.stem,"version":"rules-trial-v1","stage":stage,"frozen_utc":datetime.datetime.now(datetime.timezone.utc).isoformat(),"prior_max":prior_max,"call_limit":68,"new_combined_cap":136,"total_budget":375,"hashes":hashes,"baseline":baseline,"dependency_path":str(dependency),"dependency_sha256":digest(dependency),"models":models,"server":base["server"],"runtime":base["runtime"],"runtime_commit":base["runtime_commit"],"limits":base["limits"],"gpu_driver":base["gpu_driver"],"campaign_seconds_limit":1200,"policy":"fixed schemas/prompts/rules/gold before responses, no retry/repair/tuning. Known model incompatibility stops that model; shared integrity/resource or uncertain execution stops all."}
    atomic(path,m);print(json.dumps({"frozen":stage,"hashes":len(hashes),"protected_files":len(baseline),"call_limit":68}),flush=True)

def execute(path,ledger_path):
    m=json.loads(path.read_text());m["self_sha256"]=digest(path);verify(ROOT,m["hashes"]);verify(REPO,m["baseline"])
    if digest(m["dependency_path"])!=m["dependency_sha256"]:raise Fault("H_PRIOR_CHANGED")
    for model in m["models"]:integrity(model["path"],model)
    from check_g0 import checks
    g0=checks();f=json.loads((ROOT/"fixtures.json").read_text(encoding="utf-8"));emoji=Emoji();ledger=Ledger(ledger_path,m)
    ledger.data["gates"]["G0"]=g0;origin=time.monotonic();models={model["id"]:model for model in m["models"]}
    items={(c["id"],c["variant"]):c for c in f["items"]}
    def one(mid,item,seed,setup=False):
        if ledger.data["global_stop"] or mid in ledger.data["model_stops"]:return None
        if time.monotonic()-origin>1200:ledger.data["global_stop"]="H_CAMPAIGN_TIMEOUT";return None
        start=time.monotonic();r=run_one(Path(m["server"]),models[mid],item,seed,item.get("system_prompt","Return only the constrained JSON probe."),item["schema"],emoji,ledger.reserve,setup,f["items"] if setup else ())
        r["total_seconds_including_ledger"]=round(time.monotonic()-start,3);ledger.finish(r)
        error=r["error"]
        compat=error in {"R_RUNTIME_EXIT","H_THINKING_CONTROL","H_TEMPLATE_HTTPError","H_SCHEMA_NOT_APPLIED","F_TRUNCATED"}
        if error:
            if compat and not r["possibly_started"] and r["process_terminated"] and r["port_released"]:ledger.data["model_stops"][mid]=error
            else:ledger.data["global_stop"]=error
        elif r["possibly_started"] or not r["process_terminated"] or not r["port_released"] or r["total_seconds_including_ledger"]>80:ledger.data["global_stop"]="H_EXECUTION_INTEGRITY"
        if any(e.startswith("H_") for e in r.get("grade",{}).get("errors",[])):ledger.data["global_stop"]="H_GRADING"
        atomic(ledger.path,ledger.data)
        print(json.dumps({"model":mid,"case":r["case"],"variant":r["variant"],"seed":seed,"kind":r["kind"],"error":error,"draft":r.get("grade",{}).get("axes",{}).get("draft"),"codes":r.get("grade",{}).get("errors",[]),"seconds":r["total_seconds"]}),flush=True)
        return r
    first=f["items"][0]
    for mid in models:
        r=one(mid,first,11,True)
        ledger.data["gates"][mid]={"G1":"pass" if r and r.get("g1")=="pass" else "fail"}
        if ledger.data["gates"][mid]["G1"]!="pass":continue
        for p in f["probes"]:one(mid,{**p,"variant":"probe"},11)
        ledger.data["gates"][mid]["G2"]="pass" if sum(r.get("probe")=="pass" for r in ledger.data["runs"] if r["model"]==mid)==2 else "fail"
    for p in f["plan"]:
        order=list(models)[::-1] if p["reverse_models"] else list(models)
        for mid in order:
            if ledger.data["gates"].get(mid,{}).get("G2")=="pass":one(mid,items[p["case"],p["variant"]],p["seed"])
    ledger.data["summary"]=summarize(ledger.data["runs"],models)
    ledger.data["alternative_trigger"]=m["stage"]=="qwen" and not ledger.data["global_stop"] and not any(s["hybrid"]["axes"].get("draft",{}).get("pass",0)==16 and s["hybrid"]["repeat_pass"]==8 and s["hybrid"]["rule_rejected"]==0 for s in ledger.data["summary"].values())
    ledger.data["elapsed_seconds"]=round(time.monotonic()-origin,3);ledger.data["cumulative_max"]=m["prior_max"]+ledger.data["calls_max"];ledger.data["remaining_total"]=375-ledger.data["cumulative_max"];ledger.data["ended_utc"]=datetime.datetime.now(datetime.timezone.utc).isoformat();atomic(ledger.path,ledger.data)
    print(json.dumps({k:ledger.data[k] for k in ["calls_confirmed","calls_possible","global_stop","model_stops","alternative_trigger","elapsed_seconds","remaining_total"]}),flush=True)
if __name__=="__main__":
    p=argparse.ArgumentParser();p.add_argument("mode",choices=["freeze","run"]);p.add_argument("--stage",choices=["qwen","alternatives"]);p.add_argument("--manifest",type=Path,required=True);p.add_argument("--ledger",type=Path);a=p.parse_args()
    try:freeze(a.stage,a.manifest) if a.mode=="freeze" else execute(a.manifest,a.ledger)
    except Exception as e:print(json.dumps({"stopped":True,"code":e.code if isinstance(e,Fault) else "H_"+type(e).__name__}));raise SystemExit(1)
