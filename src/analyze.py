"""results/counts.json 의 건수로 2x2 표를 만들고 ROR / PRR / IC 를 계산합니다.

    python src/analyze.py

네트워크를 쓰지 않습니다. 입력은 results/counts.json 하나입니다.

산출
    results/signals.json              모든 분석 x 약물 x 이상반응군의 칸과 지표 전체
    results/signals.csv               같은 내용의 평면 표(그림·표 작성용)
    results/summary.json              README 에 싣는 집계값
    results/sensitivity_changes.csv   주 분석과 민감도 분석의 판정이 달라진 조합
    results/metadata.json             수집·실행 메타와 계산 검산 결과

검산
    표준 라이브러리로 구현한 카이제곱 p 값을 scipy 와 맞춰 봅니다.
    scipy 가 없으면 건너뛰고 그 사실을 metadata 에 남깁니다.
"""
from __future__ import annotations

import csv
import json
import platform
import statistics
import sys
from pathlib import Path

sys.stdout.reconfigure(encoding="utf-8")
sys.path.insert(0, str(Path(__file__).resolve().parent))

import config as C
import disproportionality as DA

ROOT = Path(__file__).resolve().parents[1]
RESULTS = ROOT / "results"
COUNTS_PATH = RESULTS / "counts.json"

CSV_COLUMNS = [
    "analysis", "drug", "drug_label", "outcome", "outcome_label", "category", "kind",
    "a", "b", "c", "d", "n_total", "expected_a", "obs_exp_ratio",
    "ror", "ror_lower", "ror_upper", "prr", "prr_lower", "prr_upper",
    "chi2", "chi2_p", "ic", "ic_lower", "ic_upper",
    "enough_cases", "signal_ror", "signal_prr", "signal_ic",
    "signal_all3", "n_metrics_positive", "status",
]


# --------------------------------------------------------------------------- 2x2 만들기

def cells_for(analysis: str, counts: dict, drug_key: str, group: str) -> tuple:
    """분석 종류별 2x2 칸. 어디서 온 수인지 한눈에 보이게 분석별로 따로 쓴다."""
    if analysis in ("primary", "recent"):
        c = counts[analysis]["counts"]
        return DA.cells_from_totals(
            n_drug_event=c[f"DE:{drug_key}:{group}"],
            n_drug=c[f"D:{drug_key}"],
            n_event=c[f"E:{group}"],
            n_total=c["N"])

    if analysis == "nonglp1_background":
        # 위 행은 primary 와 같고, 아래 행은 GLP-1 4종이 없는 신고만으로 다시 만듭니다.
        p = counts["primary"]["counts"]
        g = counts["nonglp1_background"]["counts"]
        a = p[f"DE:{drug_key}:{group}"]
        b = p[f"D:{drug_key}"] - a
        c_ = g[f"E_noglp1:{group}"]
        d_ = g["N_noglp1"] - c_
        if min(a, b, c_, d_) < 0:
            raise DA.CellError(f"음수 칸: {analysis}/{drug_key}/{group}")
        return a, b, c_, d_

    raise KeyError(analysis)


# --------------------------------------------------------------------------- 본체

def run() -> dict:
    payload = json.loads(COUNTS_PATH.read_text(encoding="utf-8"))
    counts = payload["analyses"]

    rows: list[dict] = []
    for analysis in C.ANALYSES:
        for d in C.DRUGS:
            for o in C.ALL_OUTCOMES:
                a, b, c, dd = cells_for(analysis, counts, d["key"], o["group"])
                res = DA.evaluate(a, b, c, dd,
                                  min_cases=C.MIN_CASES,
                                  ror_lower_cut=C.ROR_LOWER_CUT,
                                  prr_cut=C.PRR_CUT,
                                  chi2_cut=C.CHI2_CUT,
                                  ic025_cut=C.IC025_CUT)
                row = {
                    "analysis": analysis,
                    "drug": d["key"], "drug_label": d["label_ko"],
                    "outcome": o["group"], "outcome_label": o["label_ko"],
                    "category": o["category"], "kind": o.get("kind", "study"),
                    "pts": o["pts"], "origin": o["origin"],
                }
                row.update(res)
                rows.append(row)

    summary = build_summary(rows, payload)
    changes = sensitivity_changes(rows)
    verify = crosscheck_chi2(rows)
    return {"rows": rows, "summary": summary, "changes": changes,
            "verify": verify, "counts_metadata": payload["metadata"]}


def build_summary(rows: list[dict], payload: dict) -> dict:
    prim = [r for r in rows if r["analysis"] == "primary"]
    study = [r for r in prim if r["kind"] == "study"]
    pos = [r for r in prim if r["kind"] == "positive"]
    neg = [r for r in prim if r["kind"] == "negative"]

    by_drug = {}
    for d in C.DRUGS:
        sub = [r for r in study if r["drug"] == d["key"]]
        by_drug[d["key"]] = {
            "label_ko": d["label_ko"],
            "n_reports": sub[0]["a"] + sub[0]["b"],
            "n_outcomes_tested": len(sub),
            "n_signal_all3": sum(r["signal_all3"] for r in sub),
            "n_discordant": sum(r["status"] == "discordant" for r in sub),
            "n_insufficient": sum(r["status"] == "insufficient" for r in sub),
            "top_ror": sorted(
                [{"outcome": r["outcome"], "label": r["outcome_label"],
                  "a": r["a"], "ror": r["ror"], "ror_lower": r["ror_lower"]}
                 for r in sub if r["ror"] is not None],
                key=lambda x: -x["ror"])[:3],
        }

    by_outcome = {}
    for o in C.OUTCOMES:
        sub = [r for r in study if r["outcome"] == o["group"]]
        by_outcome[o["group"]] = {
            "label_ko": o["label_ko"], "category": o["category"],
            "n_drugs_signal_all3": sum(r["signal_all3"] for r in sub),
            "ror_by_drug": {r["drug"]: r["ror"] for r in sub},
            "a_by_drug": {r["drug"]: r["a"] for r in sub},
        }

    return {
        "faers_last_updated": payload["metadata"]["api_last_updated"],
        "shift_vs_primary": shift_diagnostic(rows),
        "n_reports_total": next(r["a"] + r["b"] + r["c"] + r["d"]
                                for r in prim if r["drug"] == "semaglutide"),
        "n_cells_primary_study": len(study),
        "n_signal_all3": sum(r["signal_all3"] for r in study),
        "n_discordant": sum(r["status"] == "discordant" for r in study),
        "n_no_signal": sum(r["status"] == "no_signal" for r in study),
        "n_insufficient": sum(r["status"] == "insufficient" for r in study),
        "controls": {
            "positive": [{"drug": r["drug"], "outcome": r["outcome"], "a": r["a"],
                          "ror": r["ror"], "status": r["status"]} for r in pos],
            "negative": [{"drug": r["drug"], "outcome": r["outcome"], "a": r["a"],
                          "ror": r["ror"], "ror_lower": r["ror_lower"],
                          "status": r["status"]} for r in neg],
            "positive_all_signal": all(r["signal_all3"] for r in pos),
            "negative_any_signal": any(r["signal_all3"] for r in neg),
        },
        "by_drug": by_drug,
        "by_outcome": by_outcome,
    }


def shift_diagnostic(rows: list[dict]) -> dict:
    """민감도 분석이 ROR 전체를 끌어올렸는지 보는 진단값.

    음성 대조는 약리학적으로 무관하므로 분석 조건을 바꿔도 ROR 1 근처에 있어야 합니다.
    음성 대조의 ROR 까지 함께 올라가면, 그 조건에서 올라간 다른 항목도
    실제 위험이 커진 것이 아니라 신고 구성이 달라진 결과로 읽어야 합니다.
    """
    idx = {(r["analysis"], r["drug"], r["outcome"]): r for r in rows}
    out = {}
    for analysis in C.ANALYSES:
        if analysis == "primary":
            continue
        per_drug = {}
        for d in C.DRUGS:
            ratios, neg = [], []
            for o in C.ALL_OUTCOMES:
                base = idx[("primary", d["key"], o["group"])]
                sens = idx[(analysis, d["key"], o["group"])]
                if base["ror"] and sens["ror"]:
                    ratios.append(sens["ror"] / base["ror"])
                    if o.get("kind") == "negative":
                        neg.append({"outcome": o["group"], "label": o["label_ko"],
                                    "ror_primary": base["ror"], "ror_sens": sens["ror"],
                                    "ratio": sens["ror"] / base["ror"]})
            ratios.sort()
            per_drug[d["key"]] = {
                "label_ko": d["label_ko"],
                "n_compared": len(ratios),
                # statistics.median 을 씁니다. 짝수 개일 때 ratios[len//2] 는 중앙값이 아니라
                # 위쪽 값이고, 문서에는 "중앙값"으로 적히기 때문입니다.
                # analyze_strata.py 와 diagnose_comparator.py 도 같은 함수를 씁니다.
                "median_ror_ratio": statistics.median(ratios) if ratios else None,
                "min_ror_ratio": ratios[0] if ratios else None,
                "max_ror_ratio": ratios[-1] if ratios else None,
                "negative_controls": neg,
                "negative_control_ratio_gt1": all(x["ratio"] > 1 for x in neg) if neg else None,
            }
        out[analysis] = per_drug
    return out


def sensitivity_changes(rows: list[dict]) -> list[dict]:
    """주 분석과 판정이 달라진 조합만 추린다."""
    idx = {(r["analysis"], r["drug"], r["outcome"]): r for r in rows}
    out = []
    for (an, dk, og), r in idx.items():
        if an == "primary":
            continue
        base = idx[("primary", dk, og)]
        if base["status"] != r["status"] or base["signal_all3"] != r["signal_all3"]:
            out.append({
                "analysis": an, "drug": dk, "outcome": og,
                "outcome_label": r["outcome_label"], "drug_label": r["drug_label"],
                "primary_status": base["status"], "primary_ror": base["ror"],
                "primary_a": base["a"],
                "sens_status": r["status"], "sens_ror": r["ror"], "sens_a": r["a"],
            })
    out.sort(key=lambda x: (x["analysis"], x["drug"], x["outcome"]))
    return out


def crosscheck_chi2(rows: list[dict]) -> dict:
    """stdlib 로 만든 카이제곱 p 를 scipy 와 비교한다."""
    try:
        from scipy.stats import chi2 as scipy_chi2
    except Exception as e:
        return {"scipy_available": False, "note": f"scipy 없음: {e.__class__.__name__}"}
    worst = 0.0
    worst_at = None
    for r in rows:
        if r["chi2"] is None:
            continue
        ref = float(scipy_chi2.sf(r["chi2"], 1))
        diff = abs(ref - r["chi2_p"])
        if diff > worst:
            worst, worst_at = diff, (r["analysis"], r["drug"], r["outcome"])
    return {"scipy_available": True, "max_abs_diff_chi2_p": worst,
            "worst_at": worst_at, "n_compared": sum(r["chi2"] is not None for r in rows)}


# --------------------------------------------------------------------------- 쓰기

def fmt(v) -> str:
    if v is None:
        return ""
    if isinstance(v, bool):
        return "1" if v else "0"
    if isinstance(v, float):
        return f"{v:.6g}"
    return str(v)


def write_outputs(res: dict) -> None:
    RESULTS.mkdir(parents=True, exist_ok=True)

    (RESULTS / "signals.json").write_text(
        json.dumps({"rows": res["rows"]}, ensure_ascii=False, indent=2, sort_keys=True) + "\n",
        encoding="utf-8", newline="\n")

    with open(RESULTS / "signals.csv", "w", encoding="utf-8", newline="\n") as fh:
        w = csv.writer(fh, lineterminator="\n")
        w.writerow(CSV_COLUMNS)
        for r in res["rows"]:
            w.writerow([fmt(r[k]) for k in CSV_COLUMNS])

    (RESULTS / "summary.json").write_text(
        json.dumps(res["summary"], ensure_ascii=False, indent=2, sort_keys=True) + "\n",
        encoding="utf-8", newline="\n")

    ch_cols = ["analysis", "drug", "drug_label", "outcome", "outcome_label",
               "primary_status", "primary_ror", "primary_a",
               "sens_status", "sens_ror", "sens_a"]
    with open(RESULTS / "sensitivity_changes.csv", "w", encoding="utf-8", newline="\n") as fh:
        w = csv.writer(fh, lineterminator="\n")
        w.writerow(ch_cols)
        for r in res["changes"]:
            w.writerow([fmt(r[k]) for k in ch_cols])

    # 수집 메타 중 "이번 실행에서 네트워크를 몇 번 탔는지"는 실행마다 달라지므로 빼 둡니다.
    # (그 값은 results/counts.json 에 그대로 남아 있습니다.) 덕분에 metadata.json 은
    # 같은 캐시로 다시 돌리면 바이트까지 같아진다 - src/check_rerun.py 가 그것을 확인합니다.
    collection = {k: v for k, v in res["counts_metadata"].items()
                  if k not in ("n_http_this_run", "n_from_cache_this_run")}
    meta = {
        "collection": collection,
        "collection_note": "실행마다 달라지는 n_http_this_run, n_from_cache_this_run 은 "
                           "results/counts.json 에 있다",
        "analysis_run": {
            "python": platform.python_version(),
            "thresholds": {
                "min_cases": C.MIN_CASES, "ror_lower_cut": C.ROR_LOWER_CUT,
                "prr_cut": C.PRR_CUT, "chi2_cut": C.CHI2_CUT,
                "ic025_cut": C.IC025_CUT, "z_975": C.Z_975,
            },
            "analyses": C.ANALYSES,
            "n_rows": len(res["rows"]),
        },
        "crosscheck_chi2_p_vs_scipy": res["verify"],
    }
    (RESULTS / "metadata.json").write_text(
        json.dumps(meta, ensure_ascii=False, indent=2, sort_keys=True) + "\n",
        encoding="utf-8", newline="\n")


def main() -> int:
    res = run()
    write_outputs(res)
    s = res["summary"]
    print(f"FAERS 갱신일 {s['faers_last_updated']} · 전체 신고 {s['n_reports_total']:,}건")
    print(f"주 분석 조합 {s['n_cells_primary_study']}개 "
          f"→ 세 지표 모두 충족 {s['n_signal_all3']}, 불일치 {s['n_discordant']}, "
          f"신호 없음 {s['n_no_signal']}, 건수 부족 {s['n_insufficient']}")
    c = s["controls"]
    print(f"대조: 양성 전부 신호 {c['positive_all_signal']} / 음성 신호 발생 {c['negative_any_signal']}")
    print(f"민감도 분석에서 판정이 바뀐 조합 {len(res['changes'])}개")
    v = res["verify"]
    if v.get("scipy_available"):
        print(f"카이제곱 p 검산: scipy 와 최대 차이 {v['max_abs_diff_chi2_p']:.3e} "
              f"({v['n_compared']}개 비교)")
    print(f"저장: results/signals.json, signals.csv, summary.json, "
          f"sensitivity_changes.csv, metadata.json")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
