"""시기 층화 보정(3단계)의 회귀 테스트. 표준 라이브러리만 쓴다.

    python tests/test_strata.py
    python -m pytest tests

확인하는 것

1. Mantel-Haenszel 이 해석적으로 알려진 경우를 맞추는지
   (층이 하나면 보통 교차비, 층별 교차비가 같으면 그 값, 그때 Breslow-Day 는 0)
2. Breslow-Day 의 기대값이 주변합을 지키고 합산 교차비를 그대로 재현하는지
3. 저장된 `strata_mh.csv` 가 `strata_counts.json` 에서 다시 계산되는지
4. 층 합계가 1단계의 a 와 같은지 (C5 — 층이 신고를 빠뜨리지 않았다)
5. C1~C5 판정이 저장된 행에서 다시 계산되는지
6. 몬테카를로 검산(`mh_validation.json`)이 SPEC 의 허용 범위 안인지
7. SPEC 문서의 층 경계와 `config.STRATA` 가 같은지
"""
from __future__ import annotations

import csv
import functools
import json
import math
import sys
import traceback
from pathlib import Path

for _s in (sys.stdout, sys.stderr):
    try:
        _s.reconfigure(encoding="utf-8")
    except Exception:
        pass

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

import config as C                      # noqa: E402
import mantel_haenszel as MH            # noqa: E402
import analyze_strata as AS             # noqa: E402
from openfda_client import cache_key    # noqa: E402

RES = ROOT / "results"
CACHE = ROOT / "data" / "cache"


@functools.cache
def counts() -> dict:
    return json.loads((RES / "strata_counts.json").read_text(encoding="utf-8"))


@functools.cache
def mh_json() -> dict:
    return json.loads((RES / "strata_mh.json").read_text(encoding="utf-8"))


@functools.cache
def mh_rows() -> list[dict]:
    with open(RES / "strata_mh.csv", encoding="utf-8", newline="") as fh:
        return list(csv.DictReader(fh))


@functools.cache
def summary() -> dict:
    return json.loads((RES / "strata_summary.json").read_text(encoding="utf-8"))


@functools.cache
def validation() -> dict:
    return json.loads((RES / "mh_validation.json").read_text(encoding="utf-8"))


@functools.cache
def diagnosis() -> dict:
    return json.loads((RES / "comparator_diagnosis.json").read_text(encoding="utf-8"))


def rel(got, want, tol=1e-9, msg=""):
    assert got is not None and want is not None, f"None 이다. {msg}"
    assert abs(got - want) <= abs(want) * tol + 1e-12, f"{got!r} != {want!r}. {msg}"


# --------------------------------------------------------------------------- 1~2. 합산식

def test_single_stratum_equals_crude():
    r = MH.mh_odds_ratio([(20, 80, 100, 9800)])
    rel(r["or_mh"], 20 * 9800 / (80 * 100))
    assert r["n_strata_used"] == 1


def test_homogeneous_strata_return_common_or():
    """층별 교차비가 전부 같으면 합산값도 그 값이어야 한다."""
    cells = [(20, 80, 100, 9800), (40, 160, 200, 19600), (10, 40, 50, 4900)]
    rel(MH.mh_odds_ratio(cells)["or_mh"], 24.5)
    bd = MH.breslow_day(cells, 24.5)
    assert abs(bd["chi2"]) < 1e-6, bd["chi2"]
    assert bd["df"] == 2


def test_breslow_day_expected_reproduces_or_and_margins():
    """기대값이 주변합 안에 있고, 그 기대값으로 만든 표의 교차비가 합산값과 같은지."""
    cells = [(20, 80, 100, 9800), (5, 300, 40, 12000), (60, 150, 300, 8000)]
    psi = MH.mh_odds_ratio(cells)["or_mh"]
    bd = MH.breslow_day(cells, psi)
    for (a, b, c, d), A in zip(cells, bd["expected"]):
        n1_, n_1, n = a + b, a + c, a + b + c + d
        assert 0 <= A <= min(n1_, n_1), (A, n1_, n_1)
        got = A * (n - n1_ - n_1 + A) / ((n1_ - A) * (n_1 - A))
        rel(got, psi, tol=1e-7, msg="기대값이 합산 교차비를 재현하지 않는다")


def test_uninformative_strata_dropped_and_reported():
    cells = [(20, 80, 100, 9800), (0, 0, 10, 100)]
    r = MH.mh_odds_ratio(cells)
    assert r["n_strata_used"] == 1 and r["dropped"] == [1]
    rel(r["or_mh"], 24.5)


def test_rejects_bad_cells():
    for bad in ([], [(1, 2, 3)], [(-1, 2, 3, 4)], [(1.5, 2, 3, 4)]):
        try:
            MH.mh_odds_ratio(bad)
        except MH.StrataError:
            continue
        raise AssertionError(f"걸러지지 않았다: {bad}")


def test_chi2_sf_matches_stored_scipy_check():
    """scipy 대조는 validate_mh.py 가 하고 결과만 저장한다. 그 값이 작은지 본다."""
    assert validation()["chi2_sf_max_abs_err_vs_scipy"] < 1e-10


# --------------------------------------------------------------------------- 3~5. 저장된 결과

def test_row_count():
    want = len(C.DRUGS) * len(C.ALL_OUTCOMES)
    assert len(mh_rows()) == want == len(mh_json()["rows"])


def test_mh_recomputed_from_counts():
    """저장된 합산값을 층별 건수에서 다시 계산해 맞춘다."""
    for r in mh_json()["rows"]:
        cells = []
        for st in C.STRATA:
            block = counts()["analyses"][st["key"]]
            cells.append(AS.cells_for(block, r["drug"], r["outcome"]))
        got = MH.evaluate(cells, min_cases=C.MIN_CASES, lower_cut=C.ROR_LOWER_CUT)
        where = f"{r['drug']}/{r['outcome']}"
        for key, gkey in (("or_mh", "or_mh"), ("mh_lower", "lower"), ("mh_upper", "upper")):
            if r[key] is None:
                assert got[gkey] is None, where
            else:
                rel(r[key], got[gkey], tol=1e-9, msg=where)
        assert r["status_mh"] == got["status"], where
        assert r["heterogeneous"] == got["heterogeneous"], where


def test_per_stratum_cells_consistent():
    for r in mh_json()["rows"]:
        for s in r["per_stratum"]:
            a, b, c, d = s["a"], s["b"], s["c"], s["d"]
            assert min(a, b, c, d) >= 0, (r["drug"], r["outcome"], s["stratum"])
            block = counts()["analyses"][s["stratum"]]["counts"]
            assert a + b + c + d == block["N"], s["stratum"]
            assert a == block[f"DE:{r['drug']}:{r['outcome']}"]


def test_strata_sum_equals_primary():
    """C5. 층이 신고를 빠뜨리면 여기서 걸린다."""
    bad = [(r["drug"], r["outcome"], r["a_strata_sum"], r["a_primary"])
           for r in mh_json()["rows"] if r["a_strata_sum"] != r["a_primary"]]
    assert not bad, f"층 합계가 1단계와 다른 칸 {len(bad)}개: {bad[:3]}"


def test_strata_cover_all_time():
    """층 경계가 끊기거나 겹치지 않는지. 겹치면 같은 신고가 두 번 세어진다."""
    spans = [(st["from"], st["to"]) for st in C.STRATA]
    assert spans == sorted(spans)
    for (f1, t1), (f2, t2) in zip(spans, spans[1:]):
        assert t1 < f2, f"층이 겹치거나 끊긴다: {t1} -> {f2}"
        y1, m1, d1 = int(t1[:4]), int(t1[4:6]), int(t1[6:])
        assert (m1, d1) == (12, 31), f"층 끝이 연말이 아니다: {t1}"
        assert f2 == f"{y1 + 1}0101", f"다음 층이 바로 이어지지 않는다: {t1} -> {f2}"


def test_counts_traceable_to_cache():
    n = 0
    for key, block in counts()["analyses"].items():
        for label, value in block["counts"].items():
            path = CACHE / f"{cache_key(block['queries'][label])}.json"
            assert path.exists(), f"캐시 없음 {key}/{label}"
            rec = json.loads(path.read_text(encoding="utf-8"))
            assert rec["search"] == block["queries"][label]
            assert rec["total"] == value, f"{key}/{label}"
            n += 1
    assert n == counts()["metadata"]["n_queries"] == 360


def test_criteria_recomputed():
    """C1~C5 를 저장된 행에서 다시 판정한다."""
    rows = mh_json()["rows"]
    neg = [r for r in rows if r["kind"] == "negative"]
    pos = [r for r in rows if r["kind"] == "positive"]
    assert len(neg) == 2 * len(C.DRUGS) and len(pos) == len(C.DRUGS)
    crit = summary()["criteria"]
    assert crit["C1_neg_controls_no_signal_mh"]["ok"] == all(
        r["status_mh"] != "signal" for r in neg)
    assert crit["C4_pos_controls_signal_mh"]["ok"] == all(
        r["status_mh"] == "signal" for r in pos)
    import statistics
    ratios = [r["or_mh"] / r["ror_primary"] for r in neg if r["or_mh"] and r["ror_primary"]]
    rel(summary()["neg_control_median_ratio_mh_vs_primary"], statistics.median(ratios))


def test_failure_is_recorded_not_hidden():
    """기준 미달이 요약에 그대로 남아 있는지. 통과로 바꿔 적으면 여기서 걸린다."""
    crit = summary()["criteria"]
    passed = [k for k, v in crit.items() if v["ok"]]
    failed = [k for k, v in crit.items() if not v["ok"]]
    assert summary()["all_criteria_passed"] == (not failed)
    # 이 자료에서는 C1·C2 가 미달이다. 통과로 바뀌면 자료나 코드가 달라진 것이므로 확인이 필요하다
    assert set(failed) == {"C1_neg_controls_no_signal_mh",
                           "C2_neg_control_shift_within_10pct"}, (passed, failed)


# --------------------------------------------------------------------------- 6. 몬테카를로 검산

def test_validation_passed_and_within_spec():
    v = validation()
    assert v["seed"] == 20261204, v["seed"]
    assert v["n_replicates"] >= 10000
    assert v["all_passed"] is True
    c = v["checks"]
    assert abs(c["M1_bias_ln_or"]["value"]) < 0.01
    assert 0.97 <= c["M2_se_ratio"]["value"] <= 1.03
    assert 0.94 <= c["M3_coverage_95"]["value"] <= 0.96
    assert 0.04 <= c["M4_bd_reject_homogeneous"]["value"] <= 0.06
    assert c["M5_bd_reject_heterogeneous"]["value"] > 0.80


def test_validation_seed_matches_spec_document():
    spec = (ROOT / "SPEC_민감도.md").read_text(encoding="utf-8")
    assert f"seed = {validation()['seed']}" in spec


# --------------------------------------------------------------------------- 7. 진단·문서

def test_diagnosis_consistent():
    d = diagnosis()
    assert d["metadata"]["n_queries"] == 40
    assert len(d["rows"]) == len(C.DRUGS) * len(C.CONTROLS)
    for r in d["rows"]:
        for layer in r["per_layer"]:
            assert min(layer["a"], layer["b"], layer["c"], layer["d"]) >= 0
    assert d["hypothesis_supported"] == (
        d["criteria"]["D1_closer_to_one"]["ok"] and d["criteria"]["D2_fewer_false_signals"]["ok"])


def test_spec_strata_match_config():
    spec = (ROOT / "SPEC_민감도.md").read_text(encoding="utf-8")
    for st in C.STRATA:
        assert st["key"] in spec, st["key"]
    assert "2016-12-31" in spec and "2017-01-01" in spec
    assert "2021-01-01" in spec and "2024-01-01" in spec


# --------------------------------------------------------------------------- 실행

def main() -> int:
    names = sorted((n for n in globals() if n.startswith("test_")),
                   key=lambda n: globals()[n].__code__.co_firstlineno)
    failed = []
    for name in names:
        try:
            globals()[name]()
        except Exception as e:
            failed.append(name)
            print(f"FAIL: {name}")
            print("      " + str(e).replace("\n", " ")[:220])
            if not isinstance(e, AssertionError):
                traceback.print_exc()
        else:
            print(f"  ok  {name}")
    print(f"\n{len(names) - len(failed)} / {len(names)} 통과"
          + (f" · 실패 {', '.join(failed)}" if failed else ""))
    return 1 if failed else 0


if __name__ == "__main__":
    raise SystemExit(main())
