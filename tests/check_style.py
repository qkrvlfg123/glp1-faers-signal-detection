"""문서와 주석의 문체를 기계가 본다.

    python tests/check_style.py              문서와 주석을 검사한다
    python tests/check_style.py --selftest   이 검사가 실제로 잡는지 본다

이 저장소의 한국어 문장 규칙은 두 가지다.

    1. **의문형을 쓰지 않는다.** 모든 파일에 적용한다. 제목도 본문도 "~는가 / ~인가 /
       ~았나 / ~을까" 로 끝내지 않고 명사구나 평서형으로 쓴다.
    2. **옮긴 파일은 명사 종결로 쓴다.** 2026-12-07 에 문체 기준을 바꿨다 — 설명을 길게
       늘이는 종결("~할 수 없다", "~하지 않는다", "~이다")을 쓰지 않고 명사나 명사형으로
       끝낸다. 아래 CONVERTED 에 적은 파일에만 적용하고, 나머지는 아직 옛 문체다.

**바뀐 자리.** 예전에는 2번이 거꾸로였다 — 명사형 종결을 금지하고 "~하지 않는다" 를
쓰게 했다. 기준이 바뀌었으므로 검사도 뒤집었다. 옛 규칙으로 쓴 문서가 아직 남아 있어서
파일 단위로 나눠 적용한다. CONVERTED 가 비어 가는 것이 옮기는 일의 진척이다.

손으로 grep 하다 보니 계속 새 문서에서 되살아났다. 규칙을 글로만 적어 두면 지켜지지 않아서
검사로 만들었다. 다른 검사와 같은 자리에서 돈다.

**일부러 보지 않는 것**

    표의 칸과 범례    `| 없음 |`, `2 = 파일 없음` 처럼 값으로 쓰인 짧은 말. 문장이 아니다.
    문장 속 이름표     "(신호 없음)으로 나왔다" 의 그 말. 문장을 끝내는 자리가 아니다.
    짧은 말            열 글자보다 짧으면 문장이 아니라 값이다 (`출력 없음`, `신호 아님`).
    빈칸으로 맞춘 표   빈칸 셋이 이어지는 줄. 2x2 설명처럼 칸을 맞춘 글이다.
    파이썬 코드 줄     독스트링과 `#` 주석만 본다. 변수와 문자열 값은 글이 아니다.
    인용 블록         `>` 로 시작하는 줄. 남의 글이라 고칠 대상이 아니다.
    코드 블록         ``` 안쪽.
    `~는지`           "맞는지 본다" 의 그 어미다. 의문형이 아니라 명사절이라서 뺐다.
                      이것을 넣으면 검사 목록 제목이 전부 걸린다.

종료코드 0 = 문제 없음, 1 = 걸린 줄이 있다.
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

TARGETS = ["*.md", "docs/*.md", "src/*.py", "tests/*.py"]

# 새 문체로 옮긴 파일. 여기 적힌 파일만 2번 규칙(설명을 늘이는 종결 금지)을 받는다.
# 옮기지 않은 파일에 규칙을 걸면 수백 줄이 한꺼번에 걸려 검사를 꺼 두게 된다 —
# 그래서 파일을 하나씩 옮기고 이 목록에 더한다.
CONVERTED = ["README.md",
             "SPEC.md", "SPEC_게임.md", "SPEC_대조.md", "SPEC_문항.md",
             "SPEC_민감도.md", "SPEC_변화.md",
             "docs/설계.md", "docs/반론.md", "docs/대조.md", "docs/변화.md",
             "docs/데이터점검.md", "docs/이야기.md", "docs/트러블슈팅.md",
             "docs/시각화보고서.md", "docs/WeGoRush_기획요약.md",
             "docs/게임내용.md", "docs/게임근거.md",
             # docs/퀴즈문항.md 는 넣지 않는다. make_quiz_items.py 가 만드는 파일이고,
             # 문항 본문이 게임의 문장 그대로라 고치면 출처와 어긋난다. 내가 쓴
             # 해설(teaches)만 quiz_config.py 에서 새 문체로 적는다.
             "docs/출처대조.md", "DECISIONS.md"]

# 문장·제목 끝의 의문 어미. `~는지` 는 넣지 않는다 (위 docstring 참조).
Q_END = re.compile(r"(는가|은가|인가|았나|었나|였나|왔나|웠나|했나|겠나|하나|되나|"
                   r"일까|을까|느냐|거냐|나요|까요)"
                   r"\s*[.?!]?\s*$")

# 위 목록은 낱말을 하나씩 적는 방식이라 **적지 않은 꼴을 놓친다.** 실제로 이 저장소에서
# (어디까지 + 과거형 축약) 가 통과했다 — 았/었/였/왔/웠 는 적었는데 갔·봤·섰·났 은
# 적지 않았기 때문이다.
# 낱말을 늘리는 대신 **받침이 ㅆ 인 음절 + '나'** 를 통째로 본다. 과거형 축약은 모두
# 종성 ㅆ 이라 이 한 줄이 그 꼴 전부를 덮는다.
_SS_NA = re.compile(r"([가-힣])나\s*[.?!]?\s*$")


def ends_question(text: str):
    """의문형 어미를 돌려준다. 아니면 None 이다.

    목록에 적은 꼴을 먼저 보고, 적지 않은 과거형 축약은 **받침으로** 잡는다.
    """
    m = Q_END.search(text)
    if m:
        return m.group(1)
    m = _SS_NA.search(text)
    if not m:
        return None
    c = ord(m.group(1)) - 0xAC00
    return m.group(1) + "나" if 0 <= c < 11172 and (c % 28) == 20 else None

# 설명을 늘이는 종결. **문장 끝만** 본다. 옮긴 파일에만 적용한다.
#   "쓸 수 없다." → "쓸 수 없음." / "하지 않는다." → "안 함." / "~의 뜻이다." → "~의 뜻."
# 문장 가운데에 오는 "없다는 것" 같은 말은 끝이 아니라서 걸리지 않는다.
VERBOSE_END = re.compile(r"(수\s*없다|지\s*않는다|지\s*않았다|지\s*못한다|이다|"
                         r"않는다|아니다)\s*\.?$")

# 문장 끝의 꾸밈 글자. `**안 함.**` 의 별표를 떼지 않으면 끝을 볼 수 없다.
TRIM = re.compile(r"[\"'\s]+$")

# 이보다 짧은 말은 문장으로 보지 않는다. `출력 없음`, `신호 아님` 처럼 값·이름표로 쓰인다.
MIN_LEN = 10


def lines_to_check(text: str, is_py: bool = False):
    """볼 줄만 골라 (줄번호, 글) 로 내놓는다.

    파이썬 파일에서는 **사람이 읽는 글만** 본다 — 독스트링 안쪽과 `#` 주석이다.
    코드 줄은 보지 않는다. `return "출력 없음"` 처럼 값으로 쓴 말이 문장으로 걸렸다.
    """
    in_code = False
    in_doc = False
    for i, raw in enumerate(text.split("\n"), 1):
        if is_py:
            line = raw.strip()
            marks = line.count(chr(34) * 3) + line.count(chr(39) * 3)
            was_doc = in_doc
            if marks % 2:
                in_doc = not in_doc
            if not (was_doc or in_doc or line.startswith("#")):
                continue
        t = raw.strip()
        if t.startswith("```"):
            in_code = not in_code
            continue
        if in_code or not t:
            continue
        if t.startswith(("|", ">", "#!")):      # 표, 인용
            continue
        if "   " in t:                          # 빈칸으로 칸을 맞춘 표 (2x2 설명 등)
            continue
        if " = " in t:                          # 범례 (`2 = 파일 없음`)
            continue
        yield i, t


# 큰따옴표로 감싼 인용. 원문을 옮긴 자리라 문체 규칙을 적용하지 않는다.
QUOTED = re.compile(chr(34) + "[^" + chr(34) + "]*" + chr(34))


def strip_quoted(t: str) -> str:
    """따옴표로 감싼 부분을 지운다. 지운 자리에 빈칸을 남겨 문장 끝이 바뀌지 않게 한다."""
    return QUOTED.sub(" ", t)


def sentences(t: str):
    """제목과 문장을 끝만 보기 좋게 쪼갠다.

    꾸밈 글자를 **먼저** 뗀다. `**안 함.**` 은 마침표 뒤에 별표가 와서, 떼지 않으면
    마침표 기준으로 쪼개지지 않는다. 실제로 그래서 `SPEC.md` 의 "안 함." 세 줄을
    놓쳤다 — 검사를 만들고도 걸리지 않아 손으로 확인하다 찾았다.
    """
    t = re.sub(r"[*_`]+", "", t)
    if t.startswith(("#", "-")):
        yield t.lstrip("#-0123456789. ").strip()
    for p in re.split(r"(?<=[.?!])\s+", t):
        p = TRIM.sub("", p.strip())
        if len(p) >= MIN_LEN:          # 짧은 말은 문장이 아니라 이름표다
            yield p


# --- 역방향 시험 -------------------------------------------------------------
# 검사가 실제로 잡는지 본다. 잡지 못하는 검사는 통과 표시만 붙는 가짜라서
# 없는 것보다 나쁘다. 실제로 이 검사는 처음에 꾸밈 글자(**) 때문에 문장을 쪼개지 못해
# SPEC.md 의 "안 함." 세 줄을 놓쳤다.
#
# 걸려야 하는 글과, **걸리지 않아야 하는 글**을 함께 넣는다. 뒤쪽이 더 중요하다 —
# 검사를 넓게 만들면 표 칸과 이름표까지 걸려서 쓸 수 없게 된다.
MUST_CATCH = [
    ("의문형 제목", "## 왜 이 순서로 하는가"),
    ("의문형 문장", "이 값이 믿을 만한 수치인가. 그것부터 본다."),
    ("의문형 과거", "그 숫자가 어디서 나왔나."),
    # 목록에 적지 않은 과거형 축약. 받침 ㅆ 규칙이 없으면 전부 빠져나간다
    ("의문형 축약 갔", "파이게임 과제에서 어디까지 갔나"),
    ("의문형 축약 렸", "그 문항을 왜 O 로 돌렸나."),
    ("의문형 축약 섰", "어느 약에서 신호가 섰나"),
    ("의문형 축약 났", "그 차이가 어디서 났나."),
]

# 옮긴 파일에서만 걸려야 하는 글. 늘인 종결이다.
MUST_CATCH_STRICT = [
    ("수 없다", "복용 판단에는 이 수치를 쓸 수 없다."),
    ("지 않는다", "인과 추론은 하지 않는다."),
    ("지 않았다", "결과를 본 뒤에 기준을 바꾸지 않았다."),
    ("하지 못한다", "같은 환자의 후속 보고를 묶지 못한다."),
    ("이다", "이것이 이 분석의 한계이다."),
    ("아니다", "발생률을 재는 자료가 아니다."),
]

MUST_PASS = [
    ("표 칸", "| 탈모 | 신호 없음 | 0.52 |"),
    ("범례", "종료코드 0 = 일치, 2 = 파일 없음"),
    ("문장 속 이름표", "급성 신손상 ROR 이 0.30(신호 없음)으로 나왔다."),
    ("짧은 값", "출력 없음"),
    ("명사 종결", "이것이 이 분석의 한계."),
    ("명사형 종결", "복용 판단에는 이 수치를 쓸 수 없음."),
    ("~는지 어미", "- 저장된 수치가 그대로 다시 계산되는지"),
    ("인용 블록", "> Adults with overweight are not eligible. Is that so?"),
    ("문장 가운데의 없다", "값이 없다는 것과 못 본다는 것은 다른 말."),
    ("따옴표 안의 원문", chr(39).join(["", "허가사항은 " + chr(34) +
     "권장 유지 용량은 2.4mg이다." + chr(34) + " 로 적는다.", ""])),
]

def selftest() -> int:
    """심은 위반을 잡고, 잡지 말아야 할 것은 그냥 두는지 본다."""
    def hits(text: str, strict: bool = False, is_py: bool = False) -> list[str]:
        found = []
        for _i, t in lines_to_check(text, is_py=is_py):
            for s in sentences(t):
                if ends_question(s):
                    found.append(f"의문형 {s[:40]}")
            if not strict:
                continue
            for s in sentences(strip_quoted(t)):
                if VERBOSE_END.search(s):
                    found.append(f"늘인 종결 {s[:40]}")
        return found

    n_catch = len(MUST_CATCH) + len(MUST_CATCH_STRICT)
    print(f"## 잡아야 하는 글 {n_catch}개")
    bad = []
    for name, text in MUST_CATCH:
        got = hits(text)
        print(f"  [{'잡힘' if got else '놓침 ***'}] {name}")
        if not got:
            bad.append(f"{name} 을 잡지 못했다")
    for name, text in MUST_CATCH_STRICT:
        got = hits(text, strict=True)
        print(f"  [{'잡힘' if got else '놓침 ***'}] 늘인 종결 {name}")
        if not got:
            bad.append(f"늘인 종결 {name} 을 잡지 못했다")
        # 옮기지 않은 파일에서는 걸리면 안 된다. 그 파일은 아직 옛 문체다
        if hits(text, strict=False):
            bad.append(f"늘인 종결 {name} 이 옮기지 않은 파일에서도 걸렸다")

    print(f"\n## 잡으면 안 되는 글 {len(MUST_PASS)}개")
    for name, text in MUST_PASS:
        got = hits(text, strict=True)
        print(f"  [{'통과' if not got else '잘못 잡음 ***'}] {name}"
              + (f" — {got}" if got else ""))
        if got:
            bad.append(f"{name} 을 잘못 잡았다")

    print(f"\n{'=' * 60}")
    if bad:
        for b in bad:
            print(f"  FAIL: {b}")
        return 1
    print(f"잡아야 할 {n_catch}개를 잡고, 잡으면 안 되는 {len(MUST_PASS)}개는 그냥 두었다")
    return 0


def main() -> int:
    if "--selftest" in sys.argv:
        return selftest()
    files = sorted({p for pat in TARGETS for p in ROOT.glob(pat)})
    bad: list[str] = []
    for p in files:
        rel = p.relative_to(ROOT).as_posix()
        text = p.read_text(encoding="utf-8")
        strict = rel in CONVERTED
        for i, t in lines_to_check(text, is_py=p.suffix == ".py"):
            for s in sentences(t):
                m = ends_question(s)
                if m:
                    bad.append(f"  FAIL: {rel}:{i} 의문형 '{m}' — {s[:70]}")
            if not strict:
                continue
            # 따옴표 안은 남의 글이다 — 허가사항·게임 문항의 원문을 그대로 옮긴 자리라
            # 고칠 수 없다. 인용 블록(>) 을 빼는 것과 같은 이유다. 문장으로 쪼개기 **전에**
            # 지운다 — 인용 안의 마침표가 문장을 끊어 따옴표 한 짝만 남기 때문이다.
            for s in sentences(strip_quoted(t)):
                m = VERBOSE_END.search(s)
                if m:
                    bad.append(f"  FAIL: {rel}:{i} 늘인 종결 "
                               f"'{m.group(1).strip()}' — {s[:70]}")

    seen, out = set(), []
    for b in bad:
        if b not in seen:
            seen.add(b)
            out.append(b)

    print(f"## 문체 검사 — 파일 {len(files)}개")
    print("   의문형 종결은 전부, 늘인 종결은 옮긴 파일만 본다. 표·범례·인용·코드는 보지 않는다.")
    rels = {p.relative_to(ROOT).as_posix() for p in files}
    # 목록에 적어 두고 파일 이름이 바뀌면 그 파일은 아무 검사도 받지 않는다. 그 상태를
    # 통과로 두지 않는다.
    missing = [c for c in CONVERTED if c not in rels]
    if missing:
        print()
        print(f"  FAIL: CONVERTED 에 적힌 파일이 없다 — {missing}")
        return 1
    print(f"   옮긴 파일 {len(CONVERTED)}개: {', '.join(CONVERTED)}")
    print(f"   아직 옛 문체인 파일 {len(rels) - len(CONVERTED)}개")
    if out:
        print()
        for line in out:
            print(line)
        print(f"\n{'=' * 60}\n걸린 줄 {len(out)}개")
        return 1
    print(f"\n{'=' * 60}\n걸린 줄 없다")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
