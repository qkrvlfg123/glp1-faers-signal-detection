"""민감도 분석 점검의 역방향 시험 — `verify_sensitivity.py` 가 실제로 잡는지 봅니다.

    python tests/selftest_sensitivity_mutations.py

민감도 분석에서 가장 하기 쉬운 거짓말은 **좋은 결과만 적는 것**입니다. 탈모가 버텼다고
쓰고 음성 대조가 깨진 것은 안 쓰는 식입니다. 그래서 '숨기는 꼴' 을 여러 개 만들어 봅니다.
"""
from __future__ import annotations

import json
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
COPY = ["src", "results", "docs", "figures", "SPEC_변화.md", "README.md"]
RUNNER = "src/verify_sensitivity.py"
SENS = "results/sensitivity_bulk.json"
DOC = "docs/변화.md"
RM = "README.md"
SPEC = "SPEC_변화.md"

FAILURE_MARKERS = ("FAIL:", "[불일치]", "[미달]")


def reported_failure(text: str) -> bool:
    return any(m in text for m in FAILURE_MARKERS)


def patch_json(tmp: Path, rel: str, fn) -> None:
    p = tmp / rel
    obj = json.loads(p.read_text(encoding="utf-8"))
    fn(obj)
    p.write_text(json.dumps(obj, ensure_ascii=False, indent=1, sort_keys=True) + "\n",
                 encoding="utf-8", newline="\n")


def patch_text(tmp: Path, rel: str, old: str, new: str) -> None:
    p = tmp / rel
    s = p.read_text(encoding="utf-8")
    n = s.count(old)
    assert n == 1, f"{rel}: 바꿀 대상이 1개가 아니다 ({n}개): {old[:40]}"
    p.write_text(s.replace(old, new), encoding="utf-8", newline="\n")


# ------------------------------------------------------------------- 규칙

def s_rule_changed_after(tmp):
    """계산한 뒤에 기준을 바꾼 꼴. SPEC 에 적힌 값과 갈린다."""
    patch_json(tmp, SENS, lambda o: o["rule"].update({"day_share": 0.30}))


def s_rule_not_in_spec(tmp):
    """SPEC 에서 기준을 지운 꼴. 그러면 '먼저 정했다' 는 말을 받칠 것이 없다."""
    patch_text(tmp, SPEC, "**10% 이상**을 차지하는 **날**을 뺍니다",
               "눈에 띄는 날을 뺀다")


def s_applied_to_one_drug(tmp):
    """한 약에서만 뺐다고 적은 꼴. 2x2 가 같은 시간 범위 위에 있지 않게 된다."""
    patch_json(tmp, SENS, lambda o: o["rule"].update(
        {"applied_to": "세마글루타이드 질의에만"}))


# ----------------------------------------------------------------- 뺀 날

def s_ordinary_day_removed(tmp):
    """10% 에 못 미치는 평범한 날까지 뺀 꼴."""
    def fn(o):
        o["excluded_days"].append({"date": "20260213", "drug": "liraglutide",
                                   "count": 8, "month": "202602",
                                   "share_of_month": 0.0152})
    patch_json(tmp, SENS, fn)


def s_day_outside_flagged_month(tmp):
    """걸리지도 않은 달의 날을 뺀 꼴."""
    def fn(o):
        o["excluded_days"].append({"date": "20260715", "drug": "semaglutide",
                                   "count": 900, "month": "202607",
                                   "share_of_month": 0.25})
    patch_json(tmp, SENS, fn)


# ----------------------------------------------------------------- 계산

def s_ror_doctored(tmp):
    """칸 수는 그대로 두고 ROR 만 고친 꼴. 다시 계산하면 드러난다."""
    def fn(o):
        for r in o["rows"]:
            if r["drug"] == "semaglutide" and r["outcome"] == "alopecia":
                r["ror"] = 2.40
    patch_json(tmp, SENS, fn)


def s_before_value_faked(tmp):
    """'빼기 전' 값을 유리하게 바꾼 꼴. signals.csv 와 갈린다."""
    def fn(o):
        for r in o["rows"]:
            if r["drug"] == "semaglutide" and r["outcome"] == "alopecia":
                r["ror_before"] = 0.70
    patch_json(tmp, SENS, fn)


def s_exclusion_did_nothing(tmp):
    """분모가 1단계와 같은 꼴. 제외가 먹지 않았다는 뜻이다."""
    def fn(o):
        for t in o["drug_totals"]:
            t[2] = t[1]
    patch_json(tmp, SENS, fn)


def s_drop_spread_evenly(tmp):
    """모든 약이 고르게 줄어든 꼴. 그러면 '덩어리가 한 약에 있었다' 가 거짓이 된다."""
    def fn(o):
        for t in o["drug_totals"]:
            t[2] = int(t[1] * 0.83)
    patch_json(tmp, SENS, fn)


def s_pair_missing(tmp):
    """결과 쌍 하나를 통째로 뺀 꼴."""
    def fn(o):
        o["rows"] = [r for r in o["rows"]
                     if not (r["drug"] == "dulaglutide" and r["outcome"] == "alopecia")]
    patch_json(tmp, SENS, fn)


# --------------------------------------------------- 숨기는 꼴 (이 시험의 요점)

def s_control_break_hidden_in_doc(tmp):
    """음성 대조가 깨진 절을 **통째로** 문서에서 지운 꼴.
    탈모가 버텼다는 이야기만 남습니다 - 민감도 분석에서 가장 하기 쉬운 거짓말입니다."""
    p = tmp / DOC
    s = p.read_text(encoding="utf-8")
    i, j = s.index("### 4.4 그런데 음성 대조가 깨졌다"), s.index("### 4.5 ")
    p.write_text(s[:i] + s[j:], encoding="utf-8", newline="\n")


def s_controls_claimed_clean(tmp):
    """깨졌는데 '음성 대조가 모두 음성으로 남았다' 고 적은 꼴."""
    patch_text(tmp, DOC, "### 4.4 그런데 음성 대조가 깨졌다",
               "### 4.4 음성 대조가 모두 음성으로 남았다")


def s_control_break_hidden_in_readme(tmp):
    """README 한계에서 깨진 값을 지운 꼴."""
    patch_text(tmp, RM, "1.04 에서 1.20 으로 올라 음성에서", "거의 움직이지 않아 그대로")


def s_order_claim_flipped(tmp):
    """순위가 그대로인데 바뀌었다고 적은 꼴. 반대 방향도 막아야 한다."""
    patch_text(tmp, DOC, "### 4.3 탈모 순위는 그대로다",
               "### 4.3 탈모 순위가 바뀌었다")


def s_figure_missing(tmp):
    """그림을 지운 꼴."""
    (tmp / "figures" / "fig16_sensitivity.png").unlink()


def s_worst_break_hidden(tmp):
    """가장 높이 깨진 리라글루타이드 1.24 만 한계에서 지운 꼴."""
    patch_text(tmp, RM, "리라글루타이드로 1.22 에서 1.24 가", "리라글루타이드로도 값이")


CASES = [
    ("가장 높이 깨진 값만 한계에서 지움", s_worst_break_hidden, "숨김"),
    ("계산 뒤에 기준을 바꿈", s_rule_changed_after, "규칙"),
    ("SPEC 에서 기준을 지움", s_rule_not_in_spec, "규칙"),
    ("한 약에만 적용했다고 적음", s_applied_to_one_drug, "규칙"),
    ("10% 미만인 평범한 날을 뺌", s_ordinary_day_removed, "뺀 날"),
    ("걸리지 않은 달의 날을 뺌", s_day_outside_flagged_month, "뺀 날"),
    ("칸 수는 그대로 두고 ROR 만 고침", s_ror_doctored, "계산"),
    ("'빼기 전' 값을 바꿈", s_before_value_faked, "계산"),
    ("분모가 줄지 않음", s_exclusion_did_nothing, "계산"),
    ("모든 약이 고르게 줄어듦", s_drop_spread_evenly, "계산"),
    ("결과 쌍 하나를 뺌", s_pair_missing, "계산"),
    ("깨진 음성 대조 절을 통째로 지움", s_control_break_hidden_in_doc, "숨김"),
    ("음성 대조가 모두 남았다고 적음", s_controls_claimed_clean, "숨김"),
    ("깨진 값을 README 한계에서 지움", s_control_break_hidden_in_readme, "숨김"),
    ("순위가 바뀌었다고 거꾸로 적음", s_order_claim_flipped, "숨김"),
    ("그림을 지움", s_figure_missing, "숨김"),
]


def run(tmp: Path) -> tuple[int, str]:
    r = subprocess.run([sys.executable, RUNNER], cwd=tmp, capture_output=True,
                       text=True, encoding="utf-8", errors="replace")
    return r.returncode, (r.stdout or "") + (r.stderr or "")


def main() -> int:
    print("## 민감도 분석 점검의 역방향 시험")
    print(f"   {len(CASES)}가지로 어긋나게 만들고, 점검이 잡는지 본다.")
    print()
    with tempfile.TemporaryDirectory() as td:
        base = Path(td) / "base"
        base.mkdir()
        for item in COPY:
            src = ROOT / item
            if not src.exists():
                continue
            if src.is_dir():
                shutil.copytree(src, base / item,
                                ignore=shutil.ignore_patterns("__pycache__"))
            else:
                shutil.copy2(src, base / item)
        code, out = run(base)
        if code != 0 or reported_failure(out):
            print("[실패] 손대지 않은 사본에서 이미 어긋난다.")
            print(out[-1500:])
            return 1
        print("   손대지 않은 사본: 통과")
        print()

        caught = 0
        for i, (name, fn, group) in enumerate(CASES, 1):
            work = Path(td) / f"case{i}"
            shutil.copytree(base, work)
            try:
                fn(work)
            except AssertionError as e:
                print(f"  {i:>3}. [준비실패] ({group}) {name} — {e}")
                continue
            code, out = run(work)
            hit = code != 0 or reported_failure(out)
            caught += hit
            print(f"  {i:>3}. [{'잡힘' if hit else '놓침'}] ({group}) {name}")
            shutil.rmtree(work)

    print()
    print(f"잡힘 {caught} / {len(CASES)}")
    print()
    print("이 시험이 덮지 않는 범위:")
    print("  - 빼기 전과 뺀 뒤 중 무엇이 맞는지 (이 자료로 고르지 못한다)")
    print("  - 대량 제출의 원인 (자료 안에 없다)")
    print("  - 10% 라는 기준이 옳은지 (먼저 정했다는 것만 본다)")
    return 0 if caught == len(CASES) else 1


if __name__ == "__main__":
    raise SystemExit(main())
