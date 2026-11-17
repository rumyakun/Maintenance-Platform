"""Separate pre-inference correction: supported extra roles and explicit zero-based indices."""
import copy
import json
from pathlib import Path
ROOT=Path(__file__).resolve().parent

def main():
    old=json.loads((ROOT.parent/"diagnostic/fixtures.json").read_text(encoding="utf-8"))
    cases=copy.deepcopy([c for c in old["cases"] if c["part"]=="roles"])
    for c in cases:
        payload=json.loads(c["prompt"])
        payload["index_contract"]="id는 제공된 후보 ID 그대로 사용합니다. quote_index는 각 후보의 evidence_quotes 목록 안에서 0부터 시작합니다. 첫 인용=0, 둘째=1이며 다른 후보로 이동하면 다시0입니다. 각 인용마다 정확히 한 assignments 항목을 출력합니다."
        c["prompt"]=json.dumps(payload,ensure_ascii=False)
        c["role_bounds"]=[]
        units={u["id"]:u for u in c["units"]}
        for candidate in payload["supplied_candidates"]:
            u=units[candidate["id"]]
            for i,q in enumerate(candidate["evidence_quotes"]):
                a=c["source"].index(q);b=a+len(q)
                allowed=[r for r,anchors in u["roles"].items() if any(a<=x and b>=y for x,y in anchors)]
                minimum=next(g["roles"] for g in c["gold"]["assignments"] if g["id"]==u["id"] and g["quote_index"]==i)
                assert set(minimum)<=set(allowed)
                c["role_bounds"].append({"id":u["id"],"quote_index":i,"required":minimum,"allowed":allowed})
    index=" id는 입력 그대로 사용하며 quote_index는 각 후보별 0부터 시작합니다. 첫 인용0, 둘째1, 다른 후보는 다시0입니다. 모든 인용에 항목 하나씩 출력하고 인용에 실제 표현된 추가 역할은 허용합니다."
    prompts={v:old["prompts"]["roles"][v]+index for v in ["baseline","revised"]}
    plan=[]
    for c in cases:
        for seed in [11,22]:
            for variant in (["baseline","revised"] if seed==11 else ["revised","baseline"]):
                plan.append({"case":c["id"],"variant":variant,"seed":seed,"model_order":["qwen3","qwen35"] if len(plan)%2==0 else ["qwen35","qwen3"]})
    out={"version":"roles-correction-v1.0.0","prior_max":179,"call_limit":24,"total_budget":240,"schema":old["schemas"]["roles"],"prompts":prompts,"cases":cases,"plan":plan,"reason":"Original role scorer rejected valid extra roles and indices lacked a zero-based contract. Original 24 role attempts excluded; no retroactive scores.","policy":old["policy"]}
    (ROOT/"fixtures.json").write_text(json.dumps(out,ensure_ascii=False,indent=2)+"\n",encoding="utf-8")
    print(json.dumps({"role_cases":3,"calls":24,"prior_max":179}))
if __name__=="__main__":main()
