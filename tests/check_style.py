"""문서와 주석의 문체를 기계가 봅니다.

    python tests/check_style.py              문서와 주석을 검사합니다
    python tests/check_style.py --selftest   이 검사가 실제로 잡는지 봅니다

이 저장소의 한국어 문장 규칙은 세 가지입니다.

    1. **의문형을 쓰지 않습니다.** 모든 파일에 적용합니다. 제목도 본문도 "~는가 / ~인가 /
       ~았나 / ~을까" 로 끝내지 않고 명사구나 평서형으로 씁니다.
    2. **메모처럼 토막 낸 명사 종결을 쓰지 않습니다.** "~할 수 없음.", "~하지 않음.",
       "~한 것." 처럼 끝내지 않습니다. 아래 CONVERTED 에 적은 파일에만 적용합니다.
    3. **문장을 합니다체로 끝냅니다.** "~합니다", "~입니다", "~했습니다" 로 끝내고
       "~한다", "~이다", "~했다" 로 끝내지 않습니다. 2번과 같은 파일에만 적용합니다.

**문체 기준을 세 번 뒤집은 자리입니다.** 명사형 금지 → 명사형 강제(2026-12-07) →
서술형(2026-12-15) → 합니다체(2026-12-17) 로 왔고, 이번으로 닫습니다. 읽는 사람이 보고서로
읽을 수 있는 쪽을 고른 것이고, 규칙이 바뀔 때마다 검사도 같이 바꿔 왔습니다. 검사만 남아
옛 기준을 지키는 상태를 만들지 않으려는 것입니다.

손으로 grep 합니다 보니 계속 새 문서에서 되살아났습니다. 규칙을 글로만 적어 두면 지켜지지
않아서 검사로 만들었습니다. 다른 검사와 같은 자리에서 돕니다.

**일부러 보지 않는 것**

    표의 칸과 범례    `| 없음 |`, `2 = 파일 없음` 처럼 값으로 쓰인 짧은 말. 문장이 아닙니다.
    문장 속 이름표     "(신호 없음)으로 나왔다" 의 그 말. 문장을 끝내는 자리가 아닙니다.
    짧은 말            열 글자보다 짧으면 문장이 아니라 값입니다 (`출력 없음`, `신호 아님`).
    빈칸으로 맞춘 표   빈칸 셋이 이어지는 줄. 2x2 설명처럼 칸을 맞춘 글입니다.
    파이썬 코드 줄     독스트링과 `#` 주석만 봅니다. 변수와 문자열 값은 글이 아닙니다.
    인용 블록         `>` 로 시작하는 줄. 남의 글이라 고칠 대상이 아닙니다.
    코드 블록         ``` 안쪽.
    `~는지`           "맞는지 본다" 의 그 어미입니다. 의문형이 아니라 명사절이라서 뺐습니다.
                      이것을 넣으면 검사 목록 제목이 전부 걸립니다.
    마침표 없는 줄     제목과 항목 이름표입니다. 명사구로 두는 자리라 2번 규칙에서 뺍니다.
                      2번은 **마침표로 끝난 문장만** 봅니다.

종료코드 0 = 문제 없음, 1 = 걸린 줄이 있습니다.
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

# 새 문체로 옮긴 파일. 여기 적힌 파일만 2번 규칙(설명을 늘이는 종결 금지)을 받습니다.
# 옮기지 않은 파일에 규칙을 걸면 수백 줄이 한꺼번에 걸려 검사를 꺼 두게 됩니다 —
# 그래서 파일을 하나씩 옮기고 이 목록에 더합니다.
CONVERTED = ["README.md",
             "SPEC.md", "SPEC_게임.md", "SPEC_대조.md", "SPEC_문항.md",
             "SPEC_민감도.md", "SPEC_변화.md",
             "docs/설계.md", "docs/반론.md", "docs/대조.md", "docs/변화.md",
             "docs/데이터점검.md", "docs/이야기.md", "docs/트러블슈팅.md",
             "docs/시각화보고서.md", "docs/WeGoRush_기획요약.md",
             "docs/게임내용.md", "docs/게임근거.md",
             # docs/퀴즈문항.md 는 넣지 않습니다. make_quiz_items.py 가 만드는 파일이고,
             # 문항 본문이 게임의 문장 그대로라 고치면 출처와 어긋납니다. 내가 쓴
             # 해설(teaches)만 quiz_config.py 에서 새 문체로 적습니다.
             "docs/출처대조.md", "DECISIONS.md"]

# 파이썬의 독스트링과 `#` 주석도 같은 규칙을 받습니다. 목록으로 적지 않고 확장자로 가릅니다.
#
# `src/config.py` 만 뺍니다. `fetch_counts._config_fingerprint()` 가 **이 파일의 바이트를
# 통째로 sha256** 해서 수집 결과에 적어 둡니다. 주석 한 글자만 고쳐도 지문이 달라져
# 커밋된 `results/` 전체와 어긋나고, 맞추려면 openFDA 재수집이 필요합니다. 문체보다
# 출처 기록이 먼저라서 이 파일은 옛 문체로 둡니다.
STRICT_PY_SKIP = {"src/config.py"}


def is_strict(rel: str) -> bool:
    if rel in STRICT_PY_SKIP:
        return False
    return rel in CONVERTED or rel.endswith(".py")

# 문장·제목 끝의 의문 어미. `~는지` 는 넣지 않습니다 (위 docstring 참조).
Q_END = re.compile(r"(는가|은가|인가|았나|었나|였나|왔나|웠나|했나|겠나|하나|되나|"
                   r"일까|을까|느냐|거냐|나요|까요)"
                   r"\s*[.?!]?\s*$")

# 위 목록은 낱말을 하나씩 적는 방식이라 **적지 않은 꼴을 놓칩니다.** 실제로 이 저장소에서
# (어디까지 + 과거형 축약) 가 통과했습니다. 았/었/였/왔/웠 는 적었는데 갔·봤·섰·났 은
# 적지 않았기 때문입니다.
# 낱말을 늘리는 대신 **받침이 ㅆ 인 음절 + '나'** 를 통째로 봅니다. 과거형 축약은 모두
# 종성 ㅆ 이라 이 한 줄이 그 꼴 전부를 덮습니다.
_SS_NA = re.compile(r"([가-힣])나\s*[.?!]?\s*$")


def ends_question(text: str):
    """의문형 어미를 돌려줍니다. 아니면 None 입니다.

    목록에 적은 꼴을 먼저 보고, 적지 않은 과거형 축약은 **받침으로** 잡습니다.
    """
    m = Q_END.search(text)
    if m:
        return m.group(1)
    m = _SS_NA.search(text)
    if not m:
        return None
    c = ord(m.group(1)) - 0xAC00
    return m.group(1) + "나" if 0 <= c < 11172 and (c % 28) == 20 else None

# 메모처럼 토막 낸 명사 종결. **마침표로 끝난 문장만** 봅니다. 옮긴 파일에만 적용합니다.
#   "쓸 수 없음." → "쓸 수 없다." / "안 함." → "하지 않는다." / "~의 뜻." → "~의 뜻이다."
# 마침표를 걸어 두는 것이 이 규칙의 범위를 정합니다. 마침표가 없으면 제목이나 항목
# 이름표이고, 그 자리의 명사구는 고칠 대상이 아닙니다. 문장 가운데의 "없음에도" 같은
# 말도 끝이 아니라서 걸리지 않습니다.
NOUN_END = re.compile(r"(없음|있음|아님|않음|못함|이었음|였음|함|됨|임|음|뿐|것|까지)"
                      r"\s*\.$")

B_BATCHIM = 17   # ㅂ


def batchim(ch: str) -> int:
    """글자의 받침 번호를 돌려줍니다. 한글이 아니면 -1 입니다."""
    c = ord(ch) - 0xAC00
    return c % 28 if 0 <= c < 11172 else -1


# 3번 규칙. 합니다체는 **ㅂ 받침 + '니다'** 입니다 (합니다·입니다·했습니다). 그 꼴이 아닌
# `~입니다.` 는 합니다체라서 걸립니다. 2번과 같이 **마침표로 끝난 문장만** 봅니다. 마침표가
# 없으면 제목이나 항목 이름표이고, 그 자리는 고칠 대상이 아닙니다.
#
# 마침표 **앞의 딸림말**도 넘겨다 봅니다. "신호가 선다(2.60)." 처럼 괄호나 대괄호가
# 끼면 끝을 보지 못해 합니다체가 그대로 남습니다. 실제로 이 꼴 48곳이 빠져나갔습니다.
_BRACKET = r"(?:\([^)]*\)|\[[^\]]*\]|「[^」]*」|『[^』]*』)"
PLAIN_END = re.compile(r"([가-힣])다\s*(?:" + _BRACKET + r"\s*)?\.$")


def ends_plain(text: str):
    """한다체 종결이면 그 꼴을 돌려줍니다. 합니다체면 None 입니다."""
    m = PLAIN_END.search(text)
    if not m:
        return None
    i = m.start(1)
    if m.group(1) == "니" and i > 0 and batchim(text[i - 1]) == B_BATCHIM:
        return None
    return m.group(1) + "다"


# 문단 앞머리의 이름표입니다. 굵게 감싼 짧은 명사구(보기: 상황, 정한 것)가 문단을 엽니다.
# `DECISIONS.md` 는 상황 / 정한 것 / 그래서 달라진 것 / 한계 를 한 묶음으로 쓰고,
# `docs/반론.md` 는 반론 / 맞는 부분 / 그래서 한 것 / 그래도 남는 것 을 씁니다. 제목과 같은
# 자리라서 2번 규칙에서 뺍니다. **열네 글자까지만** 이름표로 봅니다. 그보다 길면 이름표가
# 아니라 문장이고, 굵게 감싸서 규칙을 피하는 샛길이 됩니다. 역방향 시험이 그 샛길을 막습니다.
LABEL_HEAD = re.compile(r"^(\s*(?:-\s*|\d+\.\s*)?)\*\*[^*]{1,14}\.\*\*")


def strip_label(t: str) -> str:
    """문단 앞머리의 이름표를 떼어 낸다. 의문형 검사(1번)는 떼기 전 글을 본다."""
    m = LABEL_HEAD.match(t)
    return t[m.end():] if m else t


# 문장 끝의 꾸밈 글자. `**안 함.**` 의 별표를 떼지 않으면 끝을 볼 수 없습니다.
TRIM = re.compile(r"[\"'\s]+$")

# 이보다 짧은 말은 문장으로 보지 않습니다. `출력 없음`, `신호 아님` 처럼 값·이름표로 쓰입니다.
MIN_LEN = 10


def lines_to_check(text: str, is_py: bool = False):
    """볼 줄만 골라 (줄번호, 글) 로 내놓습니다.

    파이썬 파일에서는 **사람이 읽는 글만** 봅니다. 독스트링 안쪽과 `#` 주석입니다.
    코드 줄은 보지 않습니다. `return "출력 없음"` 처럼 값으로 쓴 말이 문장으로 걸렸습니다.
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


# 큰따옴표로 감싼 인용. 원문을 옮긴 자리라 문체 규칙을 적용하지 않습니다.
QUOTED = re.compile(chr(34) + "[^" + chr(34) + "]*" + chr(34))


def strip_quoted(t: str) -> str:
    """따옴표로 감싼 부분을 지운다. 지운 자리에 빈칸을 남겨 문장 끝이 바뀌지 않게 한다."""
    return QUOTED.sub(" ", t)


def sentences(t: str):
    """제목과 문장을 끝만 보기 좋게 쪼갭니다.

    꾸밈 글자를 **먼저** 뗍니다. `**안 함.**` 은 마침표 뒤에 별표가 와서, 떼지 않으면
    마침표 기준으로 쪼개지지 않습니다. 실제로 그래서 `SPEC.md` 의 "안 함." 세 줄을
    놓쳤습니다. 검사를 만들고도 걸리지 않아 손으로 확인하다 찾았습니다.
    """
    t = re.sub(r"[*_`]+", "", t)
    if t.startswith(("#", "-")):
        yield t.lstrip("#-0123456789. ").strip()
    for p in re.split(r"(?<=[.?!])\s+", t):
        p = TRIM.sub("", p.strip())
        if len(p) >= MIN_LEN:          # 짧은 말은 문장이 아니라 이름표다
            yield p


# --- 역방향 시험 -------------------------------------------------------------
# 검사가 실제로 잡는지 봅니다. 잡지 못하는 검사는 통과 표시만 붙는 가짜라서
# 없는 것보다 나쁩니다. 실제로 이 검사는 처음에 꾸밈 글자(**) 때문에 문장을 쪼개지 못해
# SPEC.md 의 "안 함." 세 줄을 놓쳤습니다.
#
# 걸려야 하는 글과, **걸리지 않아야 하는 글**을 함께 넣습니다. 뒤쪽이 더 중요합니다 —
# 검사를 넓게 만들면 표 칸과 이름표까지 걸려서 쓸 수 없게 됩니다.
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

# 옮긴 파일에서만 걸려야 하는 글. 메모처럼 토막 낸 명사 종결입니다.
MUST_CATCH_STRICT = [
    ("수 없음", "복용 판단에는 이 수치를 쓸 수 없음."),
    ("하지 않음", "인과 추론은 하지 않음."),
    ("바꾸지 않았음", "결과를 본 뒤에 기준을 바꾸지 않았음."),
    ("묶지 못함", "같은 환자의 후속 보고를 묶지 못함."),
    ("~임", "이것이 이 분석의 한계임."),
    ("아님", "발생률을 재는 자료가 아님."),
    ("~한 것", "문항 하나를 확인하다 범위가 커진 것."),
    # 이름표 예외가 샛길이 되지 않는지 봅니다. 열네 글자를 넘으면 굵게 감싸도 걸립니다
    ("긴 문장을 굵게 감싼 꼴", "**복용 판단에는 이 수치를 쓸 수 없음.**"),
    # 3번 규칙. 합니다체 종결은 꼴마다 받침이 달라서 대표 꼴을 모두 넣습니다
    ("한다체 현재", "이 분석은 인과를 말하지 않는다."),
    ("한다체 과거", "결과를 본 뒤에 기준을 바꾸지 않았다."),
    ("한다체 계사", "이것이 이 분석의 한계이다."),
    ("한다체 부정", "복용 판단에는 이 수치를 쓸 수 없다."),
    ("한다체 ㄴ받침", "신고 건수를 약마다 따로 센다."),
    # '아니다' 는 '니다' 로 끝나지만 앞 글자에 ㅂ 받침이 없어서 합니다체가 아닙니다
    ("한다체 아니다", "이 값은 발생률이 아니다."),
    ("한다체를 굵게 감싼 꼴", "**결과를 본 뒤에 기준을 바꾸지 않았다.**"),
    # 마침표 앞의 딸림말이 샛길이 되지 않는지 봅니다
    ("딸림말이 붙은 한다체", "오남용 주장은 세마글루타이드에서만 신호가 선다(2.60)."),
    ("대괄호가 붙은 한다체", "같은 환경에서 두 번 돌리면 바이트가 같다 [src/check_rerun.py]."),
]

MUST_PASS = [
    ("표 칸", "| 탈모 | 신호 없음 | 0.52 |"),
    ("범례", "종료코드 0 = 일치, 2 = 파일 없음"),
    ("문장 속 이름표", "급성 신손상 ROR 이 0.30(신호 없음)으로 나왔습니다."),
    ("짧은 값", "출력 없음"),
    ("합니다체 종결", "이것이 이 분석의 한계입니다."),
    ("합니다체 부정", "복용 판단에는 이 수치를 쓸 수 없습니다."),
    ("합니다체 과거", "결과를 본 뒤에 기준을 바꾸지 않았습니다."),
    ("합니다체 ㅂ받침 어간", "신고 건수를 약마다 따로 셉니다."),
    ("제목의 명사구", "## 탈모가 한국 허가사항에 기재된 것"),
    ("제목의 한다체", "## 신고 건수를 약마다 따로 센다"),
    ("항목 이름표", "- 신고 건수와 데이터베이스 갱신일을 적은 표"),
    ("문단 앞머리 이름표", "**그래서 달라진 것.** 기준이 사람의 기억이 아니라 파일입니다."),
    ("문장 가운데의 없음", "값이 없음에도 그대로 쓴 자리를 따로 적었습니다."),
    ("~는지 어미", "- 저장된 수치가 그대로 다시 계산되는지"),
    ("인용 블록", "> Adults with overweight are not eligible. Is that so?"),
    ("문장 가운데의 없다", "값이 없다는 것과 못 본다는 것은 다른 말."),
    ("따옴표 안의 원문", chr(39).join(["", "허가사항은 " + chr(34) +
     "권장 유지 용량은 2.4mg이다." + chr(34) + " 로 적습니다.", ""])),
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
            for s in sentences(strip_label(strip_quoted(t))):
                if NOUN_END.search(s):
                    found.append(f"명사 종결 {s[:40]}")
                if ends_plain(s):
                    found.append(f"한다체 종결 {s[:40]}")
        return found

    n_catch = len(MUST_CATCH) + len(MUST_CATCH_STRICT)
    print(f"## 잡아야 하는 글 {n_catch}개")
    bad = []
    for name, text in MUST_CATCH:
        got = hits(text)
        print(f"  [{'잡힘' if got else '놓침 ***'}] {name}")
        if not got:
            bad.append(f"{name} 을 잡지 못했습니다")
    for name, text in MUST_CATCH_STRICT:
        got = hits(text, strict=True)
        print(f"  [{'잡힘' if got else '놓침 ***'}] {name}")
        if not got:
            bad.append(f"{name} 을 잡지 못했습니다")
        # 옮기지 않은 파일에서는 걸리면 안 됩니다. 그 파일은 아직 옛 문체다
        if hits(text, strict=False):
            bad.append(f"{name} 이 옮기지 않은 파일에서도 걸렸습니다")

    print(f"\n## 잡으면 안 되는 글 {len(MUST_PASS)}개")
    for name, text in MUST_PASS:
        got = hits(text, strict=True)
        print(f"  [{'통과' if not got else '잘못 잡음 ***'}] {name}"
              + (f" — {got}" if got else ""))
        if got:
            bad.append(f"{name} 을 잘못 잡았습니다")

    print(f"\n{'=' * 60}")
    if bad:
        for b in bad:
            print(f"  FAIL: {b}")
        return 1
    print(f"잡아야 할 {n_catch}개를 잡고, 잡으면 안 되는 {len(MUST_PASS)}개는 그냥 두었습니다")
    return 0


def main() -> int:
    if "--selftest" in sys.argv:
        return selftest()
    files = sorted({p for pat in TARGETS for p in ROOT.glob(pat)})
    bad: list[str] = []
    for p in files:
        rel = p.relative_to(ROOT).as_posix()
        text = p.read_text(encoding="utf-8")
        strict = is_strict(rel)
        for i, t in lines_to_check(text, is_py=p.suffix == ".py"):
            for s in sentences(t):
                m = ends_question(s)
                if m:
                    bad.append(f"  FAIL: {rel}:{i} 의문형 '{m}' — {s[:70]}")
            if not strict:
                continue
            # 따옴표 안은 남의 글이다 — 허가사항·게임 문항의 원문을 그대로 옮긴 자리라
            # 고칠 수 없습니다. 인용 블록(>) 을 빼는 것과 같은 이유입니다. 문장으로 쪼개기 **전에**
            # 지웁니다. 인용 안의 마침표가 문장을 끊어 따옴표 한 짝만 남기 때문입니다.
            for s in sentences(strip_label(strip_quoted(t))):
                m = NOUN_END.search(s)
                if m:
                    bad.append(f"  FAIL: {rel}:{i} 명사 종결 "
                               f"'{m.group(1).strip()}' — {s[:70]}")
                p = ends_plain(s)
                if p:
                    bad.append(f"  FAIL: {rel}:{i} 한다체 종결 '{p}' — {s[:70]}")

    seen, out = set(), []
    for b in bad:
        if b not in seen:
            seen.add(b)
            out.append(b)

    print(f"## 문체 검사 — 파일 {len(files)}개")
    print("   의문형 종결은 전부, 명사·한다체 종결은 옮긴 문서와 파이썬만 봅니다."
          " 표·범례·인용·코드와 마침표 없는 제목은 보지 않는다.")
    rels = {p.relative_to(ROOT).as_posix() for p in files}
    # 목록에 적어 두고 파일 이름이 바뀌면 그 파일은 아무 검사도 받지 않습니다. 그 상태를
    # 통과로 두지 않습니다.
    missing = [c for c in CONVERTED if c not in rels]
    if missing:
        print()
        print(f"  FAIL: CONVERTED 에 적힌 파일이 없습니다 — {missing}")
        return 1
    print(f"   옮긴 파일 {len(CONVERTED)}개: {', '.join(CONVERTED)}")
    print(f"   아직 옛 문체인 파일 {len(rels) - len(CONVERTED)}개")
    if out:
        print()
        for line in out:
            print(line)
        print(f"\n{'=' * 60}\n걸린 줄 {len(out)}개")
        return 1
    print(f"\n{'=' * 60}\n걸린 줄 없습니다")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
