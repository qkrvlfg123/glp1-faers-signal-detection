"""7단계 점검 — 추이를 그대로 믿으면 안 되는 구간을 코드가 제대로 찾았는지 봅니다.

    python src/verify_timeline.py

SPEC_변화 6절의 기준을 그대로 봅니다. **출처 파일에 적힌 값을 다시 읽지 않고**, 월별
원자료에서 다시 셉니다. 적힌 수를 읽는 것은 같은 수를 두 번 보는 것입니다.
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

for _s in (sys.stdout, sys.stderr):
    try:
        _s.reconfigure(encoding="utf-8")
    except Exception:
        pass

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from docsec import sec                                   # noqa: E402
SRC = ROOT / "results" / "timeline.json"
DOC = ROOT / "docs" / "변화.md"

_ok, _bad = 0, []


def check(name: str, cond: bool, detail: str = "") -> None:
    global _ok
    if cond:
        _ok += 1
        print(f"  [일치] {name}")
    else:
        _bad.append((name, detail))
        print(f"  [불일치] {name}")
        if detail:
            print(f"           {detail}")


def month_add(m: str, k: int) -> str:
    n = int(m[:4]) * 12 + int(m[4:]) - 1 + k
    return f"{n // 12}{n % 12 + 1:02d}"


def main() -> int:
    if not SRC.exists():
        print(f"[실패] {SRC} 가 없다. 먼저 src/fetch_timeline.py 를 돌려야 한다.")
        return 1
    d = json.loads(SRC.read_text(encoding="utf-8"))
    cov, drugs, meta = d["coverage"], d["drugs"], d["metadata"]
    allm = cov["all_reports_by_month"]
    doc = DOC.read_text(encoding="utf-8") if DOC.exists() else ""

    print("## 자료 상한")
    # 1. 자료의 끝을 원자료에서 다시 찾습니다
    recomputed = max((m for m in allm if allm[m] > 0), default=None)
    check("자료가 덮는 마지막 달을 다시 세어도 같다",
          recomputed == cov["last_month_with_reports"],
          f"다시 세니 {recomputed}, 적힌 값은 {cov['last_month_with_reports']}")

    # 2. 추출일과 자료의 끝이 다르면, 그 사실이 기록돼 있어야 합니다
    ext = meta["api_last_updated"][:4] + meta["api_last_updated"][5:7]
    gap = cov["months_short_of_last_updated"]
    check("추출일과 자료 끝의 차이가 산술과 맞는다",
          gap == (int(ext[:4]) * 12 + int(ext[4:])) -
          (int(recomputed[:4]) * 12 + int(recomputed[4:])),
          f"적힌 차이 {gap}")
    if gap:
        check("추출일을 자료의 끝으로 쓰지 않았다 — 문서가 그 차이를 적는다",
              recomputed[:4] in doc and str(int(recomputed[4:])) in doc,
              "문서에 실제 마지막 달이 없다")

    # 3. 절벽이 약물 탓이 아닌지 — 약물을 걸지 않은 전체에서도 끊기는지
    after = month_add(recomputed, 1)
    check("절벽은 특정 약물의 일이 아니다 (전체 신고도 같은 달에 끊긴다)",
          allm.get(after, 0) == 0,
          f"전체 신고가 {after} 에 {allm.get(after)}건 있다")
    check("절벽 직전 달에는 신고가 충분히 있다 (완만한 감소가 아니다)",
          allm[recomputed] > 0.5 * max(allm.values()),
          f"{recomputed} = {allm[recomputed]:,}, 최대 = {max(allm.values()):,}")

    print()
    print("## 대량 제출")
    rule = meta["bulk_rule"]
    n_bulk = sum(len(v["bulk_submissions"]) for v in drugs.values())
    check("대량 제출 규칙이 자료를 보기 전에 정한 값이다 (0.5 / 사흘)",
          rule["share"] == 0.50 and rule["days"] == 3, str(rule))
    check("대량 제출 구간을 하나 이상 찾았다", n_bulk > 0, "하나도 못 찾았다")

    # 4. 걸린 달마다 비율을 다시 계산합니다
    for k, v in drugs.items():
        for b in v["bulk_submissions"]:
            share = sum(x["count"] for x in b["top_days"]) / b["total"]
            # 저장된 값은 소수 넷째 자리로 반올림돼 있습니다. 같은 자리에서 견줍니다
            check(f"{k} {b['month']} 의 집중도를 다시 세어도 같다",
                  round(share, 4) == b["top_share"],
                  f"다시 세니 {share:.6f} (반올림 {round(share, 4)}), "
                  f"적힌 값 {b['top_share']}")
            check(f"{k} {b['month']} 은 규칙을 실제로 넘는다",
                  share >= rule["share"] and b["total"] >= rule["min_month_n"],
                  f"{share:.3f} / {b['total']}")

    # 5. 걸러낸 목록을 규칙에서 처음부터 다시 만듭니다. 빠뜨린 달도, 넘친 달도 봅니다
    flagged = {(k, b["month"]) for k, v in drugs.items() for b in v["bulk_submissions"]}
    expect = {(k, m)
              for k, v in drugs.items()
              for m, s in v["top3_share_by_month"].items()
              if s >= rule["share"] and v["received_by_month"].get(m, 0)
              >= rule["min_month_n"]}
    check("걸러낸 목록이 규칙에서 그대로 다시 나온다",
          flagged == expect,
          f"빠뜨림 {sorted(expect - flagged)}, 넘침 {sorted(flagged - expect)}")

    print()
    print("## 최초 수신일 대 최종 수신일")
    # 6. 최근 달일수록 최종이 큰지 — 후속 보고가 들어오는 중이라는 표지
    k = "semaglutide"
    tail = sorted(drugs[k]["received_by_month"])[-3:]
    rising = sum(1 for m in tail
                 if drugs[k]["receipt_by_month"].get(m, 0) >
                 drugs[k]["received_by_month"].get(m, 0))
    check("최근 석 달은 최종 수신일 기준이 더 크다 (아직 차오르는 중)",
          rising >= 2, f"{rising}/3 개월만 그렇다")

    print()
    print("## 문서")
    if doc:
        # **문서 전체가 아니라 그 절에서** 봅니다. 다른 절에 같은 말이 들어오면 이 자리를
        # 지워도 통과합니다. 7단계에서 5절을 새로 쓰자 실제로 그렇게 됐습니다 (docsec.py)
        s12 = sec(doc, "### 1.2")
        check("문서가 '보고 수는 사용량이 아니다' 를 적는다",
              "사용량이 아닙니다" in doc, "그 말이 없다")
        # 낱말이 있는지가 아니라, **걸린 달마다** 달과 집중도가 적혀 있는지 봅니다.
        # "대량 제출" 이라는 글자는 다른 자리에도 나오므로 그것만 보면 통과해 버립니다
        for k, v in drugs.items():
            for b in v["bulk_submissions"]:
                m, pct = b["month"], f"{b['top_share'] * 100:.1f}%"
                check(f"1.2 절이 {m} 대량 제출을 달과 집중도까지 적는다",
                      f"{m[:4]}-{m[4:]}" in s12 and pct in s12,
                      f"'{m[:4]}-{m[4:]}' 또는 '{pct}' 가 1.2 절에 없다")
        check("1.2 절이 대량 제출의 원인을 단정하지 않는다고 그 자리에서 적는다",
              "확정하지 않습니다" in s12 or "단정하지 않습니다" in s12,
              "1.2 절에 단정 금지 문장이 없다")
    check("그림 fig15_timeline.png 가 있다",
          (ROOT / "figures" / "fig15_timeline.png").exists(), "없다")

    print()
    print("=" * 60)
    if _bad:
        print(f"일치 {_ok}개, 불일치 {len(_bad)}개")
        for n, dt in _bad:
            print(f"  FAIL: {n}" + (f" — {dt}" if dt else ""))
        return 1
    print(f"일치 {_ok}개 — 추이에서 믿으면 안 되는 구간을 모두 표시했다")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
