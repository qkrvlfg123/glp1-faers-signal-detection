"""결과 14개를 약마다의 바탕과 견준 그림 (SPEC_대조 4).

    python src/make_figure_outcomes.py

산출: figures/fig18_outcomes_vs_baseline.png

**이 그림이 보여야 하는 것.** 띠가 약마다 다른 높이·다른 너비로 깔린다는 것, 그리고
위장관 증상은 어느 약에서도 띠를 벗어나지만 **세마글루타이드에서는 띠가 넓어 많은 것이
안에 들어옵니다**는 것입니다. 띠 안에 들어온 것은 '없다' 가 아니라 '가리지 못한다'입니다.

수치는 results/negative_controls.json 에서 읽습니다. 손으로 옮기지 않습니다.
"""
from __future__ import annotations

import json
import sys
import textwrap
from pathlib import Path

for _s in (sys.stdout, sys.stderr):
    try:
        _s.reconfigure(encoding="utf-8")
    except Exception:
        pass

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

import matplotlib                                        # noqa: E402
matplotlib.use("Agg")
import matplotlib.pyplot as plt                          # noqa: E402

import config as C                                       # noqa: E402

SRC = ROOT / "results" / "negative_controls.json"
FIGS = ROOT / "figures"
KO_FONTS = ["Malgun Gothic", "NanumGothic", "Noto Sans KR", "Noto Sans CJK KR", "DejaVu Sans"]
INK, INK2 = "#191919", "#666666"
BLUE, ORANGE, RED = "#2f6fb3", "#e06c2a", "#b4361a"
BAND = "#dfe6ee"


def main() -> int:
    if not SRC.exists():
        print(f"[실패] {SRC} 가 없습니다. 먼저 src/build_controls.py 를 돌려야 합니다.")
        return 1
    d = json.loads(SRC.read_text(encoding="utf-8"))
    keys = [x["key"] for x in C.DRUGS]
    ko = {x["key"]: x["label_ko"] for x in C.DRUGS}
    groups = [o["group"] for o in C.OUTCOMES]
    ko_out = {o["group"]: o["label_ko"] for o in C.OUTCOMES}
    oc = d["outcomes"]

    plt.rcParams.update({"font.family": KO_FONTS, "axes.unicode_minus": False,
                         "figure.facecolor": "white", "axes.facecolor": "white",
                         "savefig.dpi": 150, "savefig.facecolor": "white"})
    fig, axes = plt.subplots(2, 2, figsize=(15.0, 9.6), sharey=True)

    for ax, k in zip(axes.ravel(), keys):
        b = d["baseline"][k]
        ax.axhspan(b["min"], b["max"], color=BAND, zorder=1)
        ax.axhline(b["median"], color=INK2, linewidth=1.0,
                   linestyle=(0, (5, 4)), zorder=2)
        ax.axhline(1.0, color="#bbbbbb", linewidth=0.8,
                   linestyle=(0, (2, 3)), zorder=1)
        for i, g in enumerate(groups):
            r = oc[g].get(k)
            if not r:
                continue
            up = r["verdict"] == "범위 밖 (위)"
            col = RED if up else BLUE
            face = col if (up and not r["thin"]) else "white"
            ax.scatter([i], [r["ror"]], s=58, marker="o", facecolor=face,
                       edgecolor=col, linewidth=1.5, zorder=5)
            if r["fragile"]:
                ax.scatter([i], [r["ror"]], s=180, marker="o",
                           facecolor="none", edgecolor=ORANGE,
                           linewidth=1.3, linestyle=":", zorder=4)
        inside = sum(1 for g in groups
                     if oc[g].get(k, {}).get("verdict") == "범위 안")
        ax.set_title(f"{ko[k]} — 바탕 {b['min']:.2f}~{b['max']:.2f} "
                     f"({b['max'] / b['min']:.1f}배 너비) · 띠 안 {inside}/14",
                     fontsize=11.4, color=INK, pad=9)
        ax.set_yscale("log")
        ax.set_xticks(range(len(groups)))
        ax.set_xticklabels([ko_out[g] for g in groups], fontsize=8.8,
                           rotation=38, ha="right")
        ax.set_xlim(-0.7, len(groups) - 0.3)
        ax.grid(axis="y", color="#eeeeee", linewidth=0.7, zorder=0)
        ax.set_axisbelow(True)
        for sp in ("top", "right"):
            ax.spines[sp].set_visible(False)
    for ax in axes[:, 0]:
        ax.set_ylabel("ROR (로그 축)", fontsize=10.2, color=INK)
    axes[0, 0].set_ylim(0.09, 160)
    # 로그 축의 기본 눈금표는 음수 기호에 U+2212 를 쓰는데 한글 글꼴에 그 글자가 없어
    # 10^-1 이 깨져 나옵니다. 눈금을 직접 적습니다
    for ax in axes.ravel():
        ax.set_yticks([0.1, 1, 10, 100])
        ax.set_yticklabels(["0.1", "1", "10", "100"], fontsize=9.4)
        ax.minorticks_off()

    hd = [
        plt.Line2D([], [], marker="s", color=BAND, linestyle="none",
                   markersize=11, label="음성 대조 10개가 흩어진 범위 (바탕)"),
        plt.Line2D([], [], color=INK2, linewidth=1.0, linestyle=(0, (5, 4)),
                   label="바탕의 중앙값"),
        plt.Line2D([], [], marker="o", color=RED, linestyle="none",
                   markersize=8, label="바탕 위로 벗어남"),
        plt.Line2D([], [], marker="o", color=RED, markerfacecolor="white",
                   linestyle="none", markersize=8,
                   label="벗어나지만 경계에서 20% 안쪽"),
        plt.Line2D([], [], marker="o", color=BLUE, markerfacecolor="white",
                   linestyle="none", markersize=8, label="바탕 안 (가리지 못함)"),
        plt.Line2D([], [], marker="o", color=ORANGE, markerfacecolor="none",
                   linestyle="none", markersize=12,
                   label="대조 하나를 빼면 판정이 뒤집힘"),
    ]
    fig.legend(handles=hd, loc="lower center", ncol=3, fontsize=9.4,
               frameon=False, bbox_to_anchor=(0.5, -0.085))

    moved = d.get("moved", [])
    cap = ("띠는 약마다 높이도 너비도 다릅니다. 위장관 증상 넷은 네 약 모두에서 띠를 "
           "벗어나므로 이 방법이 신호를 잡는다는 것이 확인됩니다. "
           f"1단계 판정과 갈리는 칸은 {len(moved)}개이고 "
           f"**{'· '.join(sorted({m['drug_ko'] for m in moved}))}에 몰려 있는데**, "
           "그 약의 띠가 가장 넓기 때문입니다. "
           "**띠 안에 들어온 것은 '일어나지 않는다' 가 아니라 '이 방법으로는 바탕과 "
           "가리지 못한다' 는 뜻입니다.**")
    # wrap=True 는 그림 너비를 넘겨 잘립니다. 직접 접는다
    fig.text(0.012, -0.115, textwrap.fill(cap, 118), fontsize=9.2, color=INK2,
             ha="left", va="top")
    fig.tight_layout()
    FIGS.mkdir(exist_ok=True)
    out = FIGS / "fig18_outcomes_vs_baseline.png"
    fig.savefig(out, bbox_inches="tight", pad_inches=0.36)
    print(f"  → {out.relative_to(ROOT)}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
