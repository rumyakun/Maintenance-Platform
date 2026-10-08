"""Role minimum coverage plus source-supported optional roles; no text exported."""
from validator import strict_json, schema_check, InvalidJSON

def grade_component(raw,case,schema,emoji):
    result={"axes":{"format":"not_evaluated","component":"not_evaluated","style":"pass","draft":"not_evaluated"},"errors":[],"critical":[],"diagnostics":[],"generated_emoji":0}
    def err(code,detail=None):
        result["errors"].append(code)
        if detail:result["diagnostics"].append({"code":code,**detail})
    try:out=strict_json(raw)
    except InvalidJSON as e:
        err(str(e));result["axes"].update(format="fail",draft="fail");return result
    if not schema_check(out,schema):
        err("F_SCHEMA");result["axes"].update(format="fail",draft="fail");return result
    result["axes"]["format"]="pass"
    gold={(r["id"],r["quote_index"]):r for r in case["role_bounds"]};ids={r["id"] for r in case["role_bounds"]};seen=set()
    for c in out["assignments"]:
        key=(c["id"],c["quote_index"])
        if c["quote_index"]!=int(c["quote_index"]) or key not in gold:
            err("E_ID_UNGROUNDED",{"id_known":c["id"] in ids,"actual_quote_index":int(c["quote_index"]) if -64<=c["quote_index"]<=64 and c["quote_index"]==int(c["quote_index"]) else "outside_range"});continue
        if key in seen:err("S_DUPLICATE_ID");continue
        seen.add(key);g=gold[key]
        extra=set(c["roles"])-set(g["allowed"]);missing=set(g["required"])-set(c["roles"])
        if extra or missing:err("E_ROLE_BINDING",{"unit_id":c["id"],"quote_index":int(c["quote_index"]),"extra_roles":sorted(extra),"missing_roles":sorted(missing),"allowed_roles":sorted(g["allowed"])})
        if len(c["roles"])!=len(set(c["roles"])):err("F_DUPLICATE_ROLE")
    if seen!=set(gold):err("Q_MISSING_ASSIGNMENT",{"missing_assignments":len(set(gold)-seen)})
    result["axes"].update(component="fail" if result["errors"] else "pass",draft="fail" if result["errors"] else "pass")
    result["errors"]=sorted(set(result["errors"]));return result
