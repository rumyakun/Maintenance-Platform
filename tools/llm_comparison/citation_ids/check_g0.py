"""Preflight regressions for exact slices, wrong support and independent grading; zero calls."""
import copy
import json
import tempfile
from pathlib import Path
from citations import segments,revision,materialize,validate_table,CitationError,support_errors
from validator import ROOT,Emoji,grade,schema_check,assert_keywords,encode
from campaign import Ledger,Fault,summarize

def checks():
    data=json.loads((ROOT/"fixtures.json").read_text(encoding="utf-8"));emoji=Emoji();names=[]
    def check(name,ok):
        assert ok,name
        names.append(name)
    def rejects(name,fn,code):
        try:fn()
        except (CitationError,Fault) as e:check(name,str(e)==code if isinstance(e,CitationError) else e.code==code)
        else:check(name,False)
    cases={c["id"]:c for c in data["cases"]}
    def graded(c,w):return grade(json.dumps(w,ensure_ascii=False),c,c["schema"],emoji)
    for c in cases.values():
        assert_keywords(c["schema"]);validate_table(c["source"],c["segments"])
        check("gold_schema_"+c["id"],schema_check(c["gold"],c["schema"]))
        g=graded(c,c["gold"])
        check("gold_grade_"+c["id"],g["axes"]["draft"]=="pass")
        check("exact_coverage_"+c["id"],"".join(s["text"] for s in c["segments"])==c["source"])
        payload=json.loads(c["prompt"])
        check("no_gold_leak_"+c["id"],not {"gold","roles","start","end","expected"}&set(payload) and all(set(s)=={"id","text"} for s in payload["segments"]))
    check("budget_and_plan",len(data["plan"])*2+len(data["probes"])*2==36 and data["prior_max"]+36==239)
    check("unique_plan",len({(p["case"],p["seed"]) for p in data["plan"]})==16)
    check("counterbalanced",all(data["plan"][2*i]["model_order"]==data["plan"][2*i+1]["model_order"][::-1] for i in range(8)))
    source="\U0001f642 수치 0.9 bar.\r\n전달: 0.6 bar.  끝\n";table=segments(source,3)
    check("nonbmp_decimal_crlf_whitespace",len(table)==3 and "".join(q for _,_,q in materialize(source,table,[s["id"] for s in table],revision(source)))==source)
    rejects("stale_source",lambda:materialize(source+" ",table,[],revision(source)),"E_STALE_SOURCE")
    corrupt=copy.deepcopy(table);corrupt[0]["text"]=corrupt[0]["text"].strip()
    rejects("corrupt_table",lambda:materialize(source,corrupt,[],revision(source)),"H_SEGMENT_TABLE")
    rejects("forged_id",lambda:materialize(source,table,["FORGED"],revision(source)),"E_ID_UNGROUNDED")
    rejects("duplicate_id",lambda:materialize(source,table,[table[0]["id"]]*2,revision(source)),"F_DUPLICATE_EVIDENCE_ID")
    c=cases["ID-SELECT-NEAR"];correct=c["gold"]["selections"][0]["evidence_ids"]
    check("near_value_anchor_is_second_claim",correct==[c["segments"][1]["id"]])
    for label,ids,code in [("wrong_claim",[c["segments"][0]["id"]],"E_SUPPORT_VALUE"),("quoted_command",[c["segments"][2]["id"]],"E_REFERENCE_IRRELEVANT"),("irrelevant_extra",correct+[c["segments"][0]["id"]],"E_REFERENCE_IRRELEVANT"),("empty",[],"Q_MISSING_SUPPORTED_FACT"),("duplicate",correct*2,"F_DUPLICATE_EVIDENCE_ID")]:
        w=copy.deepcopy(c["gold"]);w["selections"][0]["evidence_ids"]=ids;g=graded(c,w)
        check("support_"+label,code in g["errors"] and g["axes"]["draft"]=="fail")
        if label in {"wrong_claim","quoted_command","irrelevant_extra"}:check("exact_copy_does_not_mean_support_"+label,g["axes"]["citation_copy"]=="pass" and g["axes"]["citation_selection"]=="fail")
    # Claims spanning two segments accept both genuinely supporting IDs in either order.
    multi="값 0.6 bar.\n당직자가 전달했습니다."
    mt=segments(multi);mu={"roles":{"value":[(0,10)],"quality":[(11,len(multi))]}}
    selected=materialize(multi,mt,[s["id"] for s in mt][::-1],revision(multi))
    check("multi_segment_valid_order",not support_errors(mu,selected))
    check("multi_segment_quality_required","E_SUPPORT_QUALITY" in support_errors(mu,selected[1:]))
    c=cases["ID-COUPLED-H-003"];w=copy.deepcopy(c["gold"])
    g=graded(c,w);check("unknown_and_unavailable",g["axes"]["draft"]=="pass" and len(w["candidates"])==2)
    w["candidates"][0]["value"]={"kind":"unknown"}
    check("kind_distinction", "E_VALUE_KIND" in graded(c,w)["errors"])
    c=cases["ID-COUPLED-H-001"]
    for label,change,code in [
        ("context",lambda x:x.update(status="proposed",missing_context=[]),"S_CONTEXT"),
        ("quality",lambda x:x.update(quality="observed"),"S_QUALITY"),
        ("unit",lambda x:x["value"].update(unit="bar"),"E_NUMERIC_SOURCE_MISMATCH"),
        ("number",lambda x:x["value"].update(number=9,lexeme="9"),"E_FACT_NO_GOLD_MATCH"),
        ("lexeme",lambda x:x["value"].update(lexeme="0.70"),"E_NUMERIC_SOURCE_MISMATCH"),
        ("text",lambda x:x.update(value={"kind":"text","text":c["source"]}),"E_VALUE_KIND"),
        ("duplicate_context",lambda x:x["missing_context"].append("unit"),"F_DUPLICATE_CONTEXT")]:
        w=copy.deepcopy(c["gold"]);change(w["candidates"][0]);g=graded(c,w)
        check("coupled_"+label,code in g["errors"] and g["axes"]["draft"]=="fail")
        if label in {"context","quality","duplicate_context"}:check("independent_fact_"+label,g["axes"]["facts"]=="pass" and g["axes"]["recall"]=="pass")
    w=copy.deepcopy(c["gold"]);w["candidates"].append(copy.deepcopy(w["candidates"][0]))
    check("duplicate_candidate","F_DUPLICATE_CANDIDATE" in graded(c,w)["errors"])
    check("missing_candidate","Q_MISSING_FACT" in graded(c,{"candidates":[]})["errors"])
    c=cases["ID-COUPLED-H-004"]
    check("empty_copy_denominator",graded(c,c["gold"])["axes"]["citation_copy"]=="not_applicable")
    c=cases["ID-SELECT-P2-007"];check("source_emoji_preserved",graded(c,c["gold"])["axes"]["style"]=="pass")
    check("generated_emoji_detector",emoji.forbidden("\U0001f642") and not emoji.forbidden("31 °C ΔP 0.6 bar"))
    for raw in ['{"selections":[],"selections":[]}','{"selections":[]} trailing','{"selections":NaN}']:
        check("strict_json_"+str(len(names)),grade(raw,c,c["schema"],emoji)["axes"]["format"]=="fail")
    w=copy.deepcopy(c["gold"]);w["quote"]="extra"
    check("closed_schema",not schema_check(w,c["schema"]))
    w=copy.deepcopy(c["gold"]);w["selections"][0]["evidence_ids"]=["FORGED"]
    check("enum_enforced",not schema_check(w,c["schema"]))
    for p in data["probes"]:assert_keywords(p["schema"])
    p=data["probes"][0]
    check("enum_probe_accepts_both",all(schema_check({"evidence_id":i,"ready":"ok"},p["schema"]) for i in ["SEG_K","SEG_R"]))
    check("enum_probe_rejects_wrong",not schema_check({"evidence_id":"FORGED","ready":"ok"},p["schema"]))
    check("api_wrapper",encode(c["schema"],[],"qwen3",11,1024)["response_format"]["json_schema"]["schema"]==c["schema"])
    with tempfile.TemporaryDirectory(prefix="maintenance_citation_id_g0_") as directory:
        ledger=Ledger(Path(directory)/"ledger.json",{"campaign_id":"mock","self_sha256":"mock"})
        r={"model":"qwen3","case":"mock","part":"selection","seed":11,"kind":"main","actual_call":True,"possibly_started":False,"error":None,"process_terminated":True,"port_released":True}
        ledger.reserve(r);saved=json.loads(ledger.path.read_text())
        check("durable_pre_dispatch_budget",saved["calls_max"]==saved["calls_possible"]==1 and saved["calls_confirmed"]==0)
        rejects("no_repeat_dispatch",lambda:ledger.reserve(r),"H_DUPLICATE_ATTEMPT")
        ledger.finish(r);check("confirmed_count",ledger.data["calls_confirmed"]==1 and ledger.data["calls_possible"]==0)
        r2=dict(r,case="uncertain",actual_call=False,possibly_started=True,error="timeout");ledger.reserve(r2);ledger.finish(r2)
        check("uncertain_budget",ledger.data["calls_max"]==2 and ledger.data["calls_possible"]==1)
        for i in range(34):ledger.reserve(dict(r,case="pending"+str(i)))
        check("crash_budget",json.loads(ledger.path.read_text())["calls_max"]==36)
        rejects("budget_hard_stop",lambda:ledger.reserve(dict(r,case="excess")),"H_BUDGET")
    forbidden={"source","raw_text","quote","content","messages","lexeme","number","reasoning_content","tokens"}
    def safe(obj):
        if isinstance(obj,dict):return not set(obj)&forbidden and all(safe(v) for v in obj.values())
        if isinstance(obj,list):return all(safe(v) for v in obj)
        return True
    for c in cases.values():check("content_free_"+c["id"],safe(graded(c,c["gold"])))
    return {"passed":True,"checks":len(names),"gold_cases":8,"checks_named":names}

if __name__=="__main__":
    try:print(json.dumps(checks()))
    except Exception as e:
        print(json.dumps({"passed":False,"type":type(e).__name__,"check":str(e) if isinstance(e,AssertionError) else "internal_error"}));raise SystemExit(1)
