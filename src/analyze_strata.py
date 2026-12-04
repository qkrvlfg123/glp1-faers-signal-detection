"""시기 층화 보정. `results/strata_counts.json` 에서 Mantel-Haenszel 합산값을 낸다.

    python src/analyze_strata.py        # 네트워크를 쓰지 않는다

하는 일 (`SPEC_민감도.md`)
    1. 층마다 2×2 를 뺄셈으로 만든다 (a, b, c, d)
    2. 층별 교차비를 Mantel-Haenszel 로 합산하고 RBG 구간을 붙인다
    3. Breslow-Day 로 층간 동질성을 본다
    4. 1단계의 primary·recent ROR 과 비교한다
    5. C1~C5 성공 기준을 판정한다

산출
    results/strata_mh.json      합산값·구간·동질성·층별 교차비
    results/strata_mh.csv       같은 내용의 표
    results/strata_summary.json C1~C5 판정

종료코드는 항상 0 이다. 기준 미달도 결과이므로 파일에 적고 화면에 띄운다.
"""
from __future__ import annotations

import csv
import json
import math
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

import config as C                  # noqa: E402
import mantel_haenszel as MH        # noqa: E402
from disproportionality import cells_from_totals     # noqa: E402

IN_COUNTS = ROOT / "results" / "strata_counts.json"
IN_SIGNALS = ROOT / "results" / "signals.csv"
OUT_JSON = ROOT / "results" / "strata_mh.json"
OUT_CSV = ROOT / "results" / "strata_mh.csv"
OUT_SUM = ROOT / "results" / "strata_summary.json"


def load_signals() -> dict:
    """1단계 결과. (analysis, drug, outcome) -> 행."""
    with open(IN_SIGNALS, encoding="utf-8", newline="") as fh:
        return {(r["analysis"], r["drug"], r["outcome"]): r for r in csv.DictReader(fh)}


def cells_for(block: dict, drug: str, outcome: str) -> tuple[int, int, int, int]:
    c = block["counts"]
    return cells_from_totals(n_drug_event=c[f"DE:{drug}:{outcome}"],
                             n_drug=c[f"D:{drug}"],
                             n_event=c[f"E:{outcome}"],
                             n_total=c["N"])


def kind_of(outcome: str) -> str:
    for o in C.ALL_OUTCOMES:
        if o["group"] == outcome:
            return o.get("category", "study") if o["group"] not in \
                {x["group"] for x in C.CONTROLS} else o.get("control", "control")
    return "study"


def control_kind(outcome: str) -> str:
    """대조 항목인지, 양성인지 음성인지. config.CONTROLS 의 정의를 그대로 쓴다."""
    for o in C.CONTROLS:
        if o["group"] == outcome:
            return o["expect"] if "expect" in o else o.get("category", "control")
    return "study"


def main() -> int:
    counts = json.loads(IN_COUNTS.read_text(encoding="utf-8"))
    signals = load_signals()
    rows = []

    for d in C.DRUGS:
        for o in C.ALL_OUTCOMES:
            cells, per_stratum = [], []
            for st in C.STRATA:
                block = counts["analyses"][st["key"]]
                t = cells_for(block, d["key"], o["group"])
                cells.append(t)
                a, b, c_, dd = t
                or_i = (a * dd / (b * c_)) if (b and c_) else None
                per_stratum.append({
                    "stratum": st["key"], "label": st["label"],
                    "a": a, "b": b, "c": c_, "d": dd,
                    "or": or_i, "informative": MH.informative(*t)})
            r = MH.evaluate(cells, min_cases=C.MIN_CASES,
                            lower_cut=C.ROR_LOWER_CUT)
            prim = signals[("primary", d["key"], o["group"])]
            rec = signals[("recent", d["key"], o["group"])]
            rows.append({
                "drug": d["key"], "drug_label": d["label_ko"],
                "outcome": o["group"], "kind": prim["kind"],
                "a_strata_sum": r["a_total"], "a_primary": int(prim["a"]),
                "or_mh": r["or_mh"], "mh_lower": r["lower"], "mh_upper": r["upper"],
                "ror_primary": float(prim["ror"]) if prim["ror"] else None,
                "ror_recent": float(rec["ror"]) if rec["ror"] else None,
                "status_mh": r["status"], "status_primary": prim["status"],
                "bd_chi2": r["bd_chi2"], "bd_p": r["bd_p"],
                "heterogeneous": r["heterogeneous"],
                "n_strata_used": r["n_strata_used"], "dropped_strata": r["dropped"],
                "per_stratum": per_stratum,
            })

    # ---- C1~C5 판정 (SPEC_민감도.md 4절)
    neg = [r for r in rows if r["kind"] == "negative"]
    pos = [r for r in rows if r["kind"] == "positive"]
    study = [r for r in rows if r["kind"] == "study"]

    def ratio(r, key):
        if r["ror_primary"] and r[key]:
            return r[key] / r["ror_primary"]
        return None

    neg_mh_ratios = [x for x in (ratio(r, "or_mh") for r in neg) if x]
    neg_rec_ratios = [x for x in (ratio(r, "ror_recent") for r in neg) if x]
    med_mh = statistics.median(neg_mh_ratios) if neg_mh_ratios else None
    med_rec = statistics.median(neg_rec_ratios) if neg_rec_ratios else None

    c1 = all(r["status_mh"] != "signal" for r in neg)
    c2 = bool(med_mh is not None and 0.90 <= med_mh <= 1.10)
    c3 = bool(med_rec is not None and med_rec > 1.10)
    c4 = all(r["status_mh"] == "signal" for r in pos)
    mismatch = [r for r in rows if r["a_strata_sum"] != r["a_primary"]]
    c5 = not mismatch

    summary = {
        "faers_last_updated": counts["metadata"]["faers_last_updated"],
        "n_strata": len(C.STRATA),
        "n_cells": len(rows),
        "n_study_cells": len(study),
        "n_signal_mh": sum(1 for r in study if r["status_mh"] == "signal"),
        "n_signal_primary": sum(1 for r in study if r["status_primary"] == "signal"),
        "n_heterogeneous": sum(1 for r in study if r["heterogeneous"]),
        "neg_control_median_ratio_mh_vs_primary": med_mh,
        "neg_control_median_ratio_recent_vs_primary": med_rec,
        "criteria": {
            "C1_neg_controls_no_signal_mh": {"ok": c1, "기준": "음성 대조 8칸 모두 신호 아님"},
            "C2_neg_control_shift_within_10pct": {
                "ok": c2, "value": med_mh, "기준": "0.90 ~ 1.10"},
            "C3_recent_shift_exceeds_10pct": {
                "ok": c3, "value": med_rec, "기준": "> 1.10 (보정 전에는 흔들렸다)"},
            "C4_pos_controls_signal_mh": {"ok": c4, "기준": "양성 대조 4칸 모두 신호"},
            "C5_strata_sum_equals_primary": {
                "ok": c5, "n_mismatch": len(mismatch),
                "기준": "층 합계 a = 1단계 a",
                "mismatch": [{"drug": r["drug"], "outcome": r["outcome"],
                              "strata_sum": r["a_strata_sum"], "primary": r["a_primary"]}
                             for r in mismatch[:10]]},
        },
    }
    summary["all_criteria_passed"] = all(v["ok"] for v in summary["criteria"].values())

    OUT_JSON.write_text(json.dumps({"metadata": counts["metadata"], "rows": rows},
                                   ensure_ascii=False, indent=1, sort_keys=True) + "\n",
                        encoding="utf-8", newline="\n")
    OUT_SUM.write_text(json.dumps(summary, ensure_ascii=False, indent=1, sort_keys=True) + "\n",
                       encoding="utf-8", newline="\n")
    cols = ["drug", "outcome", "kind", "a_strata_sum", "a_primary", "or_mh",
            "mh_lower", "mh_upper", "ror_primary", "ror_recent", "status_mh",
            "status_primary", "bd_chi2", "bd_p", "heterogeneous", "n_strata_used"]
    with open(OUT_CSV, "w", encoding="utf-8", newline="") as fh:
        w = csv.writer(fh, lineterminator="\n")
        w.writerow(cols)
        for r in rows:
            w.writerow([("" if r[k] is None else r[k]) for k in cols])

    print(f"층 {len(C.STRATA)}개 · 칸 {len(rows)}개 (연구 {len(study)}, 대조 {len(pos) + len(neg)})")
    print(f"\n## 성공 기준 (SPEC_민감도.md 4절)")
    for name, v in summary["criteria"].items():
        val = f"  {v['value']:.4f}" if v.get("value") is not None else ""
        extra = f"  불일치 {v['n_mismatch']}칸" if "n_mismatch" in v else ""
        print(f"  [{'통과' if v['ok'] else '미달'}] {name:40s}{val}{extra}   {v['기준']}")
    print(f"\n음성 대조 중앙 변동  MH {med_mh if med_mh is None else round(med_mh, 3)}"
          f"  ·  recent {med_rec if med_rec is None else round(med_rec, 3)}")
    print(f"신호 수  primary {summary['n_signal_primary']}  ->  MH {summary['n_signal_mh']}"
          f"   (층간 불균질 {summary['n_heterogeneous']}칸)")
    print(f"\n{OUT_JSON.relative_to(ROOT)} / {OUT_CSV.relative_to(ROOT)} / "
          f"{OUT_SUM.relative_to(ROOT)} 작성")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
