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

종료코드 0 = 일치, 1 = 불일치.
"""
from __future__ import annotations

import hashlib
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


def sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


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

    print("\n" + ("재실행 일치 확인" if ok else "재실행 결과가 다르다"))
    return 0 if ok else 1


if __name__ == "__main__":
    raise SystemExit(main())
