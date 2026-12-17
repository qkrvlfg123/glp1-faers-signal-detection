"""CI 적용 검사의 역방향 시험 — `check_ci_coverage.py` 가 실제로 잡는지 봅니다.

    python tests/selftest_ci_coverage_mutations.py

이 검사가 막으려는 것은 **거짓 통과**입니다. 그러니 거짓 통과를 만들어 넣어 봐야 합니다.
가장 중요한 변이는 세 번째입니다. 원본 없이 종료코드 0 을 돌려주는 검사를 만듭니다.
그 변이를 잡지 못하면 이 검사는 아무것도 지키지 않습니다.
"""
from __future__ import annotations

import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

for _s in (sys.stdout, sys.stderr):
    try:
        _s.reconfigure(encoding="utf-8")
    except Exception:
        pass

ROOT = Path(__file__).resolve().parents[1]
COPY = ["src", "tests", ".github", "README.md", "data/sources", "results", "docs"]
RUNNER = "tests/check_ci_coverage.py"
CI = ".github/workflows/tests.yml"
RM = "README.md"
FAILURE_MARKERS = ("FAIL:", "[불일치]")


def reported_failure(t: str) -> bool:
    return any(m in t for m in FAILURE_MARKERS)


def patch_text(tmp: Path, rel: str, old: str, new: str) -> None:
    p = tmp / rel
    s = p.read_text(encoding="utf-8")
    n = s.count(old)
    assert n == 1, f"{rel}: 바꿀 대상이 1개가 아니다 ({n}개): {old[:40]}"
    p.write_text(s.replace(old, new), encoding="utf-8", newline=chr(10))


def c_new_checker_not_in_ci(tmp):
    """검사를 새로 만들고 CI 에 걸지 않은 꼴."""
    (tmp / "src" / "verify_newthing.py").write_text(
        "import sys" + chr(10) + "raise SystemExit(0)" + chr(10),
        encoding="utf-8", newline=chr(10))


def c_checker_dropped_from_ci(tmp):
    """CI 에서 검사 한 줄을 지운 꼴."""
    patch_text(tmp, CI, "python -I tests/check_tables.py", "true")


def c_false_pass_on_missing_source(tmp):
    """원본이 없는데 0 을 돌려주게 만든 꼴 — 이 시험의 요점이다."""
    p = tmp / "src" / "verify_step1.py"
    p.write_text('"""원본 없이 통과하는 꼴."""' + chr(10) + "raise SystemExit(0)" + chr(10),
                 encoding="utf-8", newline=chr(10))


def c_wrong_exit_code(tmp):
    """못 했는데 1(불일치)로 끝내 '원본 없음' 과 구별되지 않게 한 꼴."""
    p = tmp / "src" / "verify_label.py"
    p.write_text('"""원본 없음을 불일치로 적는 꼴."""' + chr(10) + "raise SystemExit(1)" + chr(10),
                 encoding="utf-8", newline=chr(10))


def c_readme_hides_outside_ci(tmp):
    """README 에서 'CI 밖' 이라는 표시를 지운 꼴."""
    p = tmp / RM
    s = p.read_text(encoding="utf-8")
    p.write_text(s.replace("CI 밖", "확인함"), encoding="utf-8", newline=chr(10))


def c_readme_hides_exit_code(tmp):
    """종료코드로 가른다는 설명을 지운 꼴."""
    patch_text(tmp, RM, "종료코드 **2**(`원본 없음`)를 돌려줍니다",
               "그 자리를 건너뛴다")


def c_self_dropped_from_ci(tmp):
    """이 검사 자신을 CI 에서 지운 꼴. 스스로를 목록에서 빼면 못 잡는다."""
    patch_text(tmp, CI, "python -I tests/check_ci_coverage.py", "true")


def c_blind_spot_note_erased(tmp):
    """'이 검사가 못 하는 것' 설명을 지운 꼴."""
    # docstring 쪽만 집습니다. 같은 글자가 점검 코드의 문자열에도 들어 있습니다
    patch_text(tmp, "tests/check_ci_coverage.py",
               "**이 검사가 못 하는 것.** 자기 자신도 목록에 세므로",
               "**참고.** 자기 자신도 목록에 세므로")


def c_name_only_in_comment(tmp):
    """CI 에서 검사를 지우고 **그 이름을 주석에만** 남긴 꼴.

    낱말이 있는지로 세면 통과합니다. 실제로 그렇게 뚫렸습니다 - pypdf 설치 단계에
    이유를 적으면서 verify_step1.py 를 주석에 쓰자 CI 안에 있는 것으로 읽혔습니다.
    주석은 돌지 않습니다.
    """
    patch_text(tmp, CI, "python -I tests/check_tables.py",
               "true  # python -I tests/check_tables.py 를 돌릴 자리다")


def c_name_only_in_step_name(tmp):
    """CI 에서 검사를 지우고 그 이름을 `name:` 에만 남긴 꼴.

    `name:` 은 사람이 읽는 이름이라 돌지 않습니다.
    """
    patch_text(tmp, CI, "run: python -I tests/check_tables.py",
               "run: true" + chr(10) + 
               "      - name: python -I tests/check_tables.py")


def c_untouched(tmp):
    """손대지 않는다. 검사가 가만히 있어야 한다."""
    return


CASES = [
    ("손대지 않음 (잡으면 안 된다)", c_untouched, False),
    ("검사를 새로 만들고 CI 에 안 걸음", c_new_checker_not_in_ci, True),
    ("CI 에서 검사 한 줄을 지움", c_checker_dropped_from_ci, True),
    ("CI 에서 지우고 이름을 주석에만 남김", c_name_only_in_comment, True),
    ("CI 에서 지우고 이름을 name: 에만 남김", c_name_only_in_step_name, True),
    ("원본 없이 0 을 돌려주게 만듦", c_false_pass_on_missing_source, True),
    ("원본 없음을 1 로 끝내 구별 불가", c_wrong_exit_code, True),
    ("README 에서 'CI 밖' 표시를 지움", c_readme_hides_outside_ci, True),
    ("README 에서 종료코드 설명을 지움", c_readme_hides_exit_code, True),
    ("이 검사 자신을 CI 에서 지움", c_self_dropped_from_ci, True),
    ("'못 하는 것' 설명을 지움", c_blind_spot_note_erased, True),
]


def run(tmp: Path):
    r = subprocess.run([sys.executable, RUNNER], cwd=tmp, capture_output=True,
                       text=True, encoding="utf-8", errors="replace")
    return r.returncode, (r.stdout or "") + (r.stderr or "")


def main() -> int:
    print("## CI 적용 검사의 역방향 시험")
    print(f"   {len(CASES)}가지를 만들고, 잡아야 할 것만 잡는지 본다.")
    print()
    with tempfile.TemporaryDirectory() as td:
        base = Path(td) / "base"
        base.mkdir()
        for item in COPY:
            src = ROOT / item
            if not src.exists():
                continue
            dst = base / item
            if src.is_dir():
                shutil.copytree(src, dst,
                                ignore=shutil.ignore_patterns("__pycache__"))
            else:
                dst.parent.mkdir(parents=True, exist_ok=True)
                shutil.copy2(src, dst)
        code, out = run(base)
        if code != 0 or reported_failure(out):
            print("[실패] 손대지 않은 사본에서 이미 어긋난다.")
            print(out[-1200:])
            return 1
        print("   손대지 않은 사본: 통과")
        print()

        ok = 0
        for i, (name, fn, want) in enumerate(CASES, 1):
            work = Path(td) / f"case{i}"
            shutil.copytree(base, work)
            try:
                fn(work)
            except AssertionError as e:
                print(f"  {i:>3}. [준비실패] {name} — {e}")
                shutil.rmtree(work)
                continue
            code, out = run(work)
            got = code != 0 or reported_failure(out)
            hit = got == want
            ok += hit
            print(f"  {i:>3}. [{'맞음' if hit else '틀림'}] {name} — "
                  f"{'잡힘' if got else '지나감'}")
            shutil.rmtree(work)

    print()
    print(f"맞음 {ok} / {len(CASES)}")
    print()
    print("이 시험이 덮지 않는 범위:")
    print("  - CI 가 실제로 그 줄을 돌렸는지 (GitHub 쪽 일이다)")
    print("  - CI 밖인 셋이 원본을 들고 돌렸을 때 맞는지 (원본이 있어야 한다)")
    return 0 if ok == len(CASES) else 1


if __name__ == "__main__":
    raise SystemExit(main())
