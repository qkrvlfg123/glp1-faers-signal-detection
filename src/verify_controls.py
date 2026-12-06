"""음성 대조 점검 (SPEC_대조 6).

    python src/verify_controls.py

**적힌 값을 읽지 않는다.** ROR 은 저장된 칸 수에서 다시 계산하고, 바탕은 대조 목록에서
다시 구하고, 판정은 범위에서 다시 낸다. 문서 검사는 절 단위로 범위를 잘라 본다.
"""
from __future__ import annotations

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
from docsec import sec                                     # noqa: E402

NC = ROOT / "results" / "negative_controls.json"
DOC = ROOT / "docs" / "대조.md"
SPEC = ROOT / "SPEC_대조.md"
RM = ROOT / "README.md"
GAME = ROOT / "docs" / "게임내용.md"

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
    if not NC.exists():
        print(f"[실패] {NC} 가 없다. build_controls.py 를 먼저 돌린다.")
        return 1
    s = json.loads(NC.read_text(encoding="utf-8"))
    doc = DOC.read_text(encoding="utf-8") if DOC.exists() else ""
    spec = SPEC.read_text(encoding="utf-8") if SPEC.exists() else ""
    rm = RM.read_text(encoding="utf-8") if RM.exists() else ""
    game = GAME.read_text(encoding="utf-8") if GAME.exists() else ""
    keys = [d["key"] for d in C.DRUGS]
    ko = {d["key"]: d["label_ko"] for d in C.DRUGS}
    ctrls = s["controls"]
    base = [c for c in ctrls if c["in_baseline"]]

    print("## 규칙을 먼저 적었는지")
    check("SPEC_대조 에 선정 기준이 있다",
          "2.2" in spec and "2,000건 이상" in spec, "기준이 SPEC 에 없다")
    check("SPEC 의 크기 기준과 자료의 값이 같다",
          s["rule"]["min_event_total"] == 2000 and s["rule"]["min_cell_a"] == 3,
          str(s["rule"]))
    check("SPEC 에 빼는 경로가 표로 있다",
          "저혈당·의식 저하" in spec and "구토·역류" in spec)
    check("판정을 중앙값이 아니라 범위로 한다고 적혀 있다",
          "범위" in s["rule"]["verdict_by"], s["rule"]["verdict_by"])

    print()
    print("## 세는 field")
    check("상품명 field 가 medicinalproduct 다",
          s["rule"]["product_field"] == "patient.drug.medicinalproduct.exact",
          s["rule"]["product_field"])
    check("brand_name 을 쓰지 않는 이유가 적혀 있다",
          "병용약" in s["rule"]["why_not_brand_name"])

    print()
    print("## 선정 기준이 지켜졌는지 — 다시 가린다")
    wrong = []
    for c in ctrls:
        expect = not c.get("excluded_by") and not c["fails_size"]
        if expect != c["in_baseline"]:
            wrong.append(c["ko"])
    check("바탕에 넣은 목록이 기준에서 그대로 다시 나온다", not wrong, str(wrong))
    for name in ("교통사고", "치아 파절"):
        c = next((x for x in ctrls if x["ko"] == name), None)
        check(f"1~6단계가 쓰던 '{name}' 이 기준에서 걸린다",
              c is not None and bool(c.get("excluded_by")),
              "걸러지지 않았다" if c else "목록에 없다")
        check(f"'{name}' 을 목록에서 지우지 않았다", c is not None)
    check("바탕에 넣은 대조가 3개 이상이다", len(base) >= 3, str(len(base)))
    check("바탕에 넣은 대조에 경로가 걸린 것이 없다",
          all(not c.get("excluded_by") for c in base),
          str([c["ko"] for c in base if c.get("excluded_by")]))
    check("바탕에 넣은 대조가 모두 크기 기준을 넘는다",
          all(c["n_event"] >= 2000 and all(c["rows"][k]["a"] >= 3 for k in keys)
              for c in base),
          str([c["ko"] for c in base
               if c["n_event"] < 2000 or any(c["rows"][k]["a"] < 3 for k in keys)]))

    print()
    print("## ROR 을 저장된 칸 수에서 다시 계산한다")
    bad = []
    for c in ctrls:
        for k in keys:
            r = c["rows"][k]
            cells = D.cells_from_totals(r["a"], s["n_drug"][k], c["n_event"],
                                        s["n_total"])
            again = D.evaluate(*cells)
            if abs(again["ror"] - r["ror"]) > 1e-9 or again["status"] != r["status"]:
                bad.append(f"{c['ko']}/{ko[k]}")
    check("대조 ROR 을 다시 계산해도 같다", not bad, str(bad[:3]))
    f = s["focus"]
    badf = []
    for k in keys:
        r = f["rows"][k]
        cells = D.cells_from_totals(r["a"], s["n_drug"][k], f["n_event"], s["n_total"])
        again = D.evaluate(*cells)
        if abs(again["ror"] - r["ror"]) > 1e-9:
            badf.append(ko[k])
    check(f"{f['outcome']} ROR 을 다시 계산해도 같다", not badf, str(badf))

    print()
    print("## 바탕을 대조 목록에서 다시 구한다")
    for k in keys:
        vals = sorted(c["rows"][k]["ror"] for c in base)
        b = s["baseline"][k]
        ok = (b["n"] == len(vals)
              and abs(b["median"] - statistics.median(vals)) < 1e-9
              and abs(b["min"] - vals[0]) < 1e-9
              and abs(b["max"] - vals[-1]) < 1e-9)
        check(f"{ko[k]} 바탕이 대조 목록에서 다시 나온다", ok,
              f"적힌 값 {b['median']:.4f}/{b['min']:.4f}/{b['max']:.4f}")

    print()
    print("## 판정을 범위에서 다시 낸다")
    for k in keys:
        b, r = s["baseline"][k], f["rows"][k]
        want = ("범위 밖 (위)" if r["ror"] > b["max"] else
                "범위 밖 (아래)" if r["ror"] < b["min"] else "범위 안")
        check(f"{ko[k]} 판정이 범위에서 다시 나온다", r["verdict"] == want,
              f"적힌 판정 {r['verdict']}, 다시 낸 판정 {want}")
    out_up = [k for k in keys if f["rows"][k]["verdict"] == "범위 밖 (위)"]
    check("범위 밖 (위) 인 약이 하나 이상이다", bool(out_up), "없다")

    print()
    print("## 견고성을 다시 돌린다")
    for k in keys:
        flips = []
        for drop in base:
            vals = sorted(c["rows"][k]["ror"] for c in base if c["pt"] != drop["pt"])
            r = f["rows"][k]["ror"]
            v = ("범위 밖 (위)" if r > vals[-1] else
                 "범위 밖 (아래)" if r < vals[0] else "범위 안")
            if v != f["rows"][k]["verdict"]:
                flips.append(drop["ko"])
        check(f"{ko[k]} 견고성이 다시 나온다",
              sorted(flips) == sorted(s["robustness"][k]),
              f"적힌 것 {s['robustness'][k]}, 다시 낸 것 {flips}")

    print()
    print("## 상품명 짝 — 가설대로인지, 어긋나는 것이 있는지")
    pairs = s["indication_pairs"]
    check("짝지을 수 없는 성분에 이유가 적혀 있다",
          all(p.get("why") for p in pairs if not p["comparable"]),
          str([p["label_ko"] for p in pairs
               if not p["comparable"] and not p.get("why")]))
    cmp_pairs = [p for p in pairs if p["comparable"]]
    check("짝지을 수 있는 성분이 둘 이상이다", len(cmp_pairs) >= 2, str(len(cmp_pairs)))
    wrongp = []
    for p in cmp_pairs:
        for pt in ("ROAD TRAFFIC ACCIDENT", "HYPOGLYCAEMIA", "TOOTH FRACTURE"):
            e = p[pt]
            if e["as_predicted"] != (e["diabetes"] > e["obesity"]):
                wrongp.append(f"{p['label_ko']}/{pt}")
    check("'가설대로' 표시가 두 값에서 다시 나온다", not wrongp, str(wrongp))
    against = [p["label_ko"] for p in cmp_pairs
               if not p["ROAD TRAFFIC ACCIDENT"]["as_predicted"]]

    print()
    print("## 문서가 자료와 어긋나지 않는지")
    check("문서가 있다", bool(doc), "docs/대조.md 가 없다")
    s_why = sec(doc, "## 1.")
    check("1절이 음성 대조를 넣는 이유를 적는다",
          "자" in s_why and ("치우침" in s_why or "편향" in s_why),
          "이유가 1절에 없다")
    # 범위 밖인 약만 범위 밖이라고 적어야 한다. 네 약 모두라고 적으면 걸린다
    s_focus = sec(doc, "### 4.2")
    for k in keys:
        v = f["rows"][k]["verdict"]
        want = f"{ko[k]}" in s_focus
        check(f"4.2 절이 {ko[k]} 를 적는다", want, "그 약이 없다")
    check("범위 안으로 들어간 약을 '신호' 라고 적지 않는다",
          "네 약 모두 바탕 밖" not in doc and "모두 신호" not in doc,
          "범위 안인 약을 신호로 적었다")
    # 4.3 절이 그 구분을 적는 자리다. 4.2 만 보면 4.3 을 고쳐도 통과한다
    s_mean = sec(doc, "### 4.3")
    check("4.3 절이 '범위 안' 과 '일어나지 않는다' 를 가른다",
          "구별되지 않는다" in s_mean
          and "범위 안인 약에서는 탈모가 일어나지 않는다" not in s_mean,
          "범위 안을 '없다' 로 바꿔 적었다")
    check("범위 밖인 약을 이름으로 적는다",
          all(ko[k] in s_focus for k in out_up), str(out_up))
    # 가설에 어긋난 성분을 적어야 한다. 이쪽이 이 단계에서 숨기기 쉬운 자리다
    # 어긋난 성분의 이름은 다른 절의 표에도 나온다. **짝을 적은 자리**에서 본다
    s_pair = sec(doc, "### 3.2")
    if against:
        check("3.2 절이 가설에 어긋난 성분을 이름으로 적는다",
              all(a in s_pair for a in against), str(against))
        check("3.2 절이 그 성분을 '반대' 라고 적는다",
              "반대" in s_pair, "어긋났다는 말이 없다")
        # 낱말을 통째로 막으면 **부정문도 못 쓴다** ("세 성분 모두에서 맞지는
        # 않았다" 가 걸렸다). 긍정으로 단정하는 꼴만 막는다
        claims = [c for c in ("모두 가설대로", "모두 맞았다", "모두 예측대로")
                  if c in doc]
        check("가설이 다 맞았다고 단정하지 않는다", not claims, str(claims))
    check("brand_name 을 쓰지 않는 이유를 문서가 적는다",
          "병용약" in doc and "brand_name" in doc)
    # 바탕이 약마다 다른 것이 이 단계의 요점이다
    check("약마다 바탕 중앙값이 다른 것을 문서가 수로 적는다",
          sum(1 for k in keys
              if f"{s['baseline'][k]['median']:.2f}" in doc) >= 3,
          "중앙값이 문서에 없다")
    check("1단계의 ROR 을 고치지 않았다는 것을 문서가 적는다",
          "고치지 않" in doc and ("읽는 법" in doc or "읽는 방식" in doc))

    print()
    print("## 기존 결론을 제한한 것을 그 자리에 적었는지")
    # "대조.md" 나 "바탕" 이 그 문서 어딘가에 있는지만 보면 느슨하다 — 실제로 2.3 절에
    # 그 말을 새로 적자 이 검사가 저절로 헐거워졌다. **제한 블록 자체**를 본다
    marker = "**나중에 제한된 것 (9단계).**"
    meds = [f"{s['baseline'][k]['median']:.2f}" for k in keys]
    check("게임내용의 순위 주장 바로 옆에 제한 블록이 있다", marker in game,
          "순위 주장 옆에 제한이 없다")
    blk = game[game.find(marker):game.find(marker) + 900] if marker in game else ""
    check("제한 블록이 약마다의 바탕 중앙값을 수로 적는다",
          sum(1 for m in meds if m in blk) >= 3, f"중앙값 {meds} 가 블록에 없다")
    check("제한 블록이 단계적 관계가 받쳐지지 않는다고 적는다",
          "받쳐지지 않" in blk, "무엇이 제한됐는지가 없다")
    # "대조.md" 만 보면 안 된다 — README 에 `출처대조.md` 가 따로 있어서 그냥 통과한다
    check("README 한계가 바탕 보정을 적고 문서로 이어 준다",
          "[docs/대조.md](docs/대조.md)" in rm and "읽는 법을 고쳤다" in rm,
          "한계에서 바탕 보정이나 문서 연결이 빠졌다")
    check("README 가 새 스크립트를 적는다",
          "build_controls.py" in rm and "verify_controls.py" in rm)
    check("그림 fig17_controls.png 가 있다",
          (ROOT / "figures" / "fig17_controls.png").exists(), "없다")

    print()
    print("=" * 60)
    if _bad:
        print(f"일치 {_ok}개, 불일치 {len(_bad)}개")
        for n, dt in _bad:
            print(f"  FAIL: {n}" + (f" — {dt}" if dt else ""))
        return 1
    print(f"일치 {_ok}개 — 음성 대조를 기준대로 고르고 바탕으로 읽었다")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
