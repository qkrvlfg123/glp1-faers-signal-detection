"""음성 대조를 고친다 (SPEC_대조).

    python src/build_controls.py [--offline]

산출: results/negative_controls.json

1~6단계는 음성 대조 두 개를 "약리학적 관련 없음" 이라고만 적고 썼다. 여기서 그 전제를
자료로 시험한다. 두 가지를 본다.

* **약점 A** — 같은 성분이 당뇨용·비만용으로 다른 상품명으로 팔린다. 성분으로 세면
  두 집단이 한 덩어리가 된다. 상품명으로 쪼개 교통사고·저혈당을 견준다.
* **약점 B** — 한 약의 음성 대조가 전부 같은 방향으로 쏠린다. 그러면 1.0 을 기준으로
  읽는 것이 틀린다. 그 약의 **바탕값**으로 쓴다.

**1단계의 ROR 값을 고치지 않는다.** 읽는 법을 고친다.
"""
from __future__ import annotations

import argparse
import json
import statistics
import sys
from pathlib import Path

for _s in (sys.stdout, sys.stderr):
    try:
        _s.reconfigure(encoding="utf-8")
    except Exception:
        pass

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

import config as C                                         # noqa: E402
import disproportionality as D                             # noqa: E402
from openfda_client import OpenFDAClient                   # noqa: E402

OUT = ROOT / "results" / "negative_controls.json"
SIGNALS = ROOT / "results" / "signals.csv"

PRODUCT_FIELD = "patient.drug.medicinalproduct.exact"

# SPEC_대조 2.2 — 계산 전에 정한 값이다
MIN_EVENT_TOTAL = 2000
MIN_CELL_A = 3

# SPEC_대조 2.1 — 빼는 경로. 대조마다 어느 줄에도 걸리지 않는 것을 적어 둔다
PATHWAYS = {
    "저혈당·의식 저하": "당뇨 적응증에서 저혈당이 판단·운전을 해칠 수 있다",
    "구토·역류": "GLP-1 의 구토가 치아를 침식시킬 수 있다",
    "체중 변화": "체중이 줄거나 늘면 같이 움직인다",
    "안과": "이 계열에 시신경 쪽 신호가 따로 있다",
    "위장관·대사·췌담도·갑상선·신장": "이 계열의 알려진 경로다",
    "정신과": "자살 생각 논란이 따로 있다",
}

# 쓸 대조 후보. `excluded_by` 가 있으면 기준에서 걸린 것이고, 바탕에 넣지 않는다
CANDIDATES = [
    {"pt": "SINUSITIS", "ko": "부비동염"},
    {"pt": "NASOPHARYNGITIS", "ko": "비인두염"},
    {"pt": "INFLUENZA", "ko": "인플루엔자"},
    {"pt": "OTITIS MEDIA", "ko": "중이염"},
    {"pt": "ACNE", "ko": "여드름"},
    {"pt": "EAR PAIN", "ko": "귀 통증"},
    {"pt": "SNEEZING", "ko": "재채기"},
    {"pt": "NASAL CONGESTION", "ko": "코막힘"},
    {"pt": "INGROWING NAIL", "ko": "내성 발톱"},
    {"pt": "SUNBURN", "ko": "일광화상"},
    {"pt": "SEASONAL ALLERGY", "ko": "계절성 알레르기"},
    {"pt": "ONYCHOMYCOSIS", "ko": "손발톱 진균증"},
    # 아래 둘은 1~6단계가 쓰던 것이다. 기준에서 걸리지만 **지우지 않는다** —
    # 빼면 무엇이 달라지는지 보이지 않는다 (SPEC_대조 5)
    {"pt": "ROAD TRAFFIC ACCIDENT", "ko": "교통사고",
     "excluded_by": "저혈당·의식 저하",
     "note": "1~6단계의 음성 대조. 외상이므로 저혈당 경로에 걸린다"},
    {"pt": "TOOTH FRACTURE", "ko": "치아 파절",
     "excluded_by": "구토·역류",
     "note": "1~6단계의 음성 대조. 구토가 치아를 침식시키는 경로에 걸린다"},
    # 경로가 실제로 있는지 보려고 일부러 넣는 것이다. 바탕에 넣지 않는다
    {"pt": "FALL", "ko": "낙상", "excluded_by": "저혈당·의식 저하",
     "note": "외상 경로가 실제로 있는지 보려고 넣었다"},
    {"pt": "WRIST FRACTURE", "ko": "손목 골절", "excluded_by": "저혈당·의식 저하",
     "note": "외상 경로가 실제로 있는지 보려고 넣었다"},
]

# SPEC_대조 3.1 — 상품명과 적응증. 성분으로 세면 한 덩어리가 되는 것을 쪼갠다
BRANDS = [
    {"product": "OZEMPIC", "ko": "오젬픽", "substance": "SEMAGLUTIDE",
     "indication": "당뇨"},
    {"product": "RYBELSUS", "ko": "리벨서스", "substance": "SEMAGLUTIDE",
     "indication": "당뇨"},
    {"product": "WEGOVY", "ko": "위고비", "substance": "SEMAGLUTIDE",
     "indication": "비만"},
    {"product": "MOUNJARO", "ko": "마운자로", "substance": "TIRZEPATIDE",
     "indication": "당뇨"},
    {"product": "ZEPBOUND", "ko": "젭바운드", "substance": "TIRZEPATIDE",
     "indication": "비만"},
    {"product": "TRULICITY", "ko": "트루리시티", "substance": "DULAGLUTIDE",
     "indication": "당뇨"},
    {"product": "VICTOZA", "ko": "빅토자", "substance": "LIRAGLUTIDE",
     "indication": "당뇨"},
    {"product": "SAXENDA", "ko": "삭센다", "substance": "LIRAGLUTIDE",
     "indication": "비만"},
]
BRAND_EVENTS = [
    {"pt": "ROAD TRAFFIC ACCIDENT", "ko": "교통사고"},
    {"pt": "HYPOGLYCAEMIA", "ko": "저혈당"},
    {"pt": "TOOTH FRACTURE", "ko": "치아 파절"},
]

# 바탕과 견줄 관심 결과
FOCUS = "alopecia"
FOCUS_PT = "ALOPECIA"


def q(*parts: str) -> str:
    return " AND ".join(f"({p})" for p in parts if p)


def drug_q(substance: str) -> str:
    return f'{C.DRUG_FIELD}:"{substance}"'


def rx_q(pt: str) -> str:
    return f'{C.REACTION_FIELD}:"{pt}"'


def prod_q(product: str) -> str:
    return f'{PRODUCT_FIELD}:"{product}"'


def ror_of(a: int, n_drug: int, n_event: int, n_total: int) -> dict:
    cells = D.cells_from_totals(a, n_drug, n_event, n_total)
    return D.evaluate(*cells)


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--offline", action="store_true",
                    help="캐시에 있는 질의만 쓴다. CI 에서 이것을 쓴다")
    args = ap.parse_args()
    cl = OpenFDAClient(ROOT / "data" / "cache", offline=args.offline)

    n_total = cl.count("receivedate:[19000101 TO 20991231]")
    n_drug = {d["key"]: cl.count(drug_q(d["substance"])) for d in C.DRUGS}
    sub_of = {d["key"]: d["substance"] for d in C.DRUGS}
    ko_of = {d["key"]: d["label_ko"] for d in C.DRUGS}
    keys = [d["key"] for d in C.DRUGS]

    # ---------------------------------------------------------- 대조 후보
    print("## 음성 대조 후보 — 기준을 통과하는지")
    controls = []
    for cand in CANDIDATES:
        pt = cand["pt"]
        n_event = cl.count(rx_q(pt))
        rec = dict(cand)
        rec["n_event"] = n_event
        rec["rows"] = {}
        fails = []
        if n_event < MIN_EVENT_TOTAL:
            fails.append(f"전체 {n_event:,} < {MIN_EVENT_TOTAL:,}")
        for k in keys:
            a = cl.count(q(drug_q(sub_of[k]), rx_q(pt)))
            res = ror_of(a, n_drug[k], n_event, n_total)
            rec["rows"][k] = {"a": a, "ror": res["ror"],
                              "lower": res["ror_lower"], "upper": res["ror_upper"],
                              "status": res["status"]}
            if a < MIN_CELL_A:
                fails.append(f"{ko_of[k]} a={a} < {MIN_CELL_A}")
        rec["fails_size"] = fails
        # 바탕에 넣는 것은 경로에도 안 걸리고 크기 기준도 넘은 것뿐이다
        rec["in_baseline"] = not cand.get("excluded_by") and not fails
        controls.append(rec)
        mark = "[바탕]" if rec["in_baseline"] else "[제외]"
        why = cand.get("excluded_by") or (fails[0] if fails else "")
        print(f"  {mark} {cand['ko']:<12} 전체 {n_event:>8,}  " +
              " ".join(f"{ko_of[k][:2]} {rec['rows'][k]['ror']:>5.2f}" for k in keys) +
              (f"   <- {why}" if why else ""))

    base_list = [c for c in controls if c["in_baseline"]]
    if len(base_list) < 3:
        print(f"[실패] 바탕에 넣을 대조가 {len(base_list)}개뿐이다.")
        return 1

    # ------------------------------------------------------------- 바탕값
    print()
    print("## 약마다의 바탕값 — 음성 대조가 흩어진 범위")
    baseline = {}
    for k in keys:
        vals = sorted(c["rows"][k]["ror"] for c in base_list)
        baseline[k] = {"n": len(vals), "median": statistics.median(vals),
                       "min": vals[0], "max": vals[-1], "values": vals}
        b = baseline[k]
        print(f"  {ko_of[k]:<10} 대조 {b['n']}개  중앙값 {b['median']:.2f}  "
              f"범위 {b['min']:.2f} ~ {b['max']:.2f}")

    # ------------------------------------------- 관심 결과를 바탕과 견준다
    print()
    print(f"## {FOCUS} 를 바탕과 견준다 (SPEC_대조 4)")
    n_focus = cl.count(rx_q(FOCUS_PT))
    focus = {}
    for k in keys:
        a = cl.count(q(drug_q(sub_of[k]), rx_q(FOCUS_PT)))
        res = ror_of(a, n_drug[k], n_focus, n_total)
        b = baseline[k]
        verdict = ("범위 밖 (위)" if res["ror"] > b["max"] else
                   "범위 밖 (아래)" if res["ror"] < b["min"] else "범위 안")
        focus[k] = {"a": a, "ror": res["ror"], "lower": res["ror_lower"],
                    "upper": res["ror_upper"], "status": res["status"],
                    "verdict": verdict,
                    "ratio_to_median": res["ror"] / b["median"]}
        print(f"  {ko_of[k]:<10} ROR {res['ror']:>5.2f}  "
              f"바탕 {b['min']:.2f}~{b['max']:.2f}  "
              f"중앙값 대비 {focus[k]['ratio_to_median']:>5.2f}배  -> {verdict}")

    # ------------------------------------- 견고성: 대조를 하나씩 빼 본다
    print()
    print("## 견고성 — 대조를 하나씩 빼도 판정이 그대로인지")
    robust = {}
    for k in keys:
        flips = []
        for drop in base_list:
            vals = sorted(c["rows"][k]["ror"] for c in base_list if c is not drop)
            r = focus[k]["ror"]
            v = ("범위 밖 (위)" if r > vals[-1] else
                 "범위 밖 (아래)" if r < vals[0] else "범위 안")
            if v != focus[k]["verdict"]:
                flips.append(drop["ko"])
        robust[k] = flips
        print(f"  {ko_of[k]:<10} " +
              ("판정이 그대로다" if not flips else f"뒤집는 대조: {flips}"))

    # ------------------------------------------- 약점 A: 상품명으로 쪼갠다
    print()
    print("## 약점 A — 같은 성분을 상품명으로 쪼갠다 (SPEC_대조 3.1)")
    brands = []
    ev_tot = {e["pt"]: cl.count(rx_q(e["pt"])) for e in BRAND_EVENTS}
    for br in BRANDS:
        nb = cl.count(prod_q(br["product"]))
        rec = dict(br)
        rec["n_reports"] = nb
        rec["events"] = {}
        for e in BRAND_EVENTS:
            a = cl.count(q(prod_q(br["product"]), rx_q(e["pt"])))
            res = ror_of(a, nb, ev_tot[e["pt"]], n_total)
            rec["events"][e["pt"]] = {"a": a, "ror": res["ror"],
                                      "lower": res["ror_lower"],
                                      "upper": res["ror_upper"]}
        brands.append(rec)
        print(f"  {br['ko']:<10}({br['indication']}) 신고 {nb:>8,}  " +
              "  ".join(f"{e['ko']} {rec['events'][e['pt']]['ror']:>5.2f}"
                        for e in BRAND_EVENTS))

    # 성분 안에서 당뇨 대 비만을 짝지어 본다
    pairs = []
    for d in C.DRUGS:
        sub = d["substance"]
        dm = [b for b in brands if b["substance"] == sub and b["indication"] == "당뇨"]
        ob = [b for b in brands if b["substance"] == sub and b["indication"] == "비만"]
        if not dm or not ob:
            pairs.append({"substance": sub, "label_ko": d["label_ko"],
                          "comparable": False,
                          "why": "비만 적응증 상품명이 없다" if not ob
                                 else "당뇨 적응증 상품명이 없다"})
            continue
        # 성분 안에서 가장 신고가 많은 상품명끼리 견준다
        a1 = max(dm, key=lambda x: x["n_reports"])
        a2 = max(ob, key=lambda x: x["n_reports"])
        rec = {"substance": sub, "label_ko": d["label_ko"], "comparable": True,
               "diabetes": a1["ko"], "obesity": a2["ko"]}
        for e in BRAND_EVENTS:
            r1 = a1["events"][e["pt"]]["ror"]
            r2 = a2["events"][e["pt"]]["ror"]
            rec[e["pt"]] = {"diabetes": r1, "obesity": r2,
                            "as_predicted": r1 > r2}
        pairs.append(rec)
    print()
    print("  성분 안에서 당뇨 대 비만 (가설: 당뇨가 높다)")
    for p in pairs:
        if not p["comparable"]:
            print(f"    {p['label_ko']:<10} 짝을 지을 수 없다 — {p['why']}")
            continue
        t = p["ROAD TRAFFIC ACCIDENT"]
        h = p["HYPOGLYCAEMIA"]
        print(f"    {p['label_ko']:<10} 교통사고 {p['diabetes']} {t['diabetes']:.2f} vs "
              f"{p['obesity']} {t['obesity']:.2f} "
              f"{'[가설대로]' if t['as_predicted'] else '[반대]'}   "
              f"저혈당 {h['diabetes']:.2f} vs {h['obesity']:.2f} "
              f"{'[가설대로]' if h['as_predicted'] else '[반대]'}")

    out = {
        "rule": {
            "min_event_total": MIN_EVENT_TOTAL,
            "min_cell_a": MIN_CELL_A,
            "pathways_excluded": PATHWAYS,
            "product_field": PRODUCT_FIELD,
            "why_not_brand_name": "patient.drug.openfda.brand_name.exact 는 신고에 적힌 "
                                  "병용약까지 센다. 세마글루타이드 신고를 그 field 로 "
                                  "세면 메트포르민과 아스피린이 상위에 올라온다. "
                                  "지표 약을 가리는 데 쓸 수 없다.",
            "verdict_by": "범위 (중앙값 하나로 나누면 이상치에 흔들린다)",
        },
        "n_total": n_total,
        "n_drug": n_drug,
        "controls": controls,
        "baseline": baseline,
        "focus": {"outcome": FOCUS, "pt": FOCUS_PT, "n_event": n_focus,
                  "rows": focus},
        "robustness": robust,
        "brands": brands,
        "indication_pairs": pairs,
    }
    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text(json.dumps(out, ensure_ascii=False, indent=1, sort_keys=True) + "\n",
                   encoding="utf-8", newline="\n")
    print()
    print(f"  바탕에 넣은 대조 {len(base_list)}개, 제외 {len(controls) - len(base_list)}개")
    print(f"  → {OUT.relative_to(ROOT)}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
