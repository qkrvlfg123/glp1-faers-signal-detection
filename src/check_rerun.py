"""재실행 일치 검증 — 같은 입력으로 두 번 돌려 같은 결과가 나오는지 확인합니다.

    python src/check_rerun.py

하는 일
    1. src/, data/cache/, data/sources/ 를 임시 폴더로 복사합니다.
    2. 그 안에서 1·2·3단계 스크립트를 처음부터 다시 돌립니다
       (fetch_counts --offline → analyze → make_quiz_items → fetch_strata --offline
        → analyze_strata → diagnose_comparator --offline → data_checks --offline).
       네트워크를 쓰지 않으므로 캐시에 담긴 2026-10-28 응답이 그대로 재사용됩니다.
       이때 PYTHONHASHSEED 를 저장소 결과를 만든 실행과 다른 값으로 줍니다. 이 분석에는 난수가
       없지만, set·dict 순회 순서가 결과에 섞여 있으면 해시 시드가 바뀔 때 드러납니다.
    3. 새로 만든 results/ 파일과 저장소의 results/ 파일을 sha256 으로 비교합니다.

counts.json 은 "이번 실행에서 네트워크를 몇 번 탔는지"를 메타에 적습니다.
처음 수집한 실행은 198/0, 캐시만 쓴 실행은 0/198 이므로 이 두 키는 당연히 달라집니다.
그래서 counts.json 은 데이터 부분(`analyses`)만 비교하고, 달라진 메타 키는 이름을 적어 보여 줍니다.
나머지 파일은 바이트가 완전히 같아야 통과합니다.

기준 환경
    바이트 일치는 **저장소 results/ 를 만든 그 환경 안에서만** 성립합니다 (DECISIONS.md D27).
    파이썬·libm·scipy 가 바뀌면 꼬리 p 값이 마지막 자리에서 갈리고 버전 문자열도 달라집니다.
    그래서 먼저 results/metadata.json 의 `analysis_run.python` 과 지금 돌리는 파이썬을
    맞춰 봅니다.
        같으면  예전처럼 바이트가 같아야 통과합니다.
        다르면  비교는 그대로 하되, 달라진 자리마다 성격을 가립니다. 끝자리 차이(상대오차
                1e-12 이하)와 환경 유래 자리만 남으면 "여기서는 못 본다" 로 끝냅니다.
                그 밖의 차이가 하나라도 있으면 불일치입니다.
    환경이 다를 때 값이 같은지는 src/check_portable.py 가 봅니다.

종료코드 0 = 일치, 1 = 불일치, 2 = 기준 환경이 아니라 바이트 비교를 못 했다.
"""
from __future__ import annotations

import csv
import hashlib
import json
import os
import platform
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
BYTE_EQUAL = ["signals.json", "signals.csv", "summary.json",
              "sensitivity_changes.csv", "metadata.json",
              "quiz_items.json", "quiz_items.csv",
              "strata_counts.json", "strata_mh.json", "strata_mh.csv",
              "strata_summary.json", "comparator_diagnosis.json",
              "data_checks.json"]
# mh_validation.json 은 뺍니다. 20,000회 반복이 3~4초라 시간 때문은 아니고, 이 파일에
# numpy 버전 문자열과 scipy 대조 오차(4e-15 수준)가 들어 있어 환경이 바뀌면 바이트가 달라집니다.
# 대신 CI 가 src/validate_mh.py 를 실제로 돌려 M1~M5 판정을 다시 만들고,
# 값의 범위는 tests/test_strata.py 가, seed 무관함은 tests/selftest_strata_mutations.py 가 봅니다.
# results/ 밖의 산출물. 문항표 본문도 같아야 합니다
DOC_EQUAL = ["docs/퀴즈문항.md"]
# 실행마다 당연히 달라지는 키. 이유를 적어 둡니다.
VOLATILE_META = {
    "n_http_this_run": "이번 실행에서 네트워크를 탄 횟수",
    "n_from_cache_this_run": "이번 실행에서 캐시를 쓴 횟수",
}
# 환경이 바뀌면 달라지는 자리. 바이트 비교가 성립하지 않는 환경(아래 baseline_python 참고)
# 에서만 이유를 붙여 보여 줍니다. 같은 환경이면 이 자리도 같아야 합니다.
ENV_DEPENDENT = {
    "analysis_run.python": "결과를 만든 파이썬 버전",
    "crosscheck_chi2_p_vs_scipy.worst_at":
        "scipy 와 가장 많이 벌어진 줄. 그 차이가 4e-15 라 여러 줄이 같은 값으로 묶이고, "
        "먼저 걸린 줄이 적힙니다. scipy·libm 이 바뀌면 묶이는 줄이 달라집니다",
}
# 끝자리 차이로 볼 상대오차. check_portable 의 일반 실수 기준과 같은 값입니다.
ULP_TOL = 1e-12


def sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def baseline_python() -> str | None:
    """저장소 results/ 를 만든 실행의 파이썬 버전. metadata.json 에 적혀 있습니다."""
    p = ROOT / "results" / "metadata.json"
    if not p.is_file():
        return None
    try:
        return json.loads(p.read_text(encoding="utf-8"))["analysis_run"]["python"]
    except Exception:
        return None


def walk(obj, path: str = ""):
    """JSON 을 (경로, 홑값) 으로 펼칩니다. 목록은 자리번호로 들어갑니다.
    목록을 통째로 두면 줄 하나의 끝자리 차이가 배열 전체의 차이로 잡혀, 성격을
    가릴 수 없고 출력도 감당이 안 됩니다. 순서가 바뀌면 자리마다 차이로 드러납니다."""
    if isinstance(obj, dict):
        for k, v in obj.items():
            yield from walk(v, f"{path}.{k}" if path else str(k))
    elif isinstance(obj, list):
        yield f"{path}[].길이", len(obj)
        for i, v in enumerate(obj):
            yield from walk(v, f"{path}[{i}]")
    else:
        yield path, obj


def near(a, b) -> bool:
    """둘 다 수이고 상대오차가 끝자리 수준이면 참."""
    if isinstance(a, bool) or isinstance(b, bool):
        return False
    if not (isinstance(a, (int, float)) and isinstance(b, (int, float))):
        return False
    if a == b:
        return True
    scale = max(abs(a), abs(b))
    return scale > 0 and abs(a - b) / scale <= ULP_TOL


def diffs_of(old: Path, new: Path) -> list[tuple[str, object, object]]:
    """같지 않은 자리를 (경로, 저장소값, 재실행값) 으로 모읍니다.
    JSON 은 키 경로로, CSV 는 '줄:열이름' 으로 짚습니다. 읽지 못하면 빈 목록을
    돌려주어 호출한 쪽이 '성격을 가리지 못했다' 로 다루게 합니다."""
    try:
        if old.suffix == ".json":
            a = dict(walk(json.loads(old.read_text(encoding="utf-8"))))
            b = dict(walk(json.loads(new.read_text(encoding="utf-8"))))
            return [(k, a.get(k), b.get(k)) for k in sorted(set(a) | set(b))
                    if a.get(k) != b.get(k)]
        ra = list(csv.DictReader(old.open(encoding="utf-8")))
        rb = list(csv.DictReader(new.open(encoding="utf-8")))
        if len(ra) != len(rb):
            return [("줄 수", len(ra), len(rb))]
        out = []
        for i, (x, y) in enumerate(zip(ra, rb), 2):
            for k in x:
                if x[k] != y.get(k):
                    out.append((f"{i}줄:{k}", x[k], y.get(k)))
        return out
    except Exception:
        return []


def as_num(v):
    try:
        return float(v)
    except (TypeError, ValueError):
        return v


def short(v, n: int = 60) -> str:
    s = str(v)
    return s if len(s) <= n else s[:n] + "…"


def env_reason(path: str) -> str | None:
    """경로가 환경 유래 자리이거나 그 아래이면 이유를 돌려줍니다."""
    key = path.split(":")[-1] if ":" in path else path
    for p, why in ENV_DEPENDENT.items():
        if key == p or key.startswith(p + ".") or key.startswith(p + "["):
            return why
    return None


def classify(ds: list[tuple[str, object, object]]) -> tuple[list, list]:
    """차이를 (환경 유래·끝자리, 그 밖) 으로 가릅니다."""
    env, real = [], []
    for path, a, b in ds:
        why = env_reason(path)
        if why:
            env.append((path, a, b, why))
        elif near(as_num(a), as_num(b)):
            env.append((path, a, b, "끝자리"))
        else:
            real.append((path, a, b))
    return env, real


# 저장소의 results/ 를 만든 실행과 일부러 다른 값. 같은 값이면 순서 의존을 못 잡습니다
HASHSEED = "424242"


def run(cmd: list[str], cwd: Path) -> None:
    env = dict(os.environ, PYTHONIOENCODING="utf-8", PYTHONHASHSEED=HASHSEED)
    r = subprocess.run(cmd, cwd=cwd, capture_output=True, text=True,
                       encoding="utf-8", errors="replace", env=env)
    if r.returncode != 0:
        print(r.stdout)
        print(r.stderr, file=sys.stderr)
        raise SystemExit(f"실행 실패: {' '.join(cmd)}")


def main() -> int:
    ok = True
    # 바이트 비교는 **저장소 결과를 만든 그 환경**에서만 성립합니다 (DECISIONS.md D27).
    # 다른 환경이면 꼬리 p 값이 libm 끝자리에서 갈리고 버전 문자열도 달라집니다.
    # 그 경우를 "재실행 결과가 다르다" 로 적으면 분석이 재현되지 않는다는 말로 읽힙니다.
    # 그래서 환경부터 보고, 다르면 종료코드 2 로 "여기서는 못 본다" 를 돌려줍니다.
    base_py, here_py = baseline_python(), platform.python_version()
    same_env = base_py == here_py
    if not same_env:
        print(f"[기준 환경이 아니다] 저장소 결과는 파이썬 {base_py} 에서 나왔고 "
              f"여기는 {here_py} 입니다.")
        print("  바이트 일치는 같은 환경 안에서만 성립합니다 (DECISIONS.md D27).")
        print("  환경이 다를 때 값이 같은지는 src/check_portable.py 가 봅니다.")
        print("  아래는 무엇이 달랐는지 성격을 가려 적은 것입니다.\n")
    unexplained = []
    with tempfile.TemporaryDirectory(prefix="glp1_rerun_") as tmpdir:
        tmp = Path(tmpdir)
        shutil.copytree(ROOT / "src", tmp / "src")
        shutil.copytree(ROOT / "data" / "cache", tmp / "data" / "cache")
        shutil.copytree(ROOT / "data" / "sources", tmp / "data" / "sources")
        shutil.copy2(ROOT / "SPEC_문항.md", tmp / "SPEC_문항.md")
        shutil.copy2(ROOT / "SPEC_민감도.md", tmp / "SPEC_민감도.md")
        (tmp / "results").mkdir(parents=True, exist_ok=True)
        (tmp / "docs").mkdir(parents=True, exist_ok=True)

        print(f"재실행 중 (캐시만 사용, 네트워크 없음, PYTHONHASHSEED={HASHSEED}) ...")
        run([sys.executable, "-I", "src/fetch_counts.py", "--offline"], tmp)
        run([sys.executable, "-I", "src/analyze.py"], tmp)
        run([sys.executable, "-I", "src/make_quiz_items.py"], tmp)
        run([sys.executable, "-I", "src/fetch_strata.py", "--offline"], tmp)
        run([sys.executable, "-I", "src/analyze_strata.py"], tmp)
        run([sys.executable, "-I", "src/diagnose_comparator.py", "--offline"], tmp)
        run([sys.executable, "-I", "src/data_checks.py", "--offline"], tmp)

        print("\n## 바이트 비교")
        for name in BYTE_EQUAL:
            a, b = ROOT / "results" / name, tmp / "results" / name
            if not b.exists():
                print(f"  [실패] {name}: 재실행 산출물이 없다")
                ok = False
                continue
            ha, hb = sha256(a), sha256(b)
            same = ha == hb
            ok &= same
            print(f"  [{'일치' if same else '불일치'}] {name}  {ha[:16]} / {hb[:16]}")
            if same or same_env:
                continue
            # 환경이 다를 때만, 그 차이가 환경으로 설명되는지 가려 적습니다.
            ds = diffs_of(a, b)
            if not ds:
                unexplained.append(f"{name}: 성격을 가리지 못했다")
                print("      차이의 성격을 가리지 못했다")
                continue
            env, real = classify(ds)
            for path, x, y, why in env[:3]:
                print(f"      [환경 유래] {path}: {short(x)} -> {short(y)}  ({why})")
            if len(env) > 3:
                print(f"      [환경 유래] 그 밖 {len(env) - 3}곳도 같은 성격이다")
            for path, x, y in real[:5]:
                print(f"      [환경으로 설명 안 됨] {path}: {short(x)} -> {short(y)}")
            if real:
                unexplained.append(f"{name}: {len(real)}곳")

        print("\n## 문항표 (results/ 밖)")
        for rel in DOC_EQUAL:
            a, b = ROOT / rel, tmp / rel
            if not b.exists():
                print(f"  [실패] {rel}: 재실행 산출물이 없다")
                ok = False
                continue
            ha, hb = sha256(a), sha256(b)
            same = ha == hb
            ok &= same
            print(f"  [{'일치' if same else '불일치'}] {rel}  {ha[:16]} / {hb[:16]}")

        print("## counts.json")
        old = json.loads((ROOT / "results" / "counts.json").read_text(encoding="utf-8"))
        new = json.loads((tmp / "results" / "counts.json").read_text(encoding="utf-8"))
        data_same = old["analyses"] == new["analyses"]
        ok &= data_same
        n = sum(len(v["counts"]) for v in old["analyses"].values())
        print(f"  [{'일치' if data_same else '불일치'}] analyses (건수 {n}개와 질의 문자열)")
        diff = [k for k in set(old["metadata"]) | set(new["metadata"])
                if old["metadata"].get(k) != new["metadata"].get(k)]
        for k in sorted(diff):
            tag = "예상된 차이" if k in VOLATILE_META else "예상 못한 차이"
            note = VOLATILE_META.get(k, "")
            print(f"  [{tag}] metadata.{k}: {old['metadata'].get(k)} -> "
                  f"{new['metadata'].get(k)}  {note}")
            if k not in VOLATILE_META:
                ok = False

    if ok:
        print("\n재실행 일치 확인")
        return 0
    if same_env:
        print("\n재실행 결과가 다르다 (같은 환경인데 달랐다)")
        return 1
    if unexplained:
        print("\n재실행 결과가 다르다 — 환경으로 설명되지 않는 차이가 있다: "
              + ", ".join(unexplained))
        return 1
    print("\n이 환경에서는 바이트 비교를 못 한다 — 달라진 자리가 모두 환경 유래다.")
    print("값이 같은지는 src/check_portable.py 로 보라.")
    return 2


if __name__ == "__main__":
    raise SystemExit(main())
