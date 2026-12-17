"""환경 간 대조의 역방향 시험 — `check_portable.py` 의 허용 오차가 새지 않는지 봅니다.

    python tests/selftest_portable_mutations.py

**왜 이 자리가 위험한가.** `check_portable.py` 는 환경이 달라도 값이 같은지 보는데,
플랫폼 libm 차이 때문에 **허용 오차**를 둡니다. 허용 오차는 필요하지만, 느슨하면
**진짜 어긋남을 통과시킵니다.** 그러면 "환경이 달라도 같다" 는 말이 빈말이 됩니다.

그래서 계층마다 양쪽을 봅니다.

| 계층 | 잡아야 하는 것 | 잡으면 안 되는 것 |
|---|---|---|
| 판정 | 아무리 작은 차이라도 | (없습니다. 판정은 예외가 없습니다) |
| 정수·문자열 | 모든 차이 | (없습니다) |
| 일반 실수 | 상대오차 1e-12 넘는 차이 | 1e-12 안의 차이 |
| 꼬리 p 값 | 상대오차 1e-6 넘는 차이 | 1e-6 안의 차이 |
| 환경 유래 | (없습니다. 통과시킵니다) | 파이썬 판 차이. 다만 **기록**해야 합니다 |

파이프라인을 다시 돌리지 않고 `compare()` 를 직접 부릅니다. 재생성은 한 가지마다 전체를
다시 만들어 느리고, 여기서 겨냥하는 것은 **비교 논리**입니다.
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
sys.path.insert(0, str(ROOT / "src"))

from check_portable import REL_NORMAL, REL_TAIL, Report, compare   # noqa: E402

# (이름, 기준값, 이 환경의 값, 키, 잡아야 하는지, 묶음)
CASES = [
    # --- 판정. 예외가 없어야 합니다
    ("판정이 signal 에서 no_signal 로 바뀜",
     "signal", "no_signal", "status", True, "판정"),
    ("판정 signal_all3 이 True 에서 False 로",
     True, False, "signal_all3", True, "판정"),
    ("판정 ok 가 True 에서 False 로", True, False, "ok", True, "판정"),
    ("판정 heterogeneous 가 뒤집힘", False, True, "heterogeneous", True, "판정"),
    # 판정 키가 실수일 때도 예외가 없어야 합니다. 허용 오차로 새면 안 됩니다
    ("**판정 키가 실수이고 1e-13 만큼 다름**",
     1.0, 1.0 * (1 + 1e-13), "in_table", True, "판정"),
    ("**판정 키가 작은 실수이고 1e-7 만큼 다름**",
     1e-10, 1e-10 * (1 + 1e-7), "informative", True, "판정"),

    # --- 정수·문자열. 그대로 같아야 합니다
    ("정수 건수가 1 늘어남", 1169, 1170, "a", True, "정수·문자열"),
    ("문자열이 달라짐", "alopecia", "alopecia ", "outcome", True, "정수·문자열"),

    # --- 일반 실수. 1e-12 가 선이다
    ("ROR 이 상대오차 1e-9 만큼 다름",
     2.53, 2.53 * (1 + 1e-9), "ror", True, "일반 실수"),
    ("ROR 이 눈에 보이게 다름", 2.53, 2.60, "ror", True, "일반 실수"),
    ("ROR 이 상대오차 1e-14 만큼 다름 (잡으면 안 된다)",
     2.53, 2.53 * (1 + 1e-14), "ror", False, "일반 실수"),

    # --- 꼬리 p 값. 1e-6 까지 받습니다
    ("chi2_p 가 상대오차 1e-3 만큼 다름",
     1e-30, 1e-30 * (1 + 1e-3), "chi2_p", True, "꼬리"),
    ("chi2_p 가 상대오차 1e-9 만큼 다름 (잡으면 안 된다)",
     1e-30, 1e-30 * (1 + 1e-9), "chi2_p", False, "꼬리"),
    ("꼬리 키가 아니어도 1e-8 미만이면 받는다 (잡으면 안 된다)",
     1e-10, 1e-10 * (1 + 1e-7), "some_value", False, "꼬리"),

    # --- 환경 유래. 통과시키되 기록한다
    ("파이썬 판이 달라짐 (잡으면 안 된다)",
     "3.14.5", "3.12.16", "python", False, "환경"),
    ("scipy 가용성이 달라짐 (잡으면 안 된다)",
     True, False, "scipy_available", False, "환경"),

    # --- 구조
    ("기준에만 있는 키", {"a": 1}, {}, "cells", True, "구조"),
    ("이 환경에만 있는 키", {}, {"a": 1}, "cells", True, "구조"),
    ("목록 길이가 다름", [1, 2, 3], [1, 2], "rows", True, "구조"),

    # --- 손대지 않음
    ("똑같은 중첩 구조 (잡으면 안 된다)",
     {"status": "signal", "ror": 2.53, "rows": [1, 2]},
     {"status": "signal", "ror": 2.53, "rows": [1, 2]}, "root", False, "무변화"),
]

ENV_RECORDED = {"파이썬 판이 달라짐 (잡으면 안 된다)",
                "scipy 가용성이 달라짐 (잡으면 안 된다)"}


def main() -> int:
    print("## 환경 간 대조의 역방향 시험")
    print(f"   {len(CASES)}가지로 어긋나게 만들고, 잡아야 할 것만 잡는지 본다.")
    print(f"   선: 일반 실수 {REL_NORMAL:.0e} · 꼬리 p 값 {REL_TAIL:.0e}")
    print()
    ok = 0
    for i, (name, base, new, key, want, group) in enumerate(CASES, 1):
        rep = Report()
        compare(base, new, f"시험.json.{key}", key, rep)
        got = not rep.ok()
        hit = got == want
        # 환경 유래는 통과시키는 것만으로는 모자라입니다. **기록**까지 해야 합니다
        if name in ENV_RECORDED and not rep.env:
            hit = False
            note = " — 통과했으나 환경 차이를 기록하지 않았다"
        else:
            note = ""
        ok += hit
        verb = "잡힘" if got else "지나감"
        print(f"  {i:>3}. [{'맞음' if hit else '틀림'}] ({group}) {name} — {verb}{note}")
        if got and not want:
            for b in (rep.bad + rep.bad_verdict)[:1]:
                print(f"        {b}")
    print()
    print(f"맞음 {ok} / {len(CASES)}")
    print()
    print("이 시험이 덮지 않는 범위:")
    print("  - 산출물을 실제로 다시 만들었을 때 맞는지 (check_portable 본체가 한다)")
    print("  - 허용 오차 값 자체가 옳은지 (측정해 정한 값이고, 여기서는 지켜지는지만 본다)")
    print("  - CSV 쪽 비교 (compare_csv 는 따로다)")
    return 0 if ok == len(CASES) else 1


if __name__ == "__main__":
    raise SystemExit(main())
