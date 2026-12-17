"""비교군 그림. `src/make_figures.py` 의 서식·색을 그대로 가져와 씁니다.

    python src/make_figures_comparison.py

산출 (figures/)
    fig11_alopecia_by_drug.png     네 약물의 탈모 ROR 과 감량 폭 — 기전의 예측과 맞는지
    fig12_tirzepatide_vs_sema.png  17개 결과 전부에서 두 약을 비교 (반대 방향 시험)

**fig11 이 보여야 하는 것** 감량 폭이 큰 쪽부터 왼쪽에 놓고, 탈모 ROR 이 같은 방향으로
내려가는지. 신뢰구간을 그려서 **어느 인접 쌍이 겹치는지**가 눈에 보이게 합니다. 순위가
단조롭다는 것과 인접 쌍이 모두 구별된다는 것은 다른 말입니다.

**fig12 가 보여야 하는 것** "터제파타이드가 신약이라 보고가 몰렸다" 가 설명이 되는지.
설명이 된다면 모든 점이 대각선 위쪽에 있어야 합니다. 탈모만 위에 있고 나머지가 아래에
있으면 그 설명은 쓸 수 없습니다.

신호 여부는 색이 아니라 표식으로 구분합니다 (색각 이상에서도 읽히게).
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

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt     # noqa: E402

import config as C                  # noqa: E402
from make_figures import setup_style, BLUE, ORANGE, GREY_MARK, NEUTRAL, FIGS  # noqa: E402

SIGNALS = ROOT / "results" / "signals.csv"
COMPARISON = ROOT / "data" / "sources" / "drug_comparison.json"

NEWLINE = chr(10)
MINUS = chr(0x2212)     # 맑은 고딕에 없는 유니코드 마이너스


def rows() -> list[dict]:
    with SIGNALS.open(encoding="utf-8", newline="") as fh:
        return list(csv.DictReader(fh))


def fig11(doc: dict) -> None:
    """감량 폭 순서대로 놓고 탈모 ROR 을 신뢰구간과 함께 그립니다. 겹치는 쌍이 드러나게 합니다."""
    order = doc["prediction"]["expected_order"]
    ko = {d["key"]: d["label_ko"] for d in doc["drugs"]}
    # 눈금 글자에서만 하이픈으로 바꿉니다. 출처 파일의 인용문은 원문 그대로 두어야 합니다
    loss = {d["key"]: d["weight_loss"].replace(MINUS, "-") for d in doc["drugs"]}
    per = doc["computed"]["analyses"]["primary"]["per_drug"]

    fig, ax = plt.subplots(figsize=(9.0, 5.0))
    for i, k in enumerate(order):
        v = per[k]
        lo, hi = v["ci"]
        # 신호 여부는 표식으로. 색만으로 구분하지 않습니다
        sig = v["status"] == "signal"
        ax.errorbar(i, v["ror"], yerr=[[v["ror"] - lo], [hi - v["ror"]]],
                    fmt="s" if sig else "o", color=BLUE if sig else ORANGE,
                    markersize=9, capsize=5, lw=1.6,
                    markerfacecolor=BLUE if sig else "white",
                    markeredgewidth=1.8, zorder=3)
        # 값과 건수를 점 오른쪽에 둡니다. 축 아래에 두면 눈금 글자와 겹쳐 잘린다
        ax.annotate(f"{v['ror']:.2f}", (i, v["ror"]), textcoords="offset points",
                    xytext=(13, 3), fontsize=10, zorder=4)
        # 건수는 왼쪽에. 값과 같은 쪽에 두면 겹침 표시 글자와 부딪힌다
        ax.annotate(f"{v['cases']:,}건", (i, v["ror"]), textcoords="offset points",
                    xytext=(-13, -4), ha="right", fontsize=8, color=NEUTRAL, zorder=4)

    ax.axhline(1.0, color=GREY_MARK, lw=1.1, ls="--", zorder=1)
    ax.annotate("ROR = 1 (차이 없음)", (len(order) - 0.45, 1.0),
                textcoords="offset points", xytext=(0, 5), ha="right",
                fontsize=8, color=NEUTRAL)

    # 겹치는 인접 쌍은 두 신뢰구간이 실제로 겹치는 높이에 표시합니다.
    # 순위가 단조롭다는 것과 인접 쌍이 모두 구별된다는 것은 다른 말입니다
    for pair in doc["computed"]["analyses"]["primary"]["adjacent_pairs"]:
        if not pair["겹침"]:
            continue
        ka, kb = pair["쌍"]
        a, b = order.index(ka), order.index(kb)
        lo = max(per[ka]["ci"][0], per[kb]["ci"][0])
        hi = min(per[ka]["ci"][1], per[kb]["ci"][1])
        # 띠를 양 끝에서 들여 그립니다. 점 바로 옆까지 칠하면 값·건수 글자가 묻힌다
        ax.fill_between([a + 0.22, b - 0.22], lo, hi, color=ORANGE, alpha=0.16, zorder=0)
        # ROR=1 점선 위에 걸리므로 흰 바탕을 깔아 읽히게 합니다
        ax.annotate("두 구간이 겹침", ((a + b) / 2, (lo + hi) / 2),
                    ha="center", va="center", fontsize=8.5, color=ORANGE, zorder=5,
                    bbox=dict(boxstyle="round,pad=0.25", facecolor="white",
                              edgecolor="none"))

    ax.set_xticks(list(range(len(order))))
    ax.set_xticklabels([ko[k] + NEWLINE + loss[k] for k in order], fontsize=9)
    ax.set_ylabel("탈모 보고 비교비 (ROR, 95% CI)")
    ax.set_title("감량 폭이 큰 약에서 탈모 보고가 더 잦음 — 기전이 예측한 순서",
                 fontsize=11.5)
    ax.set_ylim(0.35, 2.15)
    ax.margins(x=0.20)
    fig.tight_layout()
    fig.savefig(FIGS / "fig11_alopecia_by_drug.png")
    plt.close(fig)


def fig12(doc: dict, data: list[dict]) -> None:
    """17개 결과 전부에서 두 약을 비교. 신약 효과라면 전부 대각선 위에 있어야 합니다."""
    ko = {o["group"]: o.get("label_ko", o["group"]) for o in C.ALL_OUTCOMES}
    pri: dict = {}
    for r in data:
        if r["analysis"] == "primary":
            pri.setdefault(r["outcome"], {})[r["drug"]] = float(r["ror"])
    pts = [(o, v["semaglutide"], v["tirzepatide"]) for o, v in pri.items()
           if "semaglutide" in v and "tirzepatide" in v]

    fig, ax = plt.subplots(figsize=(7.4, 6.6))
    top = max(max(s_, t_) for _, s_, t_ in pts)
    lim = [0.18, top * 3.2]          # 오른쪽 위에 이름이 들어갈 자리를 둡니다
    ax.plot(lim, lim, color=GREY_MARK, lw=1.1, ls="--", zorder=1)
    ax.annotate("두 약이 같은 자리", (top * 0.55, top * 0.55),
                textcoords="offset points", xytext=(10, -18), ha="left",
                fontsize=9, color=GREY_MARK)

    # 위쪽(터제파타이드가 더 높은 것)만 이름을 답니다. 아래쪽은 이름이 겹쳐 읽히지 않습니다
    for o, s_, t_ in pts:
        above = t_ > s_
        ax.scatter(s_, t_, s=96 if above else 40,
                   marker="s" if above else "o",
                   color=BLUE if above else ORANGE,
                   facecolor=BLUE if above else "white",
                   edgecolor=BLUE if above else ORANGE, lw=1.6, zorder=3)
        if above:
            ax.annotate(ko.get(o, o), (s_, t_), textcoords="offset points",
                        xytext=(12, 4), fontsize=12, color=BLUE, weight="bold")

    n_above = sum(1 for _, s_, t_ in pts if t_ > s_)
    ax.annotate("위쪽 = 터제파타이드가 더 높습니다", (lim[0] * 1.25, top * 2.0),
                fontsize=9.5, color=BLUE)
    ax.annotate(f"아래쪽 = 세마글루타이드가 더 높습니다 ({len(pts) - n_above}개)",
                (lim[0] * 2.4, lim[0] * 1.15), fontsize=9.5, color=ORANGE)

    ax.set_xscale("log")
    ax.set_yscale("log")
    ax.set_xlim(lim)
    ax.set_ylim(lim)
    ax.set_xlabel("세마글루타이드 ROR")
    ax.set_ylabel("터제파타이드 ROR")
    ax.set_title("'신약이라 보고가 몰렸다' 로는 설명되지 않습니다" + NEWLINE
                 + f"{len(pts)}개 결과 중 터제파타이드가 더 높은 것은 {n_above}개",
                 fontsize=11.5)
    fig.tight_layout()
    fig.savefig(FIGS / "fig12_tirzepatide_vs_sema.png")
    plt.close(fig)


def main() -> int:
    if not COMPARISON.exists():
        print(f"[실패] {COMPARISON} 가 없습니다. "
              "먼저 src/build_comparison_source.py 를 돌려야 합니다.")
        return 1
    setup_style()
    doc = json.loads(COMPARISON.read_text(encoding="utf-8"))
    data = rows()
    FIGS.mkdir(parents=True, exist_ok=True)
    fig11(doc)
    fig12(doc, data)
    print("## figures/")
    print("  fig11_alopecia_by_drug.png     네 약물의 탈모 ROR 과 감량 폭")
    print("  fig12_tirzepatide_vs_sema.png  17개 결과 전부에서 두 약을 비교")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
