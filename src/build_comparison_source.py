"""네 약물 비교를 `data/sources/drug_comparison.json` 으로 만듭니다.

    python src/build_comparison_source.py

**비교군을 쓰는 이유.** 한 약물의 ROR 하나로는 그 약이 그 부작용을 일으키는지에 답할 수
없습니다. 보고 행태, 출시 시기, 적응증이 다 섞여 있습니다. 그런데 **같은 계열 네 약물을
나란히 놓으면 질문을 바꿀 수 있습니다**: "이 신호가 약마다 어떻게 다른가, 그 차이가 기전이
예측하는 방향인가".

**예측이 먼저 있었습니다.** 탈모의 기전은 **휴지기 탈모**입니다. 칼로리가 크게 모자라면 성장기
모발이 휴지기로 넘어가 두세 달 뒤 한꺼번에 빠집니다. 그 기전이 맞다면 **체중이 더 많이
빠지는 약에서 탈모가 더 자주 보고되어야 합니다.** 이 파일은 그 예측을 적고, 계산 결과와
맞춰 봅니다. 기전을 쓸 때 이미 적어 둔 예측이라 사후에 고른 것이 아닙니다.

**반대 방향도 봅니다.** 터제파타이드는 가장 최근에 나온 약이라 "신약이라 보고가 몰린다"
(notoriety bias) 로 설명될 수 있습니다. 그 설명이 맞다면 **모든 결과에서** 높아야 합니다. 그래서
17개 결과 전부를 비교해 몇 개가 어느 방향인지 셉니다. 이 반대 시험이 없으면 순위 일치는
우연과 구별되지 않습니다.

**ROR 은 약물 간 크기 비교용 지표가 아닙니다.** 약마다 분모(전체 보고 건수)와 보고 행태가
달라 1.84 와 1.13 의 비(1.63배)를 효과 크기의 비로 읽을 수 없습니다. 이 파일은 **순위**만
씁니다.

`data/sources/` 의 다른 파일과 같은 규칙을 따릅니다. 수치마다 출처, 출처마다 한계,
계산 결과는 `results/signals.csv` 에서 **매번 다시 읽어** 적습니다.
"""
from __future__ import annotations

import csv
import json
import sys
from pathlib import Path

for _s in (sys.stdout, sys.stderr):
    try:
        _s.reconfigure(encoding="utf-8")
    except Exception:
        pass

ROOT = Path(__file__).resolve().parents[1]
SIGNALS = ROOT / "results" / "signals.csv"
OUT = ROOT / "data" / "sources" / "drug_comparison.json"

# 감량 폭이 큰 쪽부터. 이 순서가 기전이 예측하는 탈모 보고 순서입니다.
DRUGS = [
    {
        "key": "tirzepatide",
        "label_ko": "터제파타이드",
        "brands": "마운자로, 젭바운드",
        # 이 구별이 중요합니다. 저장소 이름이 'glp1' 이지만 이 약은 GLP-1 단독이 아닙니다.
        "pharm_class": "GIP 수용체 · GLP-1 수용체 **이중작용제**(dual agonist). "
                       "GIP 서열을 바탕으로 한 39개 아미노산 합성 펩타이드이고, C20 "
                       "지방이산을 붙여 알부민과 결합해 주 1회 투여가 된다.",
        "class_quote": "Tirzepatide is a GIP receptor and GLP-1 receptor agonist. It "
                       "contains a C20 fatty diacid that enables albumin binding and "
                       "prolongs the half-life. Tirzepatide selectively binds to and "
                       "activates both the GIP and GLP-1 receptors, the targets for "
                       "native GIP and GLP-1.",
        "class_source": "FDA Zepbound 허가사항 12.1 Mechanism of Action",
        "obesity_indication": True,
        "weight_loss": "−20.9% (72주, 15 mg)",
        "weight_loss_trial": "SURMOUNT-1",
        "citation": "Jastreboff AM, Aronne LJ, Ahmad NN, et al. Tirzepatide Once Weekly "
                    "for the Treatment of Obesity. N Engl J Med 2022;387(3):205-216.",
        "doi": "10.1056/NEJMoa2206038",
        "pmid": "35658024",
        "quote": "The mean percentage change in weight at week 72 was ... −20.9% (95% CI, "
                 "−21.8 to −19.9) with 15-mg doses and −3.1% (95% CI, −4.3 to −1.9) with "
                 "placebo (P<0.001 for all comparisons with placebo).",
        "limits": "N=2539, 이중맹검, 당뇨 없는 비만. 치료 의향(treatment-regimen) 추정량이다.",
    },
    {
        "key": "semaglutide",
        "label_ko": "세마글루타이드",
        "brands": "위고비, 오젬픽, 리벨서스",
        "pharm_class": "GLP-1 수용체 **단일작용제**(monoagonist). 아실화된 GLP-1 유사체다.",
        "obesity_indication": True,
        "weight_loss": "−14.9% (68주, 2.4 mg)",
        "weight_loss_trial": "STEP 1",
        "citation": "Wilding JPH, Batterham RL, Calanna S, et al. Once-Weekly Semaglutide "
                    "in Adults with Overweight or Obesity. N Engl J Med "
                    "2021;384(11):989-1002.",
        "doi": "10.1056/NEJMoa2032183",
        "pmid": "33567185",
        "quote": "The mean change in body weight from baseline to week 68 was −14.9% in "
                 "the semaglutide group as compared with −2.4% with placebo, for an "
                 "estimated treatment difference of −12.4 percentage points (95% CI, "
                 "−13.4 to −11.5; P<0.001).",
        "limits": "N=1961, 이중맹검. **추정량을 섞지 않아야 한다** — 같은 논문의 "
                  "trial-product 추정량은 −16.9% 다. 이 저장소는 1차 추정량 −14.9% 를 쓴다.",
    },
    {
        "key": "liraglutide",
        "label_ko": "리라글루타이드",
        "brands": "삭센다, 빅토자",
        "pharm_class": "GLP-1 수용체 단일작용제. 아실화된 GLP-1 유사체다.",
        "obesity_indication": True,
        "weight_loss": "−8.4 kg (56주, 3.0 mg)",
        "weight_loss_trial": "SCALE Obesity and Prediabetes",
        "citation": "Pi-Sunyer X, Astrup A, Fujioka K, et al. A Randomized, Controlled "
                    "Trial of 3.0 mg of Liraglutide in Weight Management. N Engl J Med "
                    "2015;373(1):11-22.",
        "doi": "10.1056/NEJMoa1411892",
        "pmid": "26132939",
        "quote": "At week 56, patients in the liraglutide group had lost a mean of "
                 "8.4±7.3 kg of body weight, and those in the placebo group had lost a "
                 "mean of 2.8±6.5 kg (a difference of −5.6 kg; 95% confidence interval, "
                 "−6.0 to −5.1; P<0.001, with last-observation-carried-forward "
                 "imputation).",
        "limits": "**퍼센트가 아니라 킬로그램으로 쓴다.** 이 시험의 1차 결과가 킬로그램으로 "
                  "보고됐고, 퍼센트는 결측 처리 방법에 따라 달라진다 — 논문 쪽은 −8.0%"
                  "(LOCF), FDA 삭센다 허가사항은 −7.4%(다중대입)다. 두 값 모두 원문을 "
                  "직접 확인하지 못해(논문 본문 접근 차단) **퍼센트는 인용하지 않는다.** "
                  "기준 체중 106.2 kg 로 나누면 약 8% 로 킬로그램 값과 맞는다.",
    },
    {
        "key": "dulaglutide",
        "label_ko": "둘라글루타이드",
        "brands": "트루리시티",
        "pharm_class": "GLP-1 수용체 단일작용제. GLP-1–Fc 융합 단백질(약 63 kDa)이다.",
        "obesity_indication": False,
        "weight_loss": "약 1~5 kg (당뇨 시험의 2차 결과)",
        "weight_loss_trial": "AWARD-11 등",
        "citation": "Frias JP, Bonora E, Nevarez Ruiz L, et al. Efficacy and Safety of "
                    "Dulaglutide 3.0 mg and 4.5 mg Versus Dulaglutide 1.5 mg in "
                    "Metformin-Treated Patients With Type 2 Diabetes (AWARD-11). "
                    "Diabetes Care 2021;44(3):765-773.",
        "doi": "10.2337/dc20-1473",
        "pmid": "33397768",
        "quote": "Dulaglutide 4.5 mg was superior to 1.5 mg for weight loss at 36 weeks "
                 "for both estimands (treatment regimen: −4.6 vs. −3.0 kg, ETD −1.6 kg, "
                 "P < 0.001; efficacy: −4.7 vs. −3.1 kg, ETD −1.6 kg, P < 0.001).",
        "limits": "**비만 적응증이 없다.** 미국 허가사항은 2형 당뇨병의 혈당 조절과 심혈관 "
                  "사건 위험 감소만 적응증으로 적고, 체중 관리는 어디에도 없다. 체중 변화는 "
                  "당뇨 시험의 **2차 결과**다. 그래서 집단도 다르다 — 이 약의 보고는 당뇨 "
                  "환자에서 나온다. 순위의 맨 아래에 두지만, 다른 셋과 같은 줄에 놓고 "
                  "크기를 견주지는 않는다.",
    },
]

HEAD_TO_HEAD = {
    "trial": "SURMOUNT-5",
    "what": "터제파타이드와 세마글루타이드를 **한 시험 안에서** 직접 비교한 유일한 공개 "
            "무작위 시험이다. 교차시험 비교의 약점이 이 한 쌍에서는 사라진다.",
    "result": "72주 체중 변화 **−20.2%**(95% CI −21.4~−19.1) 대 **−13.7%**"
              "(−14.9~−12.6), 차이 −6.5%p(−8.1~−4.9), P<0.001",
    "quote": "The least-squares mean percent change in weight at week 72 was −20.2% "
             "(95% confidence interval [CI], −21.4 to −19.1) with tirzepatide and −13.7% "
             "(95% CI, −14.9 to −12.6) with semaglutide (P<0.001).",
    "citation": "Aronne LJ, Horn DB, le Roux CW, et al. Tirzepatide as Compared with "
                "Semaglutide for the Treatment of Obesity. N Engl J Med "
                "2025;393(1):26-36.",
    "doi": "10.1056/NEJMoa2416394",
    "pmid": "40353578",
    "limits": "**공개표지다**(주사 장치에 상표가 있어 맹검이 안 된다). **이긴 약의 제조사가 "
              "후원했다.** 그리고 고정 용량 비교가 아니라 **최대 내성 용량**끼리의 비교다 — "
              "터제파타이드 10 또는 15 mg, 세마글루타이드 1.7 또는 2.4 mg. 그래서 "
              "'15 mg 대 2.4 mg' 이라고 적으면 틀린다. N=751, 당뇨 없는 비만, 72주.",
}

PREDICTION = {
    "outcome": "alopecia",
    "mechanism": "휴지기 탈모(telogen effluvium). 칼로리가 크게 모자라면 몸이 모발 기질에 "
                 "쓸 에너지를 줄이고, 성장기 모발이 휴지기로 넘어가 두세 달 뒤 한꺼번에 "
                 "빠진다.",
    "predicts": "체중이 더 많이 빠지는 약에서 탈모가 더 자주 보고된다.",
    "expected_order": ["tirzepatide", "semaglutide", "liraglutide", "dulaglutide"],
    "why_not_post_hoc": "이 예측은 기전을 적을 때 함께 적었고(`derived_harms.json` 의 "
                        "`loss_to_alopecia`), 계산 결과를 보고 순서를 고른 것이 아니다. "
                        "순서의 근거는 감량 폭이고, 감량 폭은 시험 결과다.",
}

LIMITS = [
    "**ROR 은 약물 간 크기 비교용 지표가 아니다.** 약마다 분모(전체 보고 건수)와 보고 "
    "행태가 달라, 1.84 와 1.13 의 비를 효과 크기의 비로 읽을 수 없다. 이 파일은 **순위**만 "
    "쓴다.",
    "**순위 일치는 인과가 아니다.** 기전이 예측한 방향과 맞는다는 것까지다. 자발적 보고 "
    "자료로는 발생률도 인과도 추정하지 않는다.",
    "**감량 폭의 출처가 한 시험이 아니다.** 터제파타이드와 세마글루타이드는 머리맞댄 "
    "시험(SURMOUNT-5)이 있지만, 리라글루타이드와 둘라글루타이드는 각각 다른 시험이다. "
    "기간(56~72주)·설계·추정량이 달라 숫자를 나란히 견주기는 어렵다. 순위만 쓴다.",
    "**둘라글루타이드는 집단이 다르다.** 비만 적응증이 없어 보고가 당뇨 환자에서 나온다. "
    "감량 폭이 작은 것과 집단이 다른 것이 섞여 있어, 맨 아래 순위의 해석이 하나로 "
    "좁혀지지 않는다.",
    "**터제파타이드는 GLP-1 단독이 아니다.** GIP/GLP-1 이중작용제다. 네 약을 'GLP-1 계열' "
    "로 묶어 부르면 부정확하다. 감량 폭이 큰 이유에 이중작용 자체가 관여할 수 있고, 그러면 "
    "'감량 폭' 과 '약의 기전' 이 갈라지지 않는다.",
    "**세마글루타이드와 리라글루타이드의 신뢰구간이 겹친다.** 인접 쌍 세 개 중 두 개만 "
    "분리된다. 네 약물의 순위가 단조롭다는 것과 인접 쌍이 모두 통계적으로 구별된다는 것은 "
    "다른 말이다.",
    "**탈모 보고는 중증도를 담지 않는다.** 되돌아왔는지, 얼마나 빠졌는지가 자발적 보고에 "
    "없다. 허가사항과 문헌은 대개 가역적이라고 적는다.",
]


def read_signals() -> list[dict]:
    with SIGNALS.open(encoding="utf-8") as f:
        return list(csv.DictReader(f))


def compute(rows: list[dict]) -> dict:
    """계산 결과는 적어 두지 않고 매번 다시 읽는다. 손으로 옮기면 거기서 틀린다."""
    keys = [d["key"] for d in DRUGS]
    out: dict = {"analyses": {}}

    for an in ("primary", "recent", "nonglp1_background"):
        per = {}
        for r in rows:
            if r["analysis"] == an and r["outcome"] == PREDICTION["outcome"]:
                per[r["drug"]] = {
                    "cases": int(r["a"]),
                    "ror": round(float(r["ror"]), 2),
                    "ci": [round(float(r["ror_lower"]), 2), round(float(r["ror_upper"]), 2)],
                    "status": r["status"],
                }
        observed = sorted(per, key=lambda k: -per[k]["ror"])
        pairs = []
        for a, b in zip(keys, keys[1:]):
            la, ua = per[a]["ci"]
            lb, ub = per[b]["ci"]
            pairs.append({"쌍": [a, b], "겹침": not (la > ub or lb > ua)})
        per_drug_order = [k for k in observed]
        out["analyses"][an] = {
            "per_drug": per,
            "observed_order": per_drug_order,
            "matches_prediction": per_drug_order == PREDICTION["expected_order"],
            "adjacent_pairs": pairs,
            "separated": sum(1 for p in pairs if not p["겹침"]),
        }

    # 반대 방향 시험: 신약 효과라면 모든 결과에서 높아야 합니다.
    ror = {}
    for r in rows:
        if r["analysis"] == "primary":
            ror.setdefault(r["outcome"], {})[r["drug"]] = float(r["ror"])
    higher = sorted(o for o, v in ror.items()
                    if "tirzepatide" in v and "semaglutide" in v
                    and v["tirzepatide"] > v["semaglutide"])
    out["reverse_test"] = {
        "question": "터제파타이드가 가장 최근 약이라 보고가 몰린 것인가 하는 것",
        "if_true": "그렇다면 **모든 결과에서** 세마글루타이드보다 높아야 한다.",
        "outcomes_compared": len(ror),
        "tirzepatide_higher_in": higher,
        "verdict": ("신약 효과로 설명되지 않는다. "
                    f"{len(ror)}개 결과 중 {len(higher)}개에서만 높고, "
                    "그 하나가 기전이 높을 것이라고 예측한 결과다."
                    if higher == [PREDICTION["outcome"]]
                    else "결과가 달라졌다. 다시 봐야 한다."),
    }
    return out


def main() -> int:
    if not SIGNALS.exists():
        print(f"[실패] {SIGNALS} 가 없다. 먼저 src/analyze.py 를 돌려야 한다.")
        return 1
    rows = read_signals()
    computed = compute(rows)

    bad: list[str] = []

    # 수치마다 출처가 달려 있어야 합니다.
    for d in DRUGS:
        for field in ("citation", "doi", "quote", "limits"):
            if not d.get(field):
                bad.append(f"{d['key']} 에 {field} 가 없다")
    for field in ("citation", "doi", "quote", "limits"):
        if not HEAD_TO_HEAD.get(field):
            bad.append(f"머리맞댄 시험에 {field} 가 없다")

    # 터제파타이드의 분류가 이중작용제로 적혀 있어야 합니다. 'GLP-1 계열' 로만 적으면 틀립니다.
    tz = next(d for d in DRUGS if d["key"] == "tirzepatide")
    if "이중작용제" not in tz["pharm_class"] or "GIP" not in tz["pharm_class"]:
        bad.append("터제파타이드를 GIP/GLP-1 이중작용제로 적지 않았다")

    # 예측 순서에 네 약물이 모두, 한 번씩 있어야 합니다.
    if sorted(PREDICTION["expected_order"]) != sorted(d["key"] for d in DRUGS):
        bad.append("예측 순서와 약물 목록이 다르다")

    # 비만 적응증이 없는 약은 그렇다고 적혀 있어야 합니다.
    du = next(d for d in DRUGS if d["key"] == "dulaglutide")
    if du["obesity_indication"] or "비만 적응증이 없다" not in du["limits"]:
        bad.append("둘라글루타이드의 적응증 없음이 적혀 있지 않다")

    # 겹치는 쌍이 있으면 한계에 그 말이 있어야 합니다. 단조 순위를 '전부 구별됨' 으로 읽히지 않게.
    pri = computed["analyses"]["primary"]
    if pri["separated"] < len(pri["adjacent_pairs"]):
        if not any("신뢰구간이 겹친다" in L for L in LIMITS):
            bad.append("겹치는 인접 쌍이 있는데 한계에 그 말이 없다")

    if bad:
        for line in bad:
            print(f"  [실패] {line}")
        return 1

    doc = {
        "what": "같은 계열 네 약물을 나란히 놓고, 탈모 기전이 예측한 순서와 맞는지 본다.",
        "why": "한 약물의 ROR 하나로는 보고 행태·출시 시기·적응증을 가려낼 수 없다. "
               "비교군을 두면 '이 차이가 기전이 예측하는 방향인가' 로 질문을 바꿀 수 있다.",
        "drugs": DRUGS,
        "head_to_head": HEAD_TO_HEAD,
        "prediction": PREDICTION,
        "computed": computed,
        "limits": LIMITS,
        "source_of_computed": "results/signals.csv (매번 다시 읽는다)",
    }
    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text(json.dumps(doc, ensure_ascii=False, indent=2) + "\n",
                   encoding="utf-8", newline="\n")

    print(f"## {OUT.relative_to(ROOT)}")
    print(f"  약물 {len(DRUGS)}개, 머리맞댄 시험 1건, 한계 {len(LIMITS)}개")
    print(f"  분류: 터제파타이드는 GIP/GLP-1 이중작용제 (나머지 셋은 단일작용제)")
    print()
    print("  기전의 예측: 감량 폭이 큰 약에서 탈모가 더 자주 보고된다")
    for an, v in computed["analyses"].items():
        mark = "맞는다" if v["matches_prediction"] else "**어긋난다**"
        line = " > ".join(f"{k} {v['per_drug'][k]['ror']}" for k in v["observed_order"])
        print(f"    [{an:20}] {mark} — {line}")
        print(f"    {'':24} 인접 쌍 {v['separated']}/{len(v['adjacent_pairs'])} 분리")
    rt = computed["reverse_test"]
    print()
    print(f"  반대 방향: {rt['outcomes_compared']}개 결과 중 터제파타이드가 더 높은 것 "
          f"{len(rt['tirzepatide_higher_in'])}개 {rt['tirzepatide_higher_in']}")
    print(f"    → {rt['verdict']}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
