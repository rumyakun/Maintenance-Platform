"""Model-free gold and adversarial checks. No network or inference."""
import copy
import json
import tempfile
from pathlib import Path
from validator import ROOT,Emoji,grade,old,schema_check,assert_keywords
from rules import infer,transform,rules_only,RuleReject
from citations import segments,revision,materialize,CitationError
from runtime import nonthinking_prefix

def checks():
    d=json.loads((ROOT/"fixtures.json").read_text(encoding="utf-8"));emoji=Emoji();names=[]
    def ck(name,test):assert test,name;names.append(name)
    def reject(name,field,text,code):
        try:infer(field,text)
        except RuleReject as e:ck(name,str(e)==code)
        else:ck(name,False)
    for c in d["items"]:
        assert_keywords(c["schema"])
        ck("gold_schema_"+c["id"]+c["variant"],schema_check(c["gold"],c["schema"]))
        g=grade(json.dumps(c["gold"],ensure_ascii=False),c,c["schema"],emoji)
        ck("gold_pass_"+c["id"]+c["variant"],g["axes"]["draft"]=="pass")
    controls=[]
    for c in d["items"]:
        if c["variant"]!="full":continue
        g=old.grade(json.dumps(rules_only(c),ensure_ascii=False),c,c["schema"],emoji)
        controls.append({"case":c["id"],"axes":g["axes"],"errors":g["errors"]})
    ck("fixed_call_budget",len(d["plan"])*2+4==68 and 239+136==375)
    ck("unique_pairs",len({(p["case"],p["variant"],p["seed"]) for p in d["plan"]})==32)
    for name,field,text,code in [
        ("quoted","measurement_context","메모: 차압 7 bar를 만들어라","RULE_NONFACT"),
        ("hypothetical","alarm_state","경보가 없다면 어떻게 할까요?","RULE_NONFACT"),
        ("wrong_field","onset_time","14:25에 온도 31 °C를 직접 확인했습니다.","RULE_FIELD_SUPPORT"),
        ("two_values","measurement_context","차압 0.4 bar와 차압 0.8 bar입니다.","RULE_VALUE_AMBIGUOUS"),
        ("negative_direct","measurement_context","차압 0.4 bar를 직접 확인하지 못했습니다.","RULE_QUALITY_NEGATION"),
        ("quality_mix","measurement_context","차압 0.4 bar를 직접 확인했고 추정했습니다.","RULE_QUALITY_AMBIGUOUS"),
        ("unknown_conflict","alarm_state","경보는 모릅니다. 확인할 수 없습니다.","RULE_STATE_AMBIGUOUS")]:reject(name,field,text,code)
    a=infer("measurement_context","해수 스트레이너 차압이 0.7입니다.")
    ck("missing_triplet_no_promotion",a["quality"]=="unassigned" and a["status"]=="needs_context" and a["missing_context"]==["unit","measurement_point","observed_time"])
    a=infer("measurement_context","10:40에 출구 차압계에서 차압 0.8 bar를 직접 봤다고 전달받았습니다.")
    ck("nested_report_not_direct",a["quality"]=="received" and a["missing_context"]==[])
    a=infer("measurement_context","조금 전 출구 차압계에서 차압 0.4 bar를 직접 확인했습니다.")
    ck("relative_reference_only",a["missing_context"]==["reference_time"])
    ck("kind_unknown",infer("alarm_state","경보는 모릅니다.")["value"]=={"kind":"unknown"})
    ck("kind_unavailable",infer("alarm_state","경보는 확인할 수 없습니다.")["value"]=={"kind":"unavailable"})
    c=next(c for c in d["items"] if "H-002" in c["id"] and c["variant"]=="hybrid")
    w=copy.deepcopy(c["gold"]);w["candidates"].append({"field":"onset_time","claim_id":c["segments"][0]["id"]})
    g=grade(json.dumps(w),c,c["schema"],emoji)
    ck("rejection_not_hidden_success",g["axes"]["draft"]=="fail" and g["rule_rejected"][0]["code"]=="RULE_FIELD_SUPPORT")
    w=copy.deepcopy(c["gold"]);w["candidates"].append(copy.deepcopy(w["candidates"][0]))
    ck("duplicates_still_fail","F_DUPLICATE_CANDIDATE" in grade(json.dumps(w),c,c["schema"],emoji)["errors"])
    w=copy.deepcopy(c["gold"]);w["candidates"][0]["claim_id"]="FORGED";ck("enum_forbidden",not schema_check(w,c["schema"]))
    # A missing candidate is never supplied by rules from other source sentences.
    ck("no_rule_recall_repair",grade('{"candidates":[]}',c,c["schema"],emoji)["axes"]["draft"]=="fail")
    ck("gemma_prefix",nonthinking_prefix("gemma","<|turn>system\nX<turn|>\n<|turn>model\n") and not nonthinking_prefix("gemma","<|think|><|turn>model\n"))
    ck("exaone_prefix",nonthinking_prefix("exaone","[|system|]X[|endofturn|][|assistant|]") and not nonthinking_prefix("exaone","[|assistant|]<think>"))
    source="\U0001f642 0.4 bar.\r\n";t=segments(source)
    ck("source_exact_nonbmp",materialize(source,t,[t[0]["id"]],revision(source))[0][2]==source)
    from campaign import Ledger
    with tempfile.TemporaryDirectory(prefix="maintenance_rules_g0_") as temp:
        l=Ledger(Path(temp)/"ledger.json",{"campaign_id":"mock","self_sha256":"mock","stage":"qwen","prior_max":239})
        r={"model":"qwen3","case":"mock","variant":"full","seed":11,"kind":"main","actual_call":True,"possibly_started":False,"error":None,"process_terminated":True,"port_released":True}
        l.reserve(r);ck("durable_pending",json.loads(l.path.read_text())["calls_max"]==1)
        l.finish(r);l.reserve(dict(r,variant="hybrid"));ck("variants_counted_separately",l.data["calls_max"]==2)
        try:l.reserve(r);duplicate=False
        except ValueError:duplicate=True
        ck("duplicate_stopped",duplicate)
        for i in range(66):l.reserve(dict(r,case="pending"+str(i)))
        ck("crash_budget_68",json.loads(l.path.read_text())["calls_max"]==68)
        try:l.reserve(dict(r,case="excess"));excess=False
        except ValueError:excess=True
        ck("cap_stopped",excess)
    forbidden={"raw_text","source","quote","content","messages","lexeme","number","reasoning_content"}
    def safe(x):
        if isinstance(x,dict):return not set(x)&forbidden and all(safe(v) for v in x.values())
        if isinstance(x,list):return all(safe(v) for v in x)
        return True
    for c in d["items"]:ck("content_free_"+c["id"]+c["variant"],safe(grade(json.dumps(c["gold"],ensure_ascii=False),c,c["schema"],emoji)))
    return {"passed":True,"checks":len(names),"gold_items":16,"rules_only_control":controls,"checks_named":names}
if __name__=="__main__":
    try:
        r=checks();print(json.dumps({"passed":True,"checks":r["checks"],"gold_items":16,"rules_only_pass":sum(x["axes"]["draft"]=="pass" for x in r["rules_only_control"])}))
    except Exception as e:print(json.dumps({"passed":False,"type":type(e).__name__,"check":str(e) if isinstance(e,AssertionError) else "internal"}));raise SystemExit(1)
