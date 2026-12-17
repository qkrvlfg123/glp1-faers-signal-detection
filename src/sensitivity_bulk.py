"""민감도 분석 — 대량 제출을 빼고 1단계를 다시 계산합니다 (SPEC_변화 7절).

    python src/sensitivity_bulk.py
    python src/sensitivity_bulk.py --offline

**왜.** 7단계에서 찾은 덩어리(사흘에 몰려 들어온 신고)가 1단계의 ROR 안에 들어 있습니다.
한계에 적어 두는 것과 빼 보는 것은 다릅니다. 빼고도 결론이 버티는지 봅니다.

**빼는 규칙은 SPEC_변화 7.1 에 먼저 적었습니다.** 걸러낸 달 안에서 그 달 전체의 10% 이상을
차지하는 날을 뺍니다. 달째로 빼지 않습니다 - 사흘 밖의 신고는 평소와 다르지 않습니다.

**모든 질의에서 같은 날을 뺍니다** (7.2). 한 약에서만 빼면 그 약의 분모만 줄어 비교가
뒤틀립니다. 2x2 의 네 칸이 같은 시간 범위 위에 있어야 합니다.

산출: results/sensitivity_bulk.json
"""
from __future__ import annotations

import argparse
import csv
import json
import sys
from pathlib import Path

for _s in (sys.stdout, sys.stderr):
    try:
        _s.reconfigure(encoding="utf-8")
    except Exception:
        pass

sys.path.insert(0, str(Path(__file__).resolve().parent))

import config as C                                       # noqa: E402
import disproportionality as D                           # noqa: E402
from openfda_client import OpenFDAClient                 # noqa: E402

ROOT = Path(__file__).resolve().parents[1]
CACHE_DIR = ROOT / "data" / "cache"
TIMELINE = ROOT / "results" / "timeline.json"
SIGNALS = ROOT / "results" / "signals.csv"
OUT = ROOT / "results" / "sensitivity_bulk.json"

# SPEC_변화 7.1 — 계산 전에 정했습니다. 걸러낸 달 안에서 이 비율 이상인 날을 뺍니다
DAY_SHARE = 0.10


def q_or_field(field: str, values: list[str]) -> str:
    return "(" + " OR ".join(f'{field}:"{v}"' for v in values) + ")"


def excluded_days(cl: OpenFDAClient, tl: dict) -> list[dict]:
    """걸러낸 달의 일별 자료를 다시 받아 10% 규칙으로 뺄 날을 고릅니다.

    timeline.json 에 적힌 상위 사흘을 그냥 쓰지 않습니다. 상위 사흘에는 평범한 날도
    섞입니다 - 리라글루타이드 2026-02 는 19일 436건 말고 13·24일이 각 8건입니다.
    """
    out: list[dict] = []
    for key, v in tl["drugs"].items():
        months = [b["month"] for b in v["bulk_submissions"]]
        if not months:
            continue
        dates = cl.date_counts(v["query"], "receivedate")
        for m in months:
            days = [d for d in dates if d["date"].startswith(m)]
            total = sum(d["count"] for d in days)
            for d in sorted(days, key=lambda x: -x["count"]):
                if d["count"] / total >= DAY_SHARE:
                    out.append({"date": d["date"], "drug": key, "count": d["count"],
                                "month": m, "share_of_month": round(d["count"] / total, 4)})
    # 같은 날이 두 약에서 걸릴 수 있습니다. 날짜 하나로 합친다
    seen, uniq = set(), []
    for d in sorted(out, key=lambda x: x["date"]):
        if d["date"] in seen:
            continue
        seen.add(d["date"])
        uniq.append(d)
    return uniq


def not_clause(days: list[dict]) -> str:
    inner = " OR ".join(f"receivedate:[{d['date']} TO {d['date']}]" for d in days)
    return f"NOT ({inner})"


def read_primary() -> dict:
    """1단계 결과. 비교 상대는 출처 파일이 아니라 계산 결과에서 읽는다."""
    rows = {}
    with SIGNALS.open(encoding="utf-8") as f:
        for r in csv.DictReader(f):
            if r["analysis"] == "primary":
                rows[(r["drug"], r["outcome"])] = r
    return rows


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--offline", action="store_true")
    args = ap.parse_args()

    if not TIMELINE.exists():
        print("[실패] results/timeline.json 이 없다. src/fetch_timeline.py 를 먼저 돌린다.")
        return 1
    tl = json.loads(TIMELINE.read_text(encoding="utf-8"))
    cl = OpenFDAClient(CACHE_DIR, offline=args.offline)

    days = excluded_days(cl, tl)
    if not days:
        print("[실패] 뺄 날이 없다. 대량 제출을 먼저 찾아야 한다.")
        return 1
    neg = not_clause(days)

    def q(*parts: str) -> str:
        return " AND ".join(f"({p})" for p in parts if p) + f" AND {neg}"

    # ---- 질의 ---------------------------------------------------------------
    # 1단계와 같은 전체 구간에서 뺀 날만 덜어낸다 (fetch_counts.ALL_SPAN 과 같은 값)
    counts = {"N": cl.count(q("receivedate:[19000101 TO 20991231]"))}
    for d in C.DRUGS:
        counts[f"D:{d['key']}"] = cl.count(q(f'{C.DRUG_FIELD}:"{d["substance"]}"'))
    for o in C.ALL_OUTCOMES:
        ev = q_or_field(C.REACTION_FIELD, o["pts"])
        counts[f"E:{o['group']}"] = cl.count(q(ev))
        for d in C.DRUGS:
            counts[f"DE:{d['key']}:{o['group']}"] = cl.count(
                q(f'{C.DRUG_FIELD}:"{d["substance"]}"', ev))

    # ---- 계산 ---------------------------------------------------------------
    primary = read_primary()
    rows, changed = [], []
    for d in C.DRUGS:
        for o in C.ALL_OUTCOMES:
            a, nd = counts[f"DE:{d['key']}:{o['group']}"], counts[f"D:{d['key']}"]
            ne = counts[f"E:{o['group']}"]
            cells = D.cells_from_totals(a, nd, ne, counts["N"])
            res = D.evaluate(*cells)
            before = primary.get((d["key"], o["group"]))
            row = {
                "drug": d["key"], "outcome": o["group"],
                "category": o.get("category", ""), "kind": o.get("kind", ""),
                "a": cells[0], "n_drug": nd, "n_event": ne, "n_total": counts["N"],
                "ror": res["ror"], "ror_lower": res["ror_lower"],
                "ror_upper": res["ror_upper"], "status": res["status"],
                "a_before": int(before["a"]) if before else None,
                "ror_before": float(before["ror"]) if before else None,
                "status_before": before["status"] if before else None,
            }
            if before and row["status"] != row["status_before"]:
                changed.append(row)
            rows.append(row)

    # 약물별 분모가 얼마나 줄었는지. 같은 날을 똑같이 뺐는데도 한 약만 크게 줄면,
    # 그 약에 덩어리가 있었다는 뜻입니다 - 이 분석이 무엇을 고쳤는지를 보여 주는 수입니다
    drug_totals = []
    for d in C.DRUGS:
        bef = next((int(r["b"]) + int(r["a"]) for (dk, _), r in primary.items()
                    if dk == d["key"]), None)
        drug_totals.append([d["key"], bef, counts[f"D:{d['key']}"]])

    out = {
        "rule": {"source": "SPEC_변화 7.1", "day_share": DAY_SHARE,
                 "applied_to": "모든 질의 (약물·결과·전체)"},
        "drug_totals": drug_totals,
        "excluded_days": days,
        "excluded_reports_total": _removed(cl, days),
        "counts": counts,
        "rows": rows,
        "status_changed": [{"drug": r["drug"], "outcome": r["outcome"],
                            "before": r["status_before"], "after": r["status"]}
                           for r in changed],
        "api_last_updated": cl.last_updated,
    }
    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text(json.dumps(out, ensure_ascii=False, indent=1, sort_keys=True) + "\n",
                   encoding="utf-8", newline="\n")
    _report(out, cl)
    return 0


def _removed(cl: OpenFDAClient, days: list[dict]) -> int:
    """뺀 날에 전체로 몇 건이 들어 있었는지. 제외의 대가를 수로 적는다."""
    inner = " OR ".join(f"receivedate:[{d['date']} TO {d['date']}]" for d in days)
    return cl.count(inner)


def _report(out: dict, cl: OpenFDAClient) -> None:
    days, rows = out["excluded_days"], out["rows"]
    print("## 뺀 날 (SPEC_변화 7.1 의 규칙)")
    for d in days:
        print(f"  {d['date']}  {d['drug']:<13} {d['count']:>6,}건 "
              f"({d['share_of_month'] * 100:.1f}% of {d['month']})")
    print(f"  전체에서 빠진 신고: {out['excluded_reports_total']:,}건 "
          f"(남은 전체 {out['counts']['N']:,}건)")

    print()
    print("## 약물마다 얼마나 빠졌나 — 제외는 한 약에 몰려 있다")
    for k, before, after in sorted(out["drug_totals"], key=lambda x: -(x[1] - x[2])):
        print(f"  {k:<14}{before:>9,} -> {after:>9,}   {(before - after) / before * 100:5.1f}% 빠짐")
    print("  (날짜로 똑같이 뺐는데 한 약만 크게 줄면, 그 약에 덩어리가 있었다는 뜻이다)")

    print()
    print("## 탈모 — 빼기 전과 뒤")
    al = {r["drug"]: r for r in rows if r["outcome"] == "alopecia"}
    order_before = sorted(al, key=lambda k: -al[k]["ror_before"])
    order_after = sorted(al, key=lambda k: -al[k]["ror"])
    print(f"  {'약물':<14}{'전 a':>8}{'전 ROR':>9}{'후 a':>8}{'후 ROR':>9}  판정")
    for k in order_after:
        r = al[k]
        print(f"  {k:<14}{r['a_before']:>8,}{r['ror_before']:>9.2f}"
              f"{r['a']:>8,}{r['ror']:>9.2f}  {r['status_before']} -> {r['status']}")
    same = order_before == order_after
    print(f"  순위: {' > '.join(order_after)}")
    print(f"  → 1단계와 {'같다' if same else '다르다'}")

    print()
    print("## 판정이 바뀐 결과")
    if out["status_changed"]:
        for c in out["status_changed"]:
            print(f"  {c['drug']} / {c['outcome']}: {c['before']} -> {c['after']}")
    else:
        print("  없다")

    print()
    print("## ROR 이 가장 많이 움직인 다섯")
    moved = sorted((r for r in rows if r["ror_before"]),
                   key=lambda r: -abs(r["ror"] / r["ror_before"] - 1))[:5]
    for r in moved:
        pct = (r["ror"] / r["ror_before"] - 1) * 100
        print(f"  {r['drug']:<13} {r['outcome']:<24} "
              f"{r['ror_before']:>6.2f} -> {r['ror']:>6.2f}  ({pct:+.1f}%)")

    print()
    print("## 대조 — 음성 대조가 음성으로 남는지가 이 분석의 자기 점검이다")
    for r in rows:
        if not r["outcome"].startswith("ctrl_"):
            continue
        warn = ""
        if "neg" in r["outcome"] and r["status"] != "no_signal":
            warn = "   <- 음성 대조가 음성이 아니다"
        print(f"  {r['drug']:<13} {r['outcome']:<26}"
              f"{r['ror_before']:>7.2f} -> {r['ror']:>6.2f} "
              f"(하한 {r['ror_lower']:.2f})  {r['status_before']} -> {r['status']}{warn}")

    print()
    print(f"캐시 {cl.n_cached}건, 새로 받음 {cl.n_http}건 → {OUT.relative_to(ROOT)}")


if __name__ == "__main__":
    raise SystemExit(main())
