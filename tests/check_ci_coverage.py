"""CI 밖에 있는 검사를 세고, 그것이 거짓 통과하지 않는지 봅니다.

    python tests/check_ci_coverage.py

**왜 필요한가.** 검사를 레포에 두고 CI 에 걸지 않으면, 아무도 돌리지 않는 검사가 됩니다.
그런데 더 나쁜 경우가 있습니다. 읽을 원본이 없을 때 검사가 **0 을 돌려주는 것**입니다.
그러면 "확인하지 않은 것" 이 "확인해서 통과한 것" 으로 바뀝니다.

이 저장소에는 CI 밖에 있어야 하는 검사가 셋 있습니다. 허가사항 원문, 논문 PDF, 게임 실행
파일을 읽는데 그 셋은 저작권과 용량 때문에 저장소에 없습니다. 그래서 두 가지를 봅니다.

1. **CI 밖인 검사가 아래 목록과 정확히 같은지.** 새 검사를 만들고 CI 에 걸지 않으면 잡습니다.
2. **그 셋이 원본 없이 돌 때 0 이 아닌지.** 종료코드 2 가 '못 했다' 는 표시입니다.

그리고 README 가 그 셋을 **CI 밖이라고 적고 있는지**도 봅니다. 코드만 올바르고 글이
가만히 있으면, 읽는 사람은 CI 가 돌린 결과로 읽습니다.

**합성 원문으로 메운 자리.** `verify_label.py` 와 `verify_step1.py` 는 원문이 없어
CI 가 돌리지 못하지만, **검사가 어긋남을 잡는 능력**은 합성 원문으로 시험합니다
(`selftest_label_mutations.py`, `selftest_step1_mutations.py`). 그 둘은 CI 안에 있습니다.
합성이 증명하지 못하는 것은 **저장된 인용문이 진짜 원문과 같은지**이고, 그것은 원문을
손에 들고 돌려야 합니다.

**이 검사가 못 하는 것.** 자기 자신도 목록에 세므로 이 파일이 CI 에서 빠지면 어긋납니다.
그러나 **이 파일과 그 역방향 시험이 CI 에서 함께 빠지면 아무것도 돌지 않으므로 아무도
알려 주지 않습니다.** 어떤 검사 체계든 자기가 실행되지 않는 경우는 스스로 잡지 못합니다.
그 자리는 사람이 워크플로 파일을 읽어야 합니다.
"""
from __future__ import annotations

import subprocess
import sys
from pathlib import Path

for _s in (sys.stdout, sys.stderr):
    try:
        _s.reconfigure(encoding="utf-8")
    except Exception:
        pass

ROOT = Path(__file__).resolve().parents[1]
CI = ROOT / ".github" / "workflows" / "tests.yml"

# 원본이 저장소에 없어 CI 가 돌릴 수 없는 검사. 늘리려면 이유를 여기 적습니다
OUTSIDE = {
    "verify_label.py": "허가사항 원문(미국 SPL xml · 한국 조항 xml)이 저장소에 없다",
    "verify_step1.py": "논문 PDF 가 저장소에 없다",
    "verify_patched_game.py": "게임 실행 파일(139MB)이 저장소에 없다",
}
NO_SOURCE_CODE = 2   # '원본 없음' 을 뜻하는 종료코드

_ok, _bad = 0, []


def check(name: str, cond: bool, detail: str = "") -> None:
    global _ok
    if cond:
        _ok += 1
        print(f"  [일치] {name}")
    else:
        _bad.append((name, detail))
        print(f"  [불일치] {name}")
        if detail:
            print(f"           {detail}")


def ci_commands(text: str) -> str:
    """CI 가 **실제로 돌리는 글만** 남깁니다.

    이름이 파일 어딘가에 있는지로 세면 **주석에 적힌 이름도 셉니다**. 주석은 돌지
    않습니다. 그렇게 한 번 뚫렸습니다 - `pypdf` 를 설치하는 단계에 이유를 적으면서
    "verify_step1.py 가 import 에서 터진다" 고 썼더니, 그 검사가 CI 안에 있는
    것으로 읽혔습니다. 낱말이 있는지로 보면 늘 이렇게 됩니다 (14번째입니다).

    그래서 주석(`#` 뒤)을 지우고, `run:` 과 그 아래 이어지는 줄만 남깁니다.
    `name:` 줄은 사람이 읽는 이름이라 돌지 않으므로 함께 버립니다.
    """
    out, in_run, run_indent = [], False, 0
    for raw in text.splitlines():
        # 줄 앞 주석만 지우면 **꼬리 주석이 남습니다**. 처음에 그렇게 뚫렸습니다.
        # YAML 평문에서도 셸에서도 " #" 뒤는 돌지 않으므로 함께 지웁니다
        line = raw.split("#", 1)[0] if raw.lstrip().startswith("#") else raw
        line = line.split(" #", 1)[0]
        stripped = line.strip()
        indent = len(line) - len(line.lstrip())
        if in_run and stripped and indent <= run_indent:
            in_run = False
        if stripped.startswith("run:"):
            out.append(stripped[4:])
            in_run, run_indent = True, indent
            continue
        if in_run:
            out.append(stripped)
    return NL_JOIN.join(out)


NL_JOIN = chr(10)


def main() -> int:
    # 이름이 파일에 있는지로 세면 주석까지 셉니다. 돌아가는 글만 봅니다
    ci = ci_commands(CI.read_text(encoding="utf-8"))
    rm = (ROOT / "README.md").read_text(encoding="utf-8")
    # 자기 자신도 셉니다. 뺐더니 **자기가 CI 에서 빠지는 것을 못 잡는** 검사가 됐습니다
    scripts = sorted({p.name for pat in ("src/verify_*.py", "src/check_*.py",
                                         "tests/check_*.py", "tests/selftest_*.py")
                      for p in ROOT.glob(pat)})

    print("## CI 에 걸린 검사와 걸리지 않은 검사")
    missing = [n for n in scripts if n not in ci]
    check("CI 밖인 검사가 적어 둔 목록과 정확히 같다",
          set(missing) == set(OUTSIDE),
          f"CI 밖: {sorted(missing)} / 적어 둔 것: {sorted(OUTSIDE)}")
    print(f"   검사 {len(scripts)}개 가운데 {len(scripts) - len(missing)}개가 CI 에 있다")

    print()
    print("## CI 밖인 검사가 거짓 통과하지 않는지")
    for name in sorted(OUTSIDE):
        p = ROOT / "src" / name
        if not p.is_file():
            check(f"{name} 가 있다", False, "없다")
            continue
        r = subprocess.run([sys.executable, str(p)], cwd=ROOT,
                           capture_output=True, text=True, encoding="utf-8",
                           errors="replace")
        # 0 이면 '원본 없이 통과했다' 는 뜻입니다. 그것이 거짓 통과다
        check(f"{name} 가 원본 없이 0 을 돌려주지 않는다",
              r.returncode != 0, f"종료코드 {r.returncode}")
        check(f"{name} 가 '원본 없음'({NO_SOURCE_CODE})으로 끝낸다",
              r.returncode == NO_SOURCE_CODE, f"종료코드 {r.returncode}")

    print()
    print("## README 가 그 셋을 CI 밖이라고 적는지")
    flat = "".join(rm.split())
    check("README 가 CI 밖이라고 밝힌다", "CI밖" in flat, "밝히지 않았다")
    # 낱말이 README 어딘가에 있는지만 보면 뚫립니다. "종료코드" 는 다른 절에도 있고
    # "2" 는 어디에나 있습니다. **그 설명 블록 안에서 붙여 쓴 꼴**을 요구합니다
    i = rm.find("검사 셋은 CI 밖에 있습니다")
    note = ""
    if i >= 0:
        j = rm.find(chr(10) * 2, i)
        note = "".join(rm[i:(j if j >= 0 else len(rm))].split())
    print()
    print("## 자기 맹점을 적는지")
    # **소스를 읽으면 안 됩니다.** 찾는 글자가 이 파일의 문자열 리터럴로 들어 있어서
    # 무슨 짓을 해도 걸립니다 - 검사가 스스로를 만족시킵니다. 두 번 그렇게 뚫렸습니다.
    # 머리글(docstring)만 봅니다. 거기에는 코드의 문자열이 들어오지 않습니다
    me = __doc__ or ""
    check("이 검사가 자기 맹점을 머리글에 적는다",
          "이 검사가 못 하는 것" in me and "아무것도 돌지 않으므로" in me,
          "머리글에 맹점을 적지 않았다")

    check("README 의 그 설명이 종료코드로 '못 했다' 를 가른다고 적는다",
          bool(note) and f"종료코드**{NO_SOURCE_CODE}**" in note
          and "원본없음" in note and "0을돌려주면" in note,
          "설명 블록을 찾지 못했다" if not note else "그 블록에 종료코드 설명이 없다")
    for name in sorted(OUTSIDE):
        check(f"README 가 {name} 를 적는다", name in rm, "없다")

    print()
    print("=" * 60)
    if _bad:
        print(f"일치 {_ok}개, 불일치 {len(_bad)}개")
        for n, d in _bad:
            print(f"  FAIL: {n}" + (f" — {d}" if d else ""))
        return 1
    print(f"일치 {_ok}개 — CI 밖인 검사가 셋이고, 셋 다 못 했다는 것을 숨기지 않는다")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
