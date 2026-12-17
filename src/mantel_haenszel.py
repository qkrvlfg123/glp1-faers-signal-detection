"""시기 층화 2×2 의 Mantel-Haenszel 합산. 표준 라이브러리만 씁니다.

`SPEC_민감도.md` 2.2 절의 식을 그대로 구현합니다.

층 i 의 2×2 를 (a, b, c, d), nᵢ = aᵢ+bᵢ+cᵢ+dᵢ 라 할 때

    Rᵢ = aᵢdᵢ/nᵢ ,  Sᵢ = bᵢcᵢ/nᵢ
    OR_MH = ΣR / ΣS                                     (Mantel & Haenszel 1959)

ln(OR_MH) 의 분산은 Robins-Breslow-Greenland (1986) 식.

    Pᵢ = (aᵢ+dᵢ)/nᵢ ,  Qᵢ = (bᵢ+cᵢ)/nᵢ
    Var = Σ(PᵢRᵢ)/(2(ΣR)²) + Σ(PᵢSᵢ+QᵢRᵢ)/(2·ΣR·ΣS) + Σ(QᵢSᵢ)/(2(ΣS)²)

층간 동질성은 Breslow-Day (1980). 층마다 주변합을 고정하고 공통 교차비 ψ = OR_MH 아래의
기대 a 를 구해 비교합니다. 기대값 Aᵢ 는 아래 이차식의 해입니다.

    (ψ−1)A² − [ψ(n₁．+n．₁) + (n−n₁．−n．₁)]A + ψ·n₁．·n．₁ = 0
    Var(Aᵢ) = [1/Aᵢ + 1/(n₁．−Aᵢ) + 1/(n．₁−Aᵢ) + 1/(n−n₁．−n．₁+Aᵢ)]⁻¹
    X² = Σ (aᵢ−Aᵢ)²/Var(Aᵢ) ,  자유도 = 층 수 − 1

정보가 없는 층(약물 신고가 0, 또는 이상반응 신고가 0)은 R·S 에 0 을 더하므로 버립니다.
버린 층은 `n_strata_used` 와 `dropped` 로 함께 보고합니다. 조용히 빼지 않습니다.

Breslow-Day 의 자유도는 **통계량에 실제로 들어간 층 수 − 1** 입니다. 기대칸이 0 에 붙어
분산이 발산하는 층은 통계량에 넣지 못하므로 자유도에서도 뺍니다. 이 자료에서는 그런 층이
없지만, 넣어 두면 통계량은 그대로인데 자유도만 커져 p 가 과대평가됩니다.

참고
    Mantel N, Haenszel W. J Natl Cancer Inst. 1959;22(4):719-48.
    Robins J, Breslow N, Greenland S. Biometrics. 1986;42(2):311-23.
    Breslow NE, Day NE. Statistical Methods in Cancer Research, Vol 1. IARC 1980. 4.4절.
"""
from __future__ import annotations

import math

Z_975 = 1.959963984540054


class StrataError(ValueError):
    pass


def _check(cells: list[tuple[int, int, int, int]]) -> None:
    if not cells:
        raise StrataError("층이 없다")
    for i, t in enumerate(cells):
        if len(t) != 4:
            raise StrataError(f"층 {i}: 칸이 4개가 아니다")
        if any((not isinstance(v, int)) or v < 0 for v in t):
            raise StrataError(f"층 {i}: 칸에 음수나 정수 아닌 값이 있다 {t}")


def informative(a: int, b: int, c: int, d: int) -> bool:
    """이 층이 교차비에 정보를 주는지. 한 행이나 한 열이 비면 주지 않는다."""
    n1_, n_1, n = a + b, a + c, a + b + c + d
    return n > 0 and 0 < n1_ < n and 0 < n_1 < n


def mh_odds_ratio(cells: list[tuple[int, int, int, int]]) -> dict:
    """층별 2×2 목록에서 OR_MH 와 95% 구간(RBG)을 구한다."""
    _check(cells)
    used, dropped = [], []
    for i, t in enumerate(cells):
        (used if informative(*t) else dropped).append(i)

    sum_r = sum_s = 0.0
    t1 = t2 = t3 = 0.0
    a_total = 0
    for i in used:
        a, b, c, d = cells[i]
        n = a + b + c + d
        r, s = a * d / n, b * c / n
        p, q = (a + d) / n, (b + c) / n
        sum_r += r
        sum_s += s
        t1 += p * r
        t2 += p * s + q * r
        t3 += q * s
        a_total += a

    out = {"n_strata": len(cells), "n_strata_used": len(used), "dropped": dropped,
           "a_total": a_total, "sum_r": sum_r, "sum_s": sum_s,
           "or_mh": None, "se_ln": None, "lower": None, "upper": None}
    if sum_r <= 0 or sum_s <= 0:
        # 한쪽이 0 이면 교차비가 0 또는 무한입니다. 구간을 만들지 않습니다
        return out

    or_mh = sum_r / sum_s
    var = (t1 / (2 * sum_r * sum_r)
           + t2 / (2 * sum_r * sum_s)
           + t3 / (2 * sum_s * sum_s))
    se = math.sqrt(var)
    out.update({"or_mh": or_mh, "se_ln": se,
                "lower": math.exp(math.log(or_mh) - Z_975 * se),
                "upper": math.exp(math.log(or_mh) + Z_975 * se)})
    return out


def _expected_a(n1_: int, n_1: int, n: int, psi: float) -> float:
    """주변합을 고정하고 공통 교차비 psi 아래의 기대 a. 이차식의 유효 구간 내 해."""
    lo = max(0.0, float(n1_ + n_1 - n))
    hi = float(min(n1_, n_1))
    if hi <= lo:
        return lo
    if abs(psi - 1.0) < 1e-12:
        return n1_ * n_1 / n                       # 독립이면 기대값이 곱/합
    A = psi - 1.0
    B = -(psi * (n1_ + n_1) + (n - n1_ - n_1))
    C = psi * n1_ * n_1
    disc = B * B - 4 * A * C
    if disc < 0:
        disc = 0.0
    root = math.sqrt(disc)
    for cand in ((-B - root) / (2 * A), (-B + root) / (2 * A)):
        if lo - 1e-9 <= cand <= hi + 1e-9:
            return min(max(cand, lo), hi)
    raise StrataError(f"기대값이 유효 구간에 없다: n1_={n1_}, n_1={n_1}, n={n}, psi={psi}")


def breslow_day(cells: list[tuple[int, int, int, int]], or_mh: float) -> dict:
    """층간 교차비가 같은지. 유의하면 합산값 하나로 말하지 않는다."""
    _check(cells)
    if or_mh is None or or_mh <= 0:
        return {"chi2": None, "df": 0, "p": None, "expected": []}
    stat, df, exp = 0.0, 0, []
    for t in cells:
        if not informative(*t):
            continue
        a, b, c, d = t
        n1_, n_1, n = a + b, a + c, a + b + c + d
        A = _expected_a(n1_, n_1, n, or_mh)
        terms = [A, n1_ - A, n_1 - A, n - n1_ - n_1 + A]
        if min(terms) <= 1e-9:
            # 기대칸이 0 에 붙으면 분산이 발산해 이 층은 통계량에 넣을 수 없습니다.
            # 자유도도 올리지 않습니다. 올리면 통계량은 그대로인데 자유도만 커져
            # p 가 실제보다 크게 나옵니다(동질성을 과하게 인정한다).
            exp.append(A)
            continue
        var = 1.0 / sum(1.0 / x for x in terms)
        stat += (a - A) ** 2 / var
        exp.append(A)
        df += 1
    df = max(df - 1, 0)
    return {"chi2": stat, "df": df, "p": chi2_sf(stat, df) if df else None,
            "expected": exp}


def chi2_sf(x: float, df: int) -> float:
    """카이제곱 상위 꼬리 확률. df 가 1 이상인 정수일 때만 씁니다.

    정규화 상불완전감마 Q(df/2, x/2) 를 연분수·급수로 계산합니다.
    `src/disproportionality.py` 의 것과 같은 방식이고, 자유도 1 이외도 받습니다.
    """
    if df <= 0:
        return float("nan")
    if x <= 0:
        return 1.0
    s, y = df / 2.0, x / 2.0
    if y < s + 1.0:
        # 급수 전개: P(s,y) 를 구해 1 에서 뺍니다
        term = 1.0 / s
        total = term
        for k in range(1, 1000):
            term *= y / (s + k)
            total += term
            if abs(term) < abs(total) * 1e-16:
                break
        return 1.0 - total * math.exp(-y + s * math.log(y) - math.lgamma(s))
    # 연분수 (Lentz): Q(s,y) 를 바로 구합니다
    tiny = 1e-300
    b = y + 1.0 - s
    c = 1.0 / tiny
    dd = 1.0 / b
    h = dd
    for i in range(1, 1000):
        an = -i * (i - s)
        b += 2.0
        dd = an * dd + b
        if abs(dd) < tiny:
            dd = tiny
        c = b + an / c
        if abs(c) < tiny:
            c = tiny
        dd = 1.0 / dd
        delta = dd * c
        h *= delta
        if abs(delta - 1.0) < 1e-16:
            break
    return h * math.exp(-y + s * math.log(y) - math.lgamma(s))


def evaluate(cells: list[tuple[int, int, int, int]], min_cases: int = 3,
             lower_cut: float = 1.0) -> dict:
    """합산·구간·동질성을 한 번에. 판정 기준은 SPEC.md 4절과 같게 둔다."""
    mh = mh_odds_ratio(cells)
    bd = breslow_day(cells, mh["or_mh"])
    enough = mh["a_total"] >= min_cases
    signal = bool(enough and mh["lower"] is not None and mh["lower"] > lower_cut)
    return {**mh,
            "bd_chi2": bd["chi2"], "bd_df": bd["df"], "bd_p": bd["p"],
            "bd_expected": bd["expected"],
            "heterogeneous": bool(bd["p"] is not None and bd["p"] < 0.05),
            "enough_cases": enough, "signal": signal,
            "status": ("insufficient" if not enough
                       else "signal" if signal else "no_signal")}
