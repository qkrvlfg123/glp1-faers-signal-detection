"""문항표 검증의 역방향 시험 — 일부러 어긋나게 바꿔 걸리는지 확인합니다.

    python tests/selftest_quiz_mutations.py

두 종류를 봅니다.

    [생성]  `src/make_quiz_items.py` 가 **거부해야** 하는 변경 (금지 표현, 근거 부족)
    [문항]  `tests/test_quiz_items.py` 가 **FAIL 로 잡아야** 하는 변경 (수치·정답·산출물 불일치)

원본은 바꾸지 않습니다. 모든 변경은 임시 폴더에서만 적용됩니다.
종료코드 0 = 모든 사례가 잡혔습니다, 1 = 잡히지 않은 사례가 있습니다.
"""
from __future__ import annotations

import csv
import json
import os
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
COPY = ["src", "tests", "results", "data", "docs",
        "SPEC.md", "SPEC_문항.md", "SPEC_민감도.md"]

TEST_RUNNER = ("문항", "tests/test_quiz_items.py")
GEN_RUNNER = ("생성", "src/make_quiz_items.py")

STEP1 = "data/sources/step1_table3.json"
QUIZ = "results/quiz_items.json"


# --------------------------------------------------------------------------- 바꾸는 방법

# 검사가 "어긋남을 보고했다"고 인정하는 표지. 종료코드만 보면 검사가 죽어도 잡힌 것으로 셉니다.
# 실제로 그런 일이 있었습니다 - SPEC 문서를 임시 폴더에 복사하지 않아 check_rerun.py 가
# FileNotFoundError 로 죽었고, 사례 두 개가 거짓 통과로 남아 있었습니다 (docs/트러블슈팅.md 19번).
FAILURE_MARKERS = ("FAIL:", "[불일치]", "예상 못한 차이", "재실행 결과가 다르다",
                   "값이 다르다", "판정 불일치", "값 불일치", "생성 중단", "[미달]")


def reported_failure(text: str) -> bool:
    return any(m in text for m in FAILURE_MARKERS)


def patch_text(tmp: Path, rel: str, old: str, new: str) -> None:
    p = tmp / rel
    src = p.read_text(encoding="utf-8")
    n = src.count(old)
    assert n == 1, f"{rel}: 바꿀 대상이 1개가 아니다 ({n}개)"
    p.write_text(src.replace(old, new), encoding="utf-8", newline="\n")


def patch_json(tmp: Path, rel: str, fn) -> None:
    p = tmp / rel
    obj = json.loads(p.read_text(encoding="utf-8"))
    fn(obj)
    p.write_text(json.dumps(obj, ensure_ascii=False, indent=1, sort_keys=True) + "\n",
                 encoding="utf-8", newline="\n")


def patch_csv(tmp: Path, rel: str, fn) -> None:
    p = tmp / rel
    with open(p, encoding="utf-8", newline="") as fh:
        r = csv.DictReader(fh)
        cols, rows = list(r.fieldnames), list(r)
    fn(rows)
    with open(p, "w", encoding="utf-8", newline="\n") as fh:
        w = csv.writer(fh, lineterminator="\n")
        w.writerow(cols)
        for row in rows:
            w.writerow([row[c] for c in cols])


def item(obj, qid):
    for it in obj["items"]:
        if it["id"] == qid:
            return it
    raise AssertionError(f"없는 문항: {qid}")


# --------------------------------------------------------------------------- 생성이 거부해야 하는 것

def g_forbidden_in_claim(tmp):
    patch_text(tmp, "src/quiz_config.py",
               '"claim": "오심은 위고비군에서 위약군의 2배 이상 비율로 나타났다.",',
               '"claim": "오심은 위고비가 유발하는 대표 반응이다.",')


def g_rate_wording_in_faers_sentence(tmp):
    patch_text(tmp, "src/make_quiz_items.py",
               'why = (f"자발신고에서 신호가 선 약은 {len(C.DRUGS)}종 중 {n_sig}종"',
               'why = (f"자발신고에서 신호가 선 약은 전체의 {100*n_sig//len(C.DRUGS)}% 이고 {n_sig}종"')


def g_placebo_number_removed(tmp):
    patch_text(tmp, "src/make_quiz_items.py",
               '''    why = (f"{row['label_ko']}{topic(row['label_ko'])} 위고비군 {fmt(d)}%, 위약군 {fmt(p)}% 로 "''',
               '''    why = (f"{row['label_ko']}{topic(row['label_ko'])} 위고비군 {fmt(d)}% 로 "''')


def g_missing_placebo_pct(tmp):
    patch_json(tmp, STEP1, lambda o: o["rows"]["nausea"]["placebo"].update({"pct": None}))


# --------------------------------------------------------------------------- 문항 테스트가 잡아야 하는 것

def t_step1_any_ae(tmp):
    patch_json(tmp, STEP1, lambda o: o["rows"]["any_ae"]["drug"].update({"pct": 99.7}))


def t_step1_nausea_placebo(tmp):
    patch_json(tmp, STEP1, lambda o: o["rows"]["nausea"]["placebo"].update({"pct": 30.0}))


def t_step1_alopecia_in_table(tmp):
    def fn(o):
        o["rows"]["alopecia"]["in_table"] = True
        o["rows"]["alopecia"]["drug"] = {"n": 100, "pct": 7.7, "events": 100,
                                         "per_100_person_yr": 5.9}
        o["rows"]["alopecia"]["placebo"] = {"n": 10, "pct": 1.5, "events": 10,
                                            "per_100_person_yr": 1.2}
    patch_json(tmp, STEP1, fn)


def t_step1_renal_placebo(tmp):
    patch_json(tmp, STEP1, lambda o: o["rows"]["acute_renal_failure"]["placebo"]
               .update({"pct": 0.1}))


def t_quiz_answer_flip(tmp):
    patch_json(tmp, QUIZ, lambda o: item(o, "Q1").update({"answer": "O"}))


def t_quiz_why_number(tmp):
    patch_text(tmp, QUIZ, "차이가 3.3%p", "차이가 4.4%p")


def t_csv_answer(tmp):
    patch_csv(tmp, "results/quiz_items.csv",
              lambda rows: rows[0].update({"answer": "O"}))


def t_md_claim(tmp):
    patch_text(tmp, "docs/퀴즈문항.md",
               "## Q4. 급성 신부전은 위고비군에서 위약군보다 더 많이 나타났다.",
               "## Q4. 급성 신부전은 위고비군에서 자주 나타났다.")


def t_step1_quote_number(tmp):
    patch_text(tmp, STEP1, "Any adverse event 1171 (89.7)",
               "Any adverse event 1171 (89.8)")


def t_absent_row_filled_with_zero(tmp):
    def fn(o):
        o["rows"]["alopecia"]["drug"] = {"n": 0, "pct": 0.0, "events": 0,
                                         "per_100_person_yr": 0.0}
        o["rows"]["alopecia"]["placebo"] = {"n": 0, "pct": 0.0, "events": 0,
                                            "per_100_person_yr": 0.0}
    patch_json(tmp, STEP1, fn)


def t_step1_count_pct_mismatch(tmp):
    patch_json(tmp, STEP1, lambda o: o["rows"]["nausea"]["drug"].update({"n": 600}))


def t_threshold_vs_spec(tmp):
    patch_text(tmp, "src/quiz_config.py", "DIFF_PP_CUT = 10.0", "DIFF_PP_CUT = 2.0")


def t_signals_off_label(tmp):
    def fn(rows):
        for r in rows:
            if (r["analysis"], r["outcome"]) == ("primary", "off_label_use"):
                r["status"] = "signal"
                r["signal_all3"] = "1"
    patch_csv(tmp, "results/signals.csv", fn)


def t_source_hash(tmp):
    patch_json(tmp, STEP1, lambda o: o.update({"source_pdf_sha256": "0" * 64}))


def t_stored_thresholds(tmp):
    patch_json(tmp, QUIZ, lambda o: o["thresholds"].update({"ratio_cut": 1.1}))


def t_wording_check_disabled(tmp):
    patch_text(tmp, "src/make_quiz_items.py",
               '    """SPEC_문항.md 5절. 걸리면 세우고 아무 파일도 쓰지 않는다."""',
               '    """SPEC_문항.md 5절. 걸리면 세우고 아무 파일도 쓰지 않는다."""\n    return')


CASES = [
    ("문항 문장에 금지 표현 '유발'", g_forbidden_in_claim, GEN_RUNNER),
    ("FAERS 근거 문장에 비율 표현", g_rate_wording_in_faers_sentence, GEN_RUNNER),
    ("임상시험 해설에서 위약군 수치 제거", g_placebo_number_removed, GEN_RUNNER),
    ("출처에서 위약군 백분율 제거", g_missing_placebo_pct, GEN_RUNNER),
    ("전체 이상반응 89.7 -> 99.7 (Q1 정답 뒤집힘)", t_step1_any_ae, TEST_RUNNER),
    ("오심 위약군 17.4 -> 30.0 (Q2 정답 뒤집힘)", t_step1_nausea_placebo, TEST_RUNNER),
    ("탈모를 표에 있는 것으로 바꿈 (Q3)", t_step1_alopecia_in_table, TEST_RUNNER),
    ("급성 신부전 위약군 0.3 -> 0.1 (Q4)", t_step1_renal_placebo, TEST_RUNNER),
    ("저장된 정답 X -> O", t_quiz_answer_flip, TEST_RUNNER),
    ("해설의 숫자 3.3 -> 4.4", t_quiz_why_number, TEST_RUNNER),
    ("CSV 의 정답만 바꿈", t_csv_answer, TEST_RUNNER),
    ("문항표 md 의 문장 바꿈", t_md_claim, TEST_RUNNER),
    ("출처 인용문의 숫자 바꿈", t_step1_quote_number, TEST_RUNNER),
    ("표에 없는 항목을 0 으로 채움", t_absent_row_filled_with_zero, TEST_RUNNER),
    ("인원과 백분율을 안 맞게", t_step1_count_pct_mismatch, TEST_RUNNER),
    ("임계값을 SPEC 과 다르게", t_threshold_vs_spec, TEST_RUNNER),
    ("허가외 사용을 4종 모두 신호로 (Q6)", t_signals_off_label, TEST_RUNNER),
    ("출처 PDF 해시 바꿈", t_source_hash, TEST_RUNNER),
    ("저장된 임계값 바꿈", t_stored_thresholds, TEST_RUNNER),
    ("금지 표현 검사를 무력화", t_wording_check_disabled, TEST_RUNNER),
]

NOT_COVERED = [
    "문항 문장이 게임에 쓸 만한 한국어인지 (금지 표현만 걸러진다)",
    "STEP 1 이 이 질문에 맞는 시험인지 (다른 시험을 썼어야 하는지는 코드로 알 수 없다)",
    "임계값 10%p·2배가 적절한지 (SPEC 과 일치하는지만 본다)",
    "표 3 밖의 부록·보충자료에 있는 수치 (논문 본문 표만 옮겼다)",
]


# --------------------------------------------------------------------------- 실행

def prepare(tmp: Path) -> None:
    for name in COPY:
        src = ROOT / name
        if src.is_dir():
            shutil.copytree(src, tmp / name)
        elif src.exists():
            shutil.copy2(src, tmp / name)
    for junk in (tmp / "tests" / "__pycache__", tmp / "src" / "__pycache__"):
        shutil.rmtree(junk, ignore_errors=True)


def run_case(name: str, mutate, runner) -> tuple[bool, str]:
    label, script = runner
    with tempfile.TemporaryDirectory(prefix="glp1_quiz_selftest_") as tmpdir:
        tmp = Path(tmpdir)
        prepare(tmp)
        try:
            mutate(tmp)
        except AssertionError as e:
            return False, f"변경 적용 실패: {e}"
        env = dict(os.environ, PYTHONIOENCODING="utf-8", PYTHONDONTWRITEBYTECODE="1")
        r = subprocess.run([sys.executable, "-I", script], cwd=tmp,
                           capture_output=True, text=True, encoding="utf-8",
                           errors="replace", env=env)
        out = (r.stdout or "") + (r.stderr or "")
        if r.returncode == 0:
            return False, f"[{label}] 통과해 버렸다"
        if not reported_failure(out):
            tail = next((ln.strip() for ln in reversed(out.splitlines()) if ln.strip()), "")
            return False, f"[{label}] 검사가 실행되지 못했다 - {tail[:100]}"
        first = ""
        for line in out.splitlines():
            if line.startswith(("FAIL:", "생성 중단:")):
                first = line.strip()
                break
        return True, f"[{label}] {first}" if first else f"[{label}] 종료코드 {r.returncode}"


def main() -> int:
    missed = []
    for i, (name, mutate, runner) in enumerate(CASES, 1):
        caught, detail = run_case(name, mutate, runner)
        print(f"  {i:2d}. [{'잡힘' if caught else '놓침'}] {name}")
        print(f"          {detail}")
        if not caught:
            missed.append(name)
    print(f"\n잡힘 {len(CASES) - len(missed)} / {len(CASES)}")
    if missed:
        print("놓친 사례:")
        for n in missed:
            print("  -", n)
    print("\n이 시험이 덮지 않는 범위:")
    for n in NOT_COVERED:
        print("  -", n)
    return 1 if missed else 0


if __name__ == "__main__":
    raise SystemExit(main())
