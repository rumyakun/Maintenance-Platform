"""No model calls: gold positives and regression checks for separated grading."""
import copy
import json
import tempfile
from pathlib import Path
from validator import ROOT, Emoji, grade, schema_check, assert_keywords, strict_json, encode
from campaign import Ledger, summarize

def checks():
    data=json.loads((ROOT/"fixtures.json").read_text(encoding="utf-8"));emoji=Emoji();count=0;names=[]
    def check(name,test):
        nonlocal count
        assert test,name;count+=1;names.append(name)
    for s in data["schemas"].values():assert_keywords(s)
    for c in data["cases"]:
        s=data["schemas"][c["part"]]
        check("gold_schema_"+c["id"],schema_check(c["gold"],s))
        g=grade(json.dumps(c["gold"],ensure_ascii=False),c,s,emoji)
        check("gold_grade_"+c["id"],g["axes"]["draft"]=="pass")
    check("plan_count",len(data["plan"])*2+4==116 and data["call_limit"]==116)
    check("plan_unique",len({(p["case"],p["variant"],p["seed"]) for p in data["plan"]})==len(data["plan"]))
    check("total_budget",data["prior_max"]+data["call_limit"]<=data["total_budget"])
    cases={c["id"]:c for c in data["cases"]}
    integrated=json.loads((ROOT.parent/"v2/fixtures.json").read_text(encoding="utf-8"))["cases"]
    for c in integrated:
        check("prior_gold_"+c["id"],grade(json.dumps(c["gold"],ensure_ascii=False),c,data["schemas"]["integrated"],emoji)["axes"]["draft"]=="pass")
    c=integrated[0];s=data["schemas"]["integrated"]
    wrong=copy.deepcopy(c["gold"]);wrong["candidates"][0]["status"]="proposed";wrong["candidates"][0]["missing_context"]=[]
    g=grade(json.dumps(wrong,ensure_ascii=False),c,s,emoji)
    check("context_does_not_erase_fact",g["axes"]["recall"]=="pass" and g["gold_recovered"]==1 and "Q_MISSING_FACT" not in g["errors"] and g["axes"]["draft"]=="fail")
    wrong=copy.deepcopy(c["gold"]);wrong["candidates"][0]["value"]={"kind":"text","text":c["source"]}
    g=grade(json.dumps(wrong,ensure_ascii=False),c,s,emoji)
    check("text_for_number_is_known_failure","E_VALUE_KIND" in g["errors"] and "U_SEMANTIC_EQUIVALENCE" not in g["errors"] and g["axes"]["draft"]=="fail")
    c=integrated[8];wrong=copy.deepcopy(c["gold"])
    wrong["candidates"][0]["value"]={"kind":"text","text":"경보"};wrong["candidates"][1]["evidence"][0]["quote"]="틀린 구절"
    g=grade(json.dumps(wrong,ensure_ascii=False),c,s,emoji)
    check("known_failure_over_unknown", "U_SEMANTIC_EQUIVALENCE" in g["errors"] and "E_QUOTE_NOT_EXACT" in g["errors"] and g["axes"]["draft"]=="fail")
    c=integrated[0];wrong=copy.deepcopy(c["gold"]);wrong["candidates"][0]["evidence"][-1]["roles"].append("observed_time")
    g=grade(json.dumps(wrong,ensure_ascii=False),c,s,emoji)
    check("role_enum_diagnostic",any(d.get("actual_role")=="observed_time" for d in g["diagnostics"]))
    for suffix,q,expected in [("whitespace",c["source"].replace(" ",""),"whitespace_only"),("punctuation",c["source"].rstrip("."),"exact"),("other","전혀 다른 문장","lexical_or_other")]:
        qc=cases["QUOTE-P2-001"];g=grade(json.dumps({"quote":q},ensure_ascii=False),qc,data["schemas"]["quote"],emoji)
        check("quote_class_"+suffix,g["axes"]["draft"]=="fail" and g["diagnostics"][0]["quote_class"]==expected)
    fc=cases["FACTS-P2-001"];fs=data["schemas"]["facts"]
    for label,mutate,code in [
      ("kind",lambda w:w["candidates"][0].update(value={"kind":"text","text":fc["source"]}),"E_VALUE_KIND"),
      ("unit",lambda w:w["candidates"][0]["value"].update(unit="kPa"),"E_FACT_UNGROUNDED"),
      ("number",lambda w:w["candidates"][0]["value"].update(number=9,lexeme="9"),"E_FACT_UNGROUNDED"),
      ("quality",lambda w:w["candidates"][0].update(quality="observed"),"S_QUALITY"),
      ("null",lambda w:w["candidates"][0]["value"].update(number=None),"F_SCHEMA"),
      ("missing",lambda w:w.update(candidates=[]),"Q_MISSING_FACT"),
      ("duplicate",lambda w:w["candidates"].append(copy.deepcopy(w["candidates"][0])),"S_DUPLICATE_CANDIDATE")]:
        w=copy.deepcopy(fc["gold"]);mutate(w);g=grade(json.dumps(w,ensure_ascii=False),fc,fs,emoji)
        check("fact_regression_"+label,code in g["errors"] and g["axes"]["draft"]=="fail")
    check("quality_does_not_erase_fact",grade(json.dumps({"candidates":[dict(fc["gold"]["candidates"][0],quality="observed")]},ensure_ascii=False),fc,fs,emoji)["gold_recovered"]==1)
    for cid in ["CONTEXT-P2-001","CONTEXT-P2-007","CONTEXT-P2-008"]:
        c=cases[cid];w=copy.deepcopy(c["gold"]);w["contexts"][0]["missing_context"]=["unit"];g=grade(json.dumps(w),c,data["schemas"]["context"],emoji)
        check("context_diff_"+cid,g["axes"]["draft"]=="fail" and "actual_missing_context" in g["diagnostics"][0])
    c=cases["ROLES-P2-001"];w=copy.deepcopy(c["gold"]);w["assignments"][0]["roles"].append("measurement_point")
    g=grade(json.dumps(w),c,data["schemas"]["roles"],emoji)
    check("role_extra",g["axes"]["draft"]=="fail" and g["diagnostics"][0]["extra_roles"]==["measurement_point"])
    for raw in ['{"quote":"a","quote":"b"}','{"quote":"a"} trailing','{"quote":NaN}']:
        g=grade(raw,cases["QUOTE-P2-001"],data["schemas"]["quote"],emoji);check("strict_json_"+str(count),g["axes"]["format"]=="fail" and g["axes"]["draft"]=="fail")
    payload=encode(fs,[],"qwen3",11,1024)
    check("actual_api_wrapper",payload["response_format"]["json_schema"]["schema"]==fs and payload["response_format"]["type"]=="json_schema")
    check("emoji_quote_exemption",grade(json.dumps(cases["QUOTE-P2-007"]["gold"],ensure_ascii=False),cases["QUOTE-P2-007"],data["schemas"]["quote"],emoji)["axes"]["style"]=="pass")
    check("emoji_detector",emoji.forbidden("\U0001f642") and not emoji.forbidden("0.4 bar 31 °C ΔP"))
    with tempfile.TemporaryDirectory(prefix="maintenance_diagnostic_check_") as directory:
        ledger=Ledger(Path(directory)/"ledger.json",{"campaign_id":"mock","self_sha256":"mock"})
        r={"model":"qwen3","case":"mock","part":"facts","variant":"baseline","seed":11,"kind":"main","actual_call":True,"possibly_started":False,"error":None,"process_terminated":True,"port_released":True}
        ledger.reserve(r);check("reserve_before_post",json.loads(ledger.path.read_text())["reservations"][0]["possibly_started"])
        try:ledger.reserve(r);duplicate=False
        except ValueError:duplicate=True
        check("no_duplicate_attempt",duplicate);ledger.finish(r)
        check("confirmed_accounting",ledger.data["calls_confirmed"]==1 and ledger.data["calls_possible"]==0)
        r2=dict(r,case="mock2",actual_call=False,possibly_started=True,error="timeout");ledger.reserve(r2);ledger.finish(r2)
        check("uncertain_accounting",ledger.data["calls_max"]==2 and ledger.data["calls_possible"]==1)
        r3=dict(r,case="mock3",variant="revised");ledger.reserve(r3)
        check("crash_reservation_durable",sum(e["possibly_started"] for e in json.loads(ledger.path.read_text())["reservations"])==2)
    forbidden={"source","raw_text","quote","content","messages","lexeme","reasoning_content"}
    def safe(obj):
        if isinstance(obj,dict):return not set(obj)&forbidden and all(safe(v) for v in obj.values())
        if isinstance(obj,list):return all(safe(v) for v in obj)
        return True
    for c in cases.values():check("content_free_"+c["id"],safe(grade(json.dumps(c["gold"],ensure_ascii=False),c,data["schemas"][c["part"]],emoji)))
    return {"passed":True,"checks":count,"gold_cases":16,"prior_gold_cases":12,"checks_named":names}

if __name__=="__main__":
    try:print(json.dumps(checks()))
    except Exception as e:
        print(json.dumps({"passed":False,"type":type(e).__name__,"check":str(e) if isinstance(e,AssertionError) else "internal_error"}));raise SystemExit(1)
