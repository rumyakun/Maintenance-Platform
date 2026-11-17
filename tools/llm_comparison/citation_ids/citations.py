"""Immutable source segments and exact materialization. Never export quoted content."""
import hashlib
import re

class CitationError(ValueError):
    pass

def revision(source):
    return hashlib.sha256(source.encode("utf-8")).hexdigest()

def segments(source,rotation=0):
    # Preserve every code point, including separators. A decimal point is not a boundary.
    ends=[m.end() for m in re.finditer(r"(?:[.!?。！？][ \t]+|\r?\n+)",source)]
    if not ends or ends[-1]!=len(source):ends.append(len(source))
    points=[0]+sorted(set(ends))
    labels=["SEG_K","SEG_R","SEG_B","SEG_W","SEG_D","SEG_N","SEG_F","SEG_T"]
    if len(points)-1>len(labels):raise CitationError("H_SEGMENT_LIMIT")
    labels=labels[rotation%len(labels):]+labels[:rotation%len(labels)]
    return [{"id":labels[i],"start":a,"end":b,"text":source[a:b]} for i,(a,b) in enumerate(zip(points,points[1:])) if a<b]

def validate_table(source,table):
    if not table or len({s["id"] for s in table})!=len(table):raise CitationError("H_SEGMENT_TABLE")
    cursor=0
    for s in table:
        if s["start"]!=cursor or not cursor<s["end"]<=len(source) or source[s["start"]:s["end"]]!=s["text"]:
            raise CitationError("H_SEGMENT_TABLE")
        cursor=s["end"]
    if cursor!=len(source):raise CitationError("H_SEGMENT_TABLE")

def materialize(source,table,ids,expected_revision):
    if expected_revision!=revision(source):raise CitationError("E_STALE_SOURCE")
    validate_table(source,table)
    byid={s["id"]:s for s in table}
    if len(ids)!=len(set(ids)):raise CitationError("F_DUPLICATE_EVIDENCE_ID")
    if any(i not in byid for i in ids):raise CitationError("E_ID_UNGROUNDED")
    return [(byid[i]["start"],byid[i]["end"],source[byid[i]["start"]:byid[i]["end"]]) for i in ids]

def support_errors(unit,selected):
    """Independent synthetic-gold support check; not a production semantic verifier."""
    errors=[]
    for role,anchors in unit["roles"].items():
        if not all(any(a<=x and b>=y for a,b,_ in selected) for x,y in anchors):
            errors.append("E_SUPPORT_"+role.upper())
    # Each selected segment must contain an actual anchor from THIS claim, not another claim.
    for a,b,_ in selected:
        if not any(a<=x and b>=y for spans in unit["roles"].values() for x,y in spans):
            errors.append("E_REFERENCE_IRRELEVANT")
    return sorted(set(errors))
