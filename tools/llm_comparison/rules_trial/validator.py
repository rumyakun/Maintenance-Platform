"""Same independent semantic rubric for full and hybrid output; never persists answer text."""
import importlib.util
import json
from pathlib import Path
from rules import transform

ROOT=Path(__file__).resolve().parent
spec=importlib.util.spec_from_file_location("frozen_id_validator",ROOT.parent/"citation_ids/validator.py")
old=importlib.util.module_from_spec(spec);spec.loader.exec_module(old)
strict_json,schema_check,assert_keywords,encode,Emoji=old.strict_json,old.schema_check,old.assert_keywords,old.encode,old.Emoji

def grade(raw,case,schema,emoji):
    if case["variant"]=="full":result=old.grade(raw,case,schema,emoji);result["rule_rejected"]=[]
    else:
        try:out=strict_json(raw)
        except old.core.InvalidJSON:
            return {"axes":{"format":"fail","draft":"fail"},"errors":["F_JSON"],"critical":[],"diagnostics":[],"rule_rejected":[]}
        if not schema_check(out,schema):return {"axes":{"format":"fail","draft":"fail"},"errors":["F_SCHEMA"],"critical":[],"diagnostics":[],"rule_rejected":[]}
        converted,rejected=transform(case,out)
        result=old.grade(json.dumps(converted,ensure_ascii=False),case,case["full_schema"],emoji)
        result["rule_rejected"]=rejected
        # Output rejection and recall are different from a fully accepted extraction.
        if rejected:
            result["errors"]=sorted(set(result["errors"]+[r["code"] for r in rejected]));result["axes"]["draft"]="fail"
    # Empty gold does not mean successful quality/context assessment of spurious candidates.
    if not case["units"]:
        result["axes"]["quality"]=result["axes"]["context"]="not_applicable"
    return result
