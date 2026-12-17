"""음성 대조 그림 (SPEC_대조).

    python src/make_figure_controls.py

산출: figures/fig17_controls.png

**이 그림이 보여야 하는 것.** 왼쪽은 "음성 대조가 1.0 에 모이지 않는다" 는 것입니다.
약마다 대조 전체가 다른 높이로 흩어지고, 그 흩어진 폭 안에 탈모가 들어가는지가 판정입니다.
오른쪽은 "같은 성분인데 적응증이 다르면 갈린다" 는 것입니다. 그래서 성분으로만 세면
집단이 섞입니다.

수치는 results/negative_controls.json 에서 읽습니다. 손으로 옮기지 않습니다.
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

import matplotlib                                        # noqa: E402
matplotlib.use("Agg")
import matplotlib.pyplot as plt                          # noqa: E402

import config as C                                       # noqa: E402

SRC = ROOT / "results" / "negative_controls.json"
FIGS = ROOT / "figures"
KO_FONTS = ["Malgun Gothic", "NanumGothic", "Noto Sans KR", "Noto Sans CJK KR", "DejaVu Sans"]
INK, INK2 = "#191919", "#666666"
BLUE, ORANGE, RED = "#2f6fb3", "#e06c2a", "#b4361a"
GREY = "#9a9a9a"


def main() -> int:
    if not SRC.exists():
        print(f"[실패] {SRC} 가 없습니다. 먼저 src/build_controls.py 를 돌려야 합니다.")
        return 1
    d = json.loads(SRC.read_text(encoding="utf-8"))
    keys = [x["key"] for x in C.DRUGS]
    ko = {x["key"]: x["label_ko"] for x in C.DRUGS}
    base = [c for c in d["controls"] if c["in_baseline"]]
    excl = [c for c in d["controls"] if not c["in_baseline"]]
    focus = d["focus"]

    plt.rcParams.update({"font.family": KO_FONTS, "axes.unicode_minus": False,
                         "figure.facecolor": "white", "axes.facecolor": "white",
                         "savefig.dpi": 150, "savefig.facecolor": "white"})
    fig, (ax, ax2) = plt.subplots(1, 2, figsize=(13.6, 6.4),
                                  gridspec_kw={"width_ratios": [1.12, 1]})

    # ---------------------------------------------------- 왼쪽: 바탕과 탈모
    for i, k in enumerate(keys):
        b = d["baseline"][k]
        ax.plot([i, i], [b["min"], b["max"]], color=GREY, linewidth=1.1,
                zorder=2, solid_capstyle="round")
        ys = [c["rows"][k]["ror"] for c in base]
        ax.scatter([i] * len(ys), ys, s=26, facecolor="white", edgecolor=GREY,
                   linewidth=1.0, zorder=3)
        ax.plot([i - 0.20, i + 0.20], [b["median"]] * 2, color=INK2,
                linewidth=1.8, zorder=4)
        # 기준에서 걸러낸 두 대조도 보여 줍니다. 어디에 있었는지가 이 단계의 요점입니다
        ye = [c["rows"][k]["ror"] for c in excl if c["ko"] in ("교통사고", "치아 파절")]
        ax.scatter([i + 0.30] * len(ye), ye, s=30, marker="x", color=ORANGE,
                   linewidth=1.3, zorder=3)
        r = focus["rows"][k]
        outside = r["verdict"].startswith("범위 밖")
        ax.scatter([i], [r["ror"]], s=150, marker="D",
                   facecolor=RED if outside else "white",
                   edgecolor=RED if outside else BLUE, linewidth=1.8, zorder=6)
        ax.annotate(f"{r['ror']:.2f}", (i, r["ror"]),
                    textcoords="offset points", xytext=(15, -1),
                    fontsize=10.2, color=RED if outside else BLUE,
                    fontweight="bold" if outside else "normal",
                    va="center", zorder=7)
        ax.text(i, 0.072, r["verdict"].replace(" (위)", "\n(위)"),
                ha="center", va="bottom", fontsize=9.4,
                color=RED if outside else INK2,
                fontweight="bold" if outside else "normal")

    ax.axhline(1.0, color=INK2, linewidth=0.8, linestyle=(0, (4, 4)), zorder=1)
    ax.text(len(keys) - 0.52, 1.03, "ROR = 1.0", fontsize=8.8, color=INK2,
            ha="right", va="bottom")
    ax.set_yscale("log")
    ax.set_xlim(-0.55, len(keys) - 0.30)
    ax.set_ylim(0.065, 5.2)
    ax.set_xticks(range(len(keys)))
    ax.set_xticklabels([ko[k] for k in keys], fontsize=10.4)
    ax.set_yticks([0.1, 0.2, 0.5, 1, 2, 5])
    ax.set_yticklabels(["0.1", "0.2", "0.5", "1", "2", "5"], fontsize=9.6)
    ax.set_ylabel("ROR (로그 축)", fontsize=10.4, color=INK)
    ax.set_title(f"음성 대조 {len(base)}개가 흩어진 범위와 탈모", fontsize=12.2,
                 color=INK, pad=12)
    for sp in ("top", "right"):
        ax.spines[sp].set_visible(False)
    ax.grid(axis="y", color="#e8e8e8", linewidth=0.7, zorder=0)
    ax.set_axisbelow(True)

    hd = [
        plt.Line2D([], [], marker="o", color=GREY, markerfacecolor="white",
                   linestyle="none", markersize=6, label=f"음성 대조 {len(base)}개"),
        plt.Line2D([], [], color=INK2, linewidth=1.8, label="대조의 중앙값"),
        plt.Line2D([], [], marker="x", color=ORANGE, linestyle="none",
                   markersize=7, label="기준에서 걸러낸 교통사고·치아 파절"),
        plt.Line2D([], [], marker="D", color=RED, linestyle="none",
                   markersize=9, label="탈모 (범위 밖)"),
        plt.Line2D([], [], marker="D", color=BLUE, markerfacecolor="white",
                   linestyle="none", markersize=9, label="탈모 (범위 안)"),
    ]
    # 범례를 축 안에 두면 세마글루타이드의 가장 높은 대조(일광화상)를 가립니다.
    # 그 점이 이 그림에서 가장 중요한 점 중 하나이므로 축 밖으로 내립니다
    ax.legend(handles=hd, loc="upper left", bbox_to_anchor=(-0.02, -0.105),
              ncol=2, fontsize=8.8, frameon=False,
              handletextpad=0.6, labelspacing=0.45, columnspacing=1.6)

    # ------------------------------------- 오른쪽: 같은 성분, 다른 적응증
    pairs = [p for p in d["indication_pairs"] if p["comparable"]]
    bmap = {b["ko"]: b for b in d["brands"]}
    PT = "ROAD TRAFFIC ACCIDENT"
    x = 0
    xt, xl = [], []
    for p in pairs:
        t = p[PT]
        for lab, val, col in ((p["diabetes"], t["diabetes"], ORANGE),
                              (p["obesity"], t["obesity"], BLUE)):
            n = bmap[lab]["n_reports"]
            ax2.bar(x, val, width=0.62, color=col, alpha=0.88, zorder=3)
            ax2.text(x, val + 0.03, f"{val:.2f}", ha="center", va="bottom",
                     fontsize=10, color=col, fontweight="bold")
            xt.append(x)
            xl.append(f"{lab}\n{n:,}건")
            x += 1
        mark = "가설대로" if t["as_predicted"] else "반대"
        ax2.text(x - 1.5, 1.52, f"{p['label_ko']} — {mark}", ha="center",
                 va="bottom", fontsize=9.8, color=INK if t["as_predicted"] else RED,
                 fontweight="normal" if t["as_predicted"] else "bold")
        x += 0.75
    ax2.axhline(1.0, color=INK2, linewidth=0.8, linestyle=(0, (4, 4)), zorder=1)
    ax2.set_xticks(xt)
    ax2.set_xticklabels(xl, fontsize=9.3)
    ax2.set_ylim(0, 1.78)
    ax2.set_ylabel("교통사고 ROR", fontsize=10.4, color=INK)
    ax2.set_title("같은 성분, 다른 적응증 — 교통사고", fontsize=12.2, color=INK,
                  pad=12)
    for sp in ("top", "right"):
        ax2.spines[sp].set_visible(False)
    ax2.grid(axis="y", color="#e8e8e8", linewidth=0.7, zorder=0)
    ax2.set_axisbelow(True)
    ax2.legend(handles=[
        plt.Line2D([], [], marker="s", color=ORANGE, linestyle="none",
                   markersize=9, label="당뇨 적응증"),
        plt.Line2D([], [], marker="s", color=BLUE, linestyle="none",
                   markersize=9, label="비만 적응증"),
    ], loc="upper right", fontsize=9.2, frameon=False)

    cap = ("왼쪽 — 음성 대조는 1.0 에 모이지 않습니다. 약마다 흩어진 높이가 다르므로, "
           "대조 하나가 1.0 에서 떨어진 거리는 그 약의 신고 구성을 가리킵니다. "
           f"탈모는 {', '.join(ko[k] for k in keys if focus['rows'][k]['verdict'].startswith('범위 밖'))}"
           " 에서만 그 범위를 벗어납니다.    오른쪽 — 성분이 같아도 적응증이 다르면 "
           "교통사고 ROR 이 갈립니다. 성분으로만 세면 두 집단이 한 덩어리로 묶입니다.")
    fig.text(0.012, -0.145, cap, fontsize=9.1, color=INK2, ha="left", va="top",
             wrap=True)
    fig.tight_layout()
    FIGS.mkdir(exist_ok=True)
    out = FIGS / "fig17_controls.png"
    fig.savefig(out, bbox_inches="tight", pad_inches=0.34)
    print(f"  → {out.relative_to(ROOT)}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
