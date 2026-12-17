"""민감도 분석 그림 — 대량 제출을 빼기 전과 뒤 (SPEC_변화 7절).

    python src/make_figure_sensitivity.py

산출: figures/fig16_sensitivity.png

**이 그림이 보여야 하는 것.** "결론이 버텼다" 가 아니라 **무엇이 얼마나 움직였는지**입니다.
그래서 안 움직인 것과 움직인 것을 한 축에 같이 놓고, **음성 대조가 선을 넘은 것**을
눈에 띄게 둡니다. 음성 대조가 넘었다는 것은 이 보정 자체의 한계.

수치는 results/sensitivity_bulk.json 에서 읽습니다. 손으로 옮기지 않습니다.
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

SRC = ROOT / "results" / "sensitivity_bulk.json"
FIGS = ROOT / "figures"
KO_FONTS = ["Malgun Gothic", "NanumGothic", "Noto Sans KR", "Noto Sans CJK KR", "DejaVu Sans"]
INK, INK2 = "#191919", "#666666"
BLUE, ORANGE, RED = "#2f6fb3", "#e06c2a", "#b4361a"


def main() -> int:
    if not SRC.exists():
        print(f"[실패] {SRC} 가 없습니다. 먼저 src/sensitivity_bulk.py 를 돌려야 합니다.")
        return 1
    d = json.loads(SRC.read_text(encoding="utf-8"))
    rows = [r for r in d["rows"] if r["ror_before"] and r["ror"]]

    plt.rcParams.update({"font.family": KO_FONTS, "axes.unicode_minus": False,
                         "figure.facecolor": "white", "axes.facecolor": "white",
                         "savefig.dpi": 150, "savefig.facecolor": "white"})
    fig, (axL, axR) = plt.subplots(1, 2, figsize=(13.2, 5.9),
                                   gridspec_kw={"width_ratios": [1.15, 1]})

    # --- 왼쪽: 전체 결과가 얼마나 움직였나 ----------------------------------
    lo = min(min(r["ror_before"], r["ror"]) for r in rows) * 0.8
    hi = max(max(r["ror_before"], r["ror"]) for r in rows) * 1.25
    axL.plot([lo, hi], [lo, hi], color="#c9c9c9", linewidth=1.0, zorder=1)
    flips = []
    for r in rows:
        neg = r["outcome"].startswith("ctrl_neg")
        flipped = neg and r["status"] != "no_signal"
        axL.scatter(r["ror_before"], r["ror"], s=46 if flipped else 22,
                    color=RED if flipped else (ORANGE if neg else BLUE),
                    alpha=1.0 if flipped else 0.65,
                    edgecolors="white", linewidths=0.6, zorder=4 if flipped else 3)
        if flipped:
            flips.append(r)
    # 뒤집힌 점이 서로 가까워 라벨이 겹칩니다. 위아래로 갈라 답니다
    ko4 = {"semaglutide": "세마", "tirzepatide": "터제",
           "liraglutide": "리라", "dulaglutide": "둘라"}
    for i, r in enumerate(sorted(flips, key=lambda x: x["ror_before"])):
        dy = 26 if i % 2 == 0 else -30
        axL.annotate(f"{ko4[r['drug']]} 음성 대조\n{r['ror_before']:.2f} → {r['ror']:.2f}",
                     xy=(r["ror_before"], r["ror"]), xytext=(-46, dy),
                     textcoords="offset points", fontsize=8.4, color=RED, zorder=6,
                     ha="center", linespacing=1.4,
                     arrowprops=dict(arrowstyle="-", color=RED, linewidth=0.8),
                     bbox=dict(boxstyle="round,pad=0.24", facecolor="white",
                               edgecolor=RED, linewidth=0.7))
    axL.axhline(1.0, color="#dddddd", linewidth=0.9, zorder=1)
    axL.axvline(1.0, color="#dddddd", linewidth=0.9, zorder=1)
    axL.set_xscale("log"); axL.set_yscale("log")
    axL.set_xlim(lo, hi); axL.set_ylim(lo, hi)
    axL.set_xlabel("빼기 전 ROR"); axL.set_ylabel("대량 제출을 뺀 뒤 ROR")
    axL.set_title(f"결과 {len(rows)}개 · 대각선 위는 빼고 나서 ROR 이 커진 결과", fontsize=11)
    axL.spines[["top", "right"]].set_visible(False)

    # --- 오른쪽: 탈모 네 약물 ------------------------------------------------
    al = {r["drug"]: r for r in d["rows"] if r["outcome"] == "alopecia"}
    ko = {"tirzepatide": "터제파타이드", "semaglutide": "세마글루타이드",
          "liraglutide": "리라글루타이드", "dulaglutide": "둘라글루타이드"}
    keys = sorted(al, key=lambda k: al[k]["ror"])
    ys = range(len(keys))
    for y, k in zip(ys, keys):
        r = al[k]
        axR.plot([r["ror_before"], r["ror"]], [y, y], color="#cccccc",
                 linewidth=1.4, zorder=2)
        # 두 값이 거의 같아 점이 포개집니다. 전은 큰 빈 동그라미로 둘러 보이게 합니다
        axR.scatter(r["ror_before"], y, s=170, facecolors="none", edgecolors=INK2,
                    linewidths=1.3, zorder=3, label="빼기 전" if y == 0 else None)
        axR.scatter(r["ror"], y, s=52, color=BLUE, zorder=4,
                    label="뺀 뒤" if y == 0 else None)
        axR.text(r["ror"], y + 0.3, f"{r['ror_before']:.2f} → {r['ror']:.2f}",
                 fontsize=8.6, color=INK, ha="center")
    axR.axvline(1.0, color="#dddddd", linewidth=1.0, zorder=1)
    axR.set_yticks(list(ys))
    axR.set_yticklabels([ko[k] for k in keys], fontsize=9.6)
    axR.set_xlabel("탈모 ROR")
    axR.set_xlim(0.3, 2.3)
    axR.set_ylim(-0.6, len(keys) - 0.3)
    axR.set_title("탈모 — 순위 그대로", fontsize=11)
    axR.legend(frameon=False, fontsize=9, loc="lower right")
    axR.spines[["top", "right", "left"]].set_visible(False)
    axR.tick_params(axis="y", length=0)

    rm = d["excluded_reports_total"]
    sema = next(t for t in d["drug_totals"] if t[0] == "semaglutide")
    fig.suptitle("사흘에 몰려 들어온 신고를 빼고 다시 계산했을 때", fontsize=13, y=1.02)
    fig.text(0.012, -0.045,
             f"7일을 모든 질의에서 똑같이 뺐습니다 (총 {rm:,}건). 그런데 세마글루타이드만 "
             f"{(sema[1] - sema[2]) / sema[1] * 100:.1f}% 감소했고, 덩어리가 그 약에 있었다는 뜻입니다. "
             "붉은 점은 음성 대조가 음성에서 벗어난 자리로, 이 보정 자체의 한계입니다.",
             fontsize=8.7, color=RED, ha="left")

    fig.tight_layout()
    out = FIGS / "fig16_sensitivity.png"
    fig.savefig(out, bbox_inches="tight")
    plt.close(fig)
    print(f"## figures/\n  {out.name}  대량 제출을 빼기 전과 뒤")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
