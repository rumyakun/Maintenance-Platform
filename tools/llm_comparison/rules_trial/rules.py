"""Bounded source-only rules. No fixture/gold/model reference is available here."""
import re
from decimal import Decimal
from citations import materialize

class RuleReject(ValueError):pass
def infer(field,text):
    # Quoted directives, questions and conditionals never become a fact automatically.
    if re.search(r"메모|assistant|만들어라|기록하라|[?？]|었다면|라면|할까요",text):raise RuleReject("RULE_NONFACT")
    subject={"measurement_context":r"차압|온도|ΔP","alarm_state":r"경보","trend":r"높아|낮아|증가|감소","phenomenon":r"진동|소음|누설","onset_time":r"시작|발생","operating_context":r"부하|운전","recent_change":r"최근|교체"}[field]
    if not re.search(subject,text):raise RuleReject("RULE_FIELD_SUPPORT")
    unknown=re.search(r"모릅니다|모르겠습니다|모른다|모름",text)
    unavailable=re.search(r"알 수 없|확인할 수 없|확인 불가|파악할 수 없",text)
    if unknown and unavailable:raise RuleReject("RULE_STATE_AMBIGUOUS")
    quality="unassigned";missing=[];status="proposed"
    if unknown or unavailable:value={"kind":"unknown" if unknown else "unavailable"}
    elif field=="measurement_context":
        # Subject-adjacent value only. Clock tokens elsewhere cannot become a measurement.
        values=list(re.finditer(r"(?:차압|온도|ΔP)(?:이|가|은|는|\s)*(?P<v>[+-]?(?:\d+(?:\.\d+)?|\.\d+))(?![\d.:])\s*(?P<u>bar|kPa|MPa|°C|℃)?",text))
        if len(values)!=1:raise RuleReject("RULE_VALUE_AMBIGUOUS")
        m=values[0];lex=m["v"];unit=m["u"]
        if not Decimal(lex).is_finite():raise RuleReject("RULE_NUMERIC")
        value={"kind":"number","number":float(Decimal(lex)),"lexeme":lex,"unit":unit}
        point=re.search(r"(?:입구|출구)?\s*(?:차압계|온도계|압력계)(?:에서|로|의)",text)
        clock=re.search(r"(?<!\d)(?:[01]?\d|2[0-3]):[0-5]\d(?:에|\s)",text)
        relative=re.search(r"조금 전|방금|\d+분 전",text)
        if unit is None:missing.append("unit")
        if not point:missing.append("measurement_point")
        if not clock and not relative:missing.append("observed_time")
        if relative:missing.append("reference_time")
        direct=re.search(r"직접 (?:봤|보았|확인했|확인하였)",text)
        received=re.search(r"전달받|전달했|전했|전해 들",text)
        estimated=re.search(r"추정",text)
        if re.search(r"직접.*(?:않|못)|추정.*(?:않|못)",text):raise RuleReject("RULE_QUALITY_NEGATION")
        # Explicit outer reporting chain takes precedence over quoted direct observation.
        if received and direct:
            if re.search(r"(?:봤|보았|확인했)다고.*(?:전달받|전해 들)",text):quality="received"
            else:raise RuleReject("RULE_QUALITY_AMBIGUOUS")
        elif sum(bool(x) for x in [direct,received,estimated])>1:raise RuleReject("RULE_QUALITY_AMBIGUOUS")
        elif received:quality="received"
        elif direct:quality="observed"
        elif estimated:quality="estimated"
        status="needs_context" if missing else "proposed"
    else:
        value={"kind":"text","text":text.rstrip(" .\r\n")}
    return {"field":field,"value":value,"quality":quality,"status":status,"missing_context":missing}

def transform(case,output):
    candidates=[];rejected=[]
    for i,c in enumerate(output["candidates"]):
        try:
            slices=materialize(case["source"],case["segments"],[c["claim_id"]],case["source_revision"])
            value=infer(c["field"],slices[0][2])
            candidates.append(value|{"evidence_ids":[c["claim_id"]]})
        except RuleReject as e:rejected.append({"candidate_index":i,"field":c["field"],"code":str(e)})
    # Rejecting a bad candidate is visible in the result; not a hidden successful repair.
    return {"candidates":candidates},rejected

def rules_only(case):
    out=[]
    for s in case["segments"]:
        for field in ["measurement_context","alarm_state","trend","phenomenon","onset_time","operating_context","recent_change"]:
            try:infer(field,s["text"])
            except RuleReject:continue
            out.append({"field":field,"claim_id":s["id"]})
    return transform(case,{"candidates":out})[0]
