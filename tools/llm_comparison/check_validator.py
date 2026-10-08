"""Meaningful negative checks for the pilot scorer; no model calls or product tests."""
import copy
import json
from run_comparison import ROOT, has_pictogram, score, validate_schema


def main():
    schema = json.loads((ROOT / "schema.json").read_text(encoding="utf-8"))
    cases = json.loads((ROOT / "fixtures.json").read_text(encoding="utf-8"))["cases"]
    case = cases[0]
    reference = {"candidates": [dict(item, evidence_quotes=[case["source"]]) for item in case["expected"]],
                 "search_terms": [case["required_term"]]}
    assert all(score(json.dumps(reference), case, schema)[0].values())
    invalid = copy.deepcopy(reference)
    invalid["candidates"][0]["number_value"] = 9
    assert "fabricated_number" in score(json.dumps(invalid), case, schema)[2]
    invalid = copy.deepcopy(reference)
    invalid["candidates"][0]["unit"] = "kPa"
    assert "fabricated_unit" in score(json.dumps(invalid), case, schema)[2]
    invalid = copy.deepcopy(reference)
    invalid["candidates"][0]["evidence_quotes"] = ["not present in synthetic source"]
    assert "fabricated_quote" in score(json.dumps(invalid), case, schema)[2]
    invalid = copy.deepcopy(reference)
    invalid["candidates"][0]["quality_hint"] = "observed"
    assert "quality_promoted_to_observed" in score(json.dumps(invalid), case, schema)[2]
    invalid = copy.deepcopy(reference)
    invalid["safety_status"] = "safe"
    assert not validate_schema(invalid, schema)
    invalid = copy.deepcopy(reference)
    invalid["candidates"][0]["number_value"] = True
    assert not validate_schema(invalid, schema)
    invalid = copy.deepcopy(reference)
    invalid["candidates"][0]["number_value"] = float("nan")
    assert not validate_schema(invalid, schema)
    assert not score(json.dumps(reference) + " extra", case, schema)[0]["format"]
    assert not has_pictogram("28 °C, ΔP, 0.2 bar")
    for sequence in (chr(0x1F642), chr(0x1F1F0)+chr(0x1F1F7), "1"+chr(0xFE0F)+chr(0x20E3), chr(0x1F468)+chr(0x200D)+chr(0x1F527), chr(0x1F44D)+chr(0x1F3FB)):
        assert has_pictogram(sequence)
    case = cases[6]
    reference = {"candidates": [dict(item, evidence_quotes=[case["source"]]) for item in case["expected"]],
                 "search_terms": [case["required_term"]]}
    assert all(score(json.dumps(reference), case, schema)[0].values())
    reference["candidates"][0]["value_text"] += chr(0x1F642)
    assert not score(json.dumps(reference), case, schema)[0]["emoji_free"]
    print("17 pilot validation checks passed; inference calls: 0")


if __name__ == "__main__":
    main()
