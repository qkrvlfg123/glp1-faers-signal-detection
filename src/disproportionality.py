"""불균형분석(disproportionality analysis) 지표 — ROR · PRR · IC.

표준 라이브러리만 씁니다. 입력은 2×2 표의 네 칸, 출력은 지표와 95% 구간, 신호 판정.

2×2 표 (SPEC 3절)

                 이상반응 E 있음   없음
    약물 D 있음        a            b
    D 없음             c            d

공식과 출처
----------
ROR (reporting odds ratio) — van Puijenbroek et al., Pharmacoepidemiol Drug Saf 2002;11:3-10.
    ROR = (a/b) / (c/d) = ad / bc
    SE(ln ROR) = sqrt(1/a + 1/b + 1/c + 1/d)
    95% CI = exp(ln ROR +- 1.96 * SE)

PRR (proportional reporting ratio) — Evans et al., Pharmacoepidemiol Drug Saf 2001;10:483-6.
    PRR = (a/(a+b)) / (c/(c+d))
    SE(ln PRR) = sqrt(1/a - 1/(a+b) + 1/c - 1/(c+d))
    신호 기준 PRR >= 2, a >= 3, 카이제곱(Yates 보정) >= 4 가 같은 논문에서 제시된 조합입니다.

IC (information component, BCPNN) — Bate et al., Eur J Clin Pharmacol 1998;54:315-21.
    사전분포를 둔 상호정보량. 아래는 MCMC 없이 쓰는 근사형(Bate 1998 부록,
    R 패키지 PhViD 의 BCPNN 구현과 같은 식)입니다. 기호는 n11=a, n1.=a+b, n.1=a+c, N=a+b+c+d.

        alpha = beta = 2,  alpha1 = beta1 = 1,  gamma11 = 1
        gamma = gamma11 * (N+alpha)*(N+beta) / ((n1.+alpha1)*(n.1+beta1))

        IC = log2[ ((n11+gamma11)/(N+gamma)) / ( ((n1.+alpha1)/(N+alpha)) * ((n.1+beta1)/(N+beta)) ) ]

        V(IC) = (1/ln2)^2 * [ (N-n11+gamma-gamma11) / ((n11+gamma11)*(1+N+gamma))
                            + (N-n1.+alpha-alpha1) / ((n1.+alpha1)*(1+N+alpha))
                            + (N-n.1+beta-beta1)   / ((n.1+beta1)*(1+N+beta)) ]

        95% 구간 = IC +- 1.96*sqrt(V(IC))

    사전분포가 들어가므로 a 가 작을 때 ROR·PRR 보다 1(=IC 0) 쪽으로 끌어당겨집니다.
    신고가 적은 칸에서 과대한 값이 나오는 것을 억제하는 성질이고, 세 지표를 같이 보는 이유입니다.

카이제곱은 Yates 연속성 보정을 씁니다.
    chi2 = sum over 4 cells of (|O-E| - 0.5)^2 / E,  자유도 1
    p = P(chi2_1 > x) = erfc(sqrt(x/2))

주의: 어느 지표도 인과를 뜻하지 않습니다. "다른 약 신고에 비해 이 조합이 더 자주 신고됐다"까지입니다.
"""
from __future__ import annotations

import math

# SPEC 4절의 임계값. config 와 같은 값을 쓰지만 이 모듈은 config 에 의존하지 않습니다
# (테스트가 임계값을 직접 넘겨 확인할 수 있게 하기 위해서입니다).
DEFAULT_MIN_CASES = 3
DEFAULT_ROR_LOWER_CUT = 1.0
DEFAULT_PRR_CUT = 2.0
DEFAULT_CHI2_CUT = 4.0
DEFAULT_IC025_CUT = 0.0
Z_975 = 1.959963984540054

LN2 = math.log(2.0)

# BCPNN 사전분포
_ALPHA = 2.0
_BETA = 2.0
_ALPHA1 = 1.0
_BETA1 = 1.0
_GAMMA11 = 1.0


class CellError(ValueError):
    pass


def check_cells(a: int, b: int, c: int, d: int) -> None:
    for name, v in (("a", a), ("b", b), ("c", c), ("d", d)):
        if not isinstance(v, int):
            raise CellError(f"{name} 가 정수가 아니다: {v!r}")
        if v < 0:
            raise CellError(f"{name} 가 음수다: {v}. 2x2 구성이 틀렸다는 뜻이다")
    if a + b == 0 or a + c == 0:
        raise CellError("약물 신고 수 또는 이상반응 신고 수가 0이다")


# --------------------------------------------------------------------------- 지표

def ror(a: int, b: int, c: int, d: int) -> dict:
    """ROR 과 95% 신뢰구간. 어느 칸이든 0이면 값이 정의되지 않아 None 을 돌려준다."""
    if min(a, b, c, d) == 0:
        return {"ror": None, "ror_lower": None, "ror_upper": None, "ror_se_ln": None}
    est = (a * d) / (b * c)
    se = math.sqrt(1 / a + 1 / b + 1 / c + 1 / d)
    return {
        "ror": est,
        "ror_lower": math.exp(math.log(est) - Z_975 * se),
        "ror_upper": math.exp(math.log(est) + Z_975 * se),
        "ror_se_ln": se,
    }


def prr(a: int, b: int, c: int, d: int) -> dict:
    """PRR 과 95% 신뢰구간."""
    n1 = a + b
    n0 = c + d
    if a == 0 or c == 0 or n0 == 0:
        return {"prr": None, "prr_lower": None, "prr_upper": None, "prr_se_ln": None}
    est = (a / n1) / (c / n0)
    var = 1 / a - 1 / n1 + 1 / c - 1 / n0
    if var <= 0:
        return {"prr": est, "prr_lower": None, "prr_upper": None, "prr_se_ln": None}
    se = math.sqrt(var)
    return {
        "prr": est,
        "prr_lower": math.exp(math.log(est) - Z_975 * se),
        "prr_upper": math.exp(math.log(est) + Z_975 * se),
        "prr_se_ln": se,
    }


def chi2_yates(a: int, b: int, c: int, d: int) -> dict:
    """Yates 보정 카이제곱(자유도 1)과 p 값."""
    n = a + b + c + d
    if n == 0:
        return {"chi2": None, "chi2_p": None}
    rows = (a + b, c + d)
    cols = (a + c, b + d)
    obs = ((a, b), (c, d))
    stat = 0.0
    for i in range(2):
        for j in range(2):
            exp = rows[i] * cols[j] / n
            if exp <= 0:
                return {"chi2": None, "chi2_p": None}
            stat += (max(abs(obs[i][j] - exp) - 0.5, 0.0) ** 2) / exp
    return {"chi2": stat, "chi2_p": math.erfc(math.sqrt(stat / 2.0))}


def ic_bcpnn(a: int, b: int, c: int, d: int) -> dict:
    """IC(정보성분)와 95% 구간. 사전분포가 있어 칸이 0이어도 계산된다."""
    n11 = float(a)
    n1_ = float(a + b)
    n_1 = float(a + c)
    n = float(a + b + c + d)
    gamma = _GAMMA11 * (n + _ALPHA) * (n + _BETA) / ((n1_ + _ALPHA1) * (n_1 + _BETA1))

    p_joint = (n11 + _GAMMA11) / (n + gamma)
    p_drug = (n1_ + _ALPHA1) / (n + _ALPHA)
    p_event = (n_1 + _BETA1) / (n + _BETA)
    est = math.log2(p_joint / (p_drug * p_event))

    var = (1.0 / LN2) ** 2 * (
        (n - n11 + gamma - _GAMMA11) / ((n11 + _GAMMA11) * (1.0 + n + gamma))
        + (n - n1_ + _ALPHA - _ALPHA1) / ((n1_ + _ALPHA1) * (1.0 + n + _ALPHA))
        + (n - n_1 + _BETA - _BETA1) / ((n_1 + _BETA1) * (1.0 + n + _BETA))
    )
    se = math.sqrt(var)
    return {
        "ic": est,
        "ic_lower": est - Z_975 * se,
        "ic_upper": est + Z_975 * se,
        "ic_se": se,
    }


def expected_a(a: int, b: int, c: int, d: int) -> float:
    """독립일 때 a 의 기대값. 관측/기대 비를 보려고 같이 남긴다."""
    n = a + b + c + d
    return (a + b) * (a + c) / n if n else float("nan")


# --------------------------------------------------------------------------- 신호 판정

def evaluate(a: int, b: int, c: int, d: int, *,
             min_cases: int = DEFAULT_MIN_CASES,
             ror_lower_cut: float = DEFAULT_ROR_LOWER_CUT,
             prr_cut: float = DEFAULT_PRR_CUT,
             chi2_cut: float = DEFAULT_CHI2_CUT,
             ic025_cut: float = DEFAULT_IC025_CUT) -> dict:
    """세 지표를 모두 계산하고 SPEC 4절 기준으로 신호 여부를 판정한다."""
    check_cells(a, b, c, d)
    out: dict = {"a": a, "b": b, "c": c, "d": d, "n_total": a + b + c + d}
    out["expected_a"] = expected_a(a, b, c, d)
    out["obs_exp_ratio"] = a / out["expected_a"] if out["expected_a"] else None
    out.update(ror(a, b, c, d))
    out.update(prr(a, b, c, d))
    out.update(chi2_yates(a, b, c, d))
    out.update(ic_bcpnn(a, b, c, d))

    enough = a >= min_cases
    out["enough_cases"] = enough
    out["signal_ror"] = bool(enough and out["ror_lower"] is not None
                             and out["ror_lower"] > ror_lower_cut)
    out["signal_prr"] = bool(enough and out["prr"] is not None and out["prr"] >= prr_cut
                             and out["chi2"] is not None and out["chi2"] >= chi2_cut)
    out["signal_ic"] = bool(enough and out["ic_lower"] > ic025_cut)
    out["signal_all3"] = bool(out["signal_ror"] and out["signal_prr"] and out["signal_ic"])
    out["signal_any"] = bool(out["signal_ror"] or out["signal_prr"] or out["signal_ic"])
    out["n_metrics_positive"] = int(out["signal_ror"]) + int(out["signal_prr"]) + int(out["signal_ic"])
    out["status"] = "insufficient" if not enough else (
        "signal" if out["signal_all3"] else
        "discordant" if out["signal_any"] else "no_signal")
    return out


def cells_from_totals(n_drug_event: int, n_drug: int, n_event: int, n_total: int) -> tuple:
    """API 가 주는 네 건수에서 2×2 칸을 만듭니다 (SPEC 3절).

    a = n(D & E), b = n(D) - a, c = n(E) - a, d = N - a - b - c
    """
    a = n_drug_event
    b = n_drug - a
    c = n_event - a
    d = n_total - a - b - c
    if min(a, b, c, d) < 0:
        raise CellError(
            f"음수 칸이 나왔다: a={a} b={b} c={c} d={d} "
            f"(n_DE={n_drug_event}, n_D={n_drug}, n_E={n_event}, N={n_total}). "
            "서로 다른 조건으로 받은 건수를 섞었을 때 생긴다")
    return a, b, c, d
