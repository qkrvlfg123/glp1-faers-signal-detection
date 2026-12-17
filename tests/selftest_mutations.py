"""검증 도구의 역방향 시험 — 일부러 어긋나게 바꿔 FAIL 이 나는지 확인합니다.

    python tests/selftest_mutations.py       # 표준 라이브러리만 씁니다

테스트가 전부 통과한다는 사실만으로는 그 테스트가 무언가를 실제로 막고 있는지 알 수 없습니다.
이 스크립트는 저장소를 임시 폴더로 복사해 한 곳씩 틀리게 바꾸고,
`tests/test_disproportionality.py` 또는 `src/check_rerun.py` 를 그대로 돌려
**어긋남이 FAIL 로 보고되는지** 확인합니다. 보고되지 않는 변경은 덮이지 않는 범위이므로 표에 남깁니다.

뒤쪽에는 **반대 방향 사례**를 둡니다. 환경에서 오는 차이(파이썬 버전 기록 등)는
`src/check_portable.py` 가 통과시켜야 하는 변경입니다. 잡히는 사례만 모으면 과민한 검사를
걸러낼 수 없습니다.

원본 파일은 바꾸지 않습니다. 모든 변경은 임시 폴더에서만 적용됩니다.
종료코드 0 = 어긋낸 사례가 전부 잡혔고 환경 유래 사례는 통과했습니다, 1 = 그렇지 않습니다.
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
COPY = ["src", "tests", "results", "data", "README.md",
        "SPEC.md", "SPEC_문항.md", "SPEC_민감도.md"]
# 시각화 보고서 대조는 docs/*.md 와 figures/*.png 를 읽습니다. 이것이 복사되지 않으면
# 그 대조가 "파일 없음"으로 조용히 건너뛰어, 어긋나게 바꿔도 통과한 것처럼 보입니다.
COPY_GLOB = [("docs", "*.md"), ("figures", "*.png")]

TEST_RUNNER = ("tests", "tests/test_disproportionality.py")
RERUN_RUNNER = ("재실행", "src/check_rerun.py")
# 환경 간 대조는 기준이 필요합니다. 임시 폴더에는 git 이 없으므로 저장소를 기준으로 줍니다
PORTABLE_RUNNER = ("환경간", "src/check_portable.py", "--baseline", str(ROOT))


# --------------------------------------------------------------------------- 바꾸는 방법

# 검사가 "어긋남을 보고했다"고 인정하는 표지. 종료코드만 보면 검사가 죽어도 잡힌 것으로 셉니다.
# 실제로 그런 일이 있었습니다. SPEC 문서를 임시 폴더에 복사하지 않아 check_rerun.py 가
# FileNotFoundError 로 죽었고, 사례 두 개가 거짓 통과로 남아 있었습니다 (docs/트러블슈팅.md 19번).
FAILURE_MARKERS = ("FAIL:", "[불일치]", "예상 못한 차이", "재실행 결과가 다르다",
                   "값이 다르다", "판정 불일치", "값 불일치", "생성 중단", "[미달]")


def reported_failure(text: str) -> bool:
    return any(m in text for m in FAILURE_MARKERS)


def patch_text(tmp: Path, rel: str, old: str, new: str, all_: bool = False) -> None:
    """파일 안의 문자열을 바꾼다. all_=False 면 바꿀 대상이 정확히 1개여야 한다."""
    p = tmp / rel
    src = p.read_text(encoding="utf-8")
    n = src.count(old)
    if all_:
        assert n >= 1, f"{rel}: 바꿀 대상이 없다"
    else:
        assert n == 1, f"{rel}: 바꿀 대상이 1개가 아니다 ({n}개)"
    p.write_text(src.replace(old, new), encoding="utf-8", newline="\n")


def patch_json(tmp: Path, rel: str, fn) -> None:
    p = tmp / rel
    obj = json.loads(p.read_text(encoding="utf-8"))
    fn(obj)
    p.write_text(json.dumps(obj, ensure_ascii=False, indent=2, sort_keys=True) + "\n",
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


def find_row(rows, analysis, drug, outcome):
    for row in rows:
        if (row["analysis"], row["drug"], row["outcome"]) == (analysis, drug, outcome):
            return row
    raise AssertionError(f"없는 조합: {analysis}/{drug}/{outcome}")


# --------------------------------------------------------------------------- 사례

def m_ror_formula(tmp):
    patch_text(tmp, "src/disproportionality.py",
               "    est = (a * d) / (b * c)",
               "    est = (a * d) / (b * c) * 1.01")


def m_prr_formula(tmp):
    patch_text(tmp, "src/disproportionality.py",
               "    est = (a / n1) / (c / n0)",
               "    est = (a / n1) / (c / n0) + 0.05")


def m_yates(tmp):
    patch_text(tmp, "src/disproportionality.py",
               "stat += (max(abs(obs[i][j] - exp) - 0.5, 0.0) ** 2) / exp",
               "stat += (max(abs(obs[i][j] - exp) - 0.0, 0.0) ** 2) / exp")


def m_ic_prior(tmp):
    patch_text(tmp, "src/disproportionality.py", "_GAMMA11 = 1.0", "_GAMMA11 = 25.0")


def m_ic_variance(tmp):
    patch_text(tmp, "src/disproportionality.py",
               "        + (n - n_1 + _BETA - _BETA1) / ((n_1 + _BETA1) * (1.0 + n + _BETA))",
               "        + 0.0 * (n - n_1 + _BETA - _BETA1) / ((n_1 + _BETA1) * (1.0 + n + _BETA))")


def m_z_quantile(tmp):
    patch_text(tmp, "src/disproportionality.py",
               "Z_975 = 1.959963984540054", "Z_975 = 1.645")


def m_min_cases(tmp):
    patch_text(tmp, "src/config.py", "MIN_CASES = 3", "MIN_CASES = 1")


def m_prr_cut(tmp):
    patch_text(tmp, "src/config.py", "PRR_CUT = 2.0", "PRR_CUT = 1.2")


def m_cells_subtraction(tmp):
    patch_text(tmp, "src/disproportionality.py",
               "    c = n_event - a\n", "    c = n_event - a + 1\n")


def m_result_ror(tmp):
    def fn(rows):
        r = find_row(rows, "primary", "semaglutide", "pancreatitis")
        r["ror"] = f"{float(r['ror']) * 1.2:.6g}"
    patch_csv(tmp, "results/signals.csv", fn)


def m_result_cell_a(tmp):
    def fn(rows):
        r = find_row(rows, "primary", "semaglutide", "alopecia")
        r["a"] = str(int(r["a"]) + 500)
    patch_csv(tmp, "results/signals.csv", fn)


def m_result_status(tmp):
    def fn(rows):
        r = find_row(rows, "primary", "semaglutide", "acute_kidney_injury")
        r["status"] = "signal"
    patch_csv(tmp, "results/signals.csv", fn)


def m_control_flag(tmp):
    def fn(rows):
        r = find_row(rows, "primary", "semaglutide", "ctrl_neg_tooth_fracture")
        r["signal_all3"] = "1"
    patch_csv(tmp, "results/signals.csv", fn)


def m_summary_count(tmp):
    patch_json(tmp, "results/summary.json",
               lambda o: o.__setitem__("n_signal_all3", o["n_signal_all3"] + 1))


def m_counts_value(tmp):
    def fn(o):
        o["analyses"]["primary"]["counts"]["DE:semaglutide:nausea"] += 7
    patch_json(tmp, "results/counts.json", fn)


def m_cache_total(tmp):
    """캐시 응답 하나의 건수를 바꾼다 (counts.json 과 대조되어야 한다)."""
    counts = json.loads((tmp / "results" / "counts.json").read_text(encoding="utf-8"))
    search = counts["analyses"]["primary"]["queries"]["E:alopecia"]
    sys.path.insert(0, str(tmp / "src"))
    from openfda_client import cache_key          # 임시 폴더 쪽 모듈
    path = tmp / "data" / "cache" / f"{cache_key(search)}.json"
    patch_json(tmp, str(path.relative_to(tmp)),
               lambda o: o.__setitem__("total", o["total"] + 1))


def m_cache_missing(tmp):
    counts = json.loads((tmp / "results" / "counts.json").read_text(encoding="utf-8"))
    search = counts["analyses"]["primary"]["queries"]["E:pancreatitis"]
    sys.path.insert(0, str(tmp / "src"))
    from openfda_client import cache_key
    (tmp / "data" / "cache" / f"{cache_key(search)}.json").unlink()


def m_readme_ror(tmp):
    """README 가 인용한 ROR 값을 하나 바꾼다."""
    rows = list(csv.DictReader(open(tmp / "results" / "signals.csv", encoding="utf-8")))
    r = find_row(rows, "primary", "semaglutide", "gastric_emptying")
    shown = f"{float(r['ror']):.2f}"
    patch_text(tmp, "README.md", shown, "12.34", all_=True)


def m_readme_date(tmp):
    patch_text(tmp, "README.md", "2026-10-28", "2026-09-30", all_=True)


def m_rerun_nondeterministic(tmp):
    """analyze.py 가 실행 시각을 결과에 넣게 만든다 (재실행 비교가 깨져야 한다)."""
    patch_text(tmp, "src/analyze.py",
               '            "n_rows": len(res["rows"]),',
               '            "n_rows": len(res["rows"]),\n'
               '            "ran_at": __import__("time").time_ns(),')


def m_rerun_cache_change(tmp):
    """캐시 응답을 바꿔 재실행 결과가 달라지게 만든다."""
    m_cache_total(tmp)


def m_portable_metric(tmp):
    """ROR 식을 틀리게 바꾼다. 환경 간 대조가 값 불일치로 잡아야 한다."""
    m_ror_formula(tmp)


def m_portable_verdict(tmp):
    """판정 임계값을 바꿔 status 가 달라지게 한다. 판정 불일치로 잡아야 한다."""
    patch_text(tmp, "src/config.py", "PRR_CUT = 2.0", "PRR_CUT = 1.0")


def m_portable_count(tmp):
    """캐시 응답 건수를 바꾼다. 정수 불일치로 잡아야 한다."""
    m_cache_total(tmp)


def m_vizdoc_count(tmp):
    """시각화 보고서의 이상반응군 수를 14 -> 15 로 바꾼다."""
    patch_text(tmp, "docs/시각화보고서.md", "이상반응군 14개", "이상반응군 15개", all_=True)


def m_vizdoc_controls(tmp):
    """시각화 보고서의 음성 대조 수를 10 -> 12 로 바꾼다."""
    patch_text(tmp, "docs/시각화보고서.md", "대조 10개", "대조 12개", all_=True)


def m_vizdoc_figure_dropped(tmp):
    """그림 한 장을 보고서에서 뺀다. 장수 대조가 잡아야 한다."""
    patch_text(tmp, "docs/시각화보고서.md",
               "![fig17](../figures/fig17_controls.png)", "", all_=True)


CASES = [
    ("ROR 식에 1.01 배", m_ror_formula, TEST_RUNNER),
    ("PRR 식에 0.05 더함", m_prr_formula, TEST_RUNNER),
    ("카이제곱 Yates 보정 제거", m_yates, TEST_RUNNER),
    ("IC 사전분포 gamma11 1 -> 25", m_ic_prior, TEST_RUNNER),
    ("IC 분산의 한 항 제거", m_ic_variance, TEST_RUNNER),
    ("정규분위수 1.96 -> 1.645", m_z_quantile, TEST_RUNNER),
    ("MIN_CASES 3 -> 1", m_min_cases, TEST_RUNNER),
    ("PRR_CUT 2.0 -> 1.2", m_prr_cut, TEST_RUNNER),
    ("2x2 칸 뺄셈 c 에 +1", m_cells_subtraction, TEST_RUNNER),
    ("결과 CSV 의 ROR 1.2 배", m_result_ror, TEST_RUNNER),
    ("결과 CSV 의 a 칸 +500", m_result_cell_a, TEST_RUNNER),
    ("결과 CSV 의 판정 뒤집기", m_result_status, TEST_RUNNER),
    ("음성 대조에 신호 표시", m_control_flag, TEST_RUNNER),
    ("summary.json 신호 수 +1", m_summary_count, TEST_RUNNER),
    ("counts.json 건수 +7", m_counts_value, TEST_RUNNER),
    ("캐시 응답 건수 +1", m_cache_total, TEST_RUNNER),
    ("캐시 파일 1개 삭제", m_cache_missing, TEST_RUNNER),
    ("README 의 ROR 값 변경", m_readme_ror, TEST_RUNNER),
    ("README 의 FAERS 갱신일 변경", m_readme_date, TEST_RUNNER),
    ("시각화 보고서의 이상반응군 수 변경", m_vizdoc_count, TEST_RUNNER),
    ("시각화 보고서의 음성 대조 수 변경", m_vizdoc_controls, TEST_RUNNER),
    ("시각화 보고서에서 그림 한 장 삭제", m_vizdoc_figure_dropped, TEST_RUNNER),
    ("analyze.py 가 실행 시각을 결과에 넣음", m_rerun_nondeterministic, RERUN_RUNNER),
    ("캐시 응답 변경 (재실행 비교)", m_rerun_cache_change, RERUN_RUNNER),
    ("ROR 식 변경 (환경 간 대조)", m_portable_metric, PORTABLE_RUNNER),
    ("PRR 기준 변경으로 판정 뒤집기 (환경 간 대조)", m_portable_verdict, PORTABLE_RUNNER),
    ("캐시 응답 건수 변경 (환경 간 대조)", m_portable_count, PORTABLE_RUNNER),
]

# 판정이 바뀌면 안 되는 변경. 환경에서 오는 차이는 통과해야 합니다
INVARIANT_CASES = [
    ("기록된 파이썬 버전이 달라짐", lambda tmp: patch_text(
        tmp, "src/analyze.py",
        '            "python": platform.python_version(),',
        '            "python": "9.9.9-test",')),
    ("scipy 가 없는 환경처럼 보이게", lambda tmp: patch_text(
        tmp, "src/analyze.py",
        "        from scipy.stats import chi2 as scipy_chi2",
        "        raise ImportError(\"테스트\")")),
]

# 테스트가 덮지 못한다고 미리 아는 범위. 거짓 안심을 막기 위해 같이 출력합니다.
NOT_COVERED = [
    "config.py 의 label_ko / origin 같은 설명 문구 (계산에 쓰이지 않는다)",
    "MedDRA PT 선정 자체의 타당성 (다른 PT 를 넣었어야 하는지는 코드로 알 수 없다)",
    "openFDA 가 돌려준 건수가 FAERS 원본과 맞는지 (API 를 신뢰하는 지점)",
    "figures/ 그림의 모양 (수치 출처는 signals.csv 로 대조되지만 그림 자체는 눈으로 봐야 한다)",
    "다른 운영체제·파이썬에서 실제로 돌린 결과 (여기서는 같은 환경에서 기준과만 대조한다. 환경 간 대조는 CI 가 ubuntu·python 3.12 로 돌린다)",
]


# --------------------------------------------------------------------------- 실행

def prepare(tmp: Path) -> None:
    for name in COPY:
        src = ROOT / name
        if src.is_dir():
            shutil.copytree(src, tmp / name)
        elif src.exists():
            shutil.copy2(src, tmp / name)
    for sub, pat in COPY_GLOB:
        if not (ROOT / sub).is_dir():
            continue
        (tmp / sub).mkdir(exist_ok=True)
        for f in sorted((ROOT / sub).glob(pat)):
            shutil.copy2(f, tmp / sub / f.name)
    for junk in (tmp / "tests" / "__pycache__", tmp / "src" / "__pycache__"):
        shutil.rmtree(junk, ignore_errors=True)


def run_case(name: str, mutate, runner) -> tuple[bool | None, str]:
    """돌려주는 값: True 는 잡힘, False 는 놓침, None 은 이 환경에서 못 봤다는 뜻입니다.

    None 이 필요한 이유. `src/check_rerun.py` 는 저장소 결과를 만든 환경이 아니면
    바이트 비교를 못 하고 종료코드 2 를 돌려줍니다. 그때도 파일마다 `[불일치]` 가
    찍히므로, 표지만 보면 **변경을 넣지 않아도** 잡힌 것으로 셉니다. 실제로 이 환경
    (다른 파이썬) 에서 두 사례가 그렇게 공짜로 통과하고 있었습니다. 끝자리 차이로
    잡은 것을 잡았다고 셀 수는 없어서, 못 본 것은 못 봤다고 적습니다.
    """
    label, script, *extra = runner
    with tempfile.TemporaryDirectory(prefix="glp1_selftest_") as tmpdir:
        tmp = Path(tmpdir)
        prepare(tmp)
        try:
            mutate(tmp)
        except AssertionError as e:
            return False, f"변경 적용 실패: {e}"
        env = dict(os.environ, PYTHONIOENCODING="utf-8", PYTHONDONTWRITEBYTECODE="1")
        r = subprocess.run([sys.executable, "-I", script, *extra], cwd=tmp,
                           capture_output=True, text=True, encoding="utf-8",
                           errors="replace", env=env)
        out = r.stdout + "\n" + r.stderr
        if r.returncode == 0:
            return False, f"[{label}] 통과해 버렸다"
        if r.returncode == 2:
            why = next((l.strip() for l in out.splitlines()
                        if l.startswith("[기준 환경이 아니다]")), "기준을 읽지 못했다")
            return None, f"[{label}] 이 환경에서는 못 봤다 — {why[:96]}"
        if not reported_failure(out):
            # 종료코드는 0 이 아니지만 어긋남을 보고한 것이 아닙니다. 검사가 죽은 것입니다
            return False, f"[{label}] 검사가 실행되지 못했다 — {first_failure(out)}"
        caught = True
        detail = first_failure(out)
        return caught, f"[{label}] {detail}"


def run_invariant(mutate) -> tuple[bool, str]:
    """환경 유래 차이만 만들고 `check_portable.py` 가 통과하는지 본다."""
    label, script, *extra = PORTABLE_RUNNER
    with tempfile.TemporaryDirectory(prefix="glp1_selftest_inv_") as tmpdir:
        tmp = Path(tmpdir)
        prepare(tmp)
        try:
            mutate(tmp)
        except AssertionError as e:
            return False, f"변경 적용 실패: {e}"
        env = dict(os.environ, PYTHONIOENCODING="utf-8", PYTHONDONTWRITEBYTECODE="1")
        r = subprocess.run([sys.executable, "-I", script, *extra], cwd=tmp,
                           capture_output=True, text=True, encoding="utf-8",
                           errors="replace", env=env)
        if r.returncode == 0:
            n_env = next((ln.strip() for ln in r.stdout.splitlines()
                          if "환경 유래 차이" in ln), "")
            return True, n_env or "통과"
        return False, first_failure(r.stdout + "\n" + r.stderr)


def first_failure(text: str) -> str:
    for line in text.splitlines():
        s = line.strip()
        if s.startswith(("FAIL:", "ERROR:")) or "[불일치]" in s or "예상 못한 차이" in s:
            return s[:110]
    for line in reversed(text.splitlines()):
        if line.strip():
            return line.strip()[:110]
    return "출력 없음"


def main() -> int:
    if not (ROOT / "README.md").exists():
        print("README.md 가 없어 README 대조 사례는 건너뛴다\n")
    cases = [c for c in CASES
             if (ROOT / "README.md").exists() or not c[0].startswith("README")]

    print(f"역방향 시험 {len(cases)}개\n")
    missed, unchecked = [], []
    for i, (name, mutate, runner) in enumerate(cases, 1):
        caught, detail = run_case(name, mutate, runner)
        mark = "잡힘" if caught else ("못 봄" if caught is None else "놓침")
        print(f"  {i:2d}. [{mark}] {name}\n          {detail}")
        if caught is None:
            unchecked.append(name)
        elif not caught:
            missed.append(name)

    print(f"\n잡힘 {len(cases) - len(missed) - len(unchecked)} / "
          f"{len(cases) - len(unchecked)}"
          + (f" (못 본 {len(unchecked)}개는 셈에서 뺐다)" if unchecked else ""))
    if missed:
        print("놓친 사례:")
        for m in missed:
            print(f"  - {m}")
    if unchecked:
        print("이 환경에서 못 본 사례 (저장소 결과를 만든 환경에서 다시 돌려야 한다):")
        for m in unchecked:
            print(f"  - {m}")

    print()
    print("판정이 바뀌면 안 되는 변경 (환경 유래 차이):")
    changed = []
    for name, mutate in INVARIANT_CASES:
        same, detail = run_invariant(mutate)
        print(f"  [{'그대로' if same else '달라짐'}] {name}")
        print(f"          {detail}")
        if not same:
            changed.append(name)
    print(f"\n그대로 {len(INVARIANT_CASES) - len(changed)} / {len(INVARIANT_CASES)}")
    print("\n이 시험이 덮지 않는 범위:")
    for n in NOT_COVERED:
        print(f"  - {n}")
    if missed or changed:
        return 1
    # 못 본 사례가 있으면 0 으로 끝내지 않습니다. 건너뛴 대조는 없는 것과 같습니다.
    return 2 if unchecked else 0


if __name__ == "__main__":
    raise SystemExit(main())
