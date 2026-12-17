"""민감도 분석 점검 (SPEC_변화 7.4).

    python src/verify_sensitivity.py

**적힌 값을 읽지 않습니다.** 뺀 날은 규칙에서 다시 고르고, ROR 은 저장된 칸 수에서 다시
계산하고, 비교 상대는 `results/signals.csv` 에서 다시 읽습니다.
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
sys.path.insert(0, str(ROOT / "src"))

import config as C                                       # noqa: E402
import disproportionality as D                           # noqa: E402

SENS = ROOT / "results" / "sensitivity_bulk.json"
TIMELINE = ROOT / "results" / "timeline.json"
SIGNALS = ROOT / "results" / "signals.csv"
DOC = ROOT / "docs" / "변화.md"
SPEC = ROOT / "SPEC_변화.md"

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


def main() -> int:
    for p in (SENS, TIMELINE, SIGNALS):
        if not p.exists():
            print(f"[실패] {p} 가 없습니다.")
            return 1
    s = json.loads(SENS.read_text(encoding="utf-8"))
    tl = json.loads(TIMELINE.read_text(encoding="utf-8"))
    doc = DOC.read_text(encoding="utf-8") if DOC.exists() else ""
    spec = SPEC.read_text(encoding="utf-8")
    rows = s["rows"]

    print("## 규칙")
    check("규칙을 SPEC 에 먼저 적었다 (10% 기준이 SPEC_변화 7.1 에 있다)",
          "10% 이상" in spec and "7.1" in spec, "SPEC 에 기준이 없다")
    check("규칙 값이 SPEC 과 같다", s["rule"]["day_share"] == 0.10,
          str(s["rule"]["day_share"]))
    check("뺀 날을 모든 질의에 똑같이 적용했다고 적혀 있다",
          "모든 질의" in s["rule"]["applied_to"], s["rule"]["applied_to"])

    print()
    print("## 뺀 날")
    # 1. 걸러낸 달의 일별 자료에서 규칙을 다시 적용합니다
    got = {d["date"] for d in s["excluded_days"]}
    check("뺀 날이 전부 대량 제출로 걸린 달 안에 있다",
          all(any(b["month"] == d["date"][:6] for v in tl["drugs"].values()
                  for b in v["bulk_submissions"]) for d in s["excluded_days"]),
          "걸리지 않은 달의 날이 섞였다")
    check("뺀 날마다 그 달의 10% 이상이다",
          all(d["share_of_month"] >= 0.10 for d in s["excluded_days"]),
          str([d for d in s["excluded_days"] if d["share_of_month"] < 0.10]))
    # 2. 걸러낸 달의 상위 사흘 중 10% 미만인 날은 빼지 않았는지
    kept = [(b["month"], x["date"], x["count"] / b["total"])
            for v in tl["drugs"].values() for b in v["bulk_submissions"]
            for x in b["top_days"] if x["count"] / b["total"] < 0.10]
    check("상위 사흘이어도 10% 미만이면 빼지 않았다",
          all(d not in got for _, d, _ in kept),
          f"10% 미만인데 뺀 날: {[d for _, d, _ in kept if d in got]}")
    check("뺀 날이 하나 이상이다", len(got) > 0, "없다")

    print()
    print("## 제외가 실제로 먹었는지")
    # 3. 약물 분모가 1단계보다 작아야 합니다
    for key, before, after in s["drug_totals"]:
        check(f"{key} 분모가 1단계보다 줄었다", after < before, f"{before} -> {after}")
    sema = next(t for t in s["drug_totals"] if t[0] == "semaglutide")
    others = [t for t in s["drug_totals"] if t[0] != "semaglutide"]
    drop_s = (sema[1] - sema[2]) / sema[1]
    check("세마글루타이드가 다른 약보다 훨씬 많이 줄었다 (덩어리가 그 약에 있었다)",
          all(drop_s > 5 * (t[1] - t[2]) / t[1] for t in others),
          f"세마 {drop_s:.3f}")

    print()
    print("## 계산")
    # 4. ROR 을 저장된 칸 수에서 다시 계산합니다
    bad = []
    for r in rows:
        cells = D.cells_from_totals(r["a"], r["n_drug"], r["n_event"], r["n_total"])
        again = D.evaluate(*cells)
        if abs(again["ror"] - r["ror"]) > 1e-9 or again["status"] != r["status"]:
            bad.append(r["drug"] + "/" + r["outcome"])
    check("저장된 칸 수에서 ROR 과 판정을 다시 계산해도 같다", not bad, str(bad[:3]))
    check(f"결과 {len(C.DRUGS)}x{len(C.ALL_OUTCOMES)} 쌍이 모두 있다",
          len(rows) == len(C.DRUGS) * len(C.ALL_OUTCOMES), str(len(rows)))

    # 5. 비교 상대를 signals.csv 에서 다시 읽습니다
    pri = {(r["drug"], r["outcome"]): r for r in csv.DictReader(
        SIGNALS.open(encoding="utf-8")) if r["analysis"] == "primary"}
    mism = [f"{r['drug']}/{r['outcome']}" for r in rows
            if (r["drug"], r["outcome"]) in pri
            and abs(float(pri[(r["drug"], r["outcome"])]["ror"]) - r["ror_before"]) > 1e-9]
    check("'빼기 전' 값이 results/signals.csv 와 같다", not mism, str(mism[:3]))

    print()
    print("## 결론이 버텼는지 — 버티지 않으면 버티지 않았다고 적는다")
    al = {r["drug"]: r for r in rows if r["outcome"] == "alopecia"}
    before_order = sorted(al, key=lambda k: -al[k]["ror_before"])
    after_order = sorted(al, key=lambda k: -al[k]["ror"])
    same = before_order == after_order
    # 맞는 말이 있는지만 보면, 틀린 말이 **같이** 있어도 통과합니다. 양쪽을 봅니다
    says_same = "순위가 그대로" in doc or "순위는 그대로" in doc
    says_diff = "순위가 바뀌" in doc or "순위가 깨" in doc
    check("탈모 순위가 1단계와 같은지를 문서가 사실대로 적는다",
          (says_same and not says_diff) if same else (says_diff and not says_same),
          f"다시 센 순위 {after_order} (1단계와 {'같다' if same else '다르다'}), "
          f"문서는 같다={says_same} 바뀌었다={says_diff}")

    print()
    print("## 자기 점검 — 음성 대조")
    negs = [r for r in rows if r["outcome"].startswith("ctrl_neg")]
    check("음성 대조가 자료에 있다", len(negs) > 0, "없다")
    broke = [f"{r['drug']}/{r['outcome']}" for r in negs if r["status"] != "no_signal"]
    # 음성 대조가 깨지는 것 자체는 막을 수 없습니다. **숨기지 않는 것**을 봅니다
    if broke:
        # 낱말이 아니라 **깨진 값 하나하나**가 문서에 적혀 있는지 봅니다
        missing = [f"{r['drug']}/{r['outcome']} {r['ror']:.2f}"
                   for r in negs if r["status"] != "no_signal"
                   and f"{r['ror']:.2f}" not in doc]
        check("깨진 음성 대조의 값이 문서에 하나씩 적혀 있다", not missing, str(missing))
        check("음성 대조가 모두 음성으로 남았다고 적지 않는다",
              "음성 대조가 모두" not in doc and "대조는 모두 음성" not in doc,
              "깨졌는데 모두 남았다고 적혀 있다")
        # 낱말이 아니라 **깨진 값**이 한계에 적혀 있는지 봅니다. "음성 대조" 는
        # README 의 다른 자리에도 나오므로 그것만 보면 그냥 통과합니다
        rm = (ROOT / "README.md").read_text(encoding="utf-8")
        broke_rows = [r for r in negs if r["status"] != "no_signal"]
        # 값이 README **어딘가에** 있는지만 보면 뚫린다 — 0절 요약에 같은 값을
        # 쓰자 이 검사가 저절로 헐거워졌습니다. **그 한계 항목 안에서** 봅니다
        br = chr(10) * 2
        i = rm.find("대량 제출을 빼면 음성 대조가 깨집니다")
        if i < 0:
            item = ""
        else:
            j, k = rm.rfind(br, 0, i), rm.find(br, i)
            item = rm[(j if j >= 0 else 0):(k if k >= 0 else len(rm))]
        # 가장 높은 것 하나만 보면, 그 값이 다른 한계에 있을 때 그냥 통과합니다.
        # **깨진 칸 전부**의 값을 그 항목 안에서 요구합니다
        gone = [f"{r['drug']}/{r['outcome']} {r['ror']:.2f}" for r in broke_rows
                if f"{r['ror']:.2f}" not in item]
        check("깨진 음성 대조의 값이 하나도 빠짐없이 README 한계 항목 안에 있다",
              bool(item) and not gone and "음성에서" in item,
              str(gone) if item else "한계 항목을 찾지 못했다")
    else:
        check("음성 대조가 모두 음성으로 남았다", True)

    print()
    print("## 문서")
    check("문서가 민감도 분석 결과를 적는다", "민감도" in doc, "없다")
    check("그림 fig16_sensitivity.png 가 있다",
          (ROOT / "figures" / "fig16_sensitivity.png").exists(), "없다")

    print()
    print("=" * 60)
    if _bad:
        print(f"일치 {_ok}개, 불일치 {len(_bad)}개")
        for n, dt in _bad:
            print(f"  FAIL: {n}" + (f" — {dt}" if dt else ""))
        return 1
    print(f"일치 {_ok}개 — 민감도 분석이 규칙대로 돌았고 결과를 숨기지 않았다")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
