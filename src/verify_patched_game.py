"""고친 실행 파일이 **의도한 곳만** 달라졌는지 원본과 대조합니다.

    py -3.10 src/verify_patched_game.py <원본 exe> <고친 exe>
    py -3.10 src/verify_patched_game.py <원본 exe> <고친 exe> --selftest

`src/patch_game.py` 가 만든 결과를 그 스크립트의 말이 아니라 **두 파일을 다시 읽어서**
봅니다. 만든 쪽과 보는 쪽을 나눈 이유는 그것뿐입니다.

보는 것

    1. 부트로더(머리 바이트)가 한 바이트도 안 바뀌었다
    2. 보관 항목의 이름·개수·차례가 같습니다
    3. 내용이 달라진 항목이 **정확히 둘**입니다 - assets/quiz2.png 와 We_Go_Rush
    4. 퀴즈 정답이 X,O,X,O,X,X 다 (2번만 뒤집혔습니다)
    5. 상수 10개가 원본과 모두 같습니다 (TOTAL_QUIZ_COUNT 6, SPECIAL_REQUIRED_CORRECT 4 포함)
    6. state 대입과 그 줄 번호가 원본과 같습니다
    7. 새 quiz2.png 가 열리고, 크기·모드가 원본과 같습니다
    8. 그림이 달라진 자리가 글상자(TEXT_BOX) 안에만 있습니다 - 틀과 테두리는 그대로입니다
    9. 고친 파일을 다시 풀어도 쿠키·목록이 어긋나지 않습니다

보지 못하는 것

    **게임이 실제로 돌아가는지는 보지 못합니다.** 실행 파일을 실행하지 않기 때문입니다.
    부트로더가 새 보관 목록을 받아들이는지는 한 번 실행해 봐야 압니다.

`--selftest` 는 반대 방향입니다. 고친 파일을 일부러 더 망가뜨려 위 검사가 잡는지 봅니다.
잡지 못하는 검사가 있으면 그 검사는 없는 것과 같습니다.

종료코드 0 = 의도한 곳만 달라졌습니다, 1 = 아닙니다, 2 = 인자·파일·파이썬 버전 문제.
"""
from __future__ import annotations

import io
import marshal
import sys
import zlib
from pathlib import Path

for _s in (sys.stdout, sys.stderr):
    try:
        _s.reconfigure(encoding="utf-8")
    except Exception:
        pass

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from build_gameflow_source import BUILD_PYTHON, extract          # noqa: E402
from patch_game import MAIN, QUIZ_PNG, TEXT_BOX, read_archive    # noqa: E402

EXPECT_ANSWERS = ["X", "O", "X", "O", "X", "X"]

ok = 0
bad: list[str] = []


def check(name: str, passed: bool, detail: str = "") -> None:
    global ok
    if passed:
        ok += 1
        print(f"  [그대로] {name}" if "안 바뀌" in name or "같다" in name
              else f"  [맞다] {name}")
    else:
        bad.append(f"{name} — {detail}")
        print(f"  [어긋남] {name}\n           {detail}")


def payload(item) -> bytes:
    return zlib.decompress(item["raw"]) if item["flag"] else item["raw"]


def norm(name: str) -> str:
    return name.replace("\\", "/")


def run(a_bytes: bytes, b_bytes: bytes) -> int:
    global ok, bad
    ok, bad = 0, []

    a_head, a_items, a_pyver, a_pylib = read_archive(a_bytes)
    b_head, b_items, b_pyver, b_pylib = read_archive(b_bytes)

    print("## 바뀌지 않아야 하는 것")
    check("부트로더가 한 바이트도 안 바뀌었다", a_head == b_head,
          f"{len(a_head):,} vs {len(b_head):,} 바이트")
    check("쿠키의 파이썬 판과 라이브러리 이름이 같다",
          (a_pyver, a_pylib) == (b_pyver, b_pylib), f"{a_pyver} vs {b_pyver}")
    a_names = [norm(i["name"]) for i in a_items]
    b_names = [norm(i["name"]) for i in b_items]
    check(f"보관 항목 {len(a_names)}개의 이름과 차례가 같다", a_names == b_names,
          f"원본만 {sorted(set(a_names) - set(b_names))} / "
          f"고친 쪽만 {sorted(set(b_names) - set(a_names))}")

    if a_names != b_names:
        print("\n항목이 달라 더 볼 수 없다")
        return 1

    amap = {norm(i["name"]): i for i in a_items}
    bmap = {norm(i["name"]): i for i in b_items}
    changed = sorted(n for n in a_names if payload(amap[n]) != payload(bmap[n]))
    check("내용이 달라진 항목이 정확히 둘이다",
          changed == sorted([QUIZ_PNG, MAIN]), f"달라진 것 {changed}")

    print("\n## 바뀌어야 하는 것")
    a_code = marshal.loads(payload(amap[MAIN]))
    b_code = marshal.loads(payload(bmap[MAIN]))
    a_found, b_found = extract(a_code), extract(b_code)
    a_ans = [q["answer"] for q in a_found["quiz"]]
    b_ans = [q["answer"] for q in b_found["quiz"]]
    check(f"원본 정답이 {a_ans} 였다", a_ans == ["X", "X", "X", "O", "X", "X"], str(a_ans))
    check(f"고친 정답이 {EXPECT_ANSWERS} 다", b_ans == EXPECT_ANSWERS, str(b_ans))
    check("2번만 뒤집혔다",
          [i for i, (x, y) in enumerate(zip(a_ans, b_ans), 1) if x != y] == [2],
          str([i for i, (x, y) in enumerate(zip(a_ans, b_ans), 1) if x != y]))

    print("\n## 함께 바뀌면 안 되는 것")
    check(f"상수 {len(a_found['constants'])}개가 모두 같다",
          a_found["constants"] == b_found["constants"],
          str({k: (v, b_found["constants"].get(k))
               for k, v in a_found["constants"].items()
               if b_found["constants"].get(k) != v}))
    check("state 대입과 줄 번호가 같다",
          a_found["state_assignments"] == b_found["state_assignments"], "달라졌다")
    check("코드에 적힌 자원 이름이 같다",
          a_found["assets_in_code"] == b_found["assets_in_code"], "달라졌다")
    check("퀴즈 그림 파일 이름이 같다",
          [q["image"] for q in a_found["quiz"]] == [q["image"] for q in b_found["quiz"]],
          "달라졌다")

    print("\n## 그림")
    try:
        import numpy as np
        from PIL import Image
    except ImportError as e:
        print(f"  [건너뜀] Pillow·numpy 가 없어 그림을 보지 못했다 ({e})")
        bad.append(f"그림 대조를 하지 못했다 ({e})")
    else:
        ia = Image.open(io.BytesIO(payload(amap[QUIZ_PNG]))).convert("RGBA")
        ib = Image.open(io.BytesIO(payload(bmap[QUIZ_PNG]))).convert("RGBA")
        check(f"새 그림이 열리고 크기가 같다 {ia.size}", ia.size == ib.size,
              f"{ia.size} vs {ib.size}")
        if ia.size == ib.size:
            diff = (np.asarray(ia).astype(int) != np.asarray(ib).astype(int)).any(axis=2)
            ys, xs = np.nonzero(diff)
            if len(xs) == 0:
                check("그림이 실제로 달라졌다", False, "한 픽셀도 다르지 않다")
            else:
                x0, y0, x1, y1 = TEXT_BOX
                inside = (xs >= x0) & (xs < x1) & (ys >= y0) & (ys < y1)
                check(f"달라진 {len(xs):,}픽셀이 모두 글상자 안이다",
                      bool(inside.all()),
                      f"밖으로 나간 것 {int((~inside).sum()):,}개, "
                      f"bbox x {xs.min()}~{xs.max()} y {ys.min()}~{ys.max()}")

    print(f"\n{'=' * 62}")
    if bad:
        print(f"맞음 {ok}개, 어긋남 {len(bad)}개")
        for b in bad:
            print(f"  FAIL: {b}")
        return 1
    print(f"맞음 {ok}개 — 의도한 두 자리만 달라졌다")
    print("  주의: 게임이 실제로 돌아가는지는 보지 못했다. 한 번 실행해 확인한다")
    return 0


# ----------------------------------------------------------------- 역방향
def selftest(a_bytes: bytes, b_bytes: bytes) -> int:
    """고친 파일을 더 망가뜨려 위 검사가 잡는지 본다."""
    import struct

    from build_gameflow_source import PYI_COOKIE

    def repack(items, head, pyver, pylib):
        from patch_game import write_archive
        return write_archive(head, items, pyver, pylib)

    head, items, pyver, pylib = read_archive(b_bytes)

    def m_other_asset(its):
        for it in its:
            if norm(it["name"]) == "assets/quiz3.png":
                raw = bytearray(payload(it))
                raw[-80:] = bytes(80)
                it["raw"] = zlib.compress(bytes(raw), 1) if it["flag"] else bytes(raw)
                it["csize"], it["usize"] = len(it["raw"]), len(raw)

    def m_drop_member(its):
        del its[len(its) // 2]

    def m_outside_box(its):
        import numpy as np
        from PIL import Image
        for it in its:
            if norm(it["name"]) == QUIZ_PNG:
                im = Image.open(io.BytesIO(payload(it))).convert("RGBA")
                a = np.asarray(im).copy()
                a[60:90, 60:90] = [255, 0, 0, 255]      # 틀 바깥을 칠한다
                buf = io.BytesIO()
                Image.fromarray(a, "RGBA").save(buf, format="PNG")
                new = buf.getvalue()
                it["raw"] = zlib.compress(new, 1) if it["flag"] else new
                it["csize"], it["usize"] = len(it["raw"]), len(new)

    def m_bootloader(its):
        pass        # 머리 바이트는 따로 흔든다

    cases = [("다른 자원(quiz3.png)도 함께 바꿈", m_other_asset),
             ("보관 항목 하나를 지움", m_drop_member),
             ("그림의 글상자 밖을 칠함", m_outside_box)]

    print("\n## 역방향 — 대조가 어긋남을 잡는지")
    missed = []
    for name, mutate in cases:
        h2, its, pv, pl = read_archive(b_bytes)
        mutate(its)
        broken = repack(its, h2, pv, pl)
        import contextlib
        buf = io.StringIO()
        with contextlib.redirect_stdout(buf):
            rc = run(a_bytes, broken)
        print(f"  [{'잡힘' if rc else '놓침'}] {name}")
        if rc == 0:
            missed.append(name)

    # 부트로더를 흔든다
    broken = bytearray(b_bytes)
    broken[100000] ^= 0xFF
    import contextlib
    buf = io.StringIO()
    with contextlib.redirect_stdout(buf):
        rc = run(a_bytes, bytes(broken))
    print(f"  [{'잡힘' if rc else '놓침'}] 부트로더 한 바이트를 뒤집음")
    if rc == 0:
        missed.append("부트로더 한 바이트를 뒤집음")

    total = len(cases) + 1
    print(f"\n잡힘 {total - len(missed)} / {total}")
    for n in missed:
        print("  놓침:", n)
    return 1 if missed else 0


def main() -> int:
    args = [a for a in sys.argv[1:] if not a.startswith("--")]
    want_self = "--selftest" in sys.argv
    if len(args) != 2:
        print(__doc__)
        return 2
    if sys.version_info[:2] != BUILD_PYTHON:
        print(f"[미달] 파이썬 {BUILD_PYTHON[0]}.{BUILD_PYTHON[1]} 이 필요하다")
        return 2
    a, b = Path(args[0]), Path(args[1])
    for p in (a, b):
        if not p.is_file():
            print(f"[미달] 파일이 없다: {p}")
            return 2

    a_bytes, b_bytes = a.read_bytes(), b.read_bytes()
    print(f"원본   {a.name}  {len(a_bytes):,} 바이트")
    print(f"고친 것 {b.name}  {len(b_bytes):,} 바이트\n")
    rc = run(a_bytes, b_bytes)
    if want_self:
        rc = max(rc, selftest(a_bytes, b_bytes))
    return rc


if __name__ == "__main__":
    raise SystemExit(main())
