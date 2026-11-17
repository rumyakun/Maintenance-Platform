"""Update stage status and indexes from the finished content-free ledgers."""
import json
from pathlib import Path
from report_rules_trial import REPO,DOC,RESULT,NAMES,TITLE,table

def write(p,t):p.write_text(t.rstrip()+"\n",encoding="utf-8")
def main():
    q=json.loads((RESULT/"rules-qwen-20261007-ledger.json").read_text());data=[q]
    if q["alternative_trigger"]:data.append(json.loads((RESULT/"rules-alternatives-20261007-ledger.json").read_text()))
    assert all("ended_utc" in d and not d["global_stop"] for d in data)
    calls=sum(d["calls_confirmed"] for d in data);possible=sum(d["calls_possible"] for d in data);maximum=239+calls+possible;remaining=375-maximum
    elapsed=sum(d["elapsed_seconds"] for d in data);processes=sum(len(d["runs"]) for d in data)
    scores="·".join(NAMES[mid]+" "+str(s["hybrid"]["axes"].get("draft",{}).get("pass",0))+"/16" for d in data for mid,s in d["summary"].items())
    p=REPO/"docs/CURRENT_STATUS.md";t=p.read_text(encoding="utf-8");lines=t.splitlines()
    lines=[("**8-2 마지막 규칙 분리 시험·대안 비교 완료 — "+scores+"·최종 선정 보류·제품 미구현·7-6 지속 보류**") if line.startswith("**8-2 ") else ("- 8단계 상태: 마지막 규칙 분리/조건부 대안 비교 완료. 새"+str(calls)+"회 확정·불확실"+str(possible)+"회·누적최대"+str(maximum)+"회/잔여"+str(remaining)+"회(관리 한도375)·최종 선정 보류.8-3∼8-5 제품/전체 M/T 미착수") if line.startswith("- 8단계 상태:") else line for line in lines]
    section=f'''### 2026-10-07 마지막 규칙 분리 시험·대안 비교

- 사용자 직접 요청의8-2 독립 가상 시험을 [고정 기준](./phase-08-llm-interpretation/RULES_AND_ALTERNATIVES_PROTOCOL_2026-10-07.md)으로 수행하고 [결과](./phase-08-llm-interpretation/RULES_AND_ALTERNATIVES_RESULTS_2026-10-07.md)·요약·모델별 기록을 갱신했다. G0 74개/gold16개·모델 없는 규칙 대조군8/8이다. 기존4+새4문항, full/hybrid 두 방식×seed2개로 모델당 본32회/구조2회를 계획했다.
- Qwen full→hybrid는 Qwen3 {q["summary"]["qwen3"]["full"]["axes"].get("draft",{}).get("pass",0)}/16→{q["summary"]["qwen3"]["hybrid"]["axes"].get("draft",{}).get("pass",0)}/16, Qwen3.5 {q["summary"]["qwen35"]["full"]["axes"].get("draft",{}).get("pass",0)}/16→{q["summary"]["qwen35"]["hybrid"]["axes"].get("draft",{}).get("pass",0)}/16다. 부분 개선과 누락/추가 후보·규칙 거절 잔존을 구분한다. 대안 조건 발동={q["alternative_trigger"]}. 새 모델 결과: {scores}.
- 규칙 대조군 통과를 모델 이해력 향상/필요성·일반화 증명으로 계산하지 않는다. 새4문항은 규칙 개발과 함께 만든 합성 검증이며 독립 holdout이 아니다. 같은 새 기준끼리 비교하고 이전 시험과 직접 향상률을 만들지 않는다. 규칙 거절 후 정답과 같아져도 이번 초안은 실패다. gold0개 품질/맥락은 해당 없음이다.
- 새 확정{calls}회/불확실{possible}회·누적{238+calls}회 확정+과거1회/새{possible}회 불확실=최대{maximum}회, 이번 관리 한도375회에서 잔여{remaining}회다. 사용자 추가 요청으로 기존240회 한도와 별도136회 범위를 정했고 과거 원장을 수정하지 않았다. 서비스 일일 제한이 아니다. 실행시간 합{elapsed:.3f}초·process{processes}개 정리. 준비/다운로드/자산 검증/보고는 별도다.
- 공개 고정 모델/55개 runtime·source/manifest/원장·기존 제품/평가 파일의 SHA256과 호출 순서·정리·내용 비보관을 최종 대조한다. 모델별 호환 중단은 품질 실패와 분리한다. Gemma 텍스트만/EXAONE 연구 비교 범위이며 최종 제품 용도/권리 판단은 보류한다. 생성 본문/인용/수치/token 배열 비보관·이모지 없는 생성 문체를 유지했다.
- 최종 선정·제품8-3 이후·전체 M/T·실제 자료/보고 문장·7-6·커밋/푸시/배포는 수행하지 않았다. 다음 검토는 규칙으로 처리 가능한 범위와 LLM이 필요한 범위를 더 다양한 미공개 입력으로 확인하는 것이다. 별도 요청에서 범위·예산을 정하며 자동 추가 시험하지 않는다.

'''
    t="\n".join(lines)+"\n";assert "### 2026-10-07 마지막 규칙 분리" not in t
    t=t.replace("### 2026-10-07 근거 ID·원문 복사 재시험",section+"### 2026-10-07 근거 ID·원문 복사 재시험",1);write(p,t)
    p=REPO/"docs/DECISION_LOG.md";t=p.read_text(encoding="utf-8");assert "## D-055 " not in t
    decision=f'''## D-055 — 마지막 규칙 분리 시험과 조건부 대안 모델 비교

- 날짜: 2026-10-07
- 상태: 확정 (사용자 직접 마지막 개선·조건부 타 모델 비교 요청). 최종 선정·제품 적용 보류
- 결정: 같은8문항/seed에서 full과 hybrid(항목/문장ID 선택+원문 규칙)를 비교했다. G0 74개·gold16개와 모델 없는 대조군8/8, 모델별 G1/G2 후 제한 본 시험을 수행했다. Qwen의 부분 개선과 안정 통과 부족을 구분하고 사전 대안 조건={q["alternative_trigger"]}에 따라 모델 비교를 처리했다.
- 이유: 인용 복사 외에 품질/모름·확인 불가/맥락·불필요 후보가 반복돼 역할을 줄여야 했다. 결과는 {scores}다. 규칙의 효과를 모델 능력 향상으로 계산하지 않고 안전한 거절도 완전 추출 성공으로 숨기지 않는다. 제한된 합성 대조군은 LLM 필요성/제품 적격을 증명하지 않는다.
- 고려한 대안: prompt 반복 보완·사후 정답 완화·후보 거절 은폐·이전과 다른 기준의 순위·새 모델 자동 최종 선정/제품 연결. 진행하지 않았다. 같은 새 평가 조건·문항/seed·source/gold를 유지했다.
- 영향: [사전 기준](./phase-08-llm-interpretation/RULES_AND_ALTERNATIVES_PROTOCOL_2026-10-07.md)·[결과](./phase-08-llm-interpretation/RULES_AND_ALTERNATIVES_RESULTS_2026-10-07.md)·요약/모델별 이력 갱신. 이번 확정{calls}회·불확실{possible}회, 누적최대{maximum}회/관리375회 잔여{remaining}회. 기존240회/원장·source/제품/사용자 변경 보존. 실행{elapsed:.3f}초·{processes}개 process 정리. 모델/양자화/권리·호환 실패를 구분한다.
- 후속 작업: 짧은 규칙 범위에서는 모델 없는 처리도 검토하고 복잡한 문장/관계의 LLM 필요 범위를 추가 확인한다. 최종 선정·제품8-3 이후·전체 M/T·실제 자료/보고 문장·7-6·커밋/푸시/배포는 자동 진행하지 않는다. 추가 검증은 별도 범위·예산을 정한다. 자동 진단 또는 조작 지시를 제공하지 않는다.

---

'''
    write(p,t.replace("## 새 결정 작성 양식",decision+"## 새 결정 작성 양식",1))
    note=f'최신8-2 [규칙 분리·대안 비교](./docs/phase-08-llm-interpretation/RULES_AND_ALTERNATIVES_RESULTS_2026-10-07.md)를 완료했습니다. {scores}. 새{calls}회·누적최대{maximum}회/관리375회 잔여{remaining}회이며 모델 없는 규칙 대조군8/8을 별도로 보고했습니다. 최종 선정·제품 연결은 보류입니다.'
    p=REPO/"README.md";t=p.read_text(encoding="utf-8");head,tail=t.split("\n",1);write(p,head+"\n\n"+note+"\n"+tail)
    for p,relative in [(DOC/"README.md","./"),(REPO/"docs/README.md","./phase-08-llm-interpretation/"),(REPO/"tools/llm_comparison/README.md","../../docs/phase-08-llm-interpretation/")]:
        t=p.read_text(encoding="utf-8");head,tail=t.split("\n",1)
        entry=f'최신 [규칙 분리·조건부 대안 비교]({relative}RULES_AND_ALTERNATIVES_RESULTS_2026-10-07.md)와 [사전 기준]({relative}RULES_AND_ALTERNATIVES_PROTOCOL_2026-10-07.md)을 따릅니다. 새{calls}회·누적최대{maximum}회/관리375회 잔여{remaining}회, 규칙 대조군8/8·제품 미구현·최종 선정 보류입니다. 아래 이전 시험은 당시의 이력입니다.'
        if p==DOC/"README.md":
            tail="\n".join("- 현재 상태: **마지막 규칙 분리·조건부 대안 비교 완료·최종 선정 보류·제품 미구현**" if line.startswith("- 현재 상태:") else line for line in tail.splitlines())
        write(p,head+"\n\n"+entry+"\n"+tail)
    p=REPO/"docs/PHASE_PLAN.md";t=p.read_text(encoding="utf-8");lines=t.splitlines()
    for i,line in enumerate(lines):
        if line.startswith("| 8-2 | 모델·제공자"):
            cells=line.split("|")
            cells[-2]=f' 마지막 규칙 분리·조건부 대안 비교 완료. 새{calls}회·누적최대{maximum}회/관리375회 잔여{remaining}회·규칙 대조군8/8·최종 선정 보류 '
            lines[i]="|".join(cells)
    write(p,"\n".join(lines))
    print(json.dumps({"updated_status_indexes":7,"decision":"D-055","new_calls":calls,"cumulative_max":maximum}))
if __name__=="__main__":main()
