"""문서와 주석의 문체를 기계가 본다.

    python tests/check_style.py              문서와 주석을 검사한다
    python tests/check_style.py --selftest   이 검사가 실제로 잡는지 본다

이 저장소의 한국어 문장 규칙은 두 가지다.

    1. **의문형을 쓰지 않는다.** 제목도 본문도 "~는가 / ~인가 / ~았나 / ~을까" 로 끝내지 않고
       평서형이나 명사구로 쓴다. "왜 하는가" 가 아니라 "하는 이유" 로 쓴다.
    2. **용언의 명사형으로 문장을 끝내지 않는다.** "확인 안 함." "차이 없음." 처럼 끝내지 않고
       "확인하지 않는다." "차이가 없다." 로 쓴다. 순수 명사·명사구 종결("…의 한계.", "…의
       보고서.")은 괜찮다.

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

# 용언의 명사형 종결. **문장 끝만** 본다.
# 앞에 빈칸이나 줄 시작이 와야 해서 `게임.md` 의 '임' 이나 `결함.` 의 '함' 같은 순수 명사는
# 걸리지 않고, 문장 끝이어야 해서 "(신호 없음)으로 나왔다" 처럼 **이름표로 쓰인 말**도
# 걸리지 않는다. 처음에는 끝을 보지 않아 이름표가 전부 걸렸다.
NOMINAL_END = re.compile(r"(?:^|[\s(\[])(안\s*함|하지\s*않음|못함|없음|있음|아님|같음|했음|"
                         r"되었음|이었음|필요함|가능함|해당함)\s*\.?$")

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
    ("용언 명사형", "- **인과 추론 안 함.** 뒤에 설명이 붙는다."),
    ("용언 명사형 2", "세 지표를 함께 보았고 신호는 없음."),
    ("용언 명사형 3", "같은 환자의 후속 보고를 묶지 못함."),
    # 목록에 적지 않은 과거형 축약. 받침 ㅆ 규칙이 없으면 전부 빠져나간다
    ("의문형 축약 갔", "파이게임 과제에서 어디까지 갔나"),
    ("의문형 축약 렸", "그 문항을 왜 O 로 돌렸나."),
    ("의문형 축약 섰", "어느 약에서 신호가 섰나"),
    ("의문형 축약 났", "그 차이가 어디서 났나."),
]

MUST_PASS = [
    ("표 칸", "| 탈모 | 신호 없음 | 0.52 |"),
    ("범례", "종료코드 0 = 일치, 2 = 파일 없음"),
    ("문장 속 이름표", "급성 신손상 ROR 이 0.30(신호 없음)으로 나왔다."),
    ("짧은 값", "출력 없음"),
    ("명사 종결", "이것이 이 분석의 한계."),
    ("~는지 어미", "- 저장된 수치가 그대로 다시 계산되는지"),
    ("인용 블록", "> Adults with overweight are not eligible. Is that so?"),
    ("평서형", "인과 추론을 하지 않는다. 발생률도 계산하지 않는다."),
]


def selftest() -> int:
    """심은 위반을 잡고, 잡지 말아야 할 것은 그냥 두는지 본다."""
    def hits(text: str, is_py: bool = False) -> list[str]:
        found = []
        for _i, t in lines_to_check(text, is_py=is_py):
            for s in sentences(t):
                if ends_question(s):
                    found.append(f"의문형 {s[:40]}")
                if NOMINAL_END.search(s):
                    found.append(f"명사형 {s[:40]}")
        return found

    print(f"## 잡아야 하는 글 {len(MUST_CATCH)}개")
    bad = []
    for name, text in MUST_CATCH:
        got = hits(text)
        print(f"  [{'잡힘' if got else '놓침 ***'}] {name}")
        if not got:
            bad.append(f"{name} 을 잡지 못했다")

    print(f"\n## 잡으면 안 되는 글 {len(MUST_PASS)}개")
    for name, text in MUST_PASS:
        got = hits(text)
        print(f"  [{'통과' if not got else '잘못 잡음 ***'}] {name}"
              + (f" — {got}" if got else ""))
        if got:
            bad.append(f"{name} 을 잘못 잡았다")

    print(f"\n{'=' * 60}")
    if bad:
        for b in bad:
            print(f"  FAIL: {b}")
        return 1
    print(f"잡아야 할 {len(MUST_CATCH)}개를 잡고, 잡으면 안 되는 {len(MUST_PASS)}개는 그냥 두었다")
    return 0


def main() -> int:
    if "--selftest" in sys.argv:
        return selftest()
    files = sorted({p for pat in TARGETS for p in ROOT.glob(pat)})
    bad: list[str] = []
    for p in files:
        rel = p.relative_to(ROOT).as_posix()
        text = p.read_text(encoding="utf-8")
        for i, t in lines_to_check(text, is_py=p.suffix == ".py"):
            for s in sentences(t):
                m = ends_question(s)
                if m:
                    bad.append(f"  FAIL: {rel}:{i} 의문형 '{m}' — {s[:70]}")
                m = NOMINAL_END.search(s)
                if m:
                    bad.append(f"  FAIL: {rel}:{i} 용언 명사형 "
                               f"'{m.group(1).strip()}' — {s[:70]}")

    seen, out = set(), []
    for b in bad:
        if b not in seen:
            seen.add(b)
            out.append(b)

    print(f"## 문체 검사 — 파일 {len(files)}개")
    print("   의문형 종결, 용언 명사형 종결을 본다. 표·범례·인용·코드는 보지 않는다.")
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
