"""한국 급여 심사·DUR 출처 점검 (SPEC_변화 8.4).

    python src/verify_reimbursement.py

**적힌 비율을 읽지 않습니다.** 빈도에서 다시 계산합니다. 그리고 문서가 자료와 어긋나는
말을 하지 않는지 봅니다. 맞는 말이 하나 있는지만 보면, 틀린 말이 **같이** 있어도
통과합니다. 이 저장소에서 그 함정에 세 번 걸렸습니다 (트러블슈팅 35).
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
SRC = ROOT / "data" / "sources" / "reimbursement_korea.json"
DOC = ROOT / "docs" / "변화.md"
SPEC = ROOT / "SPEC_변화.md"
RM = ROOT / "README.md"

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
    if not SRC.exists():
        print(f"[실패] {SRC} 가 없다. build_reimbursement_source.py 를 먼저 돌린다.")
        return 1
    s = json.loads(SRC.read_text(encoding="utf-8"))
    it = s["items"]
    doc = DOC.read_text(encoding="utf-8") if DOC.exists() else ""
    spec = SPEC.read_text(encoding="utf-8") if SPEC.exists() else ""
    rm = RM.read_text(encoding="utf-8") if RM.exists() else ""

    print("## 출처의 꼴")
    check("항목마다 kind 가 정해진 세 값 중 하나다",
          all(v["kind"] in ("primary", "secondary", "absent") for v in it.values()),
          str([k for k, v in it.items()
               if v["kind"] not in ("primary", "secondary", "absent")]))
    check("1차 출처로 확인한 항목이 있다",
          sum(1 for v in it.values() if v["kind"] == "primary") >= 1)
    check("없다고 적은 항목마다 찾아본 것과 이유가 있다",
          all(v.get("searched") and v.get("why")
              for v in it.values() if v["kind"] == "absent"),
          str([k for k, v in it.items()
               if v["kind"] == "absent" and not (v.get("searched") and v.get("why"))]))
    check("1차·2차 항목마다 출처가 적혀 있다",
          all(v.get("citation") for v in it.values() if v["kind"] != "absent"),
          str([k for k, v in it.items()
               if v["kind"] != "absent" and not v.get("citation")]))
    check("항목마다 한계가 적혀 있다",
          all(v.get("limits") for v in it.values()),
          str([k for k, v in it.items() if not v.get("limits")]))
    check("세어 둔 개수가 항목에서 다시 나온다",
          all(s["counts"][k] == sum(1 for v in it.values() if v["kind"] == k)
              for k in ("primary", "secondary", "absent")),
          str(s["counts"]))

    print()
    print("## DUR 표 — 비율을 빈도에서 다시 계산한다")
    t = it["kr_dur_wegovy_override"]["table"]
    check("항목별 경고의 합이 전체 경고와 같다",
          sum(r["경고"] for r in t["항목"]) == t["경고"],
          f"{sum(r['경고'] for r in t['항목']):,} vs {t['경고']:,}")
    check("항목별 유지의 합이 전체 유지와 같다",
          sum(r["유지"] for r in t["항목"]) == t["유지"],
          f"{sum(r['유지'] for r in t['항목']):,} vs {t['유지']:,}")
    check("경고가 점검보다 많지 않다", t["경고"] <= t["점검"])
    check("항목마다 유지가 경고보다 많지 않다",
          all(r["유지"] <= r["경고"] for r in t["항목"]))
    off = []
    for r in t["항목"]:
        got = round(r["유지"] / r["경고"] * 100, 1)
        if abs(got - r["미변경률"]) > 0.1:
            off.append(f"{r['항목']} {r['미변경률']} vs {got}")
    check("미변경률이 모두 빈도에서 0.1 안으로 나온다", not off, str(off))
    # 작은 어긋남을 조용히 넘기지 않습니다
    rough = [r["항목"] for r in t["항목"]
             if round(r["유지"] / r["경고"] * 100, 1) != r["미변경률"]]
    note = it["kr_dur_wegovy_override"].get("rounding_note", "")
    check("사사오입과 어긋나는 항목을 rounding_note 가 이름까지 적는다",
          all(x in note for x in rough) and bool(rough) == bool(note),
          f"어긋남 {rough}, 기록 {'있다' if note else '없다'}")
    check("전체 미변경률 97.3% 가 빈도에서 나온다",
          abs(round(t["유지"] / t["경고"] * 100, 1) - 97.3) <= 0.1,
          str(round(t["유지"] / t["경고"] * 100, 1)))

    print()
    print("## 기관 쏠림 — 평균과 배수를 다시 계산한다")
    c = it["kr_dur_wegovy_override"]["concentration"]
    check("상위10 기관당 평균 x 10 이 상위10 합계와 같다",
          abs(c["위고비 상위10 기관당 평균"] * 10 - c["위고비 상위10 기관 점검"]) <= 10,
          str(c["위고비 상위10 기관당 평균"] * 10))
    check("191배가 두 평균의 비에서 나온다",
          abs(c["위고비 상위10 기관당 평균"] / c["전체 기관당 평균"] - c["배수"]) <= 1,
          str(round(c["위고비 상위10 기관당 평균"] / c["전체 기관당 평균"], 1)))
    check("상위10 비중 18.6% 가 점검 수에서 나온다",
          abs(round(c["위고비 상위10 기관 점검"] / t["점검"] * 100, 1)
              - c["위고비 상위10 비중"]) <= 0.1,
          str(round(c["위고비 상위10 기관 점검"] / t["점검"] * 100, 1)))

    print()
    print("## 중복 처방 — 연도별 합과 합계의 차이")
    d = it["kr_dur_duplicate_glp1"]["by_year"]
    gap = d["합계"] - (d["2025년"] + d["2026년 1~8월"])
    check("연도별 합이 합계를 넘지 않는다", gap >= 0, str(gap))
    check("연도별 합과 합계의 차이를 한계가 수까지 적는다",
          (not gap) or str(gap) in it["kr_dur_duplicate_glp1"]["limits"],
          f"차이 {gap}")

    print()
    print("## 연령 — 20대와 30대를 합친 값인지")
    a = it["kr_mounjaro_overtook"]["age"]
    band = {b["대"]: b["비율"] for b in a["구간"]}
    check("20대 + 30대가 52.9 와 맞는다",
          abs(band["20대"] + band["30대"] - a["마운자로 20·30대 비중"]) <= 0.05,
          str(band["20대"] + band["30대"]))
    check("구간의 합이 100을 넘지 않는다", sum(band.values()) <= 100,
          str(sum(band.values())))
    check("20대만 보면 52.9 보다 훨씬 작다는 것이 자료에 남아 있다",
          band["20대"] < 20, str(band["20대"]))

    print()
    print("## 약평위 — 1차 출처로 본 것")
    n = it["kr_not_yet_reviewed"]
    check("확인한 회차 목록이 있다", bool(n.get("checked")))
    ck = n["checked"]
    apply_day = "2026-10-07"
    after = [x for x in ck if x["날짜"] >= apply_day]
    check("신청일 이후 회차를 두 번 이상 확인했다", len(after) >= 2,
          str([x["회차"] for x in after]))
    check("확인한 회차에 위고비가 있는 것이 없다",
          all(x["위고비"] == "없음" for x in ck),
          str([x["회차"] for x in ck if x["위고비"] != "없음"]))
    check("회차마다 보도자료 번호가 적혀 있다",
          all(isinstance(x.get("brdBltNo"), int) for x in ck))
    check("신청일보다 앞선 회차는 세지 않았다고 적혀 있다",
          any("신청일보다 앞선다" in x.get("비고", "") for x in ck
              if x["날짜"] < apply_day),
          "앞선 회차에 설명이 없다")

    print()
    print("## 문서가 자료와 어긋나지 않는지")
    check("문서가 급여 심사 경과를 적는다", "급여" in doc and "약제급여평가위원회" in doc)
    # 심의 전인데 급여가 됐다고 적으면 안 됩니다. 맞는 말이 있는지가 아니라
    # **틀린 말이 없는지**를 봅니다
    wrong = [w for w in ("급여가 결정됐다", "급여 적용이 결정", "급여화됐다",
                         "건강보험이 적용된다", "급여 기준이 확정") if w in doc]
    check("'급여가 결정됐다' 류의 말이 문서에 없다", not wrong, str(wrong))
    check("아직 심의 전이라는 것을 문서가 적는다",
          "심의" in doc and ("아직" in doc or "전이다" in doc or "받지 않았다" in doc))
    check("1차 출처로 확인한 회차 셋을 문서가 날짜까지 적는다",
          all(x["날짜"] in doc for x in ck),
          str([x["날짜"] for x in ck if x["날짜"] not in doc]))
    # 기사 제목을 그대로 옮기면 틀리는 자리
    # 틀린 꼴을 아예 금지하면 **그것을 지적하는 글도 못 씁니다.** 그래서 나타나는 것은
    # 막지 않고, 나타난 자리마다 '제목' 이라는 말이 가까이 있는지를 봅니다. 지적 없이
    # 단정하면 걸립니다
    loose = []
    for pat in ("20대가 52.9", "20대 52.9", "20대가 53%"):
        k = 0
        while (k := doc.find(pat, k)) >= 0:
            # 앞 글자가 따옴표면 **인용**이고, 아니면 **단정**입니다. 거리로 보면
            # 가까이 있는 다른 문장이 받쳐 줘서 그냥 통과합니다
            if doc[k - 1:k] not in ("'", '"', "‘", "“", "「"):
                loose.append(f"{pat} (따옴표 밖)")
            k += 1
    check("20대 비중을 52.9%·53% 로 단정하지 않는다 (따옴표 안 인용만 허용한다)",
          not loose, str(loose))
    check("기사 제목이 본문과 다르다는 것을 문서가 적는다",
          "제목" in sec(doc, "### 5.5"), "5.5 절에 제목 지적이 없다")
    check("52.9% 가 20·30대를 합친 값이라는 것을 문서가 밝힌다",
          "52.9" in doc and ("20·30대" in doc or "20대와 30대" in doc),
          "합친 값이라는 설명이 없다")
    check("20대만의 값 16.9% 를 문서가 함께 적는다", "16.9" in doc)
    check("DUR 미변경률을 문서가 적는다", "97.3" in doc)
    s53 = sec(doc, "### 5.3")
    check("5.3 절의 표가 경고가 뜬 비율 76.9% 를 적는다",
          s53.count("76.9") >= 2,
          "표와 설명 두 자리에 있어야 한다. 미변경률만 남기면 수가 커 보인다")
    check("'경고에 강제력이 없다' 는 성질을 문서가 적는다",
          "강제력" in doc or "강제하지" in doc)
    # 수를 세게 읽는 것을 막는 말이 있어야 합니다
    check("미변경이 곧 부적절한 처방이라는 뜻이 아니라고 문서가 적는다",
          "부적절" in doc and ("뜻이 아닙니다" in doc or "뜻은 아닙니다" in doc),
          "미변경률을 그대로 오남용으로 읽게 둔다")
    s56 = sec(doc, "### 5.6")
    check("5.6 절이 '원자료를 받지 못했다' 를 그 자리에서 적는다",
          "원자료를 받지 못했다" in s56,
          "다른 절에 같은 말이 있어도 이 자리에 없으면 걸린다")
    check("사사오입 어긋남을 문서가 적는다",
          (not rough) or "96.4" in doc, "0.05%p 차이를 적지 않았다")

    print()
    print("## 풀지 못한 충돌 — 네 날짜를 다 적었는지")
    app = it["kr_application_date"]
    dates = app.get("conflict_dates", [])
    s57 = sec(doc, "### 5.7")
    check("충돌에 날짜 목록이 있다", len(dates) >= 3, str(dates))
    check("5.7 절이 충돌하는 날짜를 하나도 빼지 않고 적는다",
          all(d in s57 for d in dates),
          str([d for d in dates if d not in s57]))
    check("충돌을 한쪽으로 정리하지 않는다",
          "풀지 못했습니다" in s57 and "고를 자료가 없습니다" in s57,
          "어느 쪽이 맞다고 적었다")
    # 내가 틀리게 적어 둔 것을 지우지 않고 남겼는지
    check("잘못 적어 둔 것을 지우지 않고 기록으로 남긴다",
          bool(app.get("conflict_note")) and "틀렸습니다" in s57,
          "번복 기록이 없다")
    check("'신청하지 않았다는 보도' 를 사실처럼 적지 않는다",
          "그런 보도는 없습니다" in s57
          or "하지 않았다고 답한 보도가 따로 있다" not in s57,
          "확인하지 않은 보도를 충돌로 적었다")

    print()
    print("## SPEC 과 README")
    check("SPEC 에 이 단계의 절을 먼저 적었다",
          "## 8." in spec and "8.4" in spec and "급여" in spec,
          "SPEC_변화 에 8절이 없다")
    check("SPEC 이 1차·2차·없음을 가르는 규칙을 적는다",
          all(w in spec for w in ("primary", "secondary", "absent")),
          "출처 등급 규칙이 SPEC 에 없다")
    check("README 가 새 스크립트를 적는다",
          "build_reimbursement_source.py" in rm and "verify_reimbursement.py" in rm)
    check("README 한계가 '국회 제출자료를 보도가 인용한 것' 이라고 적는다",
          "국회 제출자료를 보도가 인용한" in rm and "원자료를 받지 못했습니다" in rm,
          "'2차 자료' 라는 낱말만으로는 어느 자리가 지워져도 통과한다")

    print()
    print("=" * 60)
    if _bad:
        print(f"일치 {_ok}개, 불일치 {len(_bad)}개")
        for nm, dt in _bad:
            print(f"  FAIL: {nm}" + (f" — {dt}" if dt else ""))
        return 1
    print(f"일치 {_ok}개 — 출처를 가려 적었고 문서가 자료와 어긋나지 않는다")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
