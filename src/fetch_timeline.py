"""월별 신고 추이를 모으고, 그대로 믿으면 안 되는 구간을 찾아냅니다 (SPEC_변화 3절).

    python src/fetch_timeline.py
    python src/fetch_timeline.py --offline      # 캐시만 씁니다

세 가지를 **코드가 자료에서 찾아냅니다.** 설정에 손으로 적지 않습니다.

1. **자료 상한** — `meta.last_updated` 는 추출일이지 자료의 끝이 아닙니다. 신고가 실제로
   존재하는 마지막 달을 찾습니다. 약물을 걸지 않은 전체 신고로 찾아야 "이 약만 끊겼다" 와
   구별됩니다.
2. **대량 제출 구간** — 한 달 신고의 절반 이상이 사흘 안에 들어온 달. 이런 덩어리가 섞이면
   분모가 흔들립니다.
3. **최초 수신일 대 최종 수신일** — `receivedate` 와 `receiptdate` 의 차이. 최근 달일수록
   최종이 크면 후속 보고가 아직 들어오는 중입니다.

산출: results/timeline.json
"""
from __future__ import annotations

import argparse
import json
import sys
from collections import defaultdict
from pathlib import Path

for _s in (sys.stdout, sys.stderr):
    try:
        _s.reconfigure(encoding="utf-8")
    except Exception:
        pass

sys.path.insert(0, str(Path(__file__).resolve().parent))

import config                                    # noqa: E402
from openfda_client import OpenFDAClient         # noqa: E402

ROOT = Path(__file__).resolve().parents[1]
CACHE_DIR = ROOT / "data" / "cache"
OUT = ROOT / "results" / "timeline.json"

# 이 달부터 봅니다. 게임을 만든 2026년 5~6월을 가운데 두려고 넉넉히 잡았습니다
FROM_MONTH = "202501"

# 한 달 신고의 이 비율 이상이 아래 일수 안에 들어오면 '대량 제출' 로 봅니다.
# 자료를 보고 정한 값이 아니라, 보기 전에 정한 값입니다 (SPEC_변화 6절)
BULK_SHARE = 0.50
BULK_DAYS = 3
MIN_MONTH_N = 500      # 신고가 적은 달은 사흘에 몰려도 의미가 없다


def to_month(dates: list[dict]) -> dict[str, int]:
    m: dict[str, int] = defaultdict(int)
    for d in dates:
        m[d["date"][:6]] += d["count"]
    return dict(m)


def concentration(dates: list[dict], month: str) -> dict | None:
    """그 달 신고가 가장 큰 BULK_DAYS 일에 얼마나 몰렸는지. 걸러내기 전의 값이다."""
    days = sorted((d for d in dates if d["date"].startswith(month)),
                  key=lambda d: -d["count"])
    total = sum(d["count"] for d in days)
    if not days or total == 0:
        return None
    top = days[:BULK_DAYS]
    return {"month": month, "total": total,
            "top_share": round(sum(d["count"] for d in top) / total, 4),
            "top_days": [{"date": d["date"], "count": d["count"]} for d in top],
            "n_days_with_reports": len(days)}


def bulk_days(dates: list[dict], month: str) -> dict | None:
    """그 달에서 가장 큰 날 BULK_DAYS 개가 달 전체의 BULK_SHARE 이상인지."""
    days = sorted((d for d in dates if d["date"].startswith(month)),
                  key=lambda d: -d["count"])
    total = sum(d["count"] for d in days)
    if total < MIN_MONTH_N or not days:
        return None
    top = days[:BULK_DAYS]
    share = sum(d["count"] for d in top) / total
    if share < BULK_SHARE:
        return None
    return {
        "month": month,
        "total": total,
        "top_days": [{"date": d["date"], "count": d["count"]} for d in top],
        "top_share": round(share, 4),
        "n_days_with_reports": len(days),
    }


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--offline", action="store_true")
    args = ap.parse_args()

    cl = OpenFDAClient(CACHE_DIR, offline=args.offline)
    field = config.DRUG_FIELD

    drugs = {d["key"]: d for d in config.DRUGS}
    keys = ["semaglutide", "tirzepatide", "liraglutide", "dulaglutide"]

    # --- 1. 전체 신고. 자료 상한은 약물을 걸지 않고 찾아야 합니다 -------------
    all_dates = cl.date_counts("", "receivedate")
    all_month = to_month(all_dates)
    months = sorted(m for m in all_month if m >= FROM_MONTH)
    last_with_data = max((m for m in all_month if all_month[m] > 0), default=None)

    # --- 2. 약물별 월별 추이 -------------------------------------------------
    per_drug: dict[str, dict] = {}
    for k in keys:
        term = drugs[k]["substance"]
        q = f'{field}:"{term}"'
        recv = cl.date_counts(q, "receivedate")
        rcpt = cl.date_counts(q, "receiptdate")
        rm, cm = to_month(recv), to_month(rcpt)
        bulk = [b for m in months if (b := bulk_days(recv, m))]
        # 걸러내기 **전**의 집중도를 모든 달에 대해 남깁니다. 이것이 없으면 점검이
        # "걸린 달이 맞는지" 만 보고 "안 걸린 달이 정말 안 걸려야 하는지" 를 못 봅니다
        conc = {m: c["top_share"] for m in months if (c := concentration(recv, m))}
        per_drug[k] = {
            "term": term,
            "query": q,
            "received_by_month": {m: rm.get(m, 0) for m in months},
            "receipt_by_month": {m: cm.get(m, 0) for m in months},
            "top3_share_by_month": conc,
            "bulk_submissions": bulk,
        }

    out = {
        "metadata": {
            "source": "openFDA Drug Adverse Event API",
            "endpoint": "https://api.fda.gov/drug/event.json",
            "drug_field": field,
            "api_last_updated": cl.last_updated,
            "from_month": FROM_MONTH,
            "bulk_rule": {"share": BULK_SHARE, "days": BULK_DAYS,
                          "min_month_n": MIN_MONTH_N},
        },
        "coverage": {
            # 추출일과 자료의 끝은 다릅니다. 이 차이를 숫자로 남깁니다
            "api_last_updated": cl.last_updated,
            "last_month_with_reports": last_with_data,
            "months_short_of_last_updated": _gap(cl.last_updated, last_with_data),
            "all_reports_by_month": {m: all_month.get(m, 0) for m in months},
        },
        "drugs": per_drug,
    }
    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text(json.dumps(out, ensure_ascii=False, indent=1, sort_keys=True) + "\n",
                   encoding="utf-8", newline="\n")

    _report(out, cl)
    return 0


def _gap(last_updated: str | None, last_month: str | None) -> int | None:
    """추출일의 달과 자료가 실제로 덮는 마지막 달 사이가 몇 달인지."""
    if not last_updated or not last_month:
        return None
    a = int(last_updated[:4]) * 12 + int(last_updated[5:7])
    b = int(last_month[:4]) * 12 + int(last_month[4:6])
    return a - b


def _report(out: dict, cl: OpenFDAClient) -> None:
    cov, drugs = out["coverage"], out["drugs"]
    print("## 자료가 덮는 범위")
    print(f"  API 가 말하는 추출일      : {cov['api_last_updated']}")
    print(f"  신고가 실제로 있는 마지막 달: {cov['last_month_with_reports']}")
    print(f"  그 차이                   : {cov['months_short_of_last_updated']}개월")
    if cov["months_short_of_last_updated"]:
        print("  → 추출일까지 자료가 있다고 읽으면 '최근에 신고가 사라졌다' 가 된다")

    print()
    print("## 월별 신고 건수 (receivedate)")
    ko = {"semaglutide": "세마", "tirzepatide": "터제",
          "liraglutide": "리라", "dulaglutide": "둘라"}
    keys = list(drugs)
    print("  " + "월".ljust(8) + "".join(k.rjust(8) for k in (ko[k] for k in keys))
          + "전체".rjust(11))
    for m in sorted(cov["all_reports_by_month"]):
        if m < "202601":
            continue
        row = "".join(f"{drugs[k]['received_by_month'].get(m, 0):>8,}" for k in keys)
        mark = "  <- 게임" if m in ("202605", "202606") else ""
        print(f"  {m:<8}{row}{cov['all_reports_by_month'][m]:>11,}{mark}")

    print()
    print("## 대량 제출로 보이는 달 "
          f"(사흘에 {int(out['metadata']['bulk_rule']['share'] * 100)}% 이상)")
    found = False
    for k in keys:
        for b in drugs[k]["bulk_submissions"]:
            found = True
            days = ", ".join(f"{d['date'][6:]}일 {d['count']:,}" for d in b["top_days"])
            print(f"  {ko[k]} {b['month']}  합계 {b['total']:,}건 중 "
                  f"{b['top_share'] * 100:.1f}% — {days}")
    if not found:
        print("  없다")

    print()
    print("## 최초 수신일 대 최종 수신일 (최근 6개월)")
    recent = sorted(cov["all_reports_by_month"])[-6:]
    for k in ("semaglutide", "tirzepatide"):
        d = drugs[k]
        parts = []
        for m in recent:
            a, b = d["received_by_month"].get(m, 0), d["receipt_by_month"].get(m, 0)
            parts.append(f"{m[4:]}월 {a:,}/{b:,}")
        print(f"  {ko[k]}  " + "  ".join(parts))
    print("  (최초/최종. 최근 달일수록 최종이 크면 후속 보고가 아직 들어오는 중이다)")

    print()
    print(f"캐시 {cl.n_cached}건, 새로 받음 {cl.n_http}건 → {OUT.relative_to(ROOT)}")


if __name__ == "__main__":
    raise SystemExit(main())
