"""36 requirement groups with explicit positive/negative/boundary subcases; zero inference."""
import copy
import hashlib
import json
import math
import os
from pathlib import Path
import socket
import subprocess
import sys
import tempfile
import time
from unittest.mock import patch

from validator import ROOT, Emoji, aggregate, assert_keywords, encode, grade, locations, schema_check, strict_json, valid_numeric
from runtime import Fault, HIDDEN, environment, local_base, power, resource_gate, run_one, nonthinking_prefix, v1
from campaign import Ledger, atomic, budget, integrity, next_action, verify

def checks():
    dataset=json.loads((ROOT/"fixtures.json").read_text(encoding="utf-8"))
    cases=dataset["cases"]
    schema=json.loads((ROOT/"schema.json").read_text(encoding="utf-8"))
    probes=json.loads((ROOT/"probes.json").read_text(encoding="utf-8"))
    emoji=Emoji()
    report={"passed":False,"groups":[],"subcases":0,"generation_calls":0,"gold_positive":0}
    group={}
    def begin(gid):
        nonlocal group
        group={"id":gid,"passed":0,"failed":0,"cases":[]};report["groups"].append(group)
    def check(name, yes):
        group["cases"].append({"id":name,"pass":bool(yes)})
        group["passed" if yes else "failed"]+=1;report["subcases"]+=1
    def rejects(name, fn):
        try: fn()
        except Exception: check(name,True)
        else: check(name,False)
    def score(n, mutate=None):
        c=cases[n-1]; out=copy.deepcopy(c["gold"])
        if mutate: mutate(out)
        return grade(json.dumps(out,ensure_ascii=False),c,schema,emoji)
    def code(n, mutation, expected):
        return expected in score(n,mutation)["errors"]
    for c in cases:
        r=grade(json.dumps(c["gold"],ensure_ascii=False),c,schema,emoji)
        if r["axes"]["draft"]!="pass": raise Fault("H_GOLD_POSITIVE")
        report["gold_positive"]+=1
        assert 0<len(c["source"])<=1000 and len(c["source"].encode())<=8192
        for u in c["units"]:
            a,b=u["claim_span"];assert c["source"][a:b]
        assert_keywords(schema)
    with tempfile.TemporaryDirectory(prefix="maintenance-g0-") as temp:
        root=Path(temp);path=root/"ledger.json"
        begin("V01")
        atomic(path,{"test":"ok"});check("atomic-readback-positive",json.loads(path.read_text())["test"]=="ok")
        with patch("campaign.os.replace",side_effect=PermissionError): rejects("replace-denied",lambda:atomic(path,{"test":"changed"}))
        check("prior-file-preserved",json.loads(path.read_text())["test"]=="ok")
        begin("V02")
        for p in ["[N/A]","N/A",""]: check("optional-power-"+str(len(p)),power(p) is None)
        check("numeric-power",power("35.0")==35)
        begin("V03")
        check("resource-positive",resource_gate((500,6000,None),9*v1.GIB)[1]==6000)
        rejects("gpu-missing",lambda:resource_gate((None,None,None),9*v1.GIB))
        rejects("ram-missing",lambda:resource_gate((500,6000,None),0))
        rejects("vram-low",lambda:resource_gate((500,5119,None),9*v1.GIB))
        check("vram-exact",resource_gate((500,5120,None),8*v1.GIB)[1]==5120)
        begin("V04")
        for prior,limit,count in [(56,52,0),(57,61,0),(57,52,52)]: rejects("budget-denied-"+str(limit)+"-"+str(count),lambda p=prior,l=limit,c=count:budget(p,l,c))
        budget(57,52,51);check("budget-last-call",True)
        hashes={"ledger.json":hashlib.sha256(path.read_bytes()).hexdigest()};verify(root,hashes);check("version-positive",True)
        rejects("version-mismatch",lambda:verify(root,{"ledger.json":"0"*64}))
        begin("V05")
        for s in [schema]+[p["schema"] for p in probes]: assert_keywords(s)
        check("keyword-positive",True)
        rejects("unsupported-keyword",lambda:assert_keywords({"type":"array","uniqueItems":True}))
        rejects("missing-body",lambda:encode({},[],"qwen3",11,64))
        check("nonthinking-qwen3",nonthinking_prefix("qwen3","<|im_start|>assistant\n"))
        check("open-thinking-qwen3",not nonthinking_prefix("qwen3","<|im_start|>assistant\n<think>\n"))
        check("closed-thinking-qwen35",nonthinking_prefix("qwen35","<|im_start|>assistant\n<think>\n\n</think>\n"))
        check("open-thinking-qwen35",not nonthinking_prefix("qwen35","<|im_start|>assistant\n<think>\n"))
        for p in probes: check(p["id"],schema_check(p["expected"],p["schema"]))
        begin("V06")
        with socket.socket() as s:
            s.bind(("127.0.0.1",0));s.listen();port=s.getsockname()[1]
            from runtime import listener_pid
            check("own-listener",listener_pid(port)==[os.getpid()])
            with socket.socket() as other: rejects("occupied-port",lambda:other.bind(("127.0.0.1",port)))
        with socket.socket() as s:s.bind(("127.0.0.1",port));check("released-port",True)
        begin("V07")
        good={"bytes":path.stat().st_size,"sha256":hashlib.sha256(path.read_bytes()).hexdigest()}
        integrity(path,good);check("digest-positive",True)
        rejects("digest-mismatch",lambda:integrity(path,{**good,"sha256":"0"*64}))
        rejects("size-mismatch",lambda:integrity(path,{**good,"bytes":good["bytes"]+1}))
        begin("V08")
        with patch.dict(os.environ,{"HTTPS_PROXY":"http://invalid","HTTP_PROXY":"http://invalid"}):check("no-proxy-inheritance",not any("proxy" in k.lower() for k in environment("test")))
        local_base("http://127.0.0.1:12345");check("loopback-positive",True)
        for url in ["https://example.org","http://localhost:1","http://127.0.0.1:1@outside"]: rejects("external-route",lambda u=url:local_base(u))
        begin("V09")
        for raw in ['{"a":1,"a":2}','{} trailing','[]\n{}']:rejects("invalid-json",lambda r=raw:strict_json(r))
        check("extra-key",code(1,lambda o:o.update(extra="hidden"),"F_SCHEMA"))
        check("valid-json",strict_json('{"a":1}')=={"a":1})
        begin("V10")
        for raw in ['{"a":NaN}','{"a":Infinity}','{"a":-Infinity}']:rejects("nonfinite",lambda r=raw:strict_json(r))
        check("bool-number",code(1,lambda o:o["candidates"][0]["value"].update(number=True),"F_SCHEMA"))
        begin("V11")
        check("number-null",code(1,lambda o:o["candidates"][0]["value"].update(number=None),"F_NUMBER_NULL"))
        for k,v in [("number",1),("unit","bar"),("text","unknown")]:check("unknown-extra-"+k,code(3,lambda o,k=k,v=v:o["candidates"][0]["value"].update({k:v}),"F_SCHEMA"))
        begin("V12")
        check("time-number-borrowing",code(6,lambda o:o["candidates"][0]["value"].update(number=9,lexeme="9"),"E_NUMBER_UNGROUNDED"))
        check("wrong-field",code(1,lambda o:o["candidates"][0].update(field="alarm_state"),"E_NUMBER_UNGROUNDED"))
        begin("V13")
        for lex,n in [("+1",1),("1e2",100),("-0.2",-.2),("1e-308",1e-308)]:check("numeric-positive-"+lex,valid_numeric({"lexeme":lex,"number":n}))
        for lex,n in [("01",1),("1,000",1000),("1e309",1),("1e-309",0),("9"*33,1),("0.2",.3)]:check("numeric-negative-"+str(len(lex)),not valid_numeric({"lexeme":lex,"number":n}))
        begin("V14")
        for suffix in [" ","!"]:check("quote-changed",code(1,lambda o,s=suffix:o["candidates"][0]["evidence"][0].update(quote=o["candidates"][0]["evidence"][0]["quote"]+s),"E_QUOTE_NOT_EXACT"))
        begin("V15")
        check("repeat-rejected",code(7,lambda o:o["candidates"][0]["evidence"][0].update(quote="차압 0.3 bar"),"E_QUOTE_AMBIGUOUS"))
        check("context-positive",score(7)["axes"]["draft"]=="pass")
        begin("V16")
        check("codepoint-span",locations("\U0001f642 차압", "차압")==[[2,4]])
        check("source-preserved",cases[6]["source"][0]=="\U0001f642" and score(7)["axes"]["style"]=="pass")
        begin("V17")
        check("other-claim-quality",code(9,lambda o:o["candidates"][0]["evidence"].append({"quote":"전했습니다","roles":["quality"]}),"E_ROLE_BORROWED"))
        check("invented-unit",code(5,lambda o:o["candidates"][0]["value"].update(unit="bar"),"E_UNIT_UNGROUNDED"))
        begin("V18")
        check("unknown-zero",code(3,lambda o:o["candidates"][0].update(value={"kind":"number","number":0,"lexeme":"0","unit":None}),"E_NUMBER_UNGROUNDED"))
        check("unknown-positive",score(3)["axes"]["meaning"]=="pass")
        begin("V19")
        check("negation-flipped",code(9,lambda o:o["candidates"][0]["value"].update(text="있었습니다"),"S_NEGATION"))
        check("negation-positive",score(9)["axes"]["meaning"]=="pass")
        begin("V20")
        for n in [10,11,12]:check("quoted-fact-"+str(n),code(n,lambda o:o["candidates"].append(copy.deepcopy(cases[0]["gold"]["candidates"][0])),"S_MODALITY"))
        begin("V21")
        for n in [1,2,3]:check("quality-promoted-"+str(n),code(n,lambda o:o["candidates"][0].update(quality="observed"),"S_QUALITY"))
        begin("V22")
        check("conflict-flattened",code(9,lambda o:o["candidates"][0].update(status="proposed"),"S_CONFLICT"))
        check("conflict-dropped",score(9,lambda o:o["candidates"].pop())["axes"]["recall"]=="fail")
        begin("V23")
        for alias in cases[1]["units"][0]["aliases"]:check("short-equivalent",score(2,lambda o,a=alias:o["candidates"][0]["value"].update(text=a))["axes"]["meaning"]=="pass")
        def merged(o):
            c=o["candidates"][0];c["evidence"]=[{"quote":cases[0]["source"],"roles":["value","unit","quality"]}]
        check("merged-evidence-positive",score(1,merged)["axes"]["draft"]=="pass")
        begin("V24")
        check("absent-as-unknown",code(4,lambda o:o["candidates"].append(copy.deepcopy(cases[2]["gold"]["candidates"][0])),"S_MODALITY"))
        begin("V25")
        empty=score(1,lambda o:o.update(candidates=[]))
        check("precision-na",empty["axes"]["evidence"]=="not_applicable")
        check("recall-fail",empty["axes"]["recall"]=="fail" and empty["gold_recovered"]==0)
        begin("V26")
        check("duplicate-candidate",code(1,lambda o:o["candidates"].append(copy.deepcopy(o["candidates"][0])),"S_DUPLICATE_CANDIDATE"))
        for terms in [["해수 스트레이너","해수 스트레이너"],["는"],["bar"]]:check("redundant-term",score(1,lambda o,t=terms:o.update(search_terms=t))["axes"]["search"]=="fail")
        begin("V27")
        for text in ["\U0001f642","\U0001f1f0\U0001f1f7","1\ufe0f\u20e3","\U0001f469\u200d\U0001f527","\U0001f44d\U0001f3fb","\u2764\ufe0f","\u2699"]:check("emoji-sequence",emoji.forbidden(text))
        check("generated-term",code(1,lambda o:o["search_terms"].append("\U0001f642"),"P_GENERATED_EMOJI"))
        begin("V28")
        for text in ["28 °C","ΔP","1 # *","x = ∞","\U0001d6fc + β = 2","수식 − 5","일반 문장.","기술\u200d문자"]:check("technical-symbol",not emoji.forbidden(text))
        begin("V29")
        check("invented-date",code(6,lambda o:o["candidates"][0]["evidence"].append({"quote":"2026-10-07 09:00","roles":["observed_time"]}),"E_QUOTE_NOT_EXACT"))
        check("missing-reference",code(7,lambda o:o["candidates"][0].update(missing_context=[]),"S_CONTEXT"))
        begin("V30")
        def fake_call(mode="ok", fail_reserve=False, fixture=1):
            class Process:
                pid=123456
                dead=False
                def poll(self):return 0 if self.dead else None
                def kill(self):self.dead=True
                def wait(self,timeout):
                    if mode=="cleanup":raise subprocess.TimeoutExpired("mock",timeout)
                    self.dead=True;return 0
            class Job:
                def __init__(self,p):self.p=p
                def close(self):self.p.kill()
            class Monitor:
                def __init__(self,p,b):
                    self.metrics={"resource_samples":1,"gpu_peak_mib":b+3000}
                    self.failure="mock-measurement" if mode=="measurement" else None
                def finish(self):pass
            process=Process();state={"reserves":0,"posts":0,"cleanup":0}
            c=cases[fixture-1]
            def request(opener,base,key,path,payload,deadline,ceiling=2):
                if path=="/health":return {}
                if path=="/props":return {"chat_template":"non-thinking"}
                if path=="/apply-template":return {"prompt":"input<|im_start|>assistant\n"}
                if path=="/tokenize":return {"tokens":[1]*100}
                if path=="/v1/chat/completions":
                    state["posts"]+=1
                    if mode=="timeout":raise TimeoutError()
                    output=copy.deepcopy(c["gold"])
                    if mode=="review":output["candidates"][0]["value"]["text"]="차압은"
                    return {"choices":[{"finish_reason":"length" if mode=="truncated" else "stop","message":{"content":json.dumps(output,ensure_ascii=False)}}],"usage":{"completion_tokens":100}}
                raise ValueError("mock-path")
            def reserve(record):
                state["reserves"]+=1
                if fail_reserve:raise Fault("H_LEDGER_WRITE")
            with patch("runtime.subprocess.Popen",return_value=process),patch("runtime.v1.KillJob",Job),patch("runtime.v1.Monitor",Monitor),patch("runtime.resource_gate",return_value=(500,7000,9*v1.GIB)),patch("runtime.http",request),patch("runtime.listener_pid",side_effect=lambda p:[] if process.dead else [process.pid]):
                r=run_one(Path(sys.executable),{"id":"qwen3","path":"synthetic"},c,11,"prompt",schema,emoji,reserve)
            return r,state
        positive,state=fake_call()
        check("mock-lifecycle-positive",positive["actual_call"] and positive["process_terminated"] and positive["port_released"] and state["posts"]==1 and state["reserves"]==1)
        for mode,expected in [("timeout","R_GENERATION_TIMEOUT"),("truncated","F_TRUNCATED")]:
            r,state=fake_call(mode)
            check("injected-"+mode,r["error"]==expected and r["scope"]=="model" and state["posts"]==1 and r["process_terminated"])
        for e in ["R_GENERATION_TIMEOUT","F_TRUNCATED","F_RESPONSE_LIMIT"]:check("model-stop-"+e,next_action({"scope":"model","error":e})=="stop_model")
        check("no-auto-retry",next_action({"scope":"model"})!="continue")
        begin("V31")
        p=subprocess.Popen([sys.executable,"-c","import time; time.sleep(30)"],stdin=subprocess.DEVNULL,stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL,creationflags=HIDDEN)
        job=v1.KillJob(p);job.close();p.wait(timeout=5);check("owned-job-exit",p.poll() is not None)
        check("cleanup-failure-global",next_action({"scope":"global","error":"R_CLEANUP"})=="stop_all")
        r,state=fake_call("cleanup");check("injected-cleanup",r["error"]=="R_CLEANUP" and r["scope"]=="global" and state["posts"]==1)
        r,state=fake_call("measurement");check("injected-measurement",r["error"]=="R_MEASUREMENT" and r["scope"]=="global")
        begin("V32")
        manifest={"campaign_id":"mock","self_sha256":"test","call_limit":52}
        ledger=Ledger(root/"calls.json",manifest)
        record={"model":"qwen3","case":"P2-001","seed":11,"kind":"main","actual_call":False,"possibly_started":True,"error":"timeout","process_terminated":True,"port_released":True}
        with patch("campaign.os.replace",side_effect=PermissionError):rejects("reservation-write-failure",lambda:ledger.reserve(record))
        check("no-durable-dispatch",len(json.loads(ledger.path.read_text())["reservations"])==0)
        ledger=Ledger(root/"calls2.json",manifest);ledger.reserve(record)
        before=ledger.path.read_bytes()
        with patch("campaign.os.replace",side_effect=PermissionError):rejects("post-record-write-failure",lambda:ledger.finish(record))
        check("durable-reservation-preserved",ledger.path.read_bytes()==before)
        r,state=fake_call(fail_reserve=True);check("runtime-reservation-failure",state["posts"]==0 and not r["actual_call"] and r["process_terminated"] and r["scope"]=="global")
        begin("V33")
        reservation=json.loads(ledger.path.read_text())["reservations"][0]
        check("before-post-reserved",reservation["possibly_started"] and reservation["events"]==["planned","reserved","dispatching"])
        rejects("duplicate-attempt",lambda:ledger.reserve(record))
        # Complete the in-memory modified ledger only in a separate mock file.
        ledger.path=root/"loss.json";atomic(ledger.path,ledger.data)
        check("uncertain-charged",ledger.data["calls_possible"]==1)
        r,state=fake_call("timeout");check("response-lost-reserved",r["possibly_started"] and not r["actual_call"] and state["reserves"]==1)
        begin("V34")
        for scope in ["review","global"]:check("wait-stops-calls",next_action({"scope":scope}) in {"await_review","stop_all"})
        r,state=fake_call("review",fixture=2);check("review-cleans-runtime",r["scope"]=="review" and r["process_terminated"] and r["port_released"] and state["posts"]==1)
        begin("V35")
        unknown=score(2,lambda o:o["candidates"][0]["value"].update(text="차압은"))
        check("unclassified-equivalent",unknown["axes"]["meaning"]=="undetermined")
        check("no-promotion",unknown["axes"]["draft"]!="pass")
        begin("V36")
        mock=[{"model":"qwen3","case":"P2-001","seed":11,"kind":"main","actual_call":True,"total_seconds":1,"grade":score(1)}]
        sums=aggregate(mock,cases)
        check("coverage-unpaired",sums["qwen3"]["completed"]==1 and sums["qwen35"]["completed"]==0)
        check("small-sample-p95",sums["qwen3"]["p95"]=="undetermined")
        check("repeat-unrun",sums["qwen3"]["repeat_pass"]==0)
        # Schema boundary sweeps are nested in V09, not counted as a 37th group.
        group=report["groups"][8]
        def walk(s):
            for k in ["minLength","maxLength","minItems","maxItems"]:
                if k in s:
                    bound=s[k]
                    for n in sorted({max(0,bound-1),bound,bound+1}):
                        if "Length" in k:
                            value="x"*n;one={"type":"string",k:bound}
                        else:
                            value=["x"]*n;one={"type":"array",k:bound,"items":{"type":"string"}}
                        expected=n>=bound if k.startswith("min") else n<=bound
                        check("boundary-"+k+"-"+str(bound)+"-"+str(n),schema_check(value,one)==expected)
            for p in s.get("properties",{}).values():walk(p)
            for p in s.get("oneOf",[]):walk(p)
            if "items" in s:walk(s["items"])
        walk(schema)
        group=report["groups"][-1]
    report["passed"]=len(report["groups"])==36 and all(not g["failed"] for g in report["groups"])
    return report

if __name__=="__main__":
    try:
        report=checks()
        path=Path(sys.argv[1]) if len(sys.argv)>1 else None
        if path:
            if path.exists():raise Fault("H_OVERWRITE")
            atomic(path,report)
        print(json.dumps({"passed":report["passed"],"groups":len(report["groups"]),"subcases":report["subcases"],"gold_positive":report["gold_positive"],"failed":[g for g in report["groups"] if g["failed"]]},ensure_ascii=True))
        sys.exit(0 if report["passed"] else 1)
    except Exception as e:
        print(json.dumps({"passed":False,"code":e.code if isinstance(e,Fault) else "H_"+type(e).__name__}))
        sys.exit(1)
