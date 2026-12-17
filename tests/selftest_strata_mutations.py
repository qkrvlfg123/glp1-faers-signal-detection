"""3단계 검증의 역방향 시험 — 일부러 어긋나게 바꿔 잡히는지 확인합니다.

    python tests/selftest_strata_mutations.py

`tests/test_strata.py` 를 그대로 돌려 FAIL 이 나는지 봅니다. 원본은 바꾸지 않습니다.

뒤쪽에는 **반대 방향 사례**를 둡니다. seed 교체는 판정이 바뀌면 안 되는 변경입니다.
잡히는 사례만 모아 두면 과민한 검사를 걸러낼 수 없으므로, "바꿨는데 그대로여야 하는" 쪽도 봅니다.

종료코드 0 = 어긋낸 사례는 전부 잡혔고, seed 를 바꾼 사례는 전부 판정이 그대로입니다.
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
COPY = ["src", "tests", "results", "data", "SPEC.md", "SPEC_문항.md", "SPEC_민감도.md"]
RUNNER = ("층화", "tests/test_strata.py")

MHJ = "results/strata_mh.json"
SUM = "results/strata_summary.json"
VAL = "results/mh_validation.json"


# 검사가 "어긋남을 보고했다"고 인정하는 표지. 종료코드만 보면 검사가 죽어도 잡힌 것으로 셉니다.
# 실제로 그런 일이 있었습니다. SPEC 문서를 임시 폴더에 복사하지 않아 check_rerun.py 가
# FileNotFoundError 로 죽었고, 사례 두 개가 거짓 통과로 남아 있었습니다 (docs/트러블슈팅.md 19번).
FAILURE_MARKERS = ("FAIL:", "[불일치]", "예상 못한 차이", "재실행 결과가 다르다",
                   "값이 다르다", "판정 불일치", "값 불일치", "생성 중단", "[미달]")


def reported_failure(text: str) -> bool:
    return any(m in text for m in FAILURE_MARKERS)


def patch_text(tmp: Path, rel: str, old: str, new: str) -> None:
    p = tmp / rel
    s = p.read_text(encoding="utf-8")
    assert s.count(old) == 1, f"{rel}: 바꿀 대상이 1개가 아니다 ({s.count(old)}개)"
    p.write_text(s.replace(old, new), encoding="utf-8", newline="\n")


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


def first_study(obj):
    for r in obj["rows"]:
        if r["kind"] == "study" and r["or_mh"]:
            return r
    raise AssertionError("연구 행이 없다")


# --------------------------------------------------------------------------- 식 건드리기

def m_mh_ratio_flipped(tmp):
    patch_text(tmp, "src/mantel_haenszel.py",
               "or_mh = sum_r / sum_s", "or_mh = sum_r / sum_s * 1.02")


def m_rbg_term_dropped(tmp):
    patch_text(tmp, "src/mantel_haenszel.py",
               "           + t2 / (2 * sum_r * sum_s)", "           + 0.0 * t2")


def m_expected_a_coefficient(tmp):
    patch_text(tmp, "src/mantel_haenszel.py",
               "    C = psi * n1_ * n_1", "    C = psi * n1_ * n_1 * 1.05")


def m_informative_always_true(tmp):
    patch_text(tmp, "src/mantel_haenszel.py",
               "    return n > 0 and 0 < n1_ < n and 0 < n_1 < n", "    return True")


def m_cell_check_off(tmp):
    patch_text(tmp, "src/mantel_haenszel.py",
               '            raise StrataError(f"층 {i}: 칸에 음수나 정수 아닌 값이 있다 {t}")',
               "            pass")


# --------------------------------------------------------------------------- 설정·층 경계

def m_strata_gap(tmp):
    patch_text(tmp, "src/config.py", '"key": "S2", "from": "20170101"',
               '"key": "S2", "from": "20180101"')


def m_strata_overlap(tmp):
    patch_text(tmp, "src/config.py", '"key": "S3", "from": "20210101"',
               '"key": "S3", "from": "20201001"')


# --------------------------------------------------------------------------- 저장된 결과

def m_counts_value(tmp):
    def fn(o):
        o["analyses"]["S4"]["counts"]["N"] += 100
    patch_json(tmp, "results/strata_counts.json", fn)


def m_mh_value(tmp):
    patch_json(tmp, MHJ, lambda o: first_study(o).update(
        {"or_mh": first_study(o)["or_mh"] * 1.2}))


def m_mh_status(tmp):
    def fn(o):
        r = first_study(o)
        r["status_mh"] = "no_signal" if r["status_mh"] == "signal" else "signal"
    patch_json(tmp, MHJ, fn)


def m_strata_sum(tmp):
    patch_json(tmp, MHJ, lambda o: o["rows"][0].update(
        {"a_strata_sum": o["rows"][0]["a_strata_sum"] + 5}))


def m_per_stratum_cell(tmp):
    patch_json(tmp, MHJ, lambda o: o["rows"][0]["per_stratum"][0].update(
        {"a": o["rows"][0]["per_stratum"][0]["a"] + 3}))


def m_hide_failure(tmp):
    """미달을 통과로 적는다. 가장 중요한 사례."""
    def fn(o):
        o["criteria"]["C1_neg_controls_no_signal_mh"]["ok"] = True
        o["criteria"]["C2_neg_control_shift_within_10pct"]["ok"] = True
        o["all_criteria_passed"] = True
    patch_json(tmp, SUM, fn)


def m_summary_median(tmp):
    patch_json(tmp, SUM, lambda o: o.update(
        {"neg_control_median_ratio_mh_vs_primary": 1.0}))


def m_validation_value(tmp):
    patch_json(tmp, VAL, lambda o: o["checks"]["M2_se_ratio"].update({"value": 1.5}))


def m_validation_seed(tmp):
    patch_json(tmp, VAL, lambda o: o.update({"seed": 1}))


def m_cache_missing(tmp):
    counts = json.loads((tmp / "results/strata_counts.json").read_text(encoding="utf-8"))
    sys.path.insert(0, str(tmp / "src"))
    from openfda_client import cache_key
    search = counts["analyses"]["S3"]["queries"]["N"]
    (tmp / "data" / "cache" / f"{cache_key(search)}.json").unlink()


def m_diagnosis_queries(tmp):
    patch_json(tmp, "results/comparator_diagnosis.json",
               lambda o: o["metadata"].update({"n_queries": 20}))


CASES = [
    ("MH 합산값에 1.02 배", m_mh_ratio_flipped),
    ("RBG 분산의 교차항 제거", m_rbg_term_dropped),
    ("Breslow-Day 이차식 계수 변경", m_expected_a_coefficient),
    ("정보 없는 층도 쓰게 바꿈", m_informative_always_true),
    ("음수 칸 검사 끔", m_cell_check_off),
    ("층 경계에 1년 구멍", m_strata_gap),
    ("층 경계를 겹치게", m_strata_overlap),
    ("층별 건수 N +100", m_counts_value),
    ("저장된 or_mh 1.2 배", m_mh_value),
    ("저장된 판정 뒤집기", m_mh_status),
    ("층 합계 a +5 (C5)", m_strata_sum),
    ("층별 칸 a +3", m_per_stratum_cell),
    ("미달을 통과로 적음", m_hide_failure),
    ("요약의 중앙 변동을 1.0 으로", m_summary_median),
    ("검산 결과값 조작", m_validation_value),
    ("검산 seed 변경", m_validation_seed),
    ("캐시 파일 1개 삭제", m_cache_missing),
    ("진단 질의 수 변경", m_diagnosis_queries),
]

# --------------------------------------------------------------------------- 판정이 바뀌면 안 되는 변경

INVARIANT_SEEDS = [1, 777, 20261205, 99991]
"""SPEC 의 seed(20261204) 가 아닌 값. M1~M5 판정은 seed 와 무관해야 합니다.

`src/validate_mh.py` 머리말이 주장하던 내용인데 확인하는 코드가 없었습니다. 검산이 seed 하나에서만
통과하는 것이라면, 그 검산은 합산식 구현이 맞다는 근거가 되지 못합니다.
"""


def run_invariant_seed(seed: int) -> tuple[bool, str]:
    """다른 seed 로 검산을 돌려 M1~M5 가 그대로 통과하는지 봅니다.

    `-I` 를 쓰지 않습니다. numpy·scipy 가 사용자 site-packages 에 있는 환경이 있습니다
    (`docs/트러블슈팅.md` 6번). 결과는 임시 경로에 씁니다. 저장소 파일은 건드리지 않습니다.
    """
    with tempfile.TemporaryDirectory(prefix="glp1_seed_") as tmpdir:
        tmp = Path(tmpdir)
        prepare(tmp)
        outfile = tmp / "mh_seed.json"
        env = dict(os.environ, PYTHONIOENCODING="utf-8", PYTHONDONTWRITEBYTECODE="1")
        r = subprocess.run([sys.executable, "src/validate_mh.py",
                            "--seed", str(seed), "--out", str(outfile)],
                           cwd=tmp, capture_output=True, text=True,
                           encoding="utf-8", errors="replace", env=env)
        if r.returncode == 2:
            return False, "건너뜀 - numpy·scipy 가 없다 (requirements.txt)"
        if r.returncode != 0 or not outfile.exists():
            tail = [ln for ln in (r.stdout or "").strip().splitlines() if ln.strip()]
            return False, f"검산이 돌지 않음: {tail[-1] if tail else r.returncode}"
        obj = json.loads(outfile.read_text(encoding="utf-8"))
        if obj["seed"] != seed:
            return False, f"기록된 seed 가 다르다: {obj['seed']}"
        bad = [k for k, c in obj["checks"].items() if not c["ok"]]
        if bad:
            return False, "판정이 바뀐 기준: " + ", ".join(bad)
        m1 = obj["checks"]["M1_bias_ln_or"]["value"]
        m3 = obj["checks"]["M3_coverage_95"]["value"]
        return True, f"M1~M5 통과 유지 (M1 {m1:+.5f} · M3 {m3:.5f})"


NOT_COVERED = [
    "층 경계를 어디로 잡아야 하는지 (연말 단위로 이어지는지만 본다)",
    "openFDA 가 돌려준 층별 건수가 FAERS 원본과 맞는지",
    "신고자 유형 외의 교란 (국가·중대성·병용약은 보지 않았다)",
    "몬테카를로 자료 생성 자체가 FAERS 를 닮았는지 (자릿수만 맞췄다)",
    "seed 4개에서 M1~M5 가 통과하는지만 본다. 어떤 seed 에서도 통과한다는 뜻은 아니다",
]


def prepare(tmp: Path) -> None:
    for name in COPY:
        src = ROOT / name
        if src.is_dir():
            shutil.copytree(src, tmp / name)
        elif src.exists():
            shutil.copy2(src, tmp / name)
    for junk in (tmp / "tests" / "__pycache__", tmp / "src" / "__pycache__"):
        shutil.rmtree(junk, ignore_errors=True)


def run_case(name, mutate) -> tuple[bool, str]:
    label, script = RUNNER
    with tempfile.TemporaryDirectory(prefix="glp1_strata_selftest_") as tmpdir:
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
        first = next((ln.strip() for ln in out.splitlines() if ln.startswith("FAIL:")), "")
        if r.returncode == 0:
            return False, f"[{label}] 통과해 버렸다"
        if not reported_failure(out):
            tail = next((ln.strip() for ln in reversed(out.splitlines()) if ln.strip()), "")
            return False, f"[{label}] 검사가 실행되지 못했다 — {tail[:100]}"
        return True, f"[{label}] {first or '종료코드 ' + str(r.returncode)}"


def main() -> int:
    missed = []
    for i, (name, mutate) in enumerate(CASES, 1):
        caught, detail = run_case(name, mutate)
        print(f"  {i:2d}. [{'잡힘' if caught else '놓침'}] {name}")
        print(f"          {detail}")
        if not caught:
            missed.append(name)
    print(f"\n잡힘 {len(CASES) - len(missed)} / {len(CASES)}")
    for n in missed:
        print("  놓침:", n)

    print()
    print("판정이 바뀌면 안 되는 변경 (seed 교체):")
    changed = []
    for seed in INVARIANT_SEEDS:
        same, detail = run_invariant_seed(seed)
        print(f"  seed {seed:<9} [{'그대로' if same else '달라짐'}] {detail}")
        if not same:
            changed.append(seed)
    print()
    print(f"그대로 {len(INVARIANT_SEEDS) - len(changed)} / {len(INVARIANT_SEEDS)}")
    for sd in changed:
        print("  달라짐: seed", sd)
    print("\n이 시험이 덮지 않는 범위:")
    for n in NOT_COVERED:
        print("  -", n)
    return 1 if (missed or changed) else 0


if __name__ == "__main__":
    raise SystemExit(main())
