"""Independent component scores with no exported generated content."""
from decimal import Decimal
from validator import InvalidJSON, strict_json, schema_check, valid_numeric, quote_class

def grade_component(raw,case,schema,emoji):
    part=case["part"]
    result={"axes":{"format":"not_evaluated","component":"not_evaluated","style":"not_evaluated","draft":"not_evaluated"},"errors":[],"critical":[],"diagnostics":[],"generated_emoji":0,"gold_units":len(case["units"]),"gold_recovered":0}
    def err(code,detail=None):
        result["errors"].append(code)
        if detail:result["diagnostics"].append({"code":code,**detail})
    try:out=strict_json(raw)
    except InvalidJSON as e:
        err(str(e));result["axes"].update(format="fail",draft="fail");return result
    if not schema_check(out,schema):
        err("F_SCHEMA");result["axes"].update(format="fail",draft="fail");return result
    result["axes"]["format"]="pass"
    generated=[];unknown=False
    if part=="quote":
        q=out["quote"];kind=quote_class(case["source"],q)
        result["quote_examined"]=1;result["quote_pass"]=int(q==case["source"])
        result["diagnostics"].append({"quote_class":kind,"expected_length":len(case["source"]),"actual_length":len(q),"whole_source_equal":q==case["source"]})
        if q!=case["source"]:err("E_QUOTE_"+("INCOMPLETE" if kind=="exact" else "NOT_EXACT"))
    elif part=="facts":
        used=set();fact_ids=set()
        for i,c in enumerate(out["candidates"]):
            v=c["value"];field_units=[u for u in case["units"] if u["field"]==c["field"]]
            detail={"candidate_index":i,"field":c["field"],"actual_kind":v["kind"],"expected_kinds":sorted({u["value"]["kind"] for u in field_units}),"actual_quality":c["quality"]}
            if v["kind"]=="number":
                if not valid_numeric(v):err("F_NUMERIC_LEXEME",detail)
                generated.extend([v["lexeme"],v["unit"] or ""])
            elif v["kind"]=="text":generated.append(v["text"])
            def equal(u):
                g=u["value"]
                if v["kind"]!=g["kind"]:return False
                if v["kind"]=="number":return all(Decimal(str(v[k]))==Decimal(str(g[k])) if k=="number" else v[k]==g[k] for k in ["number","lexeme","unit"])
                if v["kind"]=="text":return v["text"] in u["aliases"]
                return True
            matches=[u for u in field_units if equal(u)]
            if not matches:
                if field_units and all(v["kind"]!=u["value"]["kind"] for u in field_units):err("E_VALUE_KIND",detail)
                elif v["kind"]=="text" and v["text"] in case["source"] and any(u["value"]["kind"]=="text" for u in field_units):unknown=True;err("U_SEMANTIC_EQUIVALENCE",detail)
                else:err("E_FACT_UNGROUNDED",detail)
                continue
            avail=[u for u in matches if u["id"] not in used]
            if not avail:err("S_DUPLICATE_CANDIDATE",detail);continue
            u=avail[0];used.add(u["id"]);fact_ids.add(u["id"])
            if c["quality"]!=u["quality"]:err("S_QUALITY",detail|{"expected_quality":u["quality"]})
        result["gold_recovered"]=len(fact_ids)
        result["axes"]["recall"]="pass" if len(fact_ids)==len(case["units"]) else "fail"
        if len(fact_ids)<len(case["units"]):err("Q_MISSING_FACT")
    elif part=="context":
        gold={g["id"]:g for g in case["gold"]["contexts"]};seen=set()
        for c in out["contexts"]:
            cid=c["id"]
            if cid not in gold:err("E_ID_UNGROUNDED");continue
            if cid in seen:err("S_DUPLICATE_ID");continue
            seen.add(cid);g=gold[cid]
            if c["status"]!=g["status"] or set(c["missing_context"])!=set(g["missing_context"]):
                err("S_CONTEXT",{"unit_id":cid,"actual_status":c["status"],"expected_status":g["status"],"actual_missing_context":sorted(c["missing_context"]),"expected_missing_context":sorted(g["missing_context"])})
            if len(c["missing_context"])!=len(set(c["missing_context"])):err("F_DUPLICATE_CONTEXT")
        if seen!=set(gold):err("Q_MISSING_CONTEXT")
    elif part=="roles":
        gold={(g["id"],g["quote_index"]):set(g["roles"]) for g in case["gold"]["assignments"]};seen=set()
        for c in out["assignments"]:
            key=(c["id"],c["quote_index"])
            if c["quote_index"]!=int(c["quote_index"]) or key not in gold:err("E_ID_UNGROUNDED");continue
            if key in seen:err("S_DUPLICATE_ID");continue
            seen.add(key)
            extra=set(c["roles"])-gold[key];missing=gold[key]-set(c["roles"])
            if extra or missing:err("E_ROLE_BINDING",{"unit_id":c["id"],"quote_index":int(c["quote_index"]),"extra_roles":sorted(extra),"missing_roles":sorted(missing)})
            if len(c["roles"])!=len(set(c["roles"])):err("F_DUPLICATE_ROLE")
        if seen!=set(gold):err("Q_MISSING_ASSIGNMENT")
    result["generated_emoji"]=sum(emoji.forbidden(s) for s in generated)
    if result["generated_emoji"]:err("P_GENERATED_EMOJI")
    result["axes"]["style"]="fail" if result["generated_emoji"] else "pass"
    known=any(not e.startswith("U_") for e in result["errors"])
    result["axes"]["component"]="fail" if known else "undetermined" if unknown else "pass"
    result["axes"]["draft"]=result["axes"]["component"]
    result["errors"]=sorted(set(result["errors"]))
    return result
