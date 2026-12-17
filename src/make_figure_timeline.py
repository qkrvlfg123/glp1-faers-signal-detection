"""월별 신고 추이 — 자료 절벽과 대량 제출을 그림에 표시합니다 (SPEC_변화 5절).

    python src/make_figure_timeline.py

산출: figures/fig15_timeline.png

**이 그림이 보여야 하는 것.** 추이선 자체보다, 그 추이를 **그대로 읽으면 안 되는 구간**이
어디인지가 먼저 보여야 합니다. 그래서 세 가지를 선 위에 얹습니다.

1. 자료가 끊기는 달 뒤쪽을 통째로 회색으로 덮습니다. 0 으로 내려가는 선을 그리지 않습니다 -
   0 은 "신고가 없었습니다" 가 아니라 "아직 적재되지 않았습니다" 이기 때문입니다.
2. 대량 제출로 걸린 달에 표를 답니다.
3. 게임을 만든 달을 세로로 긋습니다.

수치는 results/timeline.json 에서 읽습니다. 손으로 옮기지 않습니다.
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

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt                  # noqa: E402

FIGS = ROOT / "figures"
SRC = ROOT / "results" / "timeline.json"

KO_FONTS = ["Malgun Gothic", "NanumGothic", "Noto Sans KR", "Noto Sans CJK KR", "DejaVu Sans"]
INK, INK2, GREY = "#191919", "#666666", "#b0b0b0"
COLOR = {"tirzepatide": "#2f6fb3", "semaglutide": "#e06c2a",
         "dulaglutide": "#6a8fa8", "liraglutide": "#a0a0a0"}
NAME = {"tirzepatide": "터제파타이드 (마운자로)", "semaglutide": "세마글루타이드 (위고비)",
        "dulaglutide": "둘라글루타이드", "liraglutide": "리라글루타이드 (삭센다)"}


def main() -> int:
    if not SRC.exists():
        print(f"[실패] {SRC} 가 없습니다. 먼저 src/fetch_timeline.py 를 돌려야 합니다.")
        return 1
    d = json.loads(SRC.read_text(encoding="utf-8"))
    cov, drugs = d["coverage"], d["drugs"]
    last = cov["last_month_with_reports"]

    # 축은 **추출일의 달까지** 늘립니다. 자료가 없는 달은 JSON 에 키가 없어서,
    # 있는 달만 그리면 절벽이 보이지 않습니다 - 그 빈자리가 이 그림의 요점입니다
    end = cov["api_last_updated"][:4] + cov["api_last_updated"][5:7]
    months, m = [], "202501"
    while m <= end:
        months.append(m)
        y, mo = int(m[:4]), int(m[4:])
        y, mo = (y + 1, 1) if mo == 12 else (y, mo + 1)
        m = f"{y}{mo:02d}"
    xs = list(range(len(months)))
    i_last = months.index(last)

    plt.rcParams.update({"font.family": KO_FONTS, "axes.unicode_minus": False,
                         "figure.facecolor": "white", "axes.facecolor": "white",
                         "savefig.dpi": 150, "savefig.facecolor": "white"})
    fig, ax = plt.subplots(figsize=(12.4, 5.8))

    # 1. 적재되지 않은 구간은 덮습니다. 0 으로 떨어지는 선을 그리지 않습니다
    if i_last < len(months) - 1:
        ax.axvspan(i_last + 0.5, len(months) - 0.5, color="#eeeeee", zorder=0)
        ax.text((i_last + 0.5 + len(months) - 0.5) / 2, 0.97,
                "아직 적재되지\n않은 구간", transform=ax.get_xaxis_transform(),
                ha="center", va="top", fontsize=8.6, color=INK2, linespacing=1.5)

    order = sorted(drugs, key=lambda k: -max(drugs[k]["received_by_month"].values()))
    for k in order:
        ys = [drugs[k]["received_by_month"].get(m, 0) for m in months[:i_last + 1]]
        ax.plot(xs[:i_last + 1], ys, color=COLOR[k], linewidth=1.9,
                marker="o", markersize=3.4, label=NAME[k], zorder=3)

    # 2. 대량 제출로 걸린 달
    seen = set()
    for k in drugs:
        for b in drugs[k]["bulk_submissions"]:
            m = b["month"]
            if m not in months or (m, k) in seen:
                continue
            seen.add((m, k))
            x = months.index(m)
            y = drugs[k]["received_by_month"][m]
            ax.annotate(f"사흘에 {b['top_share'] * 100:.0f}%",
                        xy=(x, y), xytext=(x, y + max(1200, y * 0.16)),
                        ha="center", fontsize=8.4, color="#b4361a", zorder=5,
                        arrowprops=dict(arrowstyle="-", color="#b4361a", linewidth=0.9),
                        bbox=dict(boxstyle="round,pad=0.26", facecolor="#fdf0ea",
                                  edgecolor="#e0a48e", linewidth=0.8))

    # 3. 게임을 만든 달
    for m in ("202605", "202606"):
        if m in months:
            ax.axvline(months.index(m), color=GREY, linewidth=0.9,
                       linestyle=(0, (4, 3)), zorder=1)
    if "202605" in months:
        ax.text(months.index("202605") + 0.5, 0.055, "게임을 만든 때",
                transform=ax.get_xaxis_transform(), fontsize=8.8, color=INK2,
                ha="center", zorder=5,
                bbox=dict(boxstyle="square,pad=0.22", facecolor="white",
                          edgecolor="none"))

    ax.set_xticks(xs[::2])
    ax.set_xticklabels([f"{m[2:4]}.{m[4:]}" for m in months[::2]], fontsize=8.8)
    ax.set_ylabel("월별 신고 건수")
    # 대량 제출 표가 제목에 닿지 않도록 위를 비워 둡니다
    peak = max(max(v for v in drugs[k]["received_by_month"].values()) for k in drugs)
    ax.set_ylim(0, peak * 1.26)
    ax.set_title("게임을 만든 뒤 6개월 동안의 자발신고 추이",
                 fontsize=12.6, pad=16)
    ax.legend(frameon=False, fontsize=9, loc="upper left")
    ax.spines[["top", "right"]].set_visible(False)
    ax.grid(axis="y", color="#eeeeee", zorder=0)

    fig.text(0.012, -0.02,
             f"openFDA 추출일 {cov['api_last_updated']}. 그런데 신고가 실제로 있는 "
             f"마지막 달은 {last[:4]}년 {int(last[4:])}월 — 오른쪽 회색 구간은 "
             "신고가 없었던 구간이 아니라 아직 신고가 들어오지 않은 구간입니다.",
             fontsize=8.6, color="#b4361a", ha="left")

    fig.tight_layout()
    out = FIGS / "fig15_timeline.png"
    fig.savefig(out, bbox_inches="tight")
    plt.close(fig)
    print(f"## figures/\n  {out.name}  월별 추이 + 자료 절벽 + 대량 제출")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
