import copy
import json
from validator import ROOT, Emoji, grade, assert_keywords

def checks():
    data=json.loads((ROOT/"fixtures.json").read_text(encoding="utf-8"));emoji=Emoji();s=data["schema"];assert_keywords(s);count=0
    def test(name,passed):
        nonlocal count
        assert passed,name;count+=1
    for c in data["cases"]:
        def score(w):return grade(json.dumps(w,ensure_ascii=False),c,s,emoji)
        test("gold_minimum_"+c["id"],score(c["gold"])["axes"]["draft"]=="pass")
        full={"assignments":[{"id":r["id"],"quote_index":r["quote_index"],"roles":r["allowed"]} for r in c["role_bounds"]]}
        test("all_source_supported_roles_"+c["id"],score(full)["axes"]["draft"]=="pass")
        wrong=copy.deepcopy(full);wrong["assignments"][0]["roles"].append("reference_time")
        test("unsupported_role_"+c["id"],"E_ROLE_BINDING" in score(wrong)["errors"])
        wrong=copy.deepcopy(full);wrong["assignments"][0]["quote_index"]=63
        test("out_of_range_"+c["id"],"E_ID_UNGROUNDED" in score(wrong)["errors"])
        wrong=copy.deepcopy(full);wrong["assignments"][0]["id"]="invalid"
        test("unknown_id_"+c["id"],"E_ID_UNGROUNDED" in score(wrong)["errors"])
        wrong=copy.deepcopy(full);wrong["assignments"].pop()
        test("missing_"+c["id"],"Q_MISSING_ASSIGNMENT" in score(wrong)["errors"])
        wrong=copy.deepcopy(full);wrong["assignments"].append(copy.deepcopy(wrong["assignments"][0]))
        test("duplicate_"+c["id"],"S_DUPLICATE_ID" in score(wrong)["errors"])
        wrong=copy.deepcopy(full);wrong["assignments"][0]["quote_index"]+=.5
        test("fractional_index_"+c["id"],"E_ID_UNGROUNDED" in score(wrong)["errors"])
    test("unique_plan",len(data["plan"])*2==24 and len({(p["case"],p["variant"],p["seed"]) for p in data["plan"]})==12)
    test("budget",data["prior_max"]+24<=240)
    return {"passed":True,"checks":count,"gold_cases":3,"supported_role_positives":3}
if __name__=="__main__":print(json.dumps(checks()))
