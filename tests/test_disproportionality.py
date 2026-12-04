"""지표 계산과 결과 파일의 회귀 테스트.

    python tests/test_disproportionality.py      # 단독 실행 (표준 라이브러리만)
    python -m pytest tests                       # pytest 가 있으면

확인하는 것

1. 손으로 푼 2x2 한 개에서 ROR · PRR · 카이제곱 · IC 가 자리까지 맞는지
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
import json
import math
import sys
import unittest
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


def load_csv(path: Path) -> list[dict]:
    with open(path, encoding="utf-8", newline="") as fh:
        return list(csv.DictReader(fh))


# --------------------------------------------------------------------------- 1~3. 지표 계산

class TestMetrics(unittest.TestCase):
    """a=20, b=80, c=100, d=9800 을 손으로 푼 값과 맞춘다."""

    A, B, Cc, D = 20, 80, 100, 9800

    def test_ror_hand(self):
        r = DA.ror(self.A, self.B, self.Cc, self.D)
        # ROR = ad/bc = (20*9800)/(80*100) = 196000/8000 = 24.5
        self.assertAlmostEqual(r["ror"], 24.5, places=10)
        # SE(lnROR) = sqrt(1/20 + 1/80 + 1/100 + 1/9800)
        se = math.sqrt(0.05 + 0.0125 + 0.01 + 1 / 9800)
        self.assertAlmostEqual(r["ror_se_ln"], se, places=12)
        self.assertAlmostEqual(r["ror_lower"], math.exp(math.log(24.5) - 1.959963984540054 * se), places=10)
        self.assertAlmostEqual(r["ror_upper"], math.exp(math.log(24.5) + 1.959963984540054 * se), places=10)
        self.assertLess(r["ror_lower"], 24.5)
        self.assertGreater(r["ror_upper"], 24.5)

    def test_prr_hand(self):
        r = DA.prr(self.A, self.B, self.Cc, self.D)
        # PRR = (20/100)/(100/9900) = 0.2 * 99 = 19.8
        self.assertAlmostEqual(r["prr"], 19.8, places=10)
        se = math.sqrt(1 / 20 - 1 / 100 + 1 / 100 - 1 / 9900)
        self.assertAlmostEqual(r["prr_se_ln"], se, places=12)

    def test_chi2_hand(self):
        r = DA.chi2_yates(self.A, self.B, self.Cc, self.D)
        # 기대값 1.2 / 98.8 / 118.8 / 9781.2, |O-E| 는 네 칸 모두 18.8
        num = (18.8 - 0.5) ** 2
        want = num / 1.2 + num / 98.8 + num / 118.8 + num / 9781.2
        self.assertAlmostEqual(r["chi2"], want, places=9)
        self.assertLess(r["chi2_p"], 1e-50)

    def test_ror_transpose_invariance(self):
        """ROR 은 교차비이므로 행과 열을 바꿔도 같아야 한다."""
        a, b, c, d = 20, 80, 100, 9800
        self.assertAlmostEqual(DA.ror(a, b, c, d)["ror"],
                               DA.ror(a, c, b, d)["ror"], places=10)

    def test_independence(self):
        """관측 = 기대인 표에서 ROR = PRR = 1, IC 는 0 근처, 카이제곱 0."""
        n, n_drug, n_event = 1_000_000, 10_000, 50_000
        a = n_drug * n_event // n
        b, c = n_drug - a, n_event - a
        d = n - a - b - c
        r = DA.evaluate(a, b, c, d)
        self.assertAlmostEqual(r["ror"], 1.0, places=9)
        self.assertAlmostEqual(r["prr"], 1.0, places=9)
        self.assertAlmostEqual(r["chi2"], 0.0, places=9)
        self.assertLess(abs(r["ic"]), 0.01)
        self.assertLess(r["ic_lower"], 0.0)          # 신호 아님
        self.assertEqual(r["status"], "no_signal")

    def test_ic_doubles_to_one(self):
        """기대값의 2배로 신고되면 IC 가 log2(2) = 1 에 가까워야 한다."""
        n, n_drug, n_event = 2_000_000, 20_000, 100_000
        expect = n_drug * n_event // n               # = 1000
        a = 2 * expect
        b, c = n_drug - a, n_event - a
        d = n - a - b - c
        r = DA.evaluate(a, b, c, d)
        self.assertAlmostEqual(r["ic"], 1.0, delta=0.02)
        self.assertGreater(r["ic_lower"], 0.0)

    def test_ic_monotonic_in_a(self):
        prev = None
        for a in (10, 50, 100, 500, 1000):
            r = DA.ic_bcpnn(a, 10_000 - a, 50_000 - a, 1_000_000 - 60_000 + a)
            if prev is not None:
                self.assertGreater(r["ic"], prev)
            prev = r["ic"]

    def test_zero_cell_returns_none(self):
        r = DA.ror(0, 100, 50, 10_000)
        self.assertIsNone(r["ror"])
        ic = DA.ic_bcpnn(0, 100, 50, 10_000)         # IC 는 사전분포가 있어 계산된다
        self.assertIsNotNone(ic["ic"])
        self.assertLess(ic["ic"], 0.0)


# --------------------------------------------------------------------------- 4. 칸 만들기

class TestCells(unittest.TestCase):
    def test_subtraction(self):
        a, b, c, d = DA.cells_from_totals(n_drug_event=100, n_drug=1000,
                                          n_event=5000, n_total=1_000_000)
        self.assertEqual((a, b, c, d), (100, 900, 4900, 994_100))
        self.assertEqual(a + b + c + d, 1_000_000)

    def test_negative_cell_raises(self):
        with self.assertRaises(DA.CellError):
            DA.cells_from_totals(n_drug_event=100, n_drug=50,
                                 n_event=5000, n_total=1_000_000)

    def test_check_cells_rejects(self):
        with self.assertRaises(DA.CellError):
            DA.check_cells(-1, 10, 10, 10)
        with self.assertRaises(DA.CellError):
            DA.check_cells(0, 0, 10, 10)


# --------------------------------------------------------------------------- 5. 임계값 경계

class TestThresholds(unittest.TestCase):
    def test_min_cases_boundary(self):
        """a = 2 면 건수 부족, 3 이면 판정에 들어간다 (SPEC 4절, MIN_CASES = 3)."""
        self.assertEqual(C.MIN_CASES, 3)
        r2 = DA.evaluate(2, 1000, 10, 1_000_000, min_cases=C.MIN_CASES)
        r3 = DA.evaluate(3, 1000, 10, 1_000_000, min_cases=C.MIN_CASES)
        self.assertEqual(r2["status"], "insufficient")
        self.assertFalse(r2["signal_all3"])
        self.assertNotEqual(r3["status"], "insufficient")

    def test_prr_cut_boundary(self):
        """PRR 이 2 미만이면 ROR 하한이 1을 넘어도 세 지표 일치가 아니다."""
        # a=300,b=29700 -> 1.0%, c=5000,d=995000 -> 0.5% => PRR = 2.0 정확
        r = DA.evaluate(300, 29_700, 5_000, 995_000)
        self.assertAlmostEqual(r["prr"], 2.0, places=9)
        self.assertTrue(r["signal_prr"])
        # 같은 행에서 a 를 줄이면 PRR < 2 가 되어 PRR 신호가 꺼진다
        r2 = DA.evaluate(280, 29_720, 5_000, 995_000)
        self.assertLess(r2["prr"], 2.0)
        self.assertFalse(r2["signal_prr"])
        self.assertFalse(r2["signal_all3"])

    def test_ror_lower_boundary(self):
        """ROR 하한이 1 아래면 ROR 신호가 꺼진다."""
        r = DA.evaluate(5, 1000, 8000, 1_000_000)
        self.assertLess(r["ror_lower"], 1.0)
        self.assertFalse(r["signal_ror"])

    def test_status_names(self):
        self.assertIn(DA.evaluate(300, 29_700, 5_000, 995_000)["status"],
                      {"signal", "discordant", "no_signal"})


# --------------------------------------------------------------------------- 6~7. 저장된 결과

class TestStoredResults(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.counts = json.loads((RESULTS / "counts.json").read_text(encoding="utf-8"))
        cls.rows = load_csv(RESULTS / "signals.csv")
        cls.summary = json.loads((RESULTS / "summary.json").read_text(encoding="utf-8"))

    def test_row_count(self):
        want = len(C.ANALYSES) * len(C.DRUGS) * len(C.ALL_OUTCOMES)
        self.assertEqual(len(self.rows), want)

    def test_cells_sum_and_bounds(self):
        for r in self.rows:
            a, b, c, d = (int(r[k]) for k in "abcd")
            self.assertEqual(a + b + c + d, int(r["n_total"]), msg=str(r)[:120])
            self.assertGreaterEqual(min(a, b, c, d), 0)

    def test_metrics_recomputed_from_cells(self):
        """CSV 에 저장된 지표를 그 행의 칸에서 다시 계산해 맞춘다."""
        for r in self.rows:
            a, b, c, d = (int(r[k]) for k in "abcd")
            got = DA.evaluate(a, b, c, d, min_cases=C.MIN_CASES,
                              ror_lower_cut=C.ROR_LOWER_CUT, prr_cut=C.PRR_CUT,
                              chi2_cut=C.CHI2_CUT, ic025_cut=C.IC025_CUT)
            for key in ("ror", "ror_lower", "prr", "chi2", "ic", "ic_lower"):
                if r[key] == "":
                    self.assertIsNone(got[key], msg=f"{r['analysis']}/{r['drug']}/{r['outcome']}/{key}")
                else:
                    self.assertAlmostEqual(
                        float(r[key]), got[key], delta=abs(got[key]) * 1e-5 + 1e-9,
                        msg=f"{r['analysis']}/{r['drug']}/{r['outcome']}/{key}")
            self.assertEqual(r["status"], got["status"],
                             msg=f"{r['analysis']}/{r['drug']}/{r['outcome']}")

    def test_cells_match_counts_json(self):
        """signals.csv 의 a, b 가 counts.json 의 건수와 일치하는지."""
        prim = self.counts["analyses"]["primary"]["counts"]
        for r in self.rows:
            if r["analysis"] != "primary":
                continue
            a = prim[f"DE:{r['drug']}:{r['outcome']}"]
            self.assertEqual(int(r["a"]), a)
            self.assertEqual(int(r["b"]), prim[f"D:{r['drug']}"] - a)
            self.assertEqual(int(r["c"]), prim[f"E:{r['outcome']}"] - a)

    def test_every_count_traceable_to_cache(self):
        """counts.json 의 모든 건수가 data/cache 의 응답 파일에 같은 값으로 있는지."""
        n_checked = 0
        for analysis, block in self.counts["analyses"].items():
            for label, value in block["counts"].items():
                search = block["queries"][label]
                path = CACHE / f"{cache_key(search)}.json"
                self.assertTrue(path.exists(), msg=f"캐시 없음: {analysis}/{label}")
                rec = json.loads(path.read_text(encoding="utf-8"))
                self.assertEqual(rec["search"], search, msg=f"질의 불일치: {label}")
                self.assertEqual(rec["total"], value, msg=f"건수 불일치: {label}")
                n_checked += 1
        self.assertEqual(n_checked, self.counts["metadata"]["n_queries"])

    def test_counts_internal_consistency(self):
        """a <= n(D), a <= n(E), n(D) <= N. 서로 다른 조건을 섞으면 깨진다."""
        for analysis in ("primary", "recent"):
            c = self.counts["analyses"][analysis]["counts"]
            for d in C.DRUGS:
                self.assertLessEqual(c[f"D:{d['key']}"], c["N"])
                for o in C.ALL_OUTCOMES:
                    a = c[f"DE:{d['key']}:{o['group']}"]
                    self.assertLessEqual(a, c[f"D:{d['key']}"])
                    self.assertLessEqual(a, c[f"E:{o['group']}"])

    def test_controls_behave(self):
        """양성 대조는 신호가 서고, 음성 대조는 서지 않아야 한다 (SPEC 5절)."""
        prim = [r for r in self.rows if r["analysis"] == "primary"]
        pos = [r for r in prim if r["kind"] == "positive"]
        neg = [r for r in prim if r["kind"] == "negative"]
        self.assertEqual(len(pos), len(C.DRUGS))
        self.assertTrue(all(r["signal_all3"] == "1" for r in pos))
        self.assertTrue(all(r["signal_all3"] == "0" for r in neg))

    def test_summary_matches_rows(self):
        prim_study = [r for r in self.rows
                      if r["analysis"] == "primary" and r["kind"] == "study"]
        self.assertEqual(self.summary["n_cells_primary_study"], len(prim_study))
        self.assertEqual(self.summary["n_signal_all3"],
                         sum(r["signal_all3"] == "1" for r in prim_study))
        self.assertEqual(self.summary["n_discordant"],
                         sum(r["status"] == "discordant" for r in prim_study))
        self.assertEqual(self.summary["n_no_signal"],
                         sum(r["status"] == "no_signal" for r in prim_study))


# --------------------------------------------------------------------------- 8. README 대조

class TestReadmeNumbers(unittest.TestCase):
    """README 의 핵심 수치가 results/ 의 값과 같은지. 본문을 고치면 여기서 걸린다."""

    @classmethod
    def setUpClass(cls):
        path = ROOT / "README.md"
        if not path.exists():
            raise unittest.SkipTest("README.md 없음")
        cls.text = path.read_text(encoding="utf-8")
        cls.summary = json.loads((RESULTS / "summary.json").read_text(encoding="utf-8"))
        cls.rows = load_csv(RESULTS / "signals.csv")

    def cell(self, drug: str, outcome: str, analysis: str = "primary") -> dict:
        for r in self.rows:
            if (r["analysis"], r["drug"], r["outcome"]) == (analysis, drug, outcome):
                return r
        raise AssertionError(f"없는 조합: {analysis}/{drug}/{outcome}")

    def test_total_reports(self):
        n = self.summary["n_reports_total"]
        self.assertIn(f"{n:,}", self.text, msg="전체 신고 건수가 README 와 다르다")

    def test_signal_counts(self):
        self.assertIn(str(self.summary["n_signal_all3"]), self.text)
        self.assertIn(str(self.summary["n_cells_primary_study"]), self.text)

    def test_faers_date(self):
        self.assertIn(self.summary["faers_last_updated"], self.text)

    def test_quoted_rors(self):
        """README 가 본문에 인용한 ROR 값들."""
        for drug, outcome in [("semaglutide", "gastric_emptying"),
                              ("semaglutide", "pancreatitis"),
                              ("semaglutide", "alopecia"),
                              ("semaglutide", "off_label_use"),
                              ("liraglutide", "pancreatitis")]:
            r = self.cell(drug, outcome)
            shown = f"{float(r['ror']):.2f}"
            self.assertIn(shown, self.text,
                          msg=f"{drug}/{outcome} ROR {shown} 가 README 에 없다")


if __name__ == "__main__":
    unittest.main(verbosity=2)
