"""환경이 달라도 같은 결과가 나오는지 확인합니다. 커밋된 산출물과 값 단위로 대조.

    python src/check_portable.py                      # 기준 = git HEAD 의 커밋본
    python src/check_portable.py --baseline <폴더>     # 기준 = 그 폴더 (results/, docs/ 를 담은 폴더)

`src/check_rerun.py` 와 나누는 역할
    check_rerun    같은 기계·같은 환경에서 두 번 돌려 **바이트가 같은지**
    check_portable 다른 기계·다른 파이썬에서 돌린 결과가 **값으로 같은지**

둘을 나눈 이유는 바이트 일치가 환경 간에는 성립하지 않기 때문입니다. 측정해 보면
파이썬 버전 문자열, scipy 유무, 그리고 꼬리에서 계산한 p 값이 환경마다 다릅니다.
p 값이 다른 것은 `math.exp` · `math.log` · `math.lgamma` 가 플랫폼 libm 마다
마지막 자리에서 갈리기 때문이고, 그 차이가 누적되는 자리가 1e-200 수준의 꼬리입니다.

그래서 키마다 다르게 봅니다.
    판정        status · signal_* · heterogeneous · ok 같은 값. **반드시 같아야 합니다**
    정수·문자열 그대로 같아야 합니다
    일반 실수   상대오차 1e-12 까지 허용 (ROR · PRR · IC · MH)
    꼬리 p 값   상대오차 1e-6 까지 허용 (chi2_p · bd_p, 또는 1e-8 미만의 값)
    환경 유래   python · numpy 버전, scipy 가용성·대조오차, 이번 실행의 네트워크 횟수.
                달라도 통과시키되 무엇이 달랐는지 전부 적습니다

종료코드 0 = 값이 같습니다, 1 = 다릅니다, 2 = 기준을 읽을 수 없습니다.
"""
from __future__ import annotations

import argparse
import csv
import io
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

# 기준과 맞춰 볼 산출물. 없으면 그 사실을 적고 넘어간다
TARGETS = [
    "results/counts.json", "results/signals.json", "results/signals.csv",
    "results/summary.json", "results/sensitivity_changes.csv", "results/metadata.json",
    "results/quiz_items.json", "results/quiz_items.csv",
    "results/strata_counts.json", "results/strata_mh.json", "results/strata_mh.csv",
    "results/strata_summary.json", "results/comparator_diagnosis.json",
    "results/data_checks.json", "results/mh_validation.json",
    "docs/퀴즈문항.md",
]

# 판정값. 하나라도 어긋나면 결론이 달라집니다
VERDICT_KEYS = {
    "status", "status_mh", "status_primary", "status_qual", "answer",
    "signal_ror", "signal_prr", "signal_ic", "signal_all3", "signal_any", "signal",
    "heterogeneous", "enough_cases", "informative", "in_table",
    "ok", "all_passed", "all_criteria_passed", "hypothesis_supported",
    "positive_all_signal", "negative_any_signal", "negative_control_ratio_gt1",
}

# 환경이 바뀌면 달라지는 것이 맞는 값
ENV_KEYS = {
    "python", "numpy", "scipy_available", "note",
    "max_abs_diff_chi2_p", "chi2_sf_max_abs_err_vs_scipy", "worst_at",
    "n_http_this_run", "n_from_cache_this_run",
}

# 아래가 통째로 환경에 달린 자리. scipy 가 없는 환경에서는 키 구성까지 달라집니다
# (scipy_available / note 만 남고 max_abs_diff_chi2_p · n_compared · worst_at 가 사라집니다).
ENV_PATH_PREFIXES = (
    "metadata.json.crosscheck_chi2_p_vs_scipy",
)

# 꼬리에서 계산해 libm 차이가 드러나는 값
TAIL_KEYS = {"chi2_p", "bd_p", "p", "bd_chi2", "chi2"}

REL_NORMAL = 1e-12
REL_TAIL = 1e-6
TAIL_BELOW = 1e-8       # 이 값보다 작은 실수는 키와 무관하게 꼬리로 본다


class Report:
    def __init__(self) -> None:
        self.n_exact = 0
        self.n_within = 0           # 허용 오차 안
        self.env: list[str] = []
        self.bad: list[str] = []
        self.bad_verdict: list[str] = []
        self.worst_rel = 0.0
        self.worst_at = ""

    def ok(self) -> bool:
        return not self.bad and not self.bad_verdict


def rel_diff(a: float, b: float) -> float:
    if a == b:
        return 0.0
    scale = max(abs(a), abs(b))
    return abs(a - b) / scale if scale else abs(a - b)


def is_env(path: str, key: str) -> bool:
    return key in ENV_KEYS or path.startswith(ENV_PATH_PREFIXES)


def compare(base, new, path: str, key: str, rep: Report) -> None:
    """같은 자리의 두 값을 비교한다. 어긋나면 rep 에 쌓는다."""
    if is_env(path, key):
        if base != new:
            rep.env.append(f"{path}: {base!r} -> {new!r}")
        else:
            rep.n_exact += 1
        return

    if isinstance(base, dict) and isinstance(new, dict):
        for k in sorted(set(base) | set(new)):
            if k not in base or k not in new:
                where = f"{path}.{k}"
                side = "기준에만" if k in base else "이 환경에만"
                if is_env(where, k):
                    rep.env.append(f"{where}: {side} 있다")
                else:
                    rep.bad.append(f"{where}: {side} 있다")
                continue
            compare(base[k], new[k], f"{path}.{k}", k, rep)
        return

    if isinstance(base, list) and isinstance(new, list):
        if len(base) != len(new):
            rep.bad.append(f"{path}: 길이 {len(base)} -> {len(new)}")
            return
        for i, (x, y) in enumerate(zip(base, new)):
            compare(x, y, f"{path}[{i}]", key, rep)
        return

    if isinstance(base, bool) or isinstance(new, bool):
        if base != new:
            (rep.bad_verdict if key in VERDICT_KEYS else rep.bad).append(
                f"{path}: {base!r} -> {new!r}")
        else:
            rep.n_exact += 1
        return

    if isinstance(base, (int, float)) and isinstance(new, (int, float)):
        # **판정은 형에 상관없이 그대로 같아야 합니다.** 머리글이 "반드시 같아야 한다" 고
        # 적었는데, 숫자일 때는 허용 오차를 받고 있었습니다. 지금 판정 키는 전부 bool·str
        # 이라 새는 자리가 없지만, 나중에 숫자 판정이 생기면 조용히 새기 시작합니다.
        # 역방향 시험을 쓰다가 찾았습니다 (D57)
        if key in VERDICT_KEYS:
            if float(base) != float(new):
                rep.bad_verdict.append(f"{path}: {base!r} -> {new!r}  (판정은 허용 오차가 없다)")
            else:
                rep.n_exact += 1
            return
        if isinstance(base, int) and isinstance(new, int):
            if base != new:
                rep.bad.append(f"{path}: {base} -> {new}")
            else:
                rep.n_exact += 1
            return
        d = rel_diff(float(base), float(new))
        if d > rep.worst_rel:
            rep.worst_rel, rep.worst_at = d, path
        if d == 0.0:
            rep.n_exact += 1
            return
        tail = key in TAIL_KEYS or max(abs(base), abs(new)) < TAIL_BELOW
        limit = REL_TAIL if tail else REL_NORMAL
        if d <= limit:
            rep.n_within += 1
        else:
            rep.bad.append(f"{path}: {base!r} -> {new!r}  (상대오차 {d:.3e} > {limit:.0e})")
        return

    if base != new:
        (rep.bad_verdict if key in VERDICT_KEYS else rep.bad).append(
            f"{path}: {base!r} -> {new!r}")
    else:
        rep.n_exact += 1


def as_number(s: str):
    try:
        return int(s)
    except ValueError:
        pass
    try:
        return float(s)
    except ValueError:
        return None


def compare_csv(base_text: str, new_text: str, name: str, rep: Report) -> None:
    br = list(csv.DictReader(io.StringIO(base_text)))
    nr = list(csv.DictReader(io.StringIO(new_text)))
    if len(br) != len(nr):
        rep.bad.append(f"{name}: 행 수 {len(br)} -> {len(nr)}")
        return
    for i, (b, n) in enumerate(zip(br, nr)):
        if set(b) != set(n):
            rep.bad.append(f"{name}[{i}]: 열 구성이 다르다")
            continue
        for col in b:
            x, y = b[col], n[col]
            bx, ny = as_number(x), as_number(y)
            if bx is None or ny is None:
                compare(x, y, f"{name}[{i}].{col}", col, rep)
            else:
                compare(bx, ny, f"{name}[{i}].{col}", col, rep)


def read_baseline(rel: str, baseline: Path | None) -> str | None:
    """기준 파일의 내용. baseline 이 없으면 git HEAD 에서 읽는다."""
    if baseline is not None:
        p = baseline / rel
        return p.read_text(encoding="utf-8") if p.exists() else None
    r = subprocess.run(["git", "-C", str(ROOT), "show", f"HEAD:{rel}"],
                       capture_output=True, text=True, encoding="utf-8", errors="replace")
    return r.stdout if r.returncode == 0 else None


def regenerate(tmp: Path) -> list[str]:
    """임시 폴더에서 산출물을 처음부터 다시 만든다. 건너뛴 단계 이름을 돌려준다."""
    shutil.copytree(ROOT / "src", tmp / "src")
    shutil.copytree(ROOT / "data" / "cache", tmp / "data" / "cache")
    shutil.copytree(ROOT / "data" / "sources", tmp / "data" / "sources")
    for doc in ("SPEC_문항.md", "SPEC_민감도.md"):
        shutil.copy2(ROOT / doc, tmp / doc)
    (tmp / "results").mkdir(parents=True, exist_ok=True)
    (tmp / "docs").mkdir(parents=True, exist_ok=True)

    steps = [
        (["-I", "src/fetch_counts.py", "--offline"], True),
        (["-I", "src/analyze.py"], True),
        (["-I", "src/make_quiz_items.py"], True),
        (["-I", "src/fetch_strata.py", "--offline"], True),
        (["-I", "src/analyze_strata.py"], True),
        (["-I", "src/diagnose_comparator.py", "--offline"], True),
        (["-I", "src/data_checks.py", "--offline"], True),
        (["src/validate_mh.py"], False),     # numpy·scipy 가 필요해 없으면 건너뛴다
    ]
    skipped = []
    env = dict(os.environ, PYTHONIOENCODING="utf-8", PYTHONDONTWRITEBYTECODE="1")
    for args, required in steps:
        r = subprocess.run([sys.executable, *args], cwd=tmp, capture_output=True,
                           text=True, encoding="utf-8", errors="replace", env=env)
        if r.returncode == 0:
            continue
        if not required and r.returncode == 2:
            skipped.append(args[-1])
            continue
        print(r.stdout)
        print(r.stderr, file=sys.stderr)
        raise SystemExit(f"재생성 실패: {' '.join(args)}")
    return skipped


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--baseline", help="기준 폴더 (생략하면 git HEAD)")
    args = ap.parse_args()
    baseline = Path(args.baseline).resolve() if args.baseline else None

    if baseline is None:
        probe = subprocess.run(["git", "-C", str(ROOT), "rev-parse", "HEAD"],
                               capture_output=True, text=True)
        if probe.returncode != 0:
            print("git 저장소가 아니라 커밋본을 읽을 수 없다. --baseline 으로 기준 폴더를 준다.")
            return 2
        print(f"기준: git HEAD {probe.stdout.strip()[:12]}")
    else:
        print(f"기준: {baseline}")

    rep = Report()
    with tempfile.TemporaryDirectory(prefix="glp1_portable_") as td:
        tmp = Path(td)
        print(f"이 환경에서 재생성 중 (python {sys.version.split()[0]}, 네트워크 없음) ...")
        skipped = regenerate(tmp)
        if skipped:
            print(f"  건너뜀: {', '.join(skipped)} (numpy·scipy 없음)")

        print("\n## 값 대조")
        for rel in TARGETS:
            base_text = read_baseline(rel, baseline)
            new_path = tmp / rel
            if base_text is None:
                print(f"  [기준 없음] {rel}")
                continue
            if not new_path.exists():
                print(f"  [산출 없음] {rel}")
                continue
            before = len(rep.bad) + len(rep.bad_verdict)
            if rel.endswith(".json"):
                compare(json.loads(base_text),
                        json.loads(new_path.read_text(encoding="utf-8")),
                        Path(rel).name, "", rep)
            elif rel.endswith(".csv"):
                compare_csv(base_text, new_path.read_text(encoding="utf-8"),
                            Path(rel).name, rep)
            else:
                compare(base_text, new_path.read_text(encoding="utf-8"),
                        Path(rel).name, "", rep)
            n_new = len(rep.bad) + len(rep.bad_verdict) - before
            print(f"  [{'같음' if n_new == 0 else '다름'}] {rel}"
                  + (f"  어긋난 자리 {n_new}개" if n_new else ""))

    print(f"\n## 요약")
    print(f"  그대로 같은 값      {rep.n_exact:,}개")
    print(f"  허용 오차 안        {rep.n_within:,}개"
          + (f"  (최대 상대오차 {rep.worst_rel:.3e} @ {rep.worst_at})"
             if rep.n_within else ""))
    print(f"  환경 유래 차이      {len(rep.env)}개")
    for line in rep.env:
        print(f"    - {line}")
    if rep.bad_verdict:
        print(f"  판정 불일치         {len(rep.bad_verdict)}개  ← 결론이 달라진다")
        for line in rep.bad_verdict[:20]:
            print(f"    - {line}")
    if rep.bad:
        print(f"  값 불일치           {len(rep.bad)}개")
        for line in rep.bad[:20]:
            print(f"    - {line}")
        if len(rep.bad) > 20:
            print(f"    ... 그 밖 {len(rep.bad) - 20}개")

    print("\n" + ("환경이 달라도 값이 같다" if rep.ok() else "값이 다르다"))
    return 0 if rep.ok() else 1


if __name__ == "__main__":
    raise SystemExit(main())
