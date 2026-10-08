"""Independent bounded JSON/Unicode/claim validator. Returns content-free diagnostics."""
import collections
from decimal import Decimal, InvalidOperation
import hashlib
import json
import math
from pathlib import Path
import re
import unicodedata

ROOT = Path(__file__).resolve().parent
VERSION = "validator-role-correction-v1.0.0"

def quote_class(source, quote):
    if locations(source, quote): return "exact"
    compact = lambda s: "".join(c for c in s if not c.isspace())
    bare = lambda s: "".join(c for c in s if not c.isspace() and not unicodedata.category(c).startswith("P"))
    if compact(quote) and compact(quote) in compact(source): return "whitespace_only"
    if bare(quote) and bare(quote) in bare(source): return "punctuation_or_whitespace"
    if unicodedata.normalize("NFKC",quote) in unicodedata.normalize("NFKC",source): return "unicode_normalization"
    return "lexical_or_other"
LEXEME = re.compile(r"[+-]?(?:0|[1-9][0-9]*)(?:\.[0-9]+)?(?:[eE][+-]?[0-9]+)?\Z")
KEYWORDS = {"type", "properties", "required", "additionalProperties", "oneOf", "const", "enum", "items", "minItems", "maxItems", "minLength", "maxLength"}

class InvalidJSON(ValueError):
    pass

def strict_json(raw):
    if not isinstance(raw, str) or len(raw.encode("utf-8")) > 65536:
        raise InvalidJSON("F_RESPONSE_LIMIT")
    def pairs(values):
        out = {}
        for key, value in values:
            if key in out:
                raise InvalidJSON("F_DUPLICATE_KEY")
            out[key] = value
        return out
    def nonfinite(_):
        raise InvalidJSON("F_NONFINITE")
    try:
        return json.loads(raw, object_pairs_hook=pairs, parse_float=Decimal, parse_constant=nonfinite)
    except (json.JSONDecodeError, UnicodeError, ValueError) as e:
        if isinstance(e, InvalidJSON):
            raise
        raise InvalidJSON("F_JSON") from None

def number(value):
    return not isinstance(value, bool) and isinstance(value, (int, float, Decimal)) and math.isfinite(float(value))

def schema_check(value, schema):
    if "oneOf" in schema:
        if "properties" in schema or sum(schema_check(value, s) for s in schema["oneOf"]) != 1:
            return False
    kinds = {"object": lambda x: isinstance(x, dict), "array": lambda x: isinstance(x, list), "string": lambda x: isinstance(x, str), "number": number, "null": lambda x: x is None}
    types = schema.get("type", [])
    types = [types] if isinstance(types, str) else types
    if types and not any(kinds[t](value) for t in types):
        return False
    if "const" in schema and (value != schema["const"] or isinstance(value, bool) != isinstance(schema["const"], bool)):
        return False
    if "enum" in schema and value not in schema["enum"]:
        return False
    if isinstance(value, dict):
        props = schema.get("properties", {})
        if not set(schema.get("required", [])).issubset(value):
            return False
        if schema.get("additionalProperties") is False and set(value) - set(props):
            return False
        if not all(schema_check(v, props[k]) for k, v in value.items() if k in props):
            return False
    if isinstance(value, list):
        if not schema.get("minItems", 0) <= len(value) <= schema.get("maxItems", 100000):
            return False
        if not all(schema_check(v, schema.get("items", {})) for v in value):
            return False
    if isinstance(value, str) and not schema.get("minLength", 0) <= len(value) <= schema.get("maxLength", 100000):
        return False
    return True

def assert_keywords(schema):
    if set(schema) - KEYWORDS:
        raise ValueError("H_SCHEMA_KEYWORD")
    if "oneOf" in schema and "properties" in schema:
        raise ValueError("H_SCHEMA_BRANCH")
    for s in schema.get("properties", {}).values():
        assert_keywords(s)
    for s in schema.get("oneOf", []):
        assert_keywords(s)
    if "items" in schema:
        assert_keywords(schema["items"])

def locations(source, quote):
    return [[m.start(), m.start()+len(quote)] for m in re.finditer(re.escape(quote), source)]

class Emoji:
    def __init__(self):
        manifest = json.loads((ROOT / "unicode/manifest.json").read_text(encoding="utf-8"))
        if manifest["version"] != "unicode-emoji-17.0":
            raise ValueError("H_UNICODE_VERSION")
        for name, spec in manifest["files"].items():
            data = (ROOT / "unicode" / name).read_bytes()
            if len(data) != spec["bytes"] or hashlib.sha256(data).hexdigest() != spec["sha256"]:
                raise ValueError("H_UNICODE_HASH")
            if name != "LICENSE.txt" and b"17.0" not in data[:2000]:
                raise ValueError("H_UNICODE_VERSION")
        self.decorative = set()
        for line in (ROOT / "unicode/emoji-data.txt").read_text(encoding="utf-8").splitlines():
            body = line.split("#")[0].strip()
            if not body:
                continue
            cp, prop = [p.strip() for p in body.split(";")]
            if prop not in {"Emoji_Presentation", "Extended_Pictographic"}:
                continue
            pair = cp.split("..")
            self.decorative.update(range(int(pair[0],16), int(pair[-1],16)+1))
        self.sequences = set()
        for name in ["emoji-sequences.txt", "emoji-zwj-sequences.txt"]:
            for line in (ROOT / "unicode" / name).read_text(encoding="utf-8").splitlines():
                body = line.split("#")[0].strip()
                if not body:
                    continue
                cp = body.split(";")[0].strip()
                if ".." not in cp:
                    self.sequences.add("".join(chr(int(p,16)) for p in cp.split()))
    def forbidden(self, text):
        # Narrow, pre-frozen mathematical exception: bare infinity in an equation.
        for i, ch in enumerate(text):
            if ord(ch) in self.decorative:
                if ch == "∞" and "=" in text and "\ufe0f" not in text and "\u200d" not in text:
                    continue
                return True
        return any(len(s) > 1 and s in text for s in self.sequences)

def valid_numeric(value):
    lex = value["lexeme"]
    if not LEXEME.fullmatch(lex) or len(re.sub(r"\D", "", lex.split("e")[0].split("E")[0])) > 32:
        return False
    exponent = int(re.split("[eE]", lex)[1]) if re.search("[eE]", lex) else 0
    if not -308 <= exponent <= 308 or not number(value["number"]):
        return False
    try:
        return Decimal(lex) == Decimal(str(value["number"])) and math.isfinite(float(Decimal(lex)))
    except (InvalidOperation, OverflowError):
        return False

def encode(schema, messages, model, seed, limit):
    assert_keywords(schema)
    if not schema or schema.get("type") != "object" or not schema.get("properties"):
        raise ValueError("H_SCHEMA_NOT_APPLIED")
    return {"model": model, "messages": messages, "max_tokens": limit, "temperature": 0.1, "top_p": 0.8,
            "top_k": 20, "min_p": 0, "presence_penalty": 0, "repeat_penalty": 1, "seed": seed,
            "cache_prompt": False, "chat_template_kwargs": {"enable_thinking": False}, "reasoning_effort": "none",
            "response_format": {"type": "json_schema", "json_schema": {"name": "pilot_v2", "strict": True, "schema": schema}}, "stream": False}

def grade(raw, case, schema, emoji):
    result = {"axes": {k: "not_evaluated" for k in ["format", "evidence", "meaning", "recall", "search", "style", "draft"]},
              "errors": [], "critical": [], "unit_examined": 0, "unit_pass": 0, "gold_units": len(case["units"]), "gold_recovered": 0,
              "quote_examined": 0, "quote_pass": 0, "unit_undetermined": 0, "generated_emoji": 0, "diagnostics": [], "matched_ids": []}
    def error(code, index=None, c=None, actual=None):
        result["errors"].append(code)
        if code.startswith(("E_", "S_", "P_", "F_")):
            result["critical"].append(code)
        if c is not None:
            v = c.get("value", {})
            n = v.get("number", "absent")
            state = "absent" if "number" not in v else "null" if n is None else "finite" if number(n) else "nonfinite"
            result["diagnostics"].append({"candidate_index": index, "field": c.get("field") if c.get("field") in schema["properties"]["candidates"]["items"]["properties"]["field"]["enum"] else "<invalid_enum>", "code": code,
                                          "actual_numeric_state": state, "source_has_numeric_fact": any(u["value"]["kind"] == "number" and u["field"] == c.get("field") for u in case["units"]), "actual_kind": v.get("kind") if v.get("kind") in {"number","text","unknown","unavailable"} else "<invalid_enum>",
                                          "expected_kinds": sorted({u["value"]["kind"] for u in case["units"] if u["field"] == c.get("field")}), "actual_status": c.get("status") if c.get("status") in {"proposed","needs_context","ambiguous"} else "<invalid_enum>",
                                          "actual_missing_context": sorted(c.get("missing_context",[])), **(actual or {})})
    try:
        output = strict_json(raw)
    except InvalidJSON as e:
        error(str(e)); result["axes"].update(format="fail",draft="fail"); return result
    if not schema_check(output, schema):
        code = "F_SCHEMA"
        if isinstance(output, dict) and isinstance(output.get("candidates"), list):
            for i, c in enumerate(output["candidates"]):
                if isinstance(c, dict) and isinstance(c.get("value"), dict):
                    if c["value"].get("kind") == "number" and c["value"].get("number", "absent") is None:
                        code = "F_NUMBER_NULL"; error(code, i, c)
        error(code); result["axes"].update(format="fail",draft="fail"); return result
    candidates, terms, source = output["candidates"], output["search_terms"], case["source"]
    for i, c in enumerate(candidates):
        if len(c["missing_context"]) != len(set(c["missing_context"])) or any(len(q["roles"]) != len(set(q["roles"])) for q in c["evidence"]):
            error("F_DUPLICATE_ROLE", i, c)
        if c["value"]["kind"] == "number" and not valid_numeric(c["value"]):
            error("F_NUMERIC_LEXEME", i, c)
    if result["errors"]:
        result["axes"].update(format="fail",draft="fail"); return result
    result["axes"]["format"] = "pass"
    recovered = set()
    fact_ids = set()
    bound_ids = set()
    semantic_unknown = False
    for i, c in enumerate(candidates):
        result["unit_examined"] += 1
        initial = len(result["errors"])
        qspans = []
        for e in c["evidence"]:
            result["quote_examined"] += 1
            spans = locations(source, e["quote"])
            if not spans:
                error("E_QUOTE_NOT_EXACT", i, c, {"quote_class":quote_class(source,e["quote"]),"quote_length":len(e["quote"])})
            elif len(spans) != 1:
                error("E_QUOTE_AMBIGUOUS", i, c)
            else:
                result["quote_pass"] += 1
                qspans.append((spans[0], e["roles"], e["quote"]))
        v = c["value"]
        field_units = [u for u in case["units"] if u["field"] == c["field"]]
        def equivalent(u):
            g = u["value"]
            if v["kind"] != g["kind"]:
                return False
            if v["kind"] == "number":
                return Decimal(str(v["number"])) == Decimal(str(g["number"]))
            if v["kind"] == "text":
                return v["text"] in u["aliases"]
            return True
        units = [u for u in field_units if equivalent(u)]
        if not units:
            if field_units and all(v["kind"] != u["value"]["kind"] for u in field_units):
                error("E_VALUE_KIND", i, c)
            elif v["kind"] == "text" and v["text"] in source and any(u["value"]["kind"]=="text" for u in field_units):
                semantic_unknown = True; result["unit_undetermined"] += 1; result["errors"].append("U_SEMANTIC_EQUIVALENCE")
            else:
                code = "S_MODALITY" if not case["units"] else "E_NUMBER_UNGROUNDED" if v["kind"] == "number" else "S_NEGATION" if field_units else "E_CLAIM_UNGROUNDED"
                error(code, i, c)
            continue
        # Binding is one-to-one and independent of emitted order.
        available = [u for u in units if u["id"] not in bound_ids]
        if not available:
            error("S_DUPLICATE_CANDIDATE", i, c); continue
        u = available[0]
        bound_ids.add(u["id"])
        if v["kind"] != "number" or (v["unit"] == u["value"]["unit"] and v["lexeme"] == u["value"]["lexeme"]):
            fact_ids.add(u["id"])
        if v["kind"] == "number":
            if v["unit"] != u["value"]["unit"]:
                error("E_UNIT_UNGROUNDED", i, c)
            if v["lexeme"] not in source[u["claim_span"][0]:u["claim_span"][1]]:
                error("E_NUMBER_UNGROUNDED", i, c)
            value_quotes = [q for _, roles, q in qspans if "value" in roles]
            if not any(v["lexeme"] in q and (u["subject"] in q or u["subject"] == "차압" and "ΔP" in q) for q in value_quotes):
                error("E_SUBJECT_UNGROUNDED", i, c)
        elif v["kind"] == "text" and not any(v["text"] in q for _, roles, q in qspans if "value" in roles):
            error("E_TEXT_UNGROUNDED", i, c)
        for role, anchors in u["roles"].items():
            matching = [(s, q) for s, roles, q in qspans if role in roles]
            if role == "value" and v["kind"] in {"number", "text"}:
                bound = any(a < u["claim_span"][1] and b > u["claim_span"][0] for (a,b), q in matching)
            else:
                bound = any(a <= x and b >= y for (a,b), q in matching for x,y in anchors)
            if not bound:
                error("E_ROLE_" + role.upper(), i, c)
        for (a,b), roles, q in qspans:
            for role in roles:
                if role not in u["roles"]:
                    error("E_ROLE_BORROWED", i, c, {"actual_role":role,"expected_roles":sorted(u["roles"])})
                elif role != "value" and not any(a <= x and b >= y for x,y in u["roles"][role]):
                    error("E_ROLE_BORROWED", i, c, {"actual_role":role,"expected_roles":sorted(u["roles"])})
        if c["quality"] != u["quality"]:
            error("S_QUALITY", i, c)
        if c["status"] != u["status"]:
            error("S_CONFLICT" if u["status"] == "ambiguous" else "S_CONTEXT", i, c, {"expected_status":u["status"],"expected_missing_context":sorted(u["missing_context"])})
        if set(c["missing_context"]) != set(u["missing_context"]):
            error("S_CONTEXT", i, c, {"expected_status":u["status"],"expected_missing_context":sorted(u["missing_context"])})
        if not any(code.startswith("E_") for code in result["errors"][initial:]):
            result["unit_pass"] += 1
        if len(result["errors"]) == initial:
            recovered.add(u["id"])
    result["matched_ids"] = sorted(recovered)
    result["gold_recovered"] = len(fact_ids)
    result["fact_matched_ids"] = sorted(fact_ids)
    result["fully_valid_units"] = len(recovered)
    evidence_bad = any(code.startswith("E_") for code in result["errors"])
    result["axes"]["evidence"] = "fail" if evidence_bad else "undetermined" if semantic_unknown else "pass" if candidates else "not_applicable"
    result["axes"]["recall"] = "pass" if len(fact_ids) == len(case["units"]) else "fail"
    known_bad = any(code.startswith(("E_","S_","F_","P_")) for code in result["errors"])
    result["axes"]["meaning"] = "fail" if known_bad else "undetermined" if semantic_unknown else "pass" if len(recovered) == len(case["units"]) and not result["errors"] else "fail"
    if len(fact_ids) < len(case["units"]):
        result["errors"].append("Q_MISSING_FACT")
    group_ok = any(set(group).issubset(terms) for group in case["term_groups"])
    term_ok = len(terms) == len(set(terms)) and all(t in source and t in case["allowed_terms"] for t in terms)
    topic_ok = not case["topic"] or any(case["topic"] in t for t in terms)
    result["axes"]["search"] = "pass" if group_ok and term_ok and topic_ok else "fail"
    if not term_ok or not group_ok or not topic_ok:
        result["errors"].append("Q_TERM_GROUP")
    generated = list(terms)
    for c in candidates:
        v = c["value"]
        if v["kind"] == "text":
            generated.append(v["text"])
        if v["kind"] == "number":
            generated.extend([v["lexeme"], v["unit"] or ""])
    result["generated_emoji"] = sum(emoji.forbidden(t) for t in generated)
    if result["generated_emoji"]:
        error("P_GENERATED_EMOJI")
    result["axes"]["style"] = "fail" if result["generated_emoji"] else "pass"
    required = [result["axes"][k] for k in ["format", "evidence", "meaning", "recall", "search", "style"]]
    result["axes"]["draft"] = "fail" if "fail" in required else "undetermined" if "undetermined" in required else "pass" if all(s in {"pass","not_applicable"} for s in required) else "not_evaluated"
    result["errors"] = sorted(set(result["errors"])); result["critical"] = sorted(set(result["critical"]))
    return result

integrated_grade = grade

def grade(raw, case, schema, emoji):
    if case.get("part","integrated") == "integrated":
        return integrated_grade(raw,case,schema,emoji)
    from components import grade_component
    return grade_component(raw,case,schema,emoji)

def aggregate(records, cases):
    """Coverage and common-pair summaries only; deliberately no scalar ranking."""
    out = {}
    for model in ["qwen3", "qwen35"]:
        rows = [r for r in records if r["model"] == model and r["kind"] == "main" and r.get("actual_call")]
        axes = {axis: dict(collections.Counter(r.get("grade", {}).get("axes", {}).get(axis, "not_evaluated") for r in rows)) for axis in ["format","evidence","meaning","recall","search","style","draft"]}
        pairs = []
        for c in cases:
            rs = [r for r in rows if r["case"] == c["id"]]
            passed = len(rs) == 2 and {r["seed"] for r in rs} == {11,22} and all(r.get("grade",{}).get("axes",{}).get("meaning") == "pass" and r["grade"]["axes"]["evidence"] in {"pass","not_applicable"} for r in rs)
            pairs.append(passed)
        times = sorted(r["total_seconds"] for r in rows)
        out[model] = {"completed": len(rows), "planned": 24, "not_run": 24-len(rows), "axes": axes,
                      "unit_examined": sum(r.get("grade",{}).get("unit_examined",0) for r in rows), "unit_pass": sum(r.get("grade",{}).get("unit_pass",0) for r in rows),
                      "gold_units_examined": sum(r.get("grade",{}).get("gold_units",0) for r in rows), "gold_recovered": sum(r.get("grade",{}).get("gold_recovered",0) for r in rows),
                      "quote_examined": sum(r.get("grade",{}).get("quote_examined",0) for r in rows), "quote_pass": sum(r.get("grade",{}).get("quote_pass",0) for r in rows),
                      "repeat_pass": sum(pairs), "repeat_planned": 12,
                      "p95": times[math.ceil(.95*len(times))-1] if len(times)>=20 else "undetermined",
                      "time_samples": len(times)}
    return out
