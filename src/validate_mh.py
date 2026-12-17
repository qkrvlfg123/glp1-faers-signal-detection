"""Mantel-Haenszel 구현의 검산. 알려진 교차비로 자료를 만들어 되찾는지 봅니다.

    python src/validate_mh.py
    python src/validate_mh.py --seed 777 --out <경로>/mh_seed777.json

`SPEC_민감도.md` 4.1 절의 M1~M5 를 그대로 확인합니다. statsmodels 를 쓸 수 없어서
외부 구현과 대조하는 대신, **참값을 넣고 만든 자료에서 그 값이 돌아오는지** 봅니다.

난수를 쓰는 유일한 곳입니다. seed 를 박고 그 값을 결과 파일에 적습니다. seed 를 바꾸면
수치가 조금 달라지지만 M1~M5 판정은 바뀌지 않아야 합니다.
`tests/selftest_strata_mutations.py` 가 그 불변을 다른 seed 4개로 실제 확인합니다.

자료 만드는 방법
    층마다 약물군 인원 n₁, 비교군 인원 n₀ 와 비교군의 사건 확률 p₀ 를 정하고,
    목표 교차비 ψ 에서 약물군 확률을 p₁ = ψp₀/(1−p₀+ψp₀) 로 둡니다.
    a ~ Binomial(n₁, p₁), c ~ Binomial(n₀, p₀) 를 뽑으면 층 교차비의 참값이 ψ입니다.

종료코드 0 = M1~M5 전부 통과, 1 = 하나라도 벗어남.
"""
from __future__ import annotations

import json
import math
import sys
from pathlib import Path

for _s in (sys.stdout, sys.stderr):
    try:
        _s.reconfigure(encoding="utf-8")
    except Exception:
        pass

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

import mantel_haenszel as MH      # noqa: E402

OUT = ROOT / "results" / "mh_validation.json"

SEED = 20261204          # SPEC_민감도.md 4.1 에 적은 값
N_REP = 20000
OR_TRUE = 2.5

# 층 구성 — FAERS 와 자릿수를 비슷하게 둡니다 (약물 신고 수백~수천, 비교군 수십만)
STRATA = [
    {"n_drug": 400, "n_other": 300_000, "p0": 0.004},
    {"n_drug": 1500, "n_other": 900_000, "p0": 0.010},
    {"n_drug": 6000, "n_other": 2_000_000, "p0": 0.020},
    {"n_drug": 2500, "n_other": 1_200_000, "p0": 0.007},
]
# M5 용 — 층마다 교차비를 다르게 둡니다
OR_HETERO = [1.0, 2.0, 4.0, 8.0]

TOL = {
    "m1_bias_abs_max": 0.01,
    "m2_se_ratio": (0.97, 1.03),
    "m3_coverage": (0.94, 0.96),
    "m4_bd_reject_homog": (0.04, 0.06),
    "m5_bd_reject_hetero_min": 0.80,
}


def parse_args(argv: list[str]) -> tuple[int, Path]:
    """`--seed N` · `--out 경로`. 기본은 SPEC 의 seed 와 results/mh_validation.json.

    SPEC 의 seed 가 아니면 `--out` 을 반드시 받습니다. 저장소의 결과 파일을 다른 seed 의
    값으로 덮으면 그 파일이 어느 seed 에서 나왔는지 흐려지고, 재실행 비교의 기준이 사라집니다.
    """
    seed, out = SEED, None
    i = 0
    while i < len(argv):
        a = argv[i]
        if a in ("--seed", "--out") and i + 1 < len(argv):
            if a == "--seed":
                seed = int(argv[i + 1])
            else:
                out = Path(argv[i + 1])
            i += 2
        else:
            raise SystemExit(f"쓸 수 없는 인자: {a}   (--seed N | --out 경로)")
    if seed != SEED and out is None:
        raise SystemExit(
            f"--seed {seed} 는 SPEC 의 seed({SEED}) 가 아니다. --out 으로 다른 경로를 지정해야 한다. "
            "저장소의 results/mh_validation.json 을 덮으면 재실행 비교의 기준이 사라진다.")
    return seed, out or OUT


def p1_from_or(p0: float, psi: float) -> float:
    return psi * p0 / (1.0 - p0 + psi * p0)


def simulate(rng, ors: list[float]) -> list[list[tuple[int, int, int, int]]]:
    """반복마다 층별 2×2 한 묶음. 한 번에 뽑아 두고 나눠 쓴다."""
    draws = []
    for st, psi in zip(STRATA, ors):
        a = rng.binomial(st["n_drug"], p1_from_or(st["p0"], psi), N_REP)
        c = rng.binomial(st["n_other"], st["p0"], N_REP)
        draws.append((a, c, st["n_drug"], st["n_other"]))
    out = []
    for r in range(N_REP):
        out.append([(int(a[r]), nd - int(a[r]), int(c[r]), no - int(c[r]))
                    for a, c, nd, no in draws])
    return out


def main(argv: list[str] | None = None) -> int:
    seed, out = parse_args(sys.argv[1:] if argv is None else argv)
    try:
        import numpy as np
        from scipy.stats import chi2
    except ImportError as e:
        print("numpy·scipy 가 필요하다 (requirements.txt):", e)
        return 2

    rng = np.random.default_rng(seed)

    # --- M1~M4: 층간 교차비가 같은 자료
    homog = simulate(rng, [OR_TRUE] * len(STRATA))
    ln_or, ses, covered, bd_p = [], [], 0, []
    for cells in homog:
        r = MH.evaluate(cells)
        if r["or_mh"] is None:
            continue
        ln_or.append(math.log(r["or_mh"]))
        ses.append(r["se_ln"])
        if r["lower"] <= OR_TRUE <= r["upper"]:
            covered += 1
        if r["bd_p"] is not None:
            bd_p.append(r["bd_p"])
    n = len(ln_or)
    mean_ln = sum(ln_or) / n
    sd_ln = math.sqrt(sum((x - mean_ln) ** 2 for x in ln_or) / (n - 1))
    mean_se = sum(ses) / n
    bias = mean_ln - math.log(OR_TRUE)
    se_ratio = mean_se / sd_ln
    coverage = covered / n
    reject_homog = sum(1 for p in bd_p if p < 0.05) / len(bd_p)

    # --- M5: 층간 교차비를 다르게 둔 자료 (역방향)
    hetero = simulate(rng, OR_HETERO)
    bd_p_h = []
    for cells in hetero:
        r = MH.evaluate(cells)
        if r["bd_p"] is not None:
            bd_p_h.append(r["bd_p"])
    reject_hetero = sum(1 for p in bd_p_h if p < 0.05) / len(bd_p_h)

    # --- chi2_sf 대조
    max_err = 0.0
    for df in range(1, 13):
        for x in (0.1, 0.5, 1.0, 2.0, 3.84, 7.81, 15.0, 30.0, 60.0):
            max_err = max(max_err, abs(MH.chi2_sf(x, df) - float(chi2.sf(x, df))))

    checks = {
        "M1_bias_ln_or": {"value": bias, "ok": abs(bias) < TOL["m1_bias_abs_max"],
                          "기준": f"|편향| < {TOL['m1_bias_abs_max']}"},
        "M2_se_ratio": {"value": se_ratio,
                        "ok": TOL["m2_se_ratio"][0] <= se_ratio <= TOL["m2_se_ratio"][1],
                        "기준": f"{TOL['m2_se_ratio']} 안"},
        "M3_coverage_95": {"value": coverage,
                           "ok": TOL["m3_coverage"][0] <= coverage <= TOL["m3_coverage"][1],
                           "기준": f"{TOL['m3_coverage']} 안"},
        "M4_bd_reject_homogeneous": {
            "value": reject_homog,
            "ok": TOL["m4_bd_reject_homog"][0] <= reject_homog <= TOL["m4_bd_reject_homog"][1],
            "기준": f"{TOL['m4_bd_reject_homog']} 안"},
        "M5_bd_reject_heterogeneous": {
            "value": reject_hetero,
            "ok": reject_hetero > TOL["m5_bd_reject_hetero_min"],
            "기준": f"> {TOL['m5_bd_reject_hetero_min']} (역방향)"},
    }
    ok = all(c["ok"] for c in checks.values())

    result = {
        "seed": seed, "n_replicates": N_REP, "or_true": OR_TRUE,
        "or_heterogeneous": OR_HETERO, "strata": STRATA,
        "numpy": np.__version__,
        "observed": {"mean_ln_or": mean_ln, "sd_ln_or": sd_ln, "mean_rbg_se": mean_se,
                     "n_used": n},
        "chi2_sf_max_abs_err_vs_scipy": max_err,
        "checks": checks, "all_passed": ok,
    }
    out.write_text(json.dumps(result, ensure_ascii=False, indent=1, sort_keys=True) + "\n",
                   encoding="utf-8", newline="\n")

    print(f"seed {seed} · 반복 {N_REP}회 · 참 교차비 {OR_TRUE}")
    for name, c in checks.items():
        print(f"  [{'통과' if c['ok'] else '벗어남'}] {name:30s} {c['value']:.5f}   {c['기준']}")
    print(f"  chi2_sf 와 scipy 최대 오차 {max_err:.3e} (108개 조합)")
    print("\n" + ("합산식 검산 통과" if ok else "검산 실패 — 식 구현을 고쳐야 한다"))
    try:
        shown = out.relative_to(ROOT)
    except ValueError:
        shown = out
    print(f"{shown} 작성")
    return 0 if ok else 1


if __name__ == "__main__":
    raise SystemExit(main())
