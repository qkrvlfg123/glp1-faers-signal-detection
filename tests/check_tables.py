"""표 전수 검사 — 마크다운 표가 깨지지 않았는지 봅니다.

    python tests/check_tables.py

**왜 따로 두나.** 깨진 표는 사람 눈으로 잘 안 보입니다. 표 가운데에 설명 문단을 끼워
넣으면 표가 둘로 쪼개지고, 뒤쪽은 머리글 없는 조각이 되어 GitHub 에서 생글로 깔립니다.
글은 그대로 읽히므로 문체 검사도 링크 검사도 지나갑니다. 실제로 9단계 주의 문단을
3.3 절 표 가운데에 끼워 넣어 표 하나가 쪼개져 있었고, 이 검사가 그것을 잡았습니다.

**문체 검사는 표의 칸을 일부러 보지 않습니다.** 칸에 든 짧은 말은 문장이 아니라 값이기
때문입니다. 그 대신 여기서 **표의 뼈대**를 봅니다. 둘의 범위가 겹치지 않습니다.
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
SEP = re.compile(r"^:?-{1,}:?$")
# 역슬래시를 붙인 파이프는 칸 구분이 아니라 글자입니다. 쪼개기 전에 치워 둡니다
ESC = "\x00"


def cells(line: str) -> list[str]:
    s = line.strip().replace(r"\|", ESC)
    if s.startswith("|"):
        s = s[1:]
    if s.endswith("|"):
        s = s[:-1]
    return [c.strip().replace(ESC, r"\|") for c in s.split("|")]


def tables(text: str):
    """울타리 밖의 표 덩어리를 (시작줄, 줄목록) 으로 돌려준다."""
    lines = text.splitlines()
    fence = False
    i = 0
    while i < len(lines):
        if lines[i].strip().startswith("```"):
            fence = not fence
            i += 1
            continue
        if fence or not lines[i].strip().startswith("|"):
            i += 1
            continue
        start = i
        blk = []
        while i < len(lines) and lines[i].strip().startswith("|"):
            blk.append(lines[i])
            i += 1
        yield start + 1, blk


def check_table_text(rel: str, text: str) -> list[str]:
    """글 한 덩이의 표를 본다. 역방향 시험이 이것을 직접 부른다."""
    bad = []
    for ln, blk in tables(text):
        if len(blk) < 2:
            bad.append(f"{rel}:{ln} 표가 한 줄뿐이다 (구분선이 없다)")
            continue
        hdr, sep = cells(blk[0]), cells(blk[1])
        if not all(SEP.match(c) for c in sep):
            bad.append(f"{rel}:{ln + 1} 둘째 줄이 구분선이 아니다 — "
                       f"표가 쪼개졌거나 머리글이 없다: {blk[1].strip()[:46]}")
            continue
        n = len(hdr)
        if len(sep) != n:
            bad.append(f"{rel}:{ln + 1} 구분선 칸 수 {len(sep)} != 머리글 {n}")
        if n < 2:
            bad.append(f"{rel}:{ln} 칸이 하나뿐인 표다")
        for k, row in enumerate(blk[2:], ln + 2):
            c = cells(row)
            if len(c) != n:
                bad.append(f"{rel}:{k} 칸 수 {len(c)} != 머리글 {n} — {row.strip()[:46]}")
            elif all(x == "" for x in c):
                bad.append(f"{rel}:{k} 빈 줄")
        for j, h in enumerate(hdr):
            if h == "" and j != 0:
                bad.append(f"{rel}:{ln} 머리글 {j + 1}번 칸이 비었다")
        if len(blk) == 2:
            bad.append(f"{rel}:{ln} 머리글만 있고 내용이 없는 표다")
    return bad


def main() -> int:
    files = sorted(ROOT.glob("*.md")) + sorted((ROOT / "docs").glob("*.md"))
    bad, n = [], 0
    for f in files:
        text = f.read_text(encoding="utf-8")
        n += sum(1 for _ in tables(text))
        bad += check_table_text(f.relative_to(ROOT).as_posix(), text)

    print("## 표 전수 검사")
    print(f"   파일 {len(files)}개, 표 {n}개")
    print()
    if bad:
        print(f"[불일치] 어긋난 표 {len(bad)}개")
        for b in bad:
            print(f"  FAIL: {b}")
        return 1
    print(f"표 {n}개 모두 뼈대가 온전하다")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
