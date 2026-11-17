"""Pin public metadata; download only when the registered Qwen trigger is met."""
import argparse
import hashlib
import json
from pathlib import Path
import shutil
import subprocess
import urllib.request

ROOT=Path(__file__).resolve().parent
DEST=Path("C:/Users/Public/Documents/ESTsoft/CreatorTemp/maintenance-llm-alternatives-20261007")
REPOS=[("gemma","google/gemma-4-E2B-it-qat-q4_0-gguf","q4_0"),("exaone","LGAI-EXAONE/EXAONE-3.5-2.4B-Instruct-GGUF","q4_k_m")]
def metadata():
    target=ROOT/"alternatives.json"
    if target.exists():raise ValueError("metadata already pinned")
    models=[]
    for mid,repo,quant in REPOS:
        with urllib.request.urlopen("https://huggingface.co/api/models/"+repo+"?blobs=true",timeout=30) as r:d=json.load(r)
        choices=[s for s in d["siblings"] if s["rfilename"].lower().endswith(".gguf") and quant in s["rfilename"].lower() and "mmproj" not in s["rfilename"].lower()]
        if len(choices)!=1:raise ValueError("ambiguous text GGUF")
        s=choices[0];lf=s["lfs"]
        if not 10**9<lf["size"]<4*10**9 or len(lf["sha256"])!=64 or len(d["sha"])!=40:raise ValueError("metadata bounds")
        filename=Path(s["rfilename"]).name
        models.append({"id":mid,"repository":repo,"revision":d["sha"],"filename":filename,"bytes":lf["size"],"sha256":lf["sha256"],"url":f'https://huggingface.co/{repo}/resolve/{d["sha"]}/{s["rfilename"]}',"path":str(DEST/filename),"quantization":quant.upper(),"license":"Apache-2.0" if mid=="gemma" else "EXAONE-1.1-NC; research evaluation only","card_url":"https://huggingface.co/"+repo})
    target.write_text(json.dumps({"models":models,"download_limit_bytes":6*2**30},indent=2)+"\n",encoding="utf-8")
    print(json.dumps({"pinned":True,"models":[{k:m[k] for k in ["id","filename","revision","bytes","sha256"]} for m in models]}),flush=True)
def download():
    ledger=ROOT.parents[2]/"docs/phase-08-llm-interpretation/comparison-results/rules-qwen-20261007-ledger.json"
    d=json.loads(ledger.read_text())
    if not d.get("alternative_trigger") or d.get("global_stop") or "ended_utc" not in d:raise ValueError("Qwen trigger not met")
    models=json.loads((ROOT/"alternatives.json").read_text())["models"]
    if sum(m["bytes"] for m in models)>6*2**30 or shutil.disk_usage(DEST.parent).free<8*2**30:raise ValueError("disk budget")
    DEST.mkdir(parents=True,exist_ok=True)
    for m in models:
        path=Path(m["path"])
        if path.parent.resolve()!=DEST.resolve():raise ValueError("path boundary")
        if not path.exists():
            partial=path.with_suffix(".gguf.partial")
            print(json.dumps({"downloading":m["id"],"bytes":m["bytes"]}),flush=True)
            subprocess.run(["curl.exe","--fail","--location","--silent","--show-error","--connect-timeout","30","--max-time","1200","--output",str(partial),m["url"]],check=True,creationflags=subprocess.CREATE_NO_WINDOW)
            with partial.open("rb") as f:sha=hashlib.file_digest(f,"sha256").hexdigest()
            if partial.stat().st_size!=m["bytes"] or sha!=m["sha256"]:raise ValueError("download hash")
            partial.replace(path)
        with path.open("rb") as f:sha=hashlib.file_digest(f,"sha256").hexdigest()
        if path.stat().st_size!=m["bytes"] or sha!=m["sha256"]:raise ValueError("asset hash")
        print(json.dumps({"verified":m["id"],"bytes":m["bytes"]}),flush=True)
if __name__=="__main__":
    p=argparse.ArgumentParser();p.add_argument("mode",choices=["metadata","download"]);a=p.parse_args()
    try:metadata() if a.mode=="metadata" else download()
    except Exception as e:print(json.dumps({"failed":True,"type":type(e).__name__}));raise SystemExit(1)
