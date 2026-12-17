"""3단계 그림. `src/make_figures.py` 의 서식·색을 그대로 가져와 씁니다.

    python src/make_figures_strata.py

산출 (figures/)
    fig8_mh_vs_naive.png     1단계 ROR · recent · 시기 층화 MH 를 항목마다 나란히
    fig9_strata_or.png       음성 대조의 층별 교차비 — 상쇄가 어디서 생겼는지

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
from make_figures import (setup_style, BLUE, ORANGE, RED, GREY_MARK,   # noqa: E402
                          NEUTRAL, FIGS)

MH_CSV = ROOT / "results" / "strata_mh.csv"
MH_JSON = ROOT / "results" / "strata_mh.json"


def rows() -> list[dict]:
    with open(MH_CSV, encoding="utf-8", newline="") as fh:
        return list(csv.DictReader(fh))


def f(x):
    return float(x) if x not in ("", None) else None


def fig8() -> None:
    """항목마다 세 값을 나란히 놓아 음성 대조가 어디로 움직였는지 보입니다."""
    data = [r for r in rows() if r["drug"] == "semaglutide"]
    data.sort(key=lambda r: -(f(r["ror_primary"]) or 0))
    labels, prim, rec, mh = [], [], [], []
    ko = {o["group"]: o.get("label_ko", o["group"]) for o in C.ALL_OUTCOMES}
    for r in data:
        # 세 값이 모두 있어야 한 줄로 견줄 수 있습니다. 없는 값을 다른 값으로 메우지 않습니다
        if any(f(r[k]) is None for k in ("ror_primary", "or_mh", "ror_recent")):
            continue
        labels.append(ko.get(r["outcome"], r["outcome"]))
        prim.append(f(r["ror_primary"]))
        rec.append(f(r["ror_recent"]))
        mh.append(f(r["or_mh"]))

    y = list(range(len(labels)))
    fig, ax = plt.subplots(figsize=(9.2, 0.42 * len(labels) + 2.0))
    ax.axvline(1.0, color=GREY_MARK, lw=1.0, zorder=1)
    for i, (p, m) in enumerate(zip(prim, mh)):
        ax.plot([p, m], [i, i], color=NEUTRAL, lw=6, solid_capstyle="round", zorder=2)
    ax.scatter(prim, y, s=52, color=BLUE, zorder=4, label="1단계 (전체 기간)")
    ax.scatter(rec, y, s=40, marker="^", color=ORANGE, zorder=4, label="recent (2023~)")
    ax.scatter(mh, y, s=58, marker="D", facecolor="none", edgecolor=RED,
               linewidths=1.6, zorder=5, label="시기 층화 MH")
    ax.set_yticks(y)
    ax.set_yticklabels(labels)
    ax.set_xscale("log")
    ax.set_xlabel("보고 비율의 비 (로그 축). 1 은 다른 약 신고와 같은 수준")
    ax.set_title("세마글루타이드 — 기간을 자를 때와 층으로 나눌 때\n"
                 "음성 대조(교통사고·치아 파절)도 함께 움직이면 그 이동은 자료 구성 탓")
    ax.grid(axis="x", alpha=0.5)
    ax.invert_yaxis()
    ax.legend(loc="lower right")
    for s in ("top", "right", "left"):
        ax.spines[s].set_visible(False)
    fig.tight_layout()
    fig.savefig(FIGS / "fig8_mh_vs_naive.png")
    plt.close(fig)


def fig9() -> None:
    """음성 대조의 층별 교차비를 그립니다. 층 나누기 전 값과 층 합산값의 차이가 생긴 자리입니다."""
    from matplotlib.lines import Line2D
    d = json.loads(MH_JSON.read_text(encoding="utf-8"))
    picks = [r for r in d["rows"]
             if r["kind"] == "negative" and r["drug"] in ("semaglutide", "tirzepatide")]
    fig, axes = plt.subplots(1, len(picks), figsize=(3.2 * len(picks), 4.0),
                             sharey=True)
    ko = {o["group"]: o.get("label_ko", o["group"]) for o in C.ALL_OUTCOMES}
    for ax, r in zip(axes, picks):
        keep = [(s_["label"], s_["or"]) for s_ in r["per_stratum"] if s_["or"]]
        ax.axhline(1.0, color=GREY_MARK, lw=1.0)
        ax.axhline(r["ror_primary"], color=ORANGE, lw=1.6, ls=":")
        ax.axhline(r["or_mh"], color=RED, lw=1.6, ls="--")
        ax.plot([x for x, _ in keep], [v for _, v in keep], color=BLUE,
                marker="o", ms=6, lw=2, zorder=5)
        ax.set_yscale("log")
        ax.set_title(r["drug_label"] + "\n" + ko.get(r["outcome"], r["outcome"]),
                     fontsize=9.5)
        ax.tick_params(axis="x", rotation=38)
        ax.grid(axis="y", alpha=0.5)
        for sp in ("top", "right"):
            ax.spines[sp].set_visible(False)
    axes[0].set_ylabel("교차비 (로그 축)")
    handles = [
        Line2D([], [], color=BLUE, marker="o", ms=6, lw=2, label="층별 교차비"),
        Line2D([], [], color=RED, lw=1.6, ls="--", label="층 합산 (MH)"),
        Line2D([], [], color=ORANGE, lw=1.6, ls=":", label="1단계 (층 나누기 전)"),
        Line2D([], [], color=GREY_MARK, lw=1.0, label="1 — 다른 약 신고와 같은 수준"),
    ]
    fig.legend(handles=handles, loc="lower center", ncol=4, frameon=False,
               bbox_to_anchor=(0.5, -0.02))
    fig.suptitle(
        "음성 대조의 층별 교차비 — 층 합산값(파선)이 층 나누기 전 값(점선)과 어긋납니다\n"
        "세마글루타이드는 층마다 1 위인데 합산 전만 1 근처입니다(상쇄). "
        "터제파타이드는 2016년 이전 신고 7건이 한 층을 들어올립니다",
        fontsize=10)
    fig.tight_layout(rect=(0, 0.06, 1, 1))
    fig.savefig(FIGS / "fig9_strata_or.png", bbox_inches="tight")
    plt.close(fig)


def main() -> int:
    setup_style()
    fig8()
    fig9()
    print("figures/fig8_mh_vs_naive.png, figures/fig9_strata_or.png 작성")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
