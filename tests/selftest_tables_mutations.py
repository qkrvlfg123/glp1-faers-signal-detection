"""표 검사의 역방향 시험 — `check_tables.py` 가 실제로 잡는지 봅니다.

    python tests/selftest_tables_mutations.py

검사를 믿으려면 **반대 방향**을 봐야 합니다. 깨진 표를 일부러 만들어 넣고 검사가 잡는지,
그리고 **온전한 표를 건드리지 않았을 때 가만히 있는지**를 함께 봅니다. 잡기만 하는 검사는
아무 표나 잡는 검사일 수도 있습니다.
"""
from __future__ import annotations

import sys
from pathlib import Path

for _s in (sys.stdout, sys.stderr):
    try:
        _s.reconfigure(encoding="utf-8")
    except Exception:
        pass

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tests"))

from check_tables import check_table_text  # noqa: E402

GOOD = r"""## 머리말

| 가 | 나 | 다 |
|---|---|---|
| 1 | 2 | 3 |
| 4 | 5 | 6 |

글 한 줄.

| 기준 | 값 | 허용 |
|---|:-:|---|
| M1 | −0.0022 | \|편향\| < 0.01 |
"""

# (이름, 글, 잡아야 하는지)
CASES = [
    ("온전한 표는 건드리지 않는다", GOOD, False),
    ("표 가운데에 문단을 끼워 쪼갬",
     GOOD.replace("| 1 | 2 | 3 |\n", "| 1 | 2 | 3 |\n\n설명 문단.\n\n"), True),
    ("구분선을 지움", GOOD.replace("|---|---|---|\n", ""), True),
    ("한 줄의 칸 수가 모자람", GOOD.replace("| 4 | 5 | 6 |", "| 4 | 5 |"), True),
    ("한 줄의 칸 수가 남음", GOOD.replace("| 4 | 5 | 6 |", "| 4 | 5 | 6 | 7 |"), True),
    ("구분선 칸 수가 머리글과 다름", GOOD.replace("|---|---|---|", "|---|---|"), True),
    ("머리글 칸을 비움", GOOD.replace("| 가 | 나 | 다 |", "| 가 |  | 다 |"), True),
    ("내용 없이 머리글만 남김",
     GOOD.replace("| 1 | 2 | 3 |\n| 4 | 5 | 6 |\n", ""), True),
    ("내용이 전부 빈 줄", GOOD.replace("| 4 | 5 | 6 |", "|  |  |  |"), True),
    ("칸이 하나뿐인 표", GOOD.replace("| 가 | 나 | 다 |\n|---|---|---|",
                                 "| 가 |\n|---|"), True),
    ("글자 그대로의 파이프를 칸으로 세지 않는다",
     GOOD.replace("−0.0022", "−0.0030"), False),
    ("울타리 안의 깨진 표는 보지 않는다",
     GOOD + "\n```\n| 가 | 나 |\n| 1 |\n```\n", False),
]


def main() -> int:
    print("## 표 검사의 역방향 시험")
    print(f"   {len(CASES)}가지로 어긋나게 만들고, 검사가 잡는지 본다.")
    print("   **온전한 표를 잡지 않는지도 함께 본다.**")
    print()
    ok = 0
    for i, (name, text, want) in enumerate(CASES, 1):
        bad = check_table_text("시험.md", text)
        got = bool(bad)
        hit = got == want
        ok += hit
        verb = "잡힘" if got else "지나감"
        mark = "맞음" if hit else "틀림"
        print(f"  {i:>3}. [{mark}] {name} — {verb}" +
              (f" ({bad[0].split(' ', 1)[1][:40]})" if bad else ""))
    print()
    print(f"맞음 {ok} / {len(CASES)}")
    print()
    print("이 시험이 덮지 않는 범위:")
    print("  - 칸 안의 값이 자료와 맞는지 (verify_* 하네스가 본다)")
    print("  - 표의 말투 (check_style.py 는 표를 일부러 보지 않는다)")
    print("  - 표가 있어야 할 자리에 없는 것")
    return 0 if ok == len(CASES) else 1


if __name__ == "__main__":
    raise SystemExit(main())
