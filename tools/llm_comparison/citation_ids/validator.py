"""Independent source-copy, support, fact and context metrics; no response text persists."""
import importlib.util
import json
from decimal import Decimal
from pathlib import Path
from citations import CitationError,materialize,support_errors

ROOT=Path(__file__).resolve().parent
VERSION="citation-ids-validator-v1.0.0"
spec=importlib.util.spec_from_file_location("pinned_validation_helpers",ROOT.parent/"diagnostic/validator.py")
core=importlib.util.module_from_spec(spec);spec.loader.exec_module(core)
strict_json,schema_check,assert_keywords,encode=core.strict_json,core.schema_check,core.assert_keywords,core.encode
Emoji,valid_numeric,number=core.Emoji,core.valid_numeric,core.number

def grade(raw,case,schema,emoji):
    axes=["format","citation_copy","citation_selection","facts","quality","context","recall","style","draft"]
    result={"axes":{a:"not_evaluated" for a in axes},"errors":[],"critical":[],"diagnostics":[],"materialized_segments":0,"exact_segments":0,"gold_units":len(case["units"]),"facts_included":0,"supported_units":0,"generated_emoji":0}
    def err(code,detail=None):
        result["errors"].append(code)
        if detail is not None:result["diagnostics"].append({"code":code,**detail})
    try:out=strict_json(raw)
    except core.InvalidJSON as e:
        err(str(e));result["axes"].update(format="fail",draft="fail");return result
    if not schema_check(out,schema):
        err("F_SCHEMA");result["axes"].update(format="fail",draft="fail");return result
    result["axes"]["format"]="pass"
    copy_bad=False;selection_bad=False;facts_bad=False;semantic_unknown=False
    fact_ids=set();supported=set();used=set();qbad=cbad=False;matched=0
    units=case["units"];byid={u["id"]:u for u in units}
    if case["part"]=="selection":items=out["selections"]
    else:items=out["candidates"]
    for i,c in enumerate(items):
        selected=[]
        try:selected=materialize(case["source"],case["segments"],c["evidence_ids"],case["source_revision"])
        except CitationError as e:err(str(e),{"candidate_index":i});selection_bad=True
        result["materialized_segments"]+=len(selected)
        for a,b,q in selected:
            if q==case["source"][a:b]:result["exact_segments"]+=1
            else:copy_bad=True;err("H_COPY_INVARIANT")
        if case["part"]=="selection":
            uid=c["candidate_id"]
            if uid not in byid:err("E_CANDIDATE_ID");selection_bad=True;continue
            if uid in used:err("F_DUPLICATE_CANDIDATE");selection_bad=True;continue
            used.add(uid);u=byid[uid]
        else:
            value=c["value"];field_units=[u for u in units if u["field"]==c["field"]]
            detail={"candidate_index":i,"field":c["field"],"actual_kind":value["kind"],"expected_kinds":sorted({u["value"]["kind"] for u in field_units}),"actual_quality":c["quality"]}
            generated=[]
            if value["kind"]=="number":
                generated=[value["lexeme"],value["unit"] or ""]
                detail.update(numeric_finite=number(value["number"]),numeric_lexeme_valid=valid_numeric(value))
                if not valid_numeric(value):err("F_NUMERIC_LEXEME",detail);facts_bad=True
            elif value["kind"]=="text":
                generated=[value["text"]];detail["text_is_source_substring"]=value["text"] in case["source"]
            result["generated_emoji"]+=sum(emoji.forbidden(t) for t in generated)
            def equivalent(u):
                g=u["value"]
                if value["kind"]!=g["kind"]:return False
                if g["kind"]=="number":return Decimal(str(value["number"]))==Decimal(str(g["number"]))
                if g["kind"]=="text":return value["text"] in u["aliases"]
                return True
            matches=[u for u in field_units if equivalent(u)]
            if not matches:
                if field_units and all(value["kind"]!=u["value"]["kind"] for u in field_units):err("E_VALUE_KIND",detail)
                elif value["kind"]=="text" and value["text"] in case["source"] and any(u["value"]["kind"]=="text" for u in field_units):semantic_unknown=True;err("U_SEMANTIC_EQUIVALENCE",detail)
                else:err("E_FACT_NO_GOLD_MATCH",detail)
                facts_bad=True;selection_bad=True;continue
            avail=[u for u in matches if u["id"] not in used]
            if not avail:err("F_DUPLICATE_CANDIDATE",detail);facts_bad=True;selection_bad=True;continue
            u=avail[0];used.add(u["id"]);matched+=1
            fact_ok=True
            if value["kind"]=="number":
                flags={"number_matches":True,"unit_matches":value["unit"]==u["value"]["unit"],"lexeme_matches":value["lexeme"]==u["value"]["lexeme"]}
                if not all(flags.values()) or not valid_numeric(value):err("E_NUMERIC_SOURCE_MISMATCH",detail|flags);fact_ok=False;facts_bad=True
            if fact_ok:fact_ids.add(u["id"])
            else:selection_bad=True;err("E_REFERENCE_VALUE_MISMATCH",{"candidate_index":i})
            if c["quality"]!=u["quality"]:qbad=True;err("S_QUALITY",detail|{"expected_quality":u["quality"]})
            if c["status"]!=u["status"] or set(c["missing_context"])!=set(u["missing_context"]):
                cbad=True;err("S_CONTEXT",{"candidate_index":i,"actual_status":c["status"],"expected_status":u["status"],"actual_missing_context":sorted(c["missing_context"]),"expected_missing_context":sorted(u["missing_context"])})
            if len(c["missing_context"])!=len(set(c["missing_context"])):cbad=True;err("F_DUPLICATE_CONTEXT")
        codes=support_errors(u,selected)
        if codes:
            selection_bad=True
            for code in codes:err(code,{"candidate_index":i,"unit_id":u["id"],"selected_segment_count":len(selected),"actual_evidence_ids":sorted(c["evidence_ids"])})
        else:supported.add(u["id"])
    result["supported_units"]=len(supported)
    if len(supported)!=len(units):selection_bad=True;err("Q_MISSING_SUPPORTED_FACT")
    result["axes"]["citation_copy"]="fail" if copy_bad else "pass" if result["materialized_segments"] else "not_applicable"
    result["axes"]["citation_selection"]="fail" if selection_bad else "pass"
    if case["part"]=="selection":
        result["axes"].update(facts="not_applicable",quality="not_applicable",context="not_applicable",recall="not_applicable")
    else:
        result["facts_included"]=len(fact_ids)
        if len(fact_ids)!=len(units):facts_bad=True;err("Q_MISSING_FACT")
        known_fact_error=any(e in {"F_NUMERIC_LEXEME","E_VALUE_KIND","E_FACT_NO_GOLD_MATCH","F_DUPLICATE_CANDIDATE","E_NUMERIC_SOURCE_MISMATCH"} for e in result["errors"])
        result["axes"]["facts"]="fail" if known_fact_error or facts_bad and not semantic_unknown else "undetermined" if semantic_unknown else "pass"
        result["axes"]["recall"]="pass" if len(fact_ids)==len(units) else "fail"
        for axis,bad in [("quality",qbad),("context",cbad)]:
            result["axes"][axis]="fail" if bad else "not_applicable" if not units and not items else "pass" if matched==len(units) else "not_evaluated"
    if result["generated_emoji"]:err("P_GENERATED_EMOJI")
    result["axes"]["style"]="fail" if result["generated_emoji"] else "pass"
    states=[v for k,v in result["axes"].items() if k!="draft"]
    result["axes"]["draft"]="fail" if "fail" in states else "undetermined" if "undetermined" in states else "pass" if all(v in {"pass","not_applicable"} for v in states) else "not_evaluated"
    result["errors"]=sorted(set(result["errors"]))
    return result
