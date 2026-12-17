"""WE GO RUSH 의 상태 전이를 순서도 그림으로 그립니다.

    python src/make_figure_gameflow.py

산출 (figures/)
    fig10_game_flow.png     상태 8개의 전이와 Y/N 분기

그리는 내용의 출처는 배포된 `We_Go_Rush.exe` 하나입니다. PyInstaller 보관 목록을 풀어
주 스크립트의 코드 객체를 파이썬 3.10 에서 역어셈블하고, 거기서 읽은 분기와 상수를 옮겼습니다.
실행 파일은 저장소에 없으므로 이 그림은 손으로 적은 좌표로 그립니다. 내용을 고칠 때는
`docs/게임내용.md` 1.2 절의 상태 전이 표와 이 파일을 함께 고칩니다.

표기 규칙
    * 모서리가 둥근 사각형은 상태, 각진 사각형은 처리, 마름모는 분기,
      양 끝이 둥근 것은 시작과 끝입니다.
    * 분기에서 나가는 선에는 Y 와 N 을 모두 적습니다. 한쪽만 적어 두지 않습니다.
    * 색은 뜻을 지지 않습니다. 흑백으로 인쇄해도 모양만으로 읽힙니다.
    * 여러 분기가 같은 끝으로 갈 때는 오른쪽 세로 선 하나로 모읍니다.
      화살촉은 모은 선의 끝에만 붙입니다.
    * 마름모는 위아래로 좁아집니다. 두 줄짜리 조건은 높이를 1.7 로 두어야 글이 넘치지 않습니다.
"""
from __future__ import annotations

import sys
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.patches import FancyBboxPatch, Polygon

for _s in (sys.stdout, sys.stderr):
    try:
        _s.reconfigure(encoding="utf-8")
    except Exception:
        pass

ROOT = Path(__file__).resolve().parents[1]
FIGS = ROOT / "figures"

# Malgun Gothic 에 U+2212(MINUS SIGN) 글리프가 없습니다. 글에는 ASCII 하이픈만 씁니다.
KO_FONTS = ["Malgun Gothic", "NanumGothic", "Noto Sans KR", "Noto Sans CJK KR", "AppleGothic", "DejaVu Sans"]

SURFACE = "#ffffff"
INK = "#191919"
INK2 = "#666666"
LINE = "#8a8a8a"
FILL = {"state": "#eef2f7", "work": "#ffffff", "decide": "#fdf4e3", "end": "#e3e7ec"}

# ---- 열 좌표 ----
L, M, R, RAIL = 1.2, 7.4, 13.0, 16.6
BACK1, BACK2, BACK3, RESTART = L - 3.4, L - 4.3, L - 5.2, L - 6.1

MERGE_Y = 3.50          # 정답·오답 처리가 만나는 가로 선
RESTART_Y = -4.0        # 해피엔드가 시작 화면으로 돌아가는 가로 선
RESTART_Y2 = -4.6       # 배드엔드 쪽

nodes: dict[str, dict] = {}

# 상태 노드와 실행 파일의 state 문자열을 잇습니다. data/sources/wegorush_flow.json 과 맞춥니다.
STATE_OF = {
    "START": "start", "STORY": "story", "GAME": "game", "QUIZ": "quiz",
    "STORY2": "story2", "SPECIAL": "special", "ENDING": "ending", "OVER": "game_over",
}

# 그린 간선. 그림을 글자로 읽지 않고 그대로 대조하려고 남깁니다 (src/verify_gameflow.py).
EDGES: list[dict] = []


def put(key, kind, x, y, text, w, h):
    nodes[key] = {"kind": kind, "x": x, "y": y, "text": text, "w": w, "h": h}


#      키          모양       x     y     글                                      너비  높이
put("START",   "end",    M,    15.4, "start\n시작 화면",                         2.7, 0.80)
put("STORY",   "state",  M,    14.0, "story\n도입 이야기 4장",                   3.2, 0.80)
put("GAME",    "state",  M,    12.2, "game - 레이싱\n45프레임마다 방해물 1개\n"
                                     "낙하 속도 매 프레임 +0.004",               4.6, 1.26)
put("HIT",     "decide", M,    10.2, "방해물과 충돌\n무적 아님",                  4.4, 1.60)
put("HITDMG",  "work",   R,    10.2, "생명 -1\n1500ms 무적",                     3.0, 0.86)
put("DEAD",    "decide", R,     7.9, "생명 = 0",                                 2.8, 1.00)
put("TIMER",   "decide", M,     7.9, "quiz_timer >= 420\n그리고 quiz_index < 6",  5.2, 1.70)
put("QUIZ",    "state",  M,     6.1, "quiz\nO/X 문항 출제",                      3.2, 0.80)
put("ANS",     "decide", M,     4.7, "정답",                                     2.4, 0.92)
put("OK",      "work",   L,     4.7, "게이지 +1\n생명 = min(3, 생명+1)\n"
                                     "이동수단 한 단계 상승",                    3.8, 1.26)
put("NG",      "work",   R,     4.7, "생명 -1",                                  2.6, 0.76)
put("DEAD2",   "decide", M,     2.6, "생명 <= 0",                                3.0, 1.00)
put("LAST",    "decide", M,     0.6, "quiz_index >= 6\n마지막 문항까지 끝",       5.0, 1.70)
put("MID",     "decide", L,     0.6, "quiz_index = 3 그리고\n중간 이야기 미표시",  5.6, 1.70)
put("PASS",    "decide", R,     0.6, "맞힌 문항 >= 4",                           3.4, 1.04)
put("STORY2",  "state",  L,    -1.2, "story2\n중간 이야기 2장",                  3.2, 0.80)
put("SPECIAL", "state",  R,    -1.2, "special\n필살기 4단계",                    3.2, 0.80)
put("ENDING",  "end",    R,    -2.7, "ending\n해피엔드 3장",                     3.2, 0.80)
put("OVER",    "end",    RAIL, -2.7, "game_over\n배드엔드 3장",                  3.2, 0.80)


def top(k):
    n = nodes[k]
    return (n["x"], n["y"] + n["h"] / 2)


def bot(k):
    n = nodes[k]
    return (n["x"], n["y"] - n["h"] / 2)


def left(k):
    n = nodes[k]
    return (n["x"] - n["w"] / 2, n["y"])


def right(k):
    n = nodes[k]
    return (n["x"] + n["w"] / 2, n["y"])


def draw_node(ax, n):
    x, y, w, h = n["x"], n["y"], n["w"], n["h"]
    if n["kind"] == "decide":
        pts = [(x, y + h / 2), (x + w / 2, y), (x, y - h / 2), (x - w / 2, y)]
        ax.add_patch(Polygon(pts, closed=True, facecolor=FILL["decide"],
                             edgecolor=INK, linewidth=1.1, zorder=2))
    else:
        rounding = h / 2 if n["kind"] == "end" else (0.02 if n["kind"] == "work" else 0.16)
        ax.add_patch(FancyBboxPatch(
            (x - w / 2, y - h / 2), w, h,
            boxstyle=f"round,pad=0,rounding_size={rounding}",
            facecolor=FILL[n["kind"]], edgecolor=INK, linewidth=1.1, zorder=2))
    ax.text(x, y, n["text"], ha="center", va="center", fontsize=8.6,
            color=INK, zorder=3, linespacing=1.5)


def arrow(ax, pts, label=None, seg=0, off=(0.0, 0.0), head=True):
    """꺾은 선을 그립니다. 라벨은 seg 번째 토막의 가운데에 off 만큼 옮겨 적습니다."""
    ax.plot([p[0] for p in pts], [p[1] for p in pts],
            color=LINE, linewidth=1.15, solid_joinstyle="miter", zorder=1)
    if head:
        ax.annotate("", xy=pts[-1], xytext=pts[-2], zorder=1,
                    arrowprops=dict(arrowstyle="-|>", color=LINE, linewidth=1.15,
                                    shrinkA=0, shrinkB=0, mutation_scale=11))
    if label:
        (x1, y1), (x2, y2) = pts[seg], pts[seg + 1]
        ax.text((x1 + x2) / 2 + off[0], (y1 + y2) / 2 + off[1], label,
                fontsize=8.8, color=INK, ha="center", va="center", zorder=4,
                bbox=dict(boxstyle="square,pad=0.16", facecolor=SURFACE, edgecolor="none"))


def edge(ax, src, dst, pts, label=None, **kw):
    """뜻이 있는 간선 하나를 그리고 동시에 기록합니다. 꾸밈용 선은 arrow 로 그립니다."""
    EDGES.append({"from": src, "to": dst, "label": label})
    arrow(ax, pts, label=label, **kw)


def build(ax):
    EDGES.clear()
    # --- 도입 ---
    edge(ax, "START", "STORY", [bot("START"), top("STORY")], "키 입력", off=(1.10, 0))
    edge(ax, "STORY", "GAME", [bot("STORY"), top("GAME")], "4장을 다 넘김", off=(1.70, 0))

    # --- 레이싱: 충돌 판정 ---
    edge(ax, "GAME", "HIT", [bot("GAME"), top("HIT")])
    edge(ax, "HIT", "HITDMG", [right("HIT"), left("HITDMG")], "Y", off=(0, 0.26))
    edge(ax, "HITDMG", "DEAD", [bot("HITDMG"), top("DEAD")])
    edge(ax, "HIT", "TIMER", [bot("HIT"), top("TIMER")], "N", off=(0.32, 0))
    edge(ax, "DEAD", "TIMER", [left("DEAD"), right("TIMER")], "N", off=(0, 0.26))

    # --- 퀴즈 시각 판정 ---
    edge(ax, "TIMER", "QUIZ", [bot("TIMER"), top("QUIZ")], "Y", off=(0.32, 0))
    edge(ax, "TIMER", "GAME", [left("TIMER"), (BACK1, nodes["TIMER"]["y"]),
                               (BACK1, nodes["GAME"]["y"]), left("GAME")], "N", off=(0, 0.26))

    # --- 채점 ---
    edge(ax, "QUIZ", "ANS", [bot("QUIZ"), top("ANS")])
    edge(ax, "ANS", "OK", [left("ANS"), right("OK")], "Y", off=(0, 0.26))
    edge(ax, "ANS", "NG", [right("ANS"), left("NG")], "N", off=(0, 0.26))
    edge(ax, "OK", "DEAD2", [bot("OK"), (nodes["OK"]["x"], MERGE_Y), (M, MERGE_Y), top("DEAD2")])
    edge(ax, "NG", "DEAD2", [bot("NG"), (nodes["NG"]["x"], MERGE_Y), (M, MERGE_Y)], head=False)

    # --- 생명 소진 ---
    edge(ax, "DEAD2", "LAST", [bot("DEAD2"), top("LAST")], "N", off=(0.32, 0))

    # --- 마지막 문항 여부 ---
    edge(ax, "LAST", "PASS", [right("LAST"), left("PASS")], "Y", off=(0, 0.26))
    edge(ax, "LAST", "MID", [left("LAST"), right("MID")], "N", off=(0, 0.26))

    # --- 통과 판정 ---
    edge(ax, "PASS", "SPECIAL", [bot("PASS"), top("SPECIAL")], "Y", off=(0.32, 0))
    edge(ax, "SPECIAL", "ENDING", [bot("SPECIAL"), top("ENDING")], "4단계 연출 끝", off=(-1.75, 0))

    # --- game_over 로 모이는 세 갈래. 오른쪽 세로 선 하나로 합칩니다 ---
    edge(ax, "DEAD", "OVER", [right("DEAD"), (RAIL, nodes["DEAD"]["y"])], "Y", off=(0, 0.26), head=False)
    edge(ax, "DEAD2", "OVER", [right("DEAD2"), (RAIL, nodes["DEAD2"]["y"])], "Y", off=(0, 0.26), head=False)
    edge(ax, "PASS", "OVER", [right("PASS"), (RAIL, nodes["PASS"]["y"])], "N", off=(0, 0.26), head=False)
    arrow(ax, [(RAIL, nodes["DEAD"]["y"]), top("OVER")])

    # --- 중간 이야기 ---
    edge(ax, "MID", "STORY2", [bot("MID"), top("STORY2")], "Y", off=(0.32, 0))
    edge(ax, "MID", "GAME", [left("MID"), (BACK2, nodes["MID"]["y"]),
                             (BACK2, nodes["GAME"]["y"] - 0.36),
                             (left("GAME")[0], nodes["GAME"]["y"] - 0.36)], "N", off=(0, 0.26))
    edge(ax, "STORY2", "GAME", [left("STORY2"), (BACK3, nodes["STORY2"]["y"]),
                                (BACK3, nodes["GAME"]["y"] + 0.36),
                                (left("GAME")[0], nodes["GAME"]["y"] + 0.36)], "2장을 다 넘김", off=(0, 0.28))

    # --- 다시 시작. 두 끝이 같은 세로 선으로 모입니다 ---
    edge(ax, "ENDING", "START",
         [bot("ENDING"), (nodes["ENDING"]["x"], RESTART_Y), (RESTART, RESTART_Y)],
         "3장을 다 넘김", seg=1, off=(0, 0.28), head=False)
    edge(ax, "OVER", "START",
         [bot("OVER"), (RAIL, RESTART_Y2), (RESTART, RESTART_Y2), (RESTART, RESTART_Y)],
         "3장을 다 넘김", seg=1, off=(0, -0.32), head=False)
    arrow(ax, [(RESTART, RESTART_Y), (RESTART, nodes["START"]["y"]), left("START")])


def legend(ax):
    x0, y0 = 13.4, 15.4
    ax.text(x0 - 0.95, y0 + 0.82, "기호", fontsize=9.2, color=INK2, ha="left", va="center")
    for i, (kind, name) in enumerate([("end", "시작·끝"), ("state", "상태"),
                                      ("work", "처리"), ("decide", "분기")]):
        y = y0 - i * 0.80
        w, h = 1.5, 0.48
        if kind == "decide":
            pts = [(x0, y + h / 2 + 0.07), (x0 + w / 2, y),
                   (x0, y - h / 2 - 0.07), (x0 - w / 2, y)]
            ax.add_patch(Polygon(pts, closed=True, facecolor=FILL["decide"],
                                 edgecolor=INK, linewidth=1.0, zorder=2))
        else:
            rounding = h / 2 if kind == "end" else (0.02 if kind == "work" else 0.10)
            ax.add_patch(FancyBboxPatch((x0 - w / 2, y - h / 2), w, h,
                                        boxstyle=f"round,pad=0,rounding_size={rounding}",
                                        facecolor=FILL[kind], edgecolor=INK,
                                        linewidth=1.0, zorder=2))
        ax.text(x0 + w / 2 + 0.25, y, name, fontsize=8.6, color=INK2, va="center")


def main() -> int:
    plt.rcParams.update({
        "font.family": "sans-serif",
        "font.sans-serif": KO_FONTS,
        "axes.unicode_minus": False,
        "figure.facecolor": SURFACE,
        "savefig.facecolor": SURFACE,
        "savefig.dpi": 170,
        "savefig.bbox": "tight",
    })
    fig, ax = plt.subplots(figsize=(13.4, 11.8))
    for n in nodes.values():
        draw_node(ax, n)
    build(ax)
    legend(ax)

    ax.set_xlim(RESTART - 1.4, RAIL + 2.4)
    ax.set_ylim(RESTART_Y2 - 0.9, 16.5)
    ax.set_aspect("equal")
    ax.axis("off")
    ax.set_title("WE GO RUSH 상태 전이 — We_Go_Rush.exe 의 분기 그대로",
                 fontsize=12.5, color=INK, pad=4)

    FIGS.mkdir(exist_ok=True)
    out = FIGS / "fig10_game_flow.png"
    fig.savefig(out)
    plt.close(fig)
    print(f"썼습니다: {out.relative_to(ROOT)}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
