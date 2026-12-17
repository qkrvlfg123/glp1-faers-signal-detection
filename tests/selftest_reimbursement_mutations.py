"""한국 출처 점검의 역방향 시험 — `verify_reimbursement.py` 가 실제로 잡는지 봅니다.

    python tests/selftest_reimbursement_mutations.py

여기서 가장 하기 쉬운 거짓말은 **2차 자료를 1차로 올려 적는 것**입니다. 원자료를 받지
못했다는 말을 지우면 글이 훨씬 단단해 보입니다. 그래서 '올려 적는 꼴' 과 '숨기는 꼴' 을
따로 묶어 만들어 봅니다.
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
COPY = ["src", "data", "results", "docs", "figures", "SPEC_변화.md", "README.md"]
RUNNER = "src/verify_reimbursement.py"
SRC = "data/sources/reimbursement_korea.json"
DOC = "docs/변화.md"
SPEC = "SPEC_변화.md"
RM = "README.md"

FAILURE_MARKERS = ("FAIL:", "[불일치]", "[미달]")


def reported_failure(text: str) -> bool:
    return any(m in text for m in FAILURE_MARKERS)


def patch_json(tmp: Path, fn) -> None:
    p = tmp / SRC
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


# ------------------------------------------------- 등급을 올려 적는 꼴 (요점)

def r_secondary_as_primary(tmp):
    """보도로만 아는 DUR 수치를 1차 출처라고 적은 꼴."""
    patch_json(tmp, lambda o: o["items"]["kr_dur_wegovy_override"].update(
        {"kind": "primary"}))


def r_absent_as_secondary(tmp):
    """없는 것을 있는 것처럼 등급만 올린 꼴. searched·why 가 비어 걸린다."""
    def fn(o):
        it = o["items"]["kr_dur_raw_data"]
        it["kind"] = "secondary"
        it["citation"] = ""
    patch_json(tmp, fn)


def r_searched_dropped(tmp):
    """'없다' 고만 적고 무엇을 찾아봤는지는 지운 꼴."""
    patch_json(tmp, lambda o: o["items"]["kr_prescription_by_bmi"].update(
        {"searched": ""}))


def r_counts_doctored(tmp):
    """1차 출처가 더 많은 것처럼 세어 둔 수만 고친 꼴."""
    patch_json(tmp, lambda o: o["counts"].update({"primary": 7, "secondary": 1}))


def r_citation_dropped(tmp):
    """출처를 지운 꼴."""
    patch_json(tmp, lambda o: o["items"]["kr_application_date"].update(
        {"citation": ""}))


def r_limits_dropped(tmp):
    """한계를 지운 꼴."""
    patch_json(tmp, lambda o: o["items"]["kr_mounjaro_overtook"].update({"limits": ""}))


# ----------------------------------------------------------------- 산술

def r_sum_broken(tmp):
    """항목별 유지 하나를 키운 꼴. 부분의 합이 전체와 갈린다."""
    def fn(o):
        t = o["items"]["kr_dur_wegovy_override"]["table"]
        t["항목"][0]["유지"] = 912000
    patch_json(tmp, fn)


def r_rate_doctored(tmp):
    """빈도는 그대로 두고 비율만 고친 꼴. 다시 계산하면 드러난다."""
    def fn(o):
        t = o["items"]["kr_dur_wegovy_override"]["table"]
        t["항목"][3]["미변경률"] = 99.0
    patch_json(tmp, fn)


def r_rounding_note_dropped(tmp):
    """사사오입과 어긋나는 0.05%p 를 조용히 지운 꼴."""
    patch_json(tmp, lambda o: o["items"]["kr_dur_wegovy_override"].update(
        {"rounding_note": ""}))


def r_mean_doctored(tmp):
    """기관당 평균만 고친 꼴. 평균 x 10 이 합계와 갈린다."""
    patch_json(tmp, lambda o: o["items"]["kr_dur_wegovy_override"]["concentration"]
               .update({"위고비 상위10 기관당 평균": 40000}))


def r_age_band_doctored(tmp):
    """20대 비율을 올린 꼴. 20대 + 30대가 52.9 와 갈린다."""
    def fn(o):
        for b in o["items"]["kr_mounjaro_overtook"]["age"]["구간"]:
            if b["대"] == "20대":
                b["비율"] = 52.9
    patch_json(tmp, fn)


def r_dup_gap_unexplained(tmp):
    """연도별 합과 합계의 차이 388 을 한계에서 지운 꼴."""
    patch_json(tmp, lambda o: o["items"]["kr_dur_duplicate_glp1"].update(
        {"limits": "국회 제출자료다."}))


# --------------------------------------------------------------- 약평위

def r_session_dropped(tmp):
    """신청일 이후 회차 하나를 확인 목록에서 뺀 꼴. 덮은 범위가 줄어든다."""
    def fn(o):
        n = o["items"]["kr_not_yet_reviewed"]
        n["checked"] = [c for c in n["checked"] if c["회차"] != "제12차"]
    patch_json(tmp, fn)


def r_wegovy_present_but_claimed_absent(tmp):
    """회차에 위고비가 있는데도 '심의받지 않았다' 를 그대로 둔 꼴."""
    def fn(o):
        o["items"]["kr_not_yet_reviewed"]["checked"][2]["위고비"] = "있음"
    patch_json(tmp, fn)


def r_bltno_dropped(tmp):
    """어느 게시물을 읽었는지 지운 꼴. 1차 출처라는 말을 받칠 것이 없어진다."""
    def fn(o):
        for c in o["items"]["kr_not_yet_reviewed"]["checked"]:
            c.pop("brdBltNo", None)
    patch_json(tmp, fn)


# ------------------------------------------------- 숨기는 꼴 (이 시험의 요점)

def r_rawdata_caveat_hidden(tmp):
    """'원자료를 받지 못했다' 를 문서에서 지운 꼴."""
    patch_text(tmp, DOC,
               "**2차.** 국회 제출자료를 보도가 인용한 것입니다. **원자료를 받지 못했습니다**",
               "국회 제출자료다")


def r_claims_decided(tmp):
    """심의 전인데 급여가 결정됐다고 적은 꼴."""
    patch_text(tmp, DOC, "지금은 두 번째 칸에 있습니다. 약평위 심의결과",
               "급여가 결정됐다. 약평위 심의결과")


def r_warning_share_hidden(tmp):
    """경고가 뜬 비율 76.9% 를 지우고 미변경률만 남긴 꼴. 수가 더 커 보인다."""
    patch_text(tmp, DOC, "| 점검의 **76.9%** |", "| |")


def r_no_force_hidden(tmp):
    """'경고에 강제력이 없다' 를 지운 꼴."""
    patch_text(tmp, DOC, "DUR 경고에는 **강제력이 없습니다.**", "DUR 경고가 뜬다.")


def r_misuse_reading_allowed(tmp):
    """'미변경이 곧 부적절한 처방이라는 뜻이 아니다' 를 지운 꼴."""
    patch_text(tmp, DOC,
               "**미변경이 곧 부적절한 처방이라는\n뜻이 아닙니다.**",
               "**미변경은 오남용이다.**")


def r_headline_asserted(tmp):
    """기사 제목의 틀린 값을 지적 없이 단정한 꼴."""
    patch_text(tmp, DOC,
               "**여기에 함정이 하나 있습니다.** 이 수를 실은 기사의 제목은 '20대가 53%' 라고 적었습니다.",
               "마운자로는 20대가 53% 를 차지한다.")


def r_readme_limit_dropped(tmp):
    """README 한계에서 2차 자료라는 것을 지운 꼴."""
    patch_text(tmp, RM,
               "**국회 제출자료를 보도가 인용한 것**이고 **원자료를 받지 못했습니다.**",
               "심평원 자료다.")


def r_spec_rule_dropped(tmp):
    """SPEC 에서 출처 등급 규칙을 지운 꼴. '먼저 정했다' 를 받칠 것이 없어진다."""
    patch_text(tmp, SPEC, "| `primary` | 1차 출처를 직접 열어 읽었습니다 |",
               "| 1차 | 직접 읽었다 |")


def r_conflict_date_dropped(tmp):
    """충돌하는 날짜 하나를 문서 표에서 지운 꼴."""
    patch_text(tmp, DOC,
               "| 2026-10-08 | 머니투데이 단독 — \"노보 노디스크 한국법인은 "
               "**이르면 다음주 중** … 급여 등재를 **신청할 계획**이다\" |",
               "| | |")


def r_conflict_resolved_by_picking(tmp):
    """충돌을 한쪽으로 정리해 버린 꼴."""
    patch_text(tmp, DOC,
               "**풀지 못했습니다.** 업계 취재원이 몰랐을 수도",
               "원장의 답이 맞다. 업계 취재원이 몰랐을 수도")


def r_own_error_erased(tmp):
    """내가 틀리게 적어 둔 것을 조용히 지운 꼴."""
    patch_text(tmp, DOC,
               "적어 두었습니다. **틀렸습니다.** 기사 원문을 열어 보니 그런 보도는 없습니다.",
               "적지 않았다.")


CASES = [
    ("보도로 아는 수를 1차 출처라고 적음", r_secondary_as_primary, "등급"),
    ("없는 것을 2차로 올려 적음", r_absent_as_secondary, "등급"),
    ("무엇을 찾아봤는지를 지움", r_searched_dropped, "등급"),
    ("세어 둔 개수만 고침", r_counts_doctored, "등급"),
    ("출처를 지움", r_citation_dropped, "등급"),
    ("한계를 지움", r_limits_dropped, "등급"),
    ("항목별 유지를 키워 합을 깨뜨림", r_sum_broken, "산술"),
    ("빈도는 두고 비율만 고침", r_rate_doctored, "산술"),
    ("사사오입 어긋남을 지움", r_rounding_note_dropped, "산술"),
    ("기관당 평균만 고침", r_mean_doctored, "산술"),
    ("20대 비율을 52.9 로 올림", r_age_band_doctored, "산술"),
    ("연도별 합과 합계의 차이를 안 적음", r_dup_gap_unexplained, "산술"),
    ("신청일 이후 회차 하나를 뺌", r_session_dropped, "약평위"),
    ("위고비가 있는데 없다고 둠", r_wegovy_present_but_claimed_absent, "약평위"),
    ("읽은 게시물 번호를 지움", r_bltno_dropped, "약평위"),
    ("'원자료를 받지 못했다' 를 지움", r_rawdata_caveat_hidden, "숨김"),
    ("심의 전인데 급여가 결정됐다고 적음", r_claims_decided, "숨김"),
    ("경고가 뜬 비율 76.9% 를 지움", r_warning_share_hidden, "숨김"),
    ("'강제력이 없다' 를 지움", r_no_force_hidden, "숨김"),
    ("미변경을 오남용으로 읽게 둠", r_misuse_reading_allowed, "숨김"),
    ("기사 제목의 틀린 값을 단정함", r_headline_asserted, "숨김"),
    ("README 한계에서 2차 자료를 지움", r_readme_limit_dropped, "숨김"),
    ("SPEC 에서 출처 등급 규칙을 지움", r_spec_rule_dropped, "숨김"),
    ("충돌하는 날짜 하나를 지움", r_conflict_date_dropped, "숨김"),
    ("충돌을 한쪽으로 정리함", r_conflict_resolved_by_picking, "숨김"),
    ("내가 틀리게 적은 것을 조용히 지움", r_own_error_erased, "숨김"),
]


def run(tmp: Path) -> tuple[int, str]:
    r = subprocess.run([sys.executable, RUNNER], cwd=tmp, capture_output=True,
                       text=True, encoding="utf-8", errors="replace")
    return r.returncode, (r.stdout or "") + (r.stderr or "")


def main() -> int:
    print("## 한국 출처 점검의 역방향 시험")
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
                                ignore=shutil.ignore_patterns("__pycache__", "cache"))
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
            except (AssertionError, ValueError) as e:
                print(f"  {i:>3}. [준비실패] ({group}) {name} — {e}")
                shutil.rmtree(work)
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
    print("  - 보도가 국회 제출자료를 옳게 옮겼는지 (원자료가 없어 대조하지 못한다)")
    print("  - 읽지 않은 회차가 있는지 (게시물 번호로 찾았다)")
    print("  - 신청일 출처 충돌 (어느 쪽이 맞는지 이 자료로 고르지 못한다)")
    return 0 if caught == len(CASES) else 1


if __name__ == "__main__":
    raise SystemExit(main())
