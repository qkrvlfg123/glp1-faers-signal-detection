"""results/signals.csv 로 그림을 만듭니다.

    python src/make_figures.py

네트워크를 쓰지 않습니다. 입력은 results/signals.csv 와 results/summary.json 뿐이고,
그림에 찍히는 값은 모두 그 파일에 있는 값입니다. 보간·추정·예시값을 넣지 않습니다.

산출 (figures/)
    fig1_forest_primary.png      약물별 ROR 과 95% 신뢰구간 (주 분석)
    fig2_ror_heatmap.png         약물 x 이상반응군 ROR 격자
    fig3_metric_agreement.png    ROR-PRR, ROR-IC 일치 여부
    fig4_controls.png            양성·음성 대조 항목
    fig5_sensitivity.png         주 분석 대비 최근 신고 제한 분석
    fig6_wegorush_claims.png     기획서가 든 부작용 5개의 검증 결과
    fig7_reporting_profile.png   신고 자료의 구성 (연도·신고자·중대성)

표기 규칙
    * 신호 상태는 색이 아니라 표식 모양으로 구분합니다 (속 찬 원 / 빈 원 / 회색 x).
      색각 이상이나 흑백 인쇄에서도 구분되게 하려는 것입니다.
    * 격자 그림만 색을 쓰되, ROR = 1 을 가운데 둔 두 방향 배색(파랑 <-> 회색 <-> 빨강)에
      칸마다 숫자를 함께 적습니다. 색만으로 값을 읽게 하지 않습니다.
    * 가로축은 비(ratio)이므로 로그 눈금을 쓰고 1 에 기준선을 둡니다.
"""
from __future__ import annotations

import csv
import json
import math
import sys
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.colors import LinearSegmentedColormap, TwoSlopeNorm
from matplotlib.lines import Line2D

for _s in (sys.stdout, sys.stderr):
    try:
        _s.reconfigure(encoding="utf-8")
    except Exception:
        pass

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
import config as C          # noqa: E402

RESULTS = ROOT / "results"
FIGS = ROOT / "figures"

# ---- 색과 잉크. 신호 여부는 색이 아니라 표식 모양으로 구분하므로(위 표기 규칙),
#      색은 격자 그림의 배경과 계열 구분에만 씁니다. 대비 검사 도구는 이 저장소에 없습니다.
SURFACE = "#ffffff"
INK = "#191919"
INK2 = "#666666"
GRID = "#e7e7e7"
BLUE = "#257de0"        # 계열 1
ORANGE = "#f47230"      # 계열 2
RED = "#ec4647"
NEUTRAL = "#efefef"
GREY_MARK = "#9c9c9c"

DIVERGING = LinearSegmentedColormap.from_list("blue_grey_red", [BLUE, NEUTRAL, RED])
DRUG_MARKERS = ["o", "s", "^", "D"]     # 약물 4종을 모양으로 구분합니다

KO_FONTS = ["Malgun Gothic", "NanumGothic", "Noto Sans KR", "Noto Sans CJK KR", "AppleGothic", "DejaVu Sans"]


def setup_style() -> None:
    plt.rcParams.update({
        "font.family": "sans-serif",
        "font.sans-serif": KO_FONTS,
        "axes.unicode_minus": False,
        "figure.facecolor": SURFACE,
        "axes.facecolor": SURFACE,
        "savefig.facecolor": SURFACE,
        "axes.edgecolor": GRID,
        "axes.labelcolor": INK2,
        "axes.titlecolor": INK,
        "text.color": INK,
        "xtick.color": INK2,
        "ytick.color": INK2,
        "xtick.labelsize": 9,
        "ytick.labelsize": 9,
        "axes.titlesize": 11,
        "axes.labelsize": 9.5,
        "grid.color": GRID,
        "grid.linewidth": 0.8,
        "legend.frameon": False,
        "legend.fontsize": 9,
        "savefig.dpi": 150,
        "savefig.bbox": "tight",
    })


def load_rows() -> list[dict]:
    with open(RESULTS / "signals.csv", encoding="utf-8", newline="") as fh:
        rows = list(csv.DictReader(fh))
    for r in rows:
        for k in ("a", "b", "c", "d", "n_total"):
            r[k] = int(r[k])
        for k in ("ror", "ror_lower", "ror_upper", "prr", "ic", "ic_lower", "chi2"):
            r[k] = float(r[k]) if r[k] != "" else None
        for k in ("signal_all3", "signal_ror", "signal_prr", "signal_ic", "enough_cases"):
            r[k] = r[k] == "1"
    return rows


def pick(rows, analysis=None, drug=None, outcome=None, kind=None) -> list[dict]:
    out = rows
    if analysis:
        out = [r for r in out if r["analysis"] == analysis]
    if drug:
        out = [r for r in out if r["drug"] == drug]
    if outcome:
        out = [r for r in out if r["outcome"] == outcome]
    if kind:
        out = [r for r in out if r["kind"] == kind]
    return out


def style_for(row: dict) -> dict:
    """신호 상태를 색이 아니라 모양으로 나타냅니다."""
    if row["status"] == "signal":
        return {"color": BLUE, "mfc": BLUE, "marker": "o", "ms": 7}
    if row["status"] == "discordant":
        return {"color": BLUE, "mfc": SURFACE, "marker": "o", "ms": 7}
    if row["status"] == "insufficient":
        return {"color": GREY_MARK, "mfc": SURFACE, "marker": "s", "ms": 6}
    return {"color": GREY_MARK, "mfc": GREY_MARK, "marker": "x", "ms": 6}


STATUS_LEGEND = [
    Line2D([], [], color=BLUE, marker="o", mfc=BLUE, ls="none", ms=7,
           label="세 지표 모두 충족 (신호)"),
    Line2D([], [], color=BLUE, marker="o", mfc=SURFACE, ls="none", ms=7,
           label="일부만 충족 (불일치)"),
    Line2D([], [], color=GREY_MARK, marker="x", ls="none", ms=6,
           label="신호 없음"),
]


def log_axis(ax, lo: float, hi: float) -> None:
    ax.set_xscale("log")
    ax.set_xlim(lo, hi)
    ax.axvline(1.0, color=INK2, lw=1.0, ls="--", zorder=1)
    ax.grid(axis="x", which="major", zorder=0)
    ax.set_axisbelow(True)
    for side in ("top", "right", "left"):
        ax.spines[side].set_visible(False)


# --------------------------------------------------------------------------- 그림 1

def fig1_forest(rows, meta) -> None:
    outcomes = [o["group"] for o in C.OUTCOMES][::-1]        # 위에서 아래로 config 순서
    labels = {o["group"]: o["label_ko"] for o in C.OUTCOMES}
    fig, axes = plt.subplots(2, 2, figsize=(13.5, 9.5), sharex=True)
    for ax, d in zip(axes.ravel(), C.DRUGS):
        n_rep = pick(rows, "primary", d["key"], "nausea")[0]
        n_rep = n_rep["a"] + n_rep["b"]
        for i, og in enumerate(outcomes):
            r = pick(rows, "primary", d["key"], og)[0]
            st = style_for(r)
            if r["ror"] is not None:
                ax.plot([r["ror_lower"], r["ror_upper"]], [i, i],
                        color=st["color"], lw=2, solid_capstyle="round", zorder=2)
                ax.plot([r["ror"]], [i], marker=st["marker"], color=st["color"],
                        mfc=st["mfc"], mew=1.6, ms=st["ms"], ls="none", zorder=3)
                ax.text(1.015, i, f"{r['ror']:.2f}",
                        transform=ax.get_yaxis_transform(), ha="left", va="center",
                        fontsize=8.5, color=INK2, clip_on=False)
        ax.set_yticks(range(len(outcomes)))
        ax.set_yticklabels([labels[o] for o in outcomes])
        ax.set_ylim(-0.7, len(outcomes) - 0.3)
        log_axis(ax, 0.15, 400)
        ax.set_title(f"{d['label_ko']}  ·  신고 {n_rep:,}건  ({d['brands']})",
                     loc="left", pad=8)
    for ax in axes[1]:
        ax.set_xlabel("ROR (보고오즈비, 로그 눈금). 가로선 = 95% 신뢰구간")
    fig.suptitle("그림 1. GLP-1 수용체작용제 4종의 이상반응 신호 — FAERS 신고 "
                 f"{meta['n_reports_total']:,}건 (갱신 {meta['faers_last_updated']})",
                 x=0.012, ha="left", fontsize=13, color=INK, y=0.995)
    fig.legend(handles=STATUS_LEGEND, loc="lower center", ncol=3,
               bbox_to_anchor=(0.5, -0.015))
    fig.text(0.012, -0.012,
             "오른쪽 숫자는 ROR 값입니다. 자발신고 자료이므로 인과도 발생률도 아닙니다. "
             "수치 출처: results/signals.csv (analysis=primary)",
             fontsize=8.5, color=INK2, ha="left")
    fig.tight_layout(rect=(0, 0.02, 1, 0.97))
    fig.subplots_adjust(wspace=0.42)
    fig.savefig(FIGS / "fig1_forest_primary.png")
    plt.close(fig)


# --------------------------------------------------------------------------- 그림 2

def fig2_heatmap(rows, meta) -> None:
    outs = [o for o in C.OUTCOMES][::-1]
    fig, ax = plt.subplots(figsize=(8.6, 8.2))
    norm = TwoSlopeNorm(vmin=math.log10(0.2), vcenter=0.0, vmax=math.log10(100))
    for j, d in enumerate(C.DRUGS):
        for i, o in enumerate(outs):
            r = pick(rows, "primary", d["key"], o["group"])[0]
            val = math.log10(r["ror"]) if r["ror"] else 0.0
            face = DIVERGING(norm(val))
            # 칸 사이에 2px 틈을 둡니다 (fill 끼리 붙지 않게)
            ax.add_patch(plt.Rectangle((j + 0.02, i + 0.02), 0.96, 0.96,
                                       facecolor=face, edgecolor=SURFACE, lw=1.5))
            lum = 0.299 * face[0] + 0.587 * face[1] + 0.114 * face[2]
            txt = "#ffffff" if lum < 0.55 else "#0b0b0b"
            mark = {"signal": "●", "discordant": "◐",
                    "no_signal": "", "insufficient": "·"}[r["status"]]
            ax.text(j + 0.5, i + 0.58, f"{r['ror']:.2f}" if r["ror"] else "-",
                    ha="center", va="center", fontsize=9.5, color=txt)
            ax.text(j + 0.5, i + 0.26, mark, ha="center", va="center",
                    fontsize=8, color=txt)
    ax.set_xlim(0, len(C.DRUGS))
    ax.set_ylim(0, len(outs))
    ax.set_xticks([j + 0.5 for j in range(len(C.DRUGS))])
    ax.set_xticklabels([d["label_ko"] for d in C.DRUGS])
    ax.set_yticks([i + 0.5 for i in range(len(outs))])
    ax.set_yticklabels([f"{o['label_ko']}  ({o['category']})" for o in outs])
    ax.tick_params(length=0)
    for s in ax.spines.values():
        s.set_visible(False)
    ax.set_title("그림 2. 약물 x 이상반응군 ROR 격자\n"
                 "칸 안 숫자가 ROR 입니다. ● = 세 지표 모두 충족, ◐ = 일부만 충족, 표식 없음 = 신호 없음",
                 loc="left", pad=12, fontsize=11.5)
    sm = plt.cm.ScalarMappable(cmap=DIVERGING, norm=norm)
    cb = fig.colorbar(sm, ax=ax, fraction=0.035, pad=0.02,
                      ticks=[math.log10(x) for x in (0.2, 0.5, 1, 2, 5, 20, 100)])
    cb.ax.set_yticklabels(["0.2", "0.5", "1", "2", "5", "20", "100"])
    cb.ax.set_title("ROR", fontsize=9, color=INK2, pad=8)
    cb.outline.set_visible(False)
    fig.text(0.0, -0.02,
             "색은 ROR 을 로그 눈금으로 나타낸 것이고, 1(회색)이 '다른 약 신고와 같은 비율'입니다. "
             "정확한 값은 칸 안 숫자로 확인합니다. 수치 출처: results/signals.csv (analysis=primary)",
             fontsize=8.5, color=INK2)
    fig.savefig(FIGS / "fig2_ror_heatmap.png")
    plt.close(fig)


# --------------------------------------------------------------------------- 그림 3

def fig3_agreement(rows, meta) -> None:
    prim = [r for r in pick(rows, "primary") if r["kind"] == "study" and r["ror"]]
    fig, axes = plt.subplots(1, 2, figsize=(12, 5.4))

    ax = axes[0]
    for r in prim:
        st = style_for(r)
        ax.plot(r["ror"], r["prr"], marker=st["marker"], color=st["color"],
                mfc=st["mfc"], mew=1.5, ms=st["ms"], ls="none", zorder=3)
    lim = (0.2, 150)
    ax.plot(lim, lim, color=INK2, lw=1, ls="--", zorder=1)
    ax.axhline(C.PRR_CUT, color=ORANGE, lw=1.4, zorder=2)
    ax.text(0.23, C.PRR_CUT * 1.08, f"PRR 신호 기준 {C.PRR_CUT:g}",
            color=ORANGE, fontsize=8.5, va="bottom")
    ax.set_xscale("log"); ax.set_yscale("log")
    ax.set_xlim(*lim); ax.set_ylim(*lim)
    ax.set_xlabel("ROR"); ax.set_ylabel("PRR")
    ax.set_title("(가) ROR 과 PRR — 점선은 두 값이 같은 선", loc="left")
    ax.grid(True); ax.set_axisbelow(True)
    for s in ("top", "right"):
        ax.spines[s].set_visible(False)

    ax = axes[1]
    for r in prim:
        st = style_for(r)
        ax.plot(math.log2(r["ror"]), r["ic"], marker=st["marker"], color=st["color"],
                mfc=st["mfc"], mew=1.5, ms=st["ms"], ls="none", zorder=3)
    lim2 = (-2.2, 7.2)
    ax.plot(lim2, lim2, color=INK2, lw=1, ls="--", zorder=1)
    ax.axhline(0, color=GRID, lw=1)
    ax.axvline(0, color=GRID, lw=1)
    ax.set_xlim(*lim2); ax.set_ylim(*lim2)
    ax.set_xlabel("log2(ROR)"); ax.set_ylabel("IC")
    ax.set_title("(나) log2(ROR) 과 IC(정보성분) — IC 는 사전분포 때문에 0 쪽으로 당겨짐",
                 loc="left")
    ax.grid(True); ax.set_axisbelow(True)
    for s in ("top", "right"):
        ax.spines[s].set_visible(False)

    fig.suptitle("그림 3. 세 지표의 일치 여부 (주 분석, 대조 항목 제외 "
                 f"{len(prim)}개 조합)", x=0.012, ha="left", fontsize=12.5)
    fig.legend(handles=STATUS_LEGEND, loc="lower center", ncol=3,
               bbox_to_anchor=(0.5, -0.04))
    fig.text(0.012, -0.075, "수치 출처: results/signals.csv (analysis=primary, kind=study)",
             fontsize=8.5, color=INK2)
    fig.tight_layout(rect=(0, 0.03, 1, 0.95))
    fig.savefig(FIGS / "fig3_metric_agreement.png")
    plt.close(fig)


# --------------------------------------------------------------------------- 그림 4

def fig4_controls(rows, meta) -> None:
    ctrl = [o for o in C.CONTROLS]
    fig, ax = plt.subplots(figsize=(10.5, 5.6))
    ylabels, y = [], 0
    for o in ctrl:
        color = BLUE if o["kind"] == "positive" else ORANGE
        for d in C.DRUGS:
            r = pick(rows, "primary", d["key"], o["group"])[0]
            mfc = color if r["status"] == "signal" else SURFACE
            ax.plot([r["ror_lower"], r["ror_upper"]], [y, y], color=color, lw=2,
                    solid_capstyle="round", zorder=2)
            ax.plot([r["ror"]], [y], marker="o", color=color, mfc=mfc, mew=1.6,
                    ms=7, ls="none", zorder=3)
            ax.text(r["ror_upper"] * 1.08, y, f"{r['ror']:.2f}  (a={r['a']:,})",
                    fontsize=8.5, color=INK2, va="center")
            ylabels.append(f"{o['label_ko']} · {d['label_ko']}")
            y += 1
        y += 0.6
    # 위 루프가 군 사이에 0.6 을 넣었으므로 눈금 위치를 따로 계산합니다
    pos, yy = [], 0
    for _ in ctrl:
        for _ in C.DRUGS:
            pos.append(yy); yy += 1
        yy += 0.6
    ax.set_yticks(pos)
    ax.set_yticklabels(ylabels)
    ax.invert_yaxis()
    log_axis(ax, 0.15, 30)
    ax.set_xlabel("ROR (로그 눈금)")
    ax.set_title("그림 4. 대조 항목 — 방법이 아무 데나 신호를 세우지 않는지 확인\n"
                 "양성 대조(허가사항에 적힌 오심·구토)는 신호가 서야 하고, "
                 "음성 대조(교통사고·치아 파절)는 서지 않는 것이 정상",
                 loc="left", pad=12, fontsize=11.5)
    ax.legend(handles=[
        Line2D([], [], color=BLUE, marker="o", mfc=BLUE, ls="-", lw=2, ms=7,
               label="양성 대조 (신호 기대)"),
        Line2D([], [], color=ORANGE, marker="o", mfc=SURFACE, ls="-", lw=2, ms=7,
               label="음성 대조 (신호 없기를 기대)"),
    ], loc="upper center", bbox_to_anchor=(0.5, -0.13), ncol=2)
    fig.text(0.0, -0.17, "a = 해당 조합의 신고 건수. 수치 출처: results/signals.csv",
             fontsize=8.5, color=INK2)
    fig.savefig(FIGS / "fig4_controls.png")
    plt.close(fig)


# --------------------------------------------------------------------------- 그림 5

def fig5_sensitivity(rows, meta) -> None:
    fig, axes = plt.subplots(2, 2, figsize=(11.5, 10))
    lim = (0.15, 300)
    for ax, d in zip(axes.ravel(), C.DRUGS):
        shift = meta["shift_vs_primary"]["recent"][d["key"]]
        n_neg = 0
        for o in C.ALL_OUTCOMES:
            b = pick(rows, "primary", d["key"], o["group"])[0]
            s = pick(rows, "recent", d["key"], o["group"])[0]
            if not (b["ror"] and s["ror"]):
                continue
            neg = o.get("kind") == "negative"
            ax.plot(b["ror"], s["ror"], marker="D" if neg else "o",
                    color=ORANGE if neg else BLUE,
                    mfc=ORANGE if neg else (BLUE if b["status"] == "signal" else SURFACE),
                    mew=1.5, ms=8 if neg else 7, ls="none", zorder=4 if neg else 3)
            if neg:
                n_neg += 1
                # 두 음성 대조의 이름표가 겹치지 않게 위아래로 번갈아 붙인다
                dy = 11 if n_neg % 2 else -15
                ax.annotate(o["label_ko"].replace("[음성대조] ", ""),
                            (b["ror"], s["ror"]), textcoords="offset points",
                            xytext=(10, dy), fontsize=8.5, color=ORANGE)
        ax.plot(lim, lim, color=INK2, lw=1, ls="--", zorder=1)
        ax.set_xscale("log"); ax.set_yscale("log")
        ax.set_xlim(*lim); ax.set_ylim(*lim)
        ax.grid(True); ax.set_axisbelow(True)
        for s_ in ("top", "right"):
            ax.spines[s_].set_visible(False)
        neg_up = sum(x["ratio"] > 1 for x in shift["negative_controls"])
        ax.set_title(f"{d['label_ko']} · ROR 비의 중앙값 {shift['median_ror_ratio']:.2f}배 · "
                     f"음성 대조 {neg_up}/{len(shift['negative_controls'])}개 상승",
                     loc="left")
        ax.set_xlabel("ROR (주 분석: FAERS 전체)")
        ax.set_ylabel("ROR (2023-01-01 이후 신고만)")
    fig.suptitle("그림 5. 최근 신고만으로 좁히면 ROR 이 전반적으로 올라갑니다 — "
                 "약과 무관한 음성 대조도 같이 움직입니다", x=0.012, ha="left", fontsize=12.5)
    fig.legend(handles=[
        Line2D([], [], color=BLUE, marker="o", mfc=BLUE, ls="none", ms=7,
               label="검증 대상 이상반응군"),
        Line2D([], [], color=ORANGE, marker="D", mfc=ORANGE, ls="none", ms=8,
               label="음성 대조 (약리학적 관련 없음)"),
    ], loc="lower center", ncol=2, bbox_to_anchor=(0.5, -0.012))
    fig.text(0.012, -0.03,
             "점선 위쪽은 기간을 좁혔을 때 ROR 이 커진 조합. 관련 없는 항목까지 함께 커지면 "
             "위험이 커진 것이 아니라 신고 구성이 달라진 것으로 읽어야 합니다. "
             "수치 출처: results/signals.csv, results/summary.json",
             fontsize=8.5, color=INK2)
    fig.tight_layout(rect=(0, 0.025, 1, 0.955))
    fig.savefig(FIGS / "fig5_sensitivity.png")
    plt.close(fig)


# --------------------------------------------------------------------------- 그림 6

CLAIMS = [("vomiting", "구토"), ("constipation", "변비"), ("alopecia", "탈모"),
          ("pancreatitis", "췌장염"), ("acute_kidney_injury", "신부전 (급성 신손상)")]


def fig6_claims(rows, meta) -> None:
    fig, ax = plt.subplots(figsize=(11.5, 6.4))
    rowsn = len(CLAIMS)
    for i, (og, label) in enumerate(CLAIMS[::-1]):
        for j, d in enumerate(C.DRUGS):
            r = pick(rows, "primary", d["key"], og)[0]
            off = (j - 1.5) * 0.17
            # 약물은 표식 모양으로, 신호 상태는 속 채움과 크기로 구분합니다
            if r["status"] == "signal":
                col, mfc, ms = BLUE, BLUE, 8
            elif r["status"] == "discordant":
                col, mfc, ms = BLUE, SURFACE, 8
            else:
                col, mfc, ms = GREY_MARK, SURFACE, 5
            ax.plot([r["ror_lower"], r["ror_upper"]], [i + off] * 2,
                    color=col, lw=1.8, solid_capstyle="round", zorder=2)
            ax.plot([r["ror"]], [i + off], marker=DRUG_MARKERS[j], color=col,
                    mfc=mfc, mew=1.5, ms=ms, ls="none", zorder=3)
        n_sig = sum(pick(rows, "primary", d["key"], og)[0]["signal_all3"]
                    for d in C.DRUGS)
        ax.text(1.02, i, f"{n_sig}/4 약물에서 신호",
                transform=ax.get_yaxis_transform(), ha="left", va="center",
                fontsize=9, color=INK if n_sig else INK2, clip_on=False)
    ax.set_yticks(range(rowsn))
    ax.set_yticklabels([lb for _, lb in CLAIMS[::-1]])
    ax.set_ylim(-0.6, rowsn - 0.4)
    log_axis(ax, 0.2, 60)
    ax.set_xlabel("ROR (로그 눈금). 가로선 = 95% 신뢰구간")
    ax.set_title("그림 6. 기획서가 든 부작용 5개의 검증 결과\n"
                 "표식 모양 = 약물, 속 찬 표식 = 세 지표 모두 충족, 큰 빈 표식 = 일부만 충족, "
                 "작은 회색 표식 = 신호 없음", loc="left", pad=12, fontsize=11.5)
    ax.legend(handles=[Line2D([], [], color=INK2, marker=DRUG_MARKERS[j], mfc=INK2,
                              ls="none", ms=7, label=d["label_ko"])
                       for j, d in enumerate(C.DRUGS)]
                      + [Line2D([], [], color=BLUE, marker="o", mfc=BLUE, ls="none",
                                ms=8, label="신호"),
                         Line2D([], [], color=BLUE, marker="o", mfc=SURFACE, ls="none",
                                ms=8, label="불일치"),
                         Line2D([], [], color=GREY_MARK, marker="o", mfc=SURFACE,
                                ls="none", ms=5, label="신호 없음")],
              loc="upper left", ncol=3, fontsize=8.5)
    fig.text(0.0, -0.04,
             "기획서의 '부작용 발생률 89.7%' 는 출처가 없어 확인 대상이 아닙니다. "
             "여기서 보는 것은 다른 약 신고와 비교한 상대적 신고 빈도뿐입니다. "
             "수치 출처: results/signals.csv",
             fontsize=8.5, color=INK2)
    fig.savefig(FIGS / "fig6_wegorush_claims.png")
    plt.close(fig)


# --------------------------------------------------------------------------- 그림 7

AQUA = "#00b894"
YELLOW = "#f2a600"
LINE_COLORS = [BLUE, ORANGE, AQUA, YELLOW]      # 선 4개. 선마다 이름표를 직접 붙인다


def fig7_reporting_profile(rows, meta) -> None:
    """신고 자료 자체의 구성을 보입니다. 지표를 읽기 전에 알아야 하는 배경입니다."""
    checks = json.loads((RESULTS / "data_checks.json").read_text(encoding="utf-8"))
    subj = checks["subjects"]
    years = [str(y) for y in range(2014, 2027)]
    fig, axes = plt.subplots(1, 3, figsize=(16, 5.6),
                             gridspec_kw={"width_ratios": [1.5, 1.1, 1.0]})

    # (가) 연도별 신고 수 — 선마다 이름을 직접 붙인다
    ax = axes[0]
    # 마지막 해의 값이 가까운 선끼리 이름표가 겹치지 않게 위아래로 밀어 둡니다
    ends = sorted(range(len(C.DRUGS)),
                  key=lambda j: subj[C.DRUGS[j]["key"]]["by_year"][years[-1]])
    nudge = {j: dy for j, dy in zip(ends, (-11, 11, 0, 0))}
    for j, (col, d) in enumerate(zip(LINE_COLORS, C.DRUGS)):
        ys = [subj[d["key"]]["by_year"][y] for y in years]
        ax.plot(range(len(years)), ys, color=col, lw=2, marker="o", ms=4,
                label=d["label_ko"])
        ax.annotate(d["label_ko"], (len(years) - 1, ys[-1]),
                    textcoords="offset points", xytext=(8, nudge.get(j, 0)),
                    fontsize=9, color=col, va="center")
    ax.set_xticks(range(len(years)))
    ax.set_xticklabels([y[2:] for y in years])
    ax.set_xlim(-0.4, len(years) + 2.2)
    ax.set_ylabel("연간 신고 건수")
    ax.set_xlabel("신고 접수 연도 (20xx)")
    ax.grid(axis="y"); ax.set_axisbelow(True)
    for s_ in ("top", "right"):
        ax.spines[s_].set_visible(False)
    ax.set_title("(가) 연도별 신고 수 — 네 약의 신고 시기가 겹치지 않습니다", loc="left")
    ax.legend(loc="upper left", ncol=2)

    # (나) 신고자 자격 구성 — 칸마다 숫자를 적습니다
    ax = axes[1]
    keys = ["all"] + [d["key"] for d in C.DRUGS]
    labels = [subj[k]["label_ko"] for k in keys]
    cats = [("소비자·비전문가", ["5"], BLUE),
            ("보건의료인 (의사·약사·기타)", ["1", "2", "3"], ORANGE),
            ("그 밖 (변호사 등)", ["4"], AQUA)]
    left = [0.0] * len(keys)
    for name, codes, col in cats:
        vals = []
        for k in keys:
            tot = subj[k]["n_reports"]
            n = sum(x["n"] for x in subj[k]["qualification"] if x["code"] in codes)
            vals.append(100 * n / tot)
        ax.barh(range(len(keys)), vals, left=left, height=0.62, color=col,
                edgecolor=SURFACE, lw=1.5, label=name)
        for i, v in enumerate(vals):
            if v >= 7:
                ax.text(left[i] + v / 2, i, f"{v:.0f}%", ha="center", va="center",
                        fontsize=8.5,
                        color="#ffffff" if col != YELLOW else "#0b0b0b")
        left = [a + b for a, b in zip(left, vals)]
    ax.set_yticks(range(len(keys)))
    ax.set_yticklabels(labels)
    ax.invert_yaxis()
    ax.set_xlim(0, 100)
    ax.set_xlabel("신고 건수 중 비율 (%)")
    ax.grid(axis="x"); ax.set_axisbelow(True)
    for s_ in ("top", "right", "left"):
        ax.spines[s_].set_visible(False)
    ax.set_title("(나) 신고자 구성 — 약마다 다름", loc="left")
    qual_legend = ax.get_legend_handles_labels()
    ax.legend().set_visible(False)

    # (다) 중대 신고 비중
    ax = axes[2]
    vals = [next((x["pct"] for x in subj[k]["serious"] if x["code"] == "1"), 0)
            for k in keys]
    ax.barh(range(len(keys)), vals, height=0.62, color=BLUE)
    for i, v in enumerate(vals):
        ax.text(v + 1.2, i, f"{v:.1f}%", va="center", fontsize=9, color=INK2)
    ax.set_yticks(range(len(keys)))
    ax.set_yticklabels(labels)
    ax.invert_yaxis()
    ax.set_xlim(0, 72)
    ax.set_xlabel("'중대' 로 표시된 신고 비율 (%)")
    ax.grid(axis="x"); ax.set_axisbelow(True)
    for s_ in ("top", "right", "left"):
        ax.spines[s_].set_visible(False)
    ax.set_title("(다) 중대 신고 비중", loc="left")

    fig.suptitle("그림 7. 신고 자료의 구성 — 약물 간 ROR 을 직접 견주기 어려운 이유",
                 x=0.008, ha="left", fontsize=12.5)
    # 범례와 각주를 아래쪽 여백 안에 함께 둡니다 (tight_layout 이 비워 둔 띠)
    fig.legend(*qual_legend, loc="center", bbox_to_anchor=(0.55, 0.065),
               ncol=3, fontsize=8.5, title="(나) 신고자 구분", title_fontsize=8.5)
    fig.text(0.008, 0.005,
             "2026년 값은 DB 갱신일(2026-10-28)까지의 부분 집계입니다. "
             "신고 시기, 신고자 구성, 중대성 구성이 약마다 다르면 "
             "ROR 차이의 일부는 약이 아니라 신고 환경에서 옵니다. "
             "수치 출처: results/data_checks.json",
             fontsize=8.5, color=INK2)
    fig.tight_layout(rect=(0, 0.16, 1, 0.93))
    fig.savefig(FIGS / "fig7_reporting_profile.png")
    plt.close(fig)


# --------------------------------------------------------------------------- 실행

def main() -> int:
    setup_style()
    FIGS.mkdir(parents=True, exist_ok=True)
    rows = load_rows()
    meta = json.loads((RESULTS / "summary.json").read_text(encoding="utf-8"))
    for fn in (fig1_forest, fig2_heatmap, fig3_agreement,
               fig4_controls, fig5_sensitivity, fig6_claims,
               fig7_reporting_profile):
        fn(rows, meta)
        print(f"  {fn.__name__} 완료")
    print(f"저장: {FIGS.relative_to(ROOT)}/ 그림 7장")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
