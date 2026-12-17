"""프로젝트가 어디서 시작해 어디까지 갔는지. `src/make_figure_gameflow.py` 의 서식을 씁니다.

    python src/make_figure_arc.py

산출 (figures/)
    fig13_project_arc.png      파이게임 과제에서 시작해 단계마다 늘어난 것과 걸린 것
    fig14_reporting_shift.png  네 약물의 보고 수 — 전체와 2023년 이후

**fig13 이 보여야 하는 것** 시작은 파이게임으로 만든 팀 과제이고, 거기서 한 단계씩
**질문을 바꿔 가며** 나아갔습니다. 단계마다 (1) 무엇을 더했고 (2) 그래서 **무엇이 걸렸는지**를
같이 적습니다. 걸린 것이 없는 단계는 그 단계를 왜 했는지 말하지 못합니다.

**fig14 가 보여야 하는 것** 게임을 만들 때 주제는 위고비였습니다. 그 사이 터제파타이드
보고가 늘어 지금은 FAERS 보고 수가 세마글루타이드보다 많습니다. **보고 수는 사용량이 아닙니다**
— 그 말을 그림 안에 적습니다.

수치는 `results/counts.json` 에서 읽습니다. 손으로 옮기지 않습니다.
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
import matplotlib.pyplot as plt                              # noqa: E402
from matplotlib.patches import FancyBboxPatch                # noqa: E402

FIGS = ROOT / "figures"
COUNTS = ROOT / "results" / "counts.json"

# Malgun Gothic 에 U+2212(MINUS SIGN) 글리프가 없습니다. 글에는 ASCII 하이픈만 씁니다.
KO_FONTS = ["Malgun Gothic", "NanumGothic", "Noto Sans KR", "Noto Sans CJK KR", "AppleGothic", "DejaVu Sans"]

SURFACE = "#ffffff"
INK = "#191919"
INK2 = "#666666"
LINE = "#8a8a8a"
BLUE = "#2f6fb3"
ORANGE = "#e06c2a"
FILL_BASE = "#e3e7ec"      # 팀 과제
FILL_STEP = "#eef2f7"      # 이어서 한 단계
FILL_FIND = "#fdf4e3"      # 그래서 걸린 것


def setup() -> None:
    plt.rcParams.update({
        "font.family": KO_FONTS,
        "axes.unicode_minus": False,
        "figure.facecolor": SURFACE,
        "axes.facecolor": SURFACE,
        "savefig.dpi": 150,
        "savefig.facecolor": SURFACE,
    })


# ---------------------------------------------------------------- fig13 전개도

# (제목, 한 일, 걸린 것)  — 걸린 것이 없는 단계는 넣지 않습니다
STEPS = [
    ("1. 게임 제작 (팀 과제)",
     "파이게임으로 위고비 복약·오남용을 다루는 레이싱 게임입니다.\n"
     "O/X 6문항과 방해물 6종, 기획서가 든 수치 3개가 들어 있습니다.",
     None),
    ("2. 게임이 한 말을 출처와 대조",
     "실행 파일을 바이트로 읽어 문항·방해물·분기를 꺼내고,\n"
     "허가사항(한국·미국)과 STEP 1 원문에 하나씩 대조했습니다.",
     "퀴즈 2번이 틀렸습니다. 허가사항과 반대입니다."),
    ("3. FAERS 로 직접 집계",
     "openFDA 자발적 보고에서 네 약물 x 17개 결과의\n"
     "ROR·PRR·IC 를 계산했고, 음성 대조와 시기 층화도 했습니다.",
     "방해물 4종의 근거가 블로그였습니다. 문헌으로 바꾸니\n"
     "술은 반대 방향이고, 담배·카페인은 받칠 근거가 없습니다."),
    ("4. 수치의 출처를 끝까지 추적",
     "인용문을 원문과 글자 단위로 대조. 한국 라벨은\n"
     "식약처 XML 을 1차 출처로 삼고 해시를 남겼습니다.",
     "내 '인용문' 3개가 사실은 요약이었습니다.\n"
     "STEP 1 비율의 분모가 완주자였습니다 (86.4 -> 80.2)."),
    ("5. 부작용에 기전을 연결",
     "파생 사슬 6개에 왜 그렇게 되는지와 그 근거를 달고,\n"
     "미확정 경로는 미확정이라고 적었습니다.",
     "탈모 판정을 뒤집었습니다. 내가 '받치지 못한다' 고\n"
     "적었는데 허가사항에는 기재돼 있었습니다."),
    ("6. 비교군으로 그 기전을 시험",
     "같은 계열 네 약물을 나란히 놓고, 감량 폭 순서와\n"
     "탈모 보고 순서가 맞는지 확인하고 반대 방향도 시험했습니다.",
     "순서가 맞았습니다. 그리고 '신약이라 보고가 몰렸다' 는\n"
     "17개 중 16개가 반대로 가서 쓸 수 없습니다."),
]


def fig13() -> None:
    n = len(STEPS)
    fig, ax = plt.subplots(figsize=(13.0, 1.72 * n + 1.1))
    ax.set_axis_off()

    x_step, w_step = 0.30, 6.5
    x_find, w_find = 7.20, 5.5
    h = 1.26
    top_y = n * 1.72

    for i, (title, did, found) in enumerate(STEPS):
        y = top_y - i * 1.72
        base = i == 0
        ax.add_patch(FancyBboxPatch(
            (x_step, y - h / 2), w_step, h,
            boxstyle="round,pad=0,rounding_size=0.14",
            facecolor=FILL_BASE if base else FILL_STEP,
            edgecolor=INK, linewidth=1.3 if base else 1.0, zorder=2))
        ax.text(x_step + 0.26, y + h / 2 - 0.27, title, fontsize=10.2,
                color=INK, va="center", weight="bold", zorder=3)
        ax.text(x_step + 0.26, y - 0.17, did, fontsize=8.8, color=INK2,
                va="center", zorder=3, linespacing=1.6)

        if found:
            ax.add_patch(FancyBboxPatch(
                (x_find, y - h / 2), w_find, h,
                boxstyle="round,pad=0,rounding_size=0.14",
                facecolor=FILL_FIND, edgecolor=ORANGE, linewidth=1.0, zorder=2))
            ax.text(x_find + 0.24, y + h / 2 - 0.27, "그래서 걸린 것", fontsize=8.6,
                    color=ORANGE, va="center", weight="bold", zorder=3)
            ax.text(x_find + 0.24, y - 0.17, found, fontsize=8.8, color=INK,
                    va="center", zorder=3, linespacing=1.6)
        # 아래 단계로 잇는 화살표
        if i < n - 1:
            ax.annotate("", xy=(x_step + w_step / 2, y - h / 2 - 0.46),
                        xytext=(x_step + w_step / 2, y - h / 2 - 0.02), zorder=1,
                        arrowprops=dict(arrowstyle="-|>", color=LINE, linewidth=1.3,
                                        shrinkA=0, shrinkB=0, mutation_scale=13))
        # 팀 과제와 그 뒤를 가르는 선. 1단계까지가 팀이 함께 만든 것입니다
        if i == 0:
            # 상자 사이 빈 틈(1.72 - h)의 한가운데. 더 내리면 아래 상자에 묻힌다
            yd = y - h / 2 - (1.72 - h) / 2
            ax.plot([x_step, x_find + w_find], [yd, yd], color=LINE,
                    linewidth=0.9, linestyle=(0, (5, 4)), zorder=4)
            ax.text(x_find + w_find, yd,
                    "여기까지가 팀 과제이고, 아래부터는 혼자 했습니다",
                    fontsize=9.2, color=INK2, ha="right", va="center", zorder=5,
                    bbox=dict(boxstyle="square,pad=0.26", facecolor=SURFACE,
                              edgecolor="none"))

    ax.text(x_step, top_y + 1.42,
            "WE GO RUSH — 파이게임 과제에서 여기까지",
            fontsize=13.5, color=INK, va="center", weight="bold")
    ax.text(x_step, top_y + 1.04,
            "단계마다 질문이 바뀌었고, 그때마다 내가 틀린 것이 하나씩 걸렸습니다.",
            fontsize=9.6, color=INK2, va="center")

    ax.set_xlim(0, 13.0)
    ax.set_ylim(top_y - (n - 1) * 1.72 - h / 2 - 0.5, top_y + 1.80)
    fig.tight_layout()
    fig.savefig(FIGS / "fig13_project_arc.png", bbox_inches="tight")
    plt.close(fig)


# ------------------------------------------------------------ fig14 보고 추이

DRUG_KO = {
    "tirzepatide": "터제파타이드\n(마운자로·젭바운드)",
    "semaglutide": "세마글루타이드\n(위고비·오젬픽)",
    "dulaglutide": "둘라글루타이드\n(트루리시티)",
    "liraglutide": "리라글루타이드\n(삭센다·빅토자)",
}


def fig14(counts: dict) -> None:
    pri = counts["analyses"]["primary"]["counts"]
    rec = counts["analyses"]["recent"]["counts"]
    keys = sorted(DRUG_KO, key=lambda k: -pri[f"D:{k}"])

    fig, ax = plt.subplots(figsize=(9.6, 5.0))
    ys = list(range(len(keys)))[::-1]
    for y, k in zip(ys, keys):
        total, recent = pri[f"D:{k}"], rec[f"D:{k}"]
        older = total - recent
        share = recent / total * 100
        ax.barh(y, recent, color=BLUE, height=0.56, zorder=3,
                label="2023년 이후 신고" if y == ys[0] else None)
        ax.barh(y, older, left=recent, color="#c9d4e0", height=0.56, zorder=3,
                label="그 이전" if y == ys[0] else None)
        ax.text(total + 3200, y, f"{total:,}건   ({share:.0f}% 가 2023년 이후)",
                va="center", fontsize=9, color=INK)

    ax.set_yticks(ys)
    ax.set_yticklabels([DRUG_KO[k] for k in keys], fontsize=9.4)
    ax.set_xlabel("FAERS 보고 수")
    ax.set_xlim(0, max(pri[f"D:{k}"] for k in keys) * 1.52)
    ax.set_xticks([0, 50000, 100000, 150000, 200000, 250000])
    ax.set_xticklabels([f"{v:,}" for v in (0, 50000, 100000, 150000, 200000, 250000)])
    ax.legend(loc="lower right", frameon=False, fontsize=9)
    ax.set_title("게임의 주제는 위고비지만, 지금 보고가 가장 많은 약은 터제파타이드입니다",
                 fontsize=12)
    ax.spines[["top", "right", "left"]].set_visible(False)
    ax.tick_params(axis="y", length=0)
    ax.grid(axis="x", color="#e8e8e8", zorder=0)

    # 축 이름 아래에 둡니다. 같은 높이에 두면 'FAERS 보고 수' 와 겹칩니다
    fig.text(0.012, -0.03,
             "보고 수는 사용량이 아닙니다. 출시 시기, 제조사의 보고 관행, 관심도가 섞여 있습니다. "
             "이 그림은 어느 약이 더 위험한지를 말하지 않습니다.",
             fontsize=8.8, color=ORANGE, ha="left")

    fig.tight_layout()
    fig.savefig(FIGS / "fig14_reporting_shift.png", bbox_inches="tight")
    plt.close(fig)


def main() -> int:
    if not COUNTS.exists():
        print(f"[실패] {COUNTS} 가 없습니다. 먼저 src/analyze.py 를 돌려야 합니다.")
        return 1
    setup()
    FIGS.mkdir(parents=True, exist_ok=True)
    counts = json.loads(COUNTS.read_text(encoding="utf-8"))
    fig13()
    fig14(counts)
    print("## figures/")
    print("  fig13_project_arc.png      파이게임 과제에서 여기까지")
    print("  fig14_reporting_shift.png  네 약물의 보고 수 — 전체와 2023년 이후")
    pri = counts["analyses"]["primary"]["counts"]
    rec = counts["analyses"]["recent"]["counts"]
    for k in sorted(DRUG_KO, key=lambda k: -pri[f"D:{k}"]):
        t, r = pri[f"D:{k}"], rec[f"D:{k}"]
        print(f"    {k:14} 전체 {t:>7,}건  2023년 이후 {r:>7,}건 ({r / t * 100:4.0f}%)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
