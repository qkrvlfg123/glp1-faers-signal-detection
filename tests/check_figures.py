"""그림 18장이 **스크립트가 만든 것이고 문서가 쓰는 것인지** 봅니다.

    python tests/check_figures.py
    python tests/check_figures.py --selftest

보는 것

    1. `figures/` 의 PNG 가 전부 `src/make_figure*.py` 안에 산출로 적혀 있습니다
       (적혀 있지 않으면 어디서 왔는지 알 수 없는 그림입니다)
    2. 그 PNG 가 전부 README 나 `docs/*.md` 가운데 한 곳 이상에서 쓰인다
       (아무도 쓰지 않는 그림은 만들어 두고 잊은 것입니다. fig8 이 실제로 그랬다)
    3. 문서가 가리키는 그림 파일이 전부 있습니다 (깨진 그림이 없습니다)
    4. `figures/` 에 PNG 가 아닌 파일이 없습니다. 게임 화면·뉴스 캡처 같은 **남의
       그림이 섞여 들어오는 자리**입니다. 이 저장소는 스크립트가 만든 그림만 넣습니다

이 검사가 못 하는 것

    **그림의 내용이 맞는지는 보지 못합니다.** 파일이 있고 쓰인다는 것까지입니다. 그림이
    그리는 수가 `results/` 와 맞는지는 `src/verify_*.py` 의 몫입니다.
"""
from __future__ import annotations

import re
import sys
from pathlib import Path

for _s in (sys.stdout, sys.stderr):
    try:
        _s.reconfigure(encoding="utf-8")
    except Exception:
        pass

ROOT = Path(__file__).resolve().parents[1]
FIGS = ROOT / "figures"

_n_ok = 0
_bad: list[str] = []


def check(name: str, passed: bool, detail: str = "") -> None:
    global _n_ok
    if passed:
        _n_ok += 1
        print(f"  [일치] {name}")
    else:
        _bad.append(f"{name} — {detail}")
        print(f"  [불일치] {name} — {detail}")


def docs_text() -> str:
    parts = [(ROOT / "README.md").read_text(encoding="utf-8")]
    for p in sorted((ROOT / "docs").glob("*.md")):
        parts.append(p.read_text(encoding="utf-8"))
    return "\n".join(parts)


def scripts_text() -> str:
    return "\n".join(p.read_text(encoding="utf-8")
                     for p in sorted((ROOT / "src").glob("make_figure*.py")))


def run(fig_names: list[str], docs: str, scripts: str) -> tuple[int, list[str]]:
    """점검 본체. 역방향 시험이 가짜 입력으로 부를 수 있도록 따로 뺐다."""
    global _n_ok, _bad
    _n_ok, _bad = 0, []

    print(f"## 그림 {len(fig_names)}장")
    no_src = [f for f in fig_names if f not in scripts]
    check("그림이 전부 make_figure 스크립트의 산출로 적혀 있다",
          not no_src, f"적혀 있지 않다: {no_src}")

    unused = [f for f in fig_names if f not in docs]
    check("그림이 전부 문서에서 쓰인다",
          not unused, f"아무도 쓰지 않는다: {unused}")

    # 문서가 가리키는 그림이 실제로 있는지. `figures/...png` 꼴만 봅니다
    # 링크 문법만 봅니다. 이름을 아스키로만 받으면 한글 이름을 가리키는 깨진
    # 링크를 놓치고, 괄호 전까지 다 받으면 `figures/*.png` 같은 **글 속 표기**
    # 까지 파일명으로 세어 멋대로 걸립니다. 둘 다 역방향 시험을 쓰다가 찾았습니다
    want = sorted(set(re.findall(r"\]\(figures/([^)\s]+\.png)\)", docs)))
    missing = [w for w in want if w not in fig_names]
    check("문서가 가리키는 그림이 전부 있다",
          not missing, f"없는 파일을 가리킨다: {missing}")

    return _n_ok, list(_bad)


def main() -> int:
    fig_names = sorted(p.name for p in FIGS.glob("*.png"))
    others = sorted(p.name for p in FIGS.iterdir()
                    if p.is_file() and p.suffix.lower() != ".png")
    n_ok, bad = run(fig_names, docs_text(), scripts_text())

    print(f"\n## figures/ 에 PNG 아닌 파일 {len(others)}개")
    if others:
        bad.append(f"PNG 아닌 파일이 있다: {others}")
        print(f"  [불일치] 남의 그림이 섞였는지 본다 — {others}")
    else:
        n_ok += 1
        print("  [일치] PNG 만 있다 — 스크립트가 만든 그림뿐이다")

    print("\n" + "=" * 60)
    if bad:
        for b in bad:
            print(f"  FAIL: {b}")
        return 1
    print(f"일치 {n_ok}개 — 그림 {len(fig_names)}장이 전부 "
          "스크립트 산출이고 전부 쓰인다")
    return 0


# ----------------------------------------------------------------- 역방향
def selftest() -> int:
    """일부러 어긋나게 만들어 위 점검이 잡는지 본다."""
    real_docs, real_src = docs_text(), scripts_text()
    figs = sorted(p.name for p in FIGS.glob("*.png"))
    one = figs[0]

    CASES = [
        ("손대지 않음 (잡으면 안 된다)", figs, real_docs, real_src, False),
        ("그림 하나를 아무 문서도 쓰지 않음", figs,
         real_docs.replace(one, "지운이름.png"), real_src, True),
        ("그림 하나가 스크립트에 산출로 없음", figs,
         real_docs, real_src.replace(one, "다른이름.png"), True),
        ("문서가 없는 그림을 가리킴", figs,
         real_docs + "\n![x](figures/없는그림.png)\n", real_src, True),
    ]
    ok = 0
    print("## 그림 점검의 역방향 시험")
    for name, fl, dc, sc, want in CASES:
        import io as _io
        import contextlib as _ctx
        buf = _io.StringIO()
        with _ctx.redirect_stdout(buf):
            _, bad = run(fl, dc, sc)
        got = bool(bad)
        hit = got == want
        ok += hit
        print(f"  [{'맞음' if hit else '틀림'}] {name} — "
              f"{'잡힘' if got else '지나감'}")
    print(f"\n맞음 {ok} / {len(CASES)}")
    print("\n이 시험이 덮지 않는 범위:")
    print("  - 그림의 내용이 맞는지 (src/verify_*.py 의 몫이다)")
    return 0 if ok == len(CASES) else 1


if __name__ == "__main__":
    raise SystemExit(selftest() if "--selftest" in sys.argv else main())
