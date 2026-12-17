"""지표 계산과 결과 파일의 회귀 테스트.

    python tests/test_disproportionality.py      # 단독 실행 (표준 라이브러리만)
    python -m pytest tests                       # pytest 가 있으면

테스트는 모듈 수준 `def test_*` 함수로 둡니다. pytest 가 그대로 수집하고,
저장소 점검 도구(`~/projects/docs/check_repos.py`)의 테스트 수 집계에도 그대로 잡힙니다.
아래 `main()` 은 pytest 없이도 같은 함수들을 돌립니다. 실패하면 `FAIL: <이름>` 을 찍고 1 로 끝납니다.

확인하는 것

1. 손으로 푼 2x2 한 개에서 ROR · PRR · 카이제곱이 자리까지 맞는지
2. 독립일 때(관측 = 기대) ROR = PRR = 1, IC = 0 근처인지
3. 기대값의 2배일 때 IC 가 1(= log2 2) 에 가까운지
4. 칸을 만드는 뺄셈(cells_from_totals)이 맞고, 음수가 나오면 멈추는지
5. SPEC 4절 임계값 경계에서 판정이 바뀌는지 (a = 2 와 3, PRR = 2 전후)
6. results/ 의 저장된 수치가 저장된 건수에서 그대로 다시 계산되는지
7. counts.json 의 모든 건수가 data/cache 의 응답 파일로 되짚어지는지
8. README 에 적힌 수치가 results/ 의 값과 같은지
"""
from __future__ import annotations

import csv
import functools
import json
import re
import math
import sys
import traceback
from pathlib import Path

for _s in (sys.stdout, sys.stderr):      # 콘솔이 cp949 일 때 한글 출력이 깨지는 것 방지
    try:
        _s.reconfigure(encoding="utf-8")
    except Exception:
        pass

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

import config as C                      # noqa: E402
import disproportionality as DA          # noqa: E402
from openfda_client import cache_key     # noqa: E402

RESULTS = ROOT / "results"
CACHE = ROOT / "data" / "cache"
Z = 1.959963984540054


# --------------------------------------------------------------------------- 보조

def close(got, want, places: int = 10, msg: str = "") -> None:
    """반올림 자리까지 같은지. unittest 의 assertAlmostEqual 과 같은 기준."""
    assert got is not None, f"값이 None 이다. {msg}"
    assert round(got - want, places) == 0, f"{got!r} != {want!r} ({places}자리). {msg}"


def rel_close(got, want, rel: float = 1e-5, msg: str = "") -> None:
    assert got is not None, f"값이 None 이다. {msg}"
    assert abs(got - want) <= abs(want) * rel + 1e-9, f"{got!r} != {want!r}. {msg}"


def raises(exc, fn, *args, **kwargs) -> None:
    try:
        fn(*args, **kwargs)
    except exc:
        return
    raise AssertionError(f"{exc.__name__} 가 나지 않았다: {fn.__name__}{args}")


@functools.cache
def counts() -> dict:
    return json.loads((RESULTS / "counts.json").read_text(encoding="utf-8"))


@functools.cache
def rows() -> list[dict]:
    with open(RESULTS / "signals.csv", encoding="utf-8", newline="") as fh:
        return list(csv.DictReader(fh))


@functools.cache
def summary() -> dict:
    return json.loads((RESULTS / "summary.json").read_text(encoding="utf-8"))


@functools.cache
def readme() -> str | None:
    path = ROOT / "README.md"
    return path.read_text(encoding="utf-8") if path.exists() else None


def cell(drug: str, outcome: str, analysis: str = "primary") -> dict:
    for r in rows():
        if (r["analysis"], r["drug"], r["outcome"]) == (analysis, drug, outcome):
            return r
    raise AssertionError(f"없는 조합: {analysis}/{drug}/{outcome}")


# 손으로 푼 2x2. 아래 세 테스트가 같은 표를 씁니다.
HAND = (20, 80, 100, 9800)


# --------------------------------------------------------------------------- 1~3. 지표 계산

def test_ror_hand():
    """ROR = ad/bc = (20*9800)/(80*100) = 24.5, SE = sqrt(1/20+1/80+1/100+1/9800)."""
    a, b, c, d = HAND
    r = DA.ror(a, b, c, d)
    close(r["ror"], 24.5)
    se = math.sqrt(0.05 + 0.0125 + 0.01 + 1 / 9800)
    close(r["ror_se_ln"], se, places=12)
    close(r["ror_lower"], math.exp(math.log(24.5) - Z * se))
    close(r["ror_upper"], math.exp(math.log(24.5) + Z * se))
    assert r["ror_lower"] < 24.5 < r["ror_upper"]


def test_prr_hand():
    """PRR = (20/100)/(100/9900) = 0.2 * 99 = 19.8."""
    a, b, c, d = HAND
    r = DA.prr(a, b, c, d)
    close(r["prr"], 19.8)
    close(r["prr_se_ln"], math.sqrt(1 / 20 - 1 / 100 + 1 / 100 - 1 / 9900), places=12)


def test_chi2_hand():
    """기대값 1.2 / 98.8 / 118.8 / 9781.2, |O-E| 는 네 칸 모두 18.8."""
    a, b, c, d = HAND
    r = DA.chi2_yates(a, b, c, d)
    num = (18.8 - 0.5) ** 2
    close(r["chi2"], num / 1.2 + num / 98.8 + num / 118.8 + num / 9781.2, places=9)
    assert r["chi2_p"] < 1e-50


def test_ror_transpose_invariance():
    """ROR 은 교차비이므로 행과 열을 바꿔도 같아야 한다."""
    a, b, c, d = HAND
    close(DA.ror(a, b, c, d)["ror"], DA.ror(a, c, b, d)["ror"])


def test_independence():
    """관측 = 기대인 표에서 ROR = PRR = 1, IC 는 0 근처, 카이제곱 0."""
    n, n_drug, n_event = 1_000_000, 10_000, 50_000
    a = n_drug * n_event // n
    b, c = n_drug - a, n_event - a
    r = DA.evaluate(a, b, c, n - a - b - c)
    close(r["ror"], 1.0, places=9)
    close(r["prr"], 1.0, places=9)
    close(r["chi2"], 0.0, places=9)
    assert abs(r["ic"]) < 0.01, r["ic"]
    assert r["ic_lower"] < 0.0            # 신호 아님
    assert r["status"] == "no_signal"


def test_ic_doubles_to_one():
    """기대값의 2배로 신고되면 IC 가 log2(2) = 1 에 가까워야 한다."""
    n, n_drug, n_event = 2_000_000, 20_000, 100_000
    a = 2 * (n_drug * n_event // n)
    b, c = n_drug - a, n_event - a
    r = DA.evaluate(a, b, c, n - a - b - c)
    assert abs(r["ic"] - 1.0) < 0.02, r["ic"]
    assert r["ic_lower"] > 0.0


def test_ic_monotonic_in_a():
    prev = None
    for a in (10, 50, 100, 500, 1000):
        ic = DA.ic_bcpnn(a, 10_000 - a, 50_000 - a, 1_000_000 - 60_000 + a)["ic"]
        if prev is not None:
            assert ic > prev, (a, ic, prev)
        prev = ic


def test_zero_cell_returns_none():
    assert DA.ror(0, 100, 50, 10_000)["ror"] is None
    ic = DA.ic_bcpnn(0, 100, 50, 10_000)        # IC 는 사전분포가 있어 계산된다
    assert ic["ic"] is not None and ic["ic"] < 0.0


# --------------------------------------------------------------------------- 4. 칸 만들기

def test_cells_subtraction():
    got = DA.cells_from_totals(n_drug_event=100, n_drug=1000,
                               n_event=5000, n_total=1_000_000)
    assert got == (100, 900, 4900, 994_100), got
    assert sum(got) == 1_000_000


def test_cells_negative_raises():
    raises(DA.CellError, DA.cells_from_totals,
           n_drug_event=100, n_drug=50, n_event=5000, n_total=1_000_000)


def test_check_cells_rejects():
    raises(DA.CellError, DA.check_cells, -1, 10, 10, 10)
    raises(DA.CellError, DA.check_cells, 0, 0, 10, 10)


# --------------------------------------------------------------------------- 5. 임계값 경계

def test_min_cases_boundary():
    """a = 2 면 건수 부족, 3 이면 판정에 들어간다 (SPEC 4절, MIN_CASES = 3)."""
    assert C.MIN_CASES == 3
    r2 = DA.evaluate(2, 1000, 10, 1_000_000, min_cases=C.MIN_CASES)
    r3 = DA.evaluate(3, 1000, 10, 1_000_000, min_cases=C.MIN_CASES)
    assert r2["status"] == "insufficient" and not r2["signal_all3"]
    assert r3["status"] != "insufficient"


def test_prr_cut_boundary():
    """PRR 이 2 미만이면 ROR 하한이 1을 넘어도 세 지표 일치가 아니다."""
    # a=300,b=29700 -> 1.0%, c=5000,d=995000 -> 0.5% => PRR = 2.0 정확
    r = DA.evaluate(300, 29_700, 5_000, 995_000)
    close(r["prr"], 2.0, places=9)
    assert r["signal_prr"]
    r2 = DA.evaluate(280, 29_720, 5_000, 995_000)
    assert r2["prr"] < 2.0 and not r2["signal_prr"] and not r2["signal_all3"]


def test_ror_lower_boundary():
    """ROR 하한이 1 아래면 ROR 신호가 꺼진다."""
    r = DA.evaluate(5, 1000, 8000, 1_000_000)
    assert r["ror_lower"] < 1.0 and not r["signal_ror"]


def test_status_names():
    assert DA.evaluate(300, 29_700, 5_000, 995_000)["status"] in {
        "signal", "discordant", "no_signal"}


# --------------------------------------------------------------------------- 6~7. 저장된 결과

def test_row_count():
    want = len(C.ANALYSES) * len(C.DRUGS) * len(C.ALL_OUTCOMES)
    assert len(rows()) == want, (len(rows()), want)


def test_cells_sum_and_bounds():
    for r in rows():
        a, b, c, d = (int(r[k]) for k in "abcd")
        assert a + b + c + d == int(r["n_total"]), str(r)[:120]
        assert min(a, b, c, d) >= 0, str(r)[:120]


def test_metrics_recomputed_from_cells():
    """CSV 에 저장된 지표를 그 행의 칸에서 다시 계산해 맞춘다."""
    for r in rows():
        a, b, c, d = (int(r[k]) for k in "abcd")
        got = DA.evaluate(a, b, c, d, min_cases=C.MIN_CASES,
                          ror_lower_cut=C.ROR_LOWER_CUT, prr_cut=C.PRR_CUT,
                          chi2_cut=C.CHI2_CUT, ic025_cut=C.IC025_CUT)
        where = f"{r['analysis']}/{r['drug']}/{r['outcome']}"
        for key in ("ror", "ror_lower", "prr", "chi2", "ic", "ic_lower"):
            if r[key] == "":
                assert got[key] is None, f"{where}/{key}"
            else:
                rel_close(float(r[key]), got[key], msg=f"{where}/{key}")
        assert r["status"] == got["status"], where


def test_cells_match_counts_json():
    """signals.csv 의 a, b, c 가 counts.json 의 건수와 일치하는지."""
    prim = counts()["analyses"]["primary"]["counts"]
    for r in rows():
        if r["analysis"] != "primary":
            continue
        a = prim[f"DE:{r['drug']}:{r['outcome']}"]
        assert int(r["a"]) == a
        assert int(r["b"]) == prim[f"D:{r['drug']}"] - a
        assert int(r["c"]) == prim[f"E:{r['outcome']}"] - a


def test_every_count_traceable_to_cache():
    """counts.json 의 모든 건수가 data/cache 의 응답 파일에 같은 값으로 있는지."""
    n_checked = 0
    for analysis, block in counts()["analyses"].items():
        for label, value in block["counts"].items():
            search = block["queries"][label]
            path = CACHE / f"{cache_key(search)}.json"
            assert path.exists(), f"캐시 없음: {analysis}/{label}"
            rec = json.loads(path.read_text(encoding="utf-8"))
            assert rec["search"] == search, f"질의 불일치: {label}"
            assert rec["total"] == value, f"건수 불일치: {label}"
            n_checked += 1
    assert n_checked == counts()["metadata"]["n_queries"]


def test_counts_internal_consistency():
    """a <= n(D), a <= n(E), n(D) <= N. 서로 다른 조건을 섞으면 깨진다."""
    for analysis in ("primary", "recent"):
        c = counts()["analyses"][analysis]["counts"]
        for d in C.DRUGS:
            assert c[f"D:{d['key']}"] <= c["N"]
            for o in C.ALL_OUTCOMES:
                a = c[f"DE:{d['key']}:{o['group']}"]
                assert a <= c[f"D:{d['key']}"], (analysis, d["key"], o["group"])
                assert a <= c[f"E:{o['group']}"], (analysis, d["key"], o["group"])


def test_controls_behave():
    """양성 대조는 신호가 서고, 음성 대조는 서지 않아야 한다 (SPEC 5절)."""
    prim = [r for r in rows() if r["analysis"] == "primary"]
    pos = [r for r in prim if r["kind"] == "positive"]
    neg = [r for r in prim if r["kind"] == "negative"]
    assert len(pos) == len(C.DRUGS)
    assert all(r["signal_all3"] == "1" for r in pos)
    assert all(r["signal_all3"] == "0" for r in neg)


def test_summary_matches_rows():
    prim_study = [r for r in rows()
                  if r["analysis"] == "primary" and r["kind"] == "study"]
    s = summary()
    assert s["n_cells_primary_study"] == len(prim_study)
    assert s["n_signal_all3"] == sum(r["signal_all3"] == "1" for r in prim_study)
    assert s["n_discordant"] == sum(r["status"] == "discordant" for r in prim_study)
    assert s["n_no_signal"] == sum(r["status"] == "no_signal" for r in prim_study)


# --------------------------------------------------------------------------- 8. README 대조
#
# README 의 핵심 수치가 results/ 의 값과 같은지. 본문을 고치면 여기서 걸립니다.
# README.md 가 없는 상태(저장소를 만드는 중)에서는 건너뜁니다.

def test_readme_total_reports():
    text = readme()
    if text is None:
        return
    n = summary()["n_reports_total"]
    assert f"{n:,}" in text, "전체 신고 건수가 README 와 다르다"


def test_readme_signal_counts():
    text = readme()
    if text is None:
        return
    assert str(summary()["n_signal_all3"]) in text
    assert str(summary()["n_cells_primary_study"]) in text


def test_readme_faers_date():
    text = readme()
    if text is None:
        return
    assert summary()["faers_last_updated"] in text


def test_readme_quoted_rors():
    """README 가 본문에 인용한 ROR 값들."""
    text = readme()
    if text is None:
        return
    for drug, outcome in [("semaglutide", "gastric_emptying"),
                          ("semaglutide", "pancreatitis"),
                          ("semaglutide", "alopecia"),
                          ("semaglutide", "off_label_use"),
                          ("liraglutide", "pancreatitis")]:
        shown = f"{float(cell(drug, outcome)['ror']):.2f}"
        assert shown in text, f"{drug}/{outcome} ROR {shown} 가 README 에 없다"


# --------------------------------------------------------------------------- 9. 시각화 보고서 대조
#
# docs/시각화보고서.md 는 그림 18장의 설계 이유를 적은 문서입니다. 그림 설명은 수치를 사람이
# 옮겨 적는 자리라 가장 쉽게 어긋납니다. 여기서 결과 파일과 맞춥니다.


def vizdoc():
    path = ROOT / "docs" / "시각화보고서.md"
    return path.read_text(encoding="utf-8") if path.exists() else None


def test_vizdoc_all_figures():
    """그림 18장이 모두 이 문서에 들어 있는지. 빠뜨리면 설명 없는 그림이 생긴다."""
    text = vizdoc()
    if text is None:
        return
    pngs = sorted(p.name for p in (ROOT / "figures").glob("*.png"))
    assert pngs, "figures/ 에 PNG 가 없다"
    for name in pngs:
        assert name in text, f"{name} 이 시각화보고서에 없다"
    assert text.count("![") == len(pngs), (
        f"보고서가 넣은 그림 {text.count(chr(33) + chr(91))}장이 figures/ 의 {len(pngs)}장과 다르다")


def test_vizdoc_counts():
    """보고서가 적은 개수(이상반응군·음성 대조·칸 수)가 결과 파일과 같은지."""
    text = vizdoc()
    if text is None:
        return
    sm = summary()
    n_out = len(sm["by_outcome"])
    n_drug = len(sm["by_drug"])
    assert f"약물 {n_drug}종 × 이상반응군 {n_out}개" in text, "약물·이상반응군 수가 결과와 다르다"
    assert f"{n_drug * n_out}칸" in text, "격자 칸 수가 약물 × 이상반응군과 다르다"
    ctrl = json.loads((ROOT / "results" / "negative_controls.json").read_text(encoding="utf-8"))
    n_base = {d: b["n"] for d, b in ctrl["baseline"].items()}
    assert len(set(n_base.values())) == 1, f"약마다 바탕에 쓴 대조 수가 다르다: {n_base}"
    assert f"대조 {list(n_base.values())[0]}개" in text, "바탕에 쓴 음성 대조 수가 결과와 다르다"


def test_vizdoc_scripts_exist():
    """다시 만드는 방법에 적은 스크립트가 실제로 있는지."""
    text = vizdoc()
    if text is None:
        return
    named = sorted(set(re.findall(r"src/(make_figure[\w]*\.py)", text)))
    assert named, "보고서가 그림 스크립트를 하나도 적지 않았다"
    for name in named:
        assert (ROOT / "src" / name).exists(), f"보고서가 적은 {name} 가 없다"
    on_disk = sorted(p.name for p in (ROOT / "src").glob("make_figure*.py"))
    assert named == on_disk, f"보고서가 적은 스크립트 {named} 가 저장소의 {on_disk} 와 다르다"


# --------------------------------------------------------------------------- 실행

def main() -> int:
    names = [n for n in globals() if n.startswith("test_")]
    names.sort(key=lambda n: globals()[n].__code__.co_firstlineno)
    failed = []
    for name in names:
        fn = globals()[name]
        try:
            fn()
        except Exception as e:
            failed.append(name)
            first = (fn.__doc__ or "").strip().splitlines()
            print(f"FAIL: {name}" + (f" — {first[0]}" if first else ""))
            print("      " + str(e).replace("\n", " ")[:200])
            if not isinstance(e, AssertionError):
                traceback.print_exc()
        else:
            print(f"  ok  {name}")
    print(f"\n{len(names) - len(failed)} / {len(names)} 통과"
          + (f" · 실패 {', '.join(failed)}" if failed else ""))
    if readme() is None:
        print("README.md 가 없어 README 대조 4개는 건너뛰었다")
    return 1 if failed else 0


if __name__ == "__main__":
    raise SystemExit(main())
