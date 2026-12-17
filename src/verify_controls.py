"""음성 대조 점검 (SPEC_대조 6).

    python src/verify_controls.py

**적힌 값을 읽지 않습니다.** ROR 은 저장된 칸 수에서 다시 계산하고, 바탕은 대조 목록에서
다시 구하고, 판정은 범위에서 다시 냅니다. 문서 검사는 절 단위로 범위를 잘라 봅니다.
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
    print("## 결과 14개 확장 (대조 4.4~4.5)")
    oc = s.get("outcomes", {})
    import csv as _csv
    pri = {}
    with (ROOT / "results" / "signals.csv").open(encoding="utf-8") as fh:
        for r in _csv.DictReader(fh):
            if r["analysis"] == "primary":
                pri[(r["drug"], r["outcome"])] = r
    check(f"결과 {len(C.OUTCOMES)}개가 모두 있다",
          len(oc) == len(C.OUTCOMES), str(sorted(oc)))
    # **적힌 ROR 을 믿지 않습니다.** signals.csv 의 2x2 칸에서 다시 계산합니다
    badv, badr = [], []
    for g, row in oc.items():
        for k, r in row.items():
            src = pri.get((k, g))
            if not src:
                badr.append(f"{k}/{g} 가 signals.csv 에 없다")
                continue
            again = D.evaluate(int(src["a"]), int(src["b"]),
                               int(src["c"]), int(src["d"]))
            if abs(again["ror"] - r["ror"]) > 1e-9:
                badr.append(f"{k}/{g} {r['ror']:.4f}!={again['ror']:.4f}")
            b = s["baseline"][k]
            want = ("범위 밖 (위)" if again["ror"] > b["max"] else
                    "범위 밖 (아래)" if again["ror"] < b["min"] else "범위 안")
            if want != r["verdict"]:
                badv.append(f"{k}/{g} {r['verdict']}!={want}")
    check("ROR 을 signals.csv 의 칸에서 다시 계산해도 같다", not badr, str(badr[:3]))
    check("판정을 바탕에서 다시 지어도 같다", not badv, str(badv[:3]))

    # 양성 대조 구실 — 위장관 증상이 네 약 모두에서 벗어나야 이 자를 쓸 수 있습니다.
    # 다 깎여 내려오면 '범위 안' 은 아무것도 뜻하지 않습니다
    gi = [g for g in ("nausea", "vomiting", "constipation", "gastric_emptying")
          if g in oc]
    notout = [f"{k}/{g}" for g in gi for k, r in oc[g].items()
              if r["verdict"] != "범위 밖 (위)"]
    check("위장관 증상 넷은 네 약 모두에서 바탕을 벗어난다 (자가 작동한다)",
          not notout, str(notout))

    # 갈리는 칸을 다시 지어 봅니다
    want_moved = set()
    for g, row in oc.items():
        for k, r in row.items():
            if ((r["status"] in ("signal", "discordant"))
                    != (r["verdict"] == "범위 밖 (위)")):
                want_moved.add((k, g))
    got_moved = {(m["drug"], m["outcome"]) for m in s.get("moved", [])}
    check("1단계와 갈리는 칸 목록을 다시 지어도 같다", want_moved == got_moved,
          str(sorted(want_moved ^ got_moved)))

    s44 = sec(doc, "### 4.4")
    s45 = sec(doc, "### 4.5")
    check("4.4 절에 결과 14개가 모두 적혀 있다",
          all(o["label_ko"] in s44 for o in C.OUTCOMES),
          str([o["label_ko"] for o in C.OUTCOMES if o["label_ko"] not in s44]))
    # 값이 그 절 **어딘가에** 있는지만 보면 뚫린다 — 바로 위 큰 표에 같은 수가
    # 이미 있어서, 갈리는 칸의 표를 지워도 그냥 통과했습니다. **줄 단위로** 봅니다
    lines44 = [" ".join(ln.split()) for ln in s44.splitlines()]
    miss = []
    for m in s["moved"]:
        want = (m["drug_ko"], m["outcome_ko"], f"{m['ror']:.2f}")
        if not any(all(w in ln for w in want) for ln in lines44):
            miss.append("/".join(want))
    check("갈리는 칸이 약·결과·값을 한 줄에 담아 4.4 절에 적혀 있다",
          not miss, str(miss))
    # 갈리는 칸이 한 약에 몰린 것은 유리한 사실이 아닙니다. 지우면 걸려야 합니다.
    # "모두" 와 약 이름은 그 절의 다른 자리에도 있으므로 **붙은 꼴**을 요구합니다
    only = sorted({m["drug_ko"] for m in s["moved"]})
    flat44 = "".join(s44.split())
    if len(only) == 1:
        said = f"모두{only[0]}" in flat44
        denied = any(w in flat44 for w in ("약마다흩어져", "방향도제각각",
                                           "여러약에걸쳐"))
        check("갈리는 칸이 한 약에 몰린 것을 4.4 절이 그대로 적는다",
              said and not denied, f"{only[0]} 에 몰렸다 (적었나={said})")
    else:
        check("갈리는 칸이 여러 약에 걸쳐 있다", True, str(only))
    check("4.5 절이 바탕 너비를 수로 적는다",
          all(f"{s['baseline'][k]['max'] / s['baseline'][k]['min']:.1f}배"
              in s45 for k in keys),
          str([k for k in keys
               if f"{s['baseline'][k]['max'] / s['baseline'][k]['min']:.1f}배"
               not in s45]))
    check("4.5 절이 '범위 안' 을 신호 없음으로 읽지 말라고 적는다",
          "구별하지 못한다" in s45 and "일어나지 않는다" in s45,
          "둔한 자와 없는 신호를 가르지 않았다")
    check("4.5 절이 자가 무뎌지는 쪽을 숨기지 않는다",
          # 종결이 "때문이다" 에서 "때문" 으로 바뀌어도 같은 말이므로 어미는 빼고 봅니다
          "무디기 때문" in s45, "방법의 한계가 없다")
    check("그림 fig18 이 있다",
          (ROOT / "figures" / "fig18_outcomes_vs_baseline.png").exists(), "없다")

    print()
    print("## 반론 문서가 자료와 어긋나지 않는지")
    reb_p = ROOT / "docs" / "반론.md"
    check("docs/반론.md 가 있다", reb_p.exists(), "없다")
    reb = reb_p.read_text(encoding="utf-8") if reb_p.exists() else ""
    # 바탕 범위와 너비를 **다시 계산해** 문서와 맞춥니다
    for k in ("semaglutide", "tirzepatide"):
        b = s["baseline"][k]
        want = f"{b['min']:.2f}~{b['max']:.2f}"
        check(f"반론 1 이 {ko[k]} 바탕 범위를 자료대로 적는다",
              want in reb, want)
    bw = s["baseline"]["semaglutide"]
    check("반론 1 이 바탕 너비를 자료대로 적는다",
          f"{bw['max'] / bw['min']:.1f}배" in reb, f"{bw['max'] / bw['min']:.1f}배")
    inside = sum(1 for g in s.get("outcomes", {})
                 if s["outcomes"][g].get("semaglutide", {}).get("verdict") == "범위 안")
    check("반론 1 이 띠 안에 든 결과 수를 자료대로 적는다",
          f"14개 중 {inside}개" in reb, f"14개 중 {inside}개")
    # 반론을 변호로 바꿔 버리지 않았는지
    flat = "".join(reb.split())
    check("반론 1 이 지적을 받아들인다",
          "전부맞습니다" in flat, "맞는 부분을 적지 않았다")
    check("세 반론 모두 '그래도 남는 것' 을 적는다",
          reb.count("**그래도 남는 것") >= 3, str(reb.count("**그래도 남는 것")))
    for bad in ("문제없다", "반박한다", "틀린 지적이다"):
        check(f"반론 문서가 '{bad}' 로 받아치지 않는다", bad not in reb, bad)

    print()
    print("## 설계 문서가 자료와 어긋나지 않는지")
    dz_p = ROOT / "docs" / "설계.md"
    check("docs/설계.md 가 있다", dz_p.exists(), "없다")
    dz = dz_p.read_text(encoding="utf-8") if dz_p.exists() else ""
    bs = s["baseline"]["semaglutide"]
    check("설계 5 가 바탕 범위를 자료대로 적는다",
          f"{bs['min']:.2f}~{bs['max']:.2f}" in dz, f"{bs['min']:.2f}~{bs['max']:.2f}")
    check("설계 5 가 바탕 너비를 자료대로 적는다",
          f"{bs['max'] / bs['min']:.1f}배" in dz, f"{bs['max'] / bs['min']:.1f}배")
    ins = sum(1 for g in s.get("outcomes", {})
              if s["outcomes"][g].get("semaglutide", {}).get("verdict") == "범위 안")
    check("설계 5 가 띠 안에 든 결과 수를 자료대로 적는다",
          f"14개 중 {ins}개" in dz, f"14개 중 {ins}개")
    tz = s["baseline"]["tirzepatide"]
    check("설계 5 가 터제파타이드 바탕 중앙값을 자료대로 적는다",
          f"{tz['median']:.2f}" in dz, f"{tz['median']:.2f}")
    # 역방향 시험 수를 세어 문서와 맞춥니다. 적어 두고 늘리지 않으면 낡습니다.
    # 줄 모양으로 세면 들여쓰기가 다른 파일에서 빗나갑니다. 구문으로 셉니다
    import ast as _ast
    n_mut = 0
    for mf in sorted((ROOT / "tests").glob("selftest_*mutations.py")):
        tree = _ast.parse(mf.read_text(encoding="utf-8"))
        for node in tree.body:
            if (isinstance(node, _ast.Assign)
                    and any(getattr(t, "id", "") == "CASES" for t in node.targets)
                    and isinstance(node.value, (_ast.List, _ast.Tuple))):
                n_mut += len(node.value.elts)
    check("설계 3 이 역방향 시험 수를 실제 개수대로 적는다",
          f"{n_mut}가지" in dz, f"실제 {n_mut}가지")
    check("설계 문서가 하지 못하는 것을 적는다",
          "이 설계가 하지 못하는 것" in dz and "틀린 결론은 가능합니다" in dz,
          "한계 절이 없다")
    for bad in ("완벽", "빈틈이 없다", "모두 막는다"):
        check(f"설계 문서가 '{bad}' 로 적지 않는다", bad not in dz, bad)

    print()
    print("## 한 번만 읽은 수 — 출처 파일과 문서가 맞는지")
    fp_p = ROOT / "data" / "sources" / "field_probe.json"
    check("field_probe.json 이 있다", fp_p.exists(), "없다")
    fp = json.loads(fp_p.read_text(encoding="utf-8")) if fp_p.exists() else {}
    dcheck_p = ROOT / "docs" / "데이터점검.md"
    dcheck = dcheck_p.read_text(encoding="utf-8") if dcheck_p.exists() else ""
    # 수가 문서 **어딘가에** 있는지만 보면 뚫립니다. 그 줄에 낱말과 수가 함께 있는지 봅니다
    docs_txt = {"데이터점검 2": dcheck, "데이터점검 2.1": dcheck, "대조 3.1": doc}
    gone = []
    for it in fp.get("items", []):
        t = docs_txt.get(it["doc"], "")
        want = f"{it['count']:,}" if it["count"] >= 1000 else str(it["count"])
        lines = [" ".join(l.split()) for l in t.splitlines() if l.strip().startswith("|")]
        # 표 꼴이 둘이다 — 약이 줄인 표(2.1·3.1)와 field 가 줄인 표(2절)입니다.
        # 어느 쪽이든 **줄 이름과 수가 한 줄에** 있어야 합니다
        tail = it["field"].split("patient.drug.")[-1]
        if not any(want in l and (it["term"] in l or tail in l) for l in lines):
            gone.append(f"{it['doc']}/{it['term']} {want}")
    check("한 번만 읽은 수가 모두 그 문서의 같은 줄에 적혀 있다", not gone, str(gone[:4]))
    check("출처 파일이 되풀이할 수 없다고 적는다",
          fp.get("reproducible_offline") is False, str(fp.get("reproducible_offline")))
    for k in ("why_not", "read_on", "how_to_recheck"):
        check(f"출처 파일에 {k} 가 있다", bool(fp.get(k)), "없다")
    check("항목마다 질의 글자가 있다",
          all(it.get("query", "").startswith("https://api.fda.gov/")
              for it in fp.get("items", [])), "빠진 항목이 있다")
    # 과장된 재현 주장을 되돌리면 잡습니다
    flat_dc = "".join(dcheck.split())
    check("데이터점검이 '수치는 전부 data_checks.json 에 있다' 고 적지 않는다",
          "수치는전부[`results/data_checks.json`]" not in flat_dc,
          "되풀이할 수 없는 수까지 그 파일에 있다고 적혀 있다")
    # 한 번 나오는지만 보면, 두 자리 중 하나를 지워도 통과합니다. 실제로 놓쳤습니다.
    # 되풀이할 수 없는 수가 든 표가 둘이므로 **두 자리 다** 요구합니다
    check("데이터점검이 한 번만 읽은 수라고 두 자리에서 밝힌다",
          flat_dc.count("한번만읽은수") >= 2 and dcheck.count("field_probe.json") >= 3,
          f"'한 번만 읽은 수' {flat_dc.count('한번만읽은수')}곳, "
          f"출처 파일 가리킴 {dcheck.count('field_probe.json')}곳")
    check("데이터점검이 앞서 틀리게 적었다는 것을 남긴다",
          "틀렸습니다" in dcheck, "되돌린 기록이 없다")
    check("대조 3.1 이 다시 던지면 다른 수가 나온다고 적는다",
          "다시던지면다른" in "".join(doc.split()), "적지 않았다")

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
    # 범위 밖인 약만 범위 밖이라고 적어야 합니다. 네 약 모두라고 적으면 걸립니다
    s_focus = sec(doc, "### 4.2")
    for k in keys:
        v = f["rows"][k]["verdict"]
        want = f"{ko[k]}" in s_focus
        check(f"4.2 절이 {ko[k]} 를 적는다", want, "그 약이 없다")
    check("범위 안으로 들어간 약을 '신호' 라고 적지 않는다",
          "네 약 모두 바탕 밖" not in doc and "모두 신호" not in doc,
          "범위 안인 약을 신호로 적었다")
    # 4.3 절이 그 구분을 적는 자리입니다. 4.2 만 보면 4.3 을 고쳐도 통과합니다
    s_mean = sec(doc, "### 4.3")
    check("4.3 절이 '범위 안' 과 '일어나지 않는다' 를 가른다",
          "구별되지 않는다" in s_mean
          and "범위 안인 약에서는 탈모가 일어나지 않는다" not in s_mean,
          "범위 안을 '없다' 로 바꿔 적었다")
    check("범위 밖인 약을 이름으로 적는다",
          all(ko[k] in s_focus for k in out_up), str(out_up))
    # 가설에 어긋난 성분을 적어야 합니다. 이쪽이 이 단계에서 숨기기 쉬운 자리입니다
    # 어긋난 성분의 이름은 다른 절의 표에도 나옵니다. **짝을 적은 자리**에서 봅니다
    s_pair = sec(doc, "### 3.2")
    if against:
        check("3.2 절이 가설에 어긋난 성분을 이름으로 적는다",
              all(a in s_pair for a in against), str(against))
        check("3.2 절이 그 성분을 '반대' 라고 적는다",
              "반대" in s_pair, "어긋났다는 말이 없다")
        # 낱말을 통째로 막으면 **부정문도 못 씁니다** ("세 성분 모두에서 맞지는
        # 않았습니다" 가 걸렸습니다). 긍정으로 단정하는 꼴만 막습니다
        claims = [c for c in ("모두 가설대로", "모두 맞았다", "모두 예측대로")
                  if c in doc]
        check("가설이 다 맞았다고 단정하지 않는다", not claims, str(claims))
    check("brand_name 을 쓰지 않는 이유를 문서가 적는다",
          "병용약" in doc and "brand_name" in doc)
    # 바탕이 약마다 다른 것이 이 단계의 요점입니다
    check("약마다 바탕 중앙값이 다른 것을 문서가 수로 적는다",
          sum(1 for k in keys
              if f"{s['baseline'][k]['median']:.2f}" in doc) >= 3,
          "중앙값이 문서에 없다")
    check("1단계의 ROR 을 고치지 않았다는 것을 문서가 적는다",
          "고치지 않" in doc and ("읽는 법" in doc or "읽는 방식" in doc))

    print()
    print("## 기존 결론을 제한한 것을 그 자리에 적었는지")
    # "대조.md" 나 "바탕" 이 그 문서 어딘가에 있는지만 보면 느슨하다 — 실제로 2.3 절에
    # 그 말을 새로 적자 이 검사가 저절로 헐거워졌습니다. **제한 블록 자체**를 봅니다
    marker = "**나중에 제한된 것 (9단계).**"
    meds = [f"{s['baseline'][k]['median']:.2f}" for k in keys]
    check("게임내용의 순위 주장 바로 옆에 제한 블록이 있다", marker in game,
          "순위 주장 옆에 제한이 없다")
    blk = game[game.find(marker):game.find(marker) + 900] if marker in game else ""
    check("제한 블록이 약마다의 바탕 중앙값을 수로 적는다",
          sum(1 for m in meds if m in blk) >= 3, f"중앙값 {meds} 가 블록에 없다")
    check("제한 블록이 단계적 관계가 받쳐지지 않는다고 적는다",
          "받쳐지지 않" in blk, "무엇이 제한됐는지가 없다")
    # "대조.md" 만 보면 안 됩니다. README 에 `출처대조.md` 가 따로 있어서 그냥 통과합니다
    # 링크가 README **어딘가에** 있는지만 보면 뚫린다 — 한계를 하나 더 쓰면서
    # 같은 링크를 또 달자 이 검사가 저절로 헐거워졌습니다. **그 항목 안에서** 봅니다
    def lim_item(text: str, phrase: str) -> str:
        """번호 매긴 한계 항목 중 phrase 를 담은 것만 떼어 낸다."""
        i = text.find(phrase)
        if i < 0:
            return ""
        br = '\n\n'
        j = text.rfind(br, 0, i)
        k = text.find(br, i)
        return text[(j if j >= 0 else 0):(k if k >= 0 else len(text))]

    it37 = lim_item(rm, "읽는 법을 고쳤습니다")
    check("README 한계가 바탕 보정을 적고 그 항목에서 문서로 이어 준다",
          bool(it37) and "[docs/대조.md](docs/대조.md)" in it37,
          "바탕 보정 한계에 문서 연결이 없다")
    # 9단계 확장의 한계도 같은 방식으로 봅니다
    it38 = lim_item(rm, "자가 무뎌집니다")
    need = [f"{m['ror']:.2f}" for m in s["moved"]]
    check("README 한계가 결과 14개 확장을 적는다", bool(it38), "없다")
    check("그 한계가 갈리는 칸의 값을 빼지 않고 적는다",
          all(v in it38 for v in need),
          str([v for v in need if v not in it38]))
    check("그 한계가 '범위 안' 을 신호 없음으로 읽지 말라고 적는다",
          # 종결이 "뜻이다" 에서 "뜻" 으로 바뀌어도 같은 말이므로 어미는 빼고 봅니다
          "구별하지 못한다는 뜻" in it38, "둔한 자와 없는 신호를 섞었다")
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
