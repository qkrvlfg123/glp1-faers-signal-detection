"""시기 층별 2×2 집계를 openFDA 에서 받습니다. 3단계 (`SPEC_민감도.md`).

    python src/fetch_strata.py                # 캐시에 없는 질의만 받습니다
    python src/fetch_strata.py --offline      # 캐시만 사용. 빠진 질의가 있으면 중단
    python src/fetch_strata.py --dry-run      # 질의 문자열만 출력

1단계와 같은 네 종류를 층마다 받습니다 (N, n(D), n(E), n(D&E)).
층 조건은 `receivedate:[from TO to]` 이고 경계는 `config.STRATA` 에 고정돼 있습니다.

질의 수 = 층 4 × (1 + 약물 4 + 이상반응 17 + 약물 4 × 이상반응 17) = 360.
openFDA 는 API 키 없이 하루 1,000건이라 층을 더 쪼개지 않습니다.

산출: results/strata_counts.json (건수 + 질의 문자열 + 수집 메타)
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

for _s in (sys.stdout, sys.stderr):
    try:
        _s.reconfigure(encoding="utf-8")
    except Exception:
        pass

sys.path.insert(0, str(Path(__file__).resolve().parent))

import config as C
from fetch_counts import _config_fingerprint
from openfda_client import OpenFDAClient, cache_key, q_and

ROOT = Path(__file__).resolve().parents[1]
CACHE_DIR = ROOT / "data" / "cache"
OUT_PATH = ROOT / "results" / "strata_counts.json"


def span(st: dict) -> str:
    return f"receivedate:[{st['from']} TO {st['to']}]"


def drug_q(drug: dict) -> str:
    return f'{C.DRUG_FIELD}:"{drug["substance"]}"'


def event_q(outcome: dict) -> str:
    from openfda_client import q_or_field
    return q_or_field(C.REACTION_FIELD, outcome["pts"])


def build_queries() -> dict:
    """{층키: {라벨: 질의}}. 라벨은 strata_counts.json 의 키가 된다."""
    q: dict[str, dict[str, str]] = {}
    for st in C.STRATA:
        s = span(st)
        block = {"N": s}
        for d in C.DRUGS:
            block[f"D:{d['key']}"] = q_and(s, drug_q(d))
        for o in C.ALL_OUTCOMES:
            block[f"E:{o['group']}"] = q_and(s, event_q(o))
            for d in C.DRUGS:
                block[f"DE:{d['key']}:{o['group']}"] = q_and(s, drug_q(d), event_q(o))
        q[st["key"]] = block
    return q


def _collection_window(queries: dict) -> dict:
    """이 파일이 쓰는 질의의 응답만 센다. 캐시 폴더 전체를 세면 다른 스크립트가 늘 때 깨진다."""
    stamps, n = [], 0
    for block in queries.values():
        for search in block.values():
            path = CACHE_DIR / f"{cache_key(search)}.json"
            if path.exists():
                rec = json.loads(path.read_text(encoding="utf-8"))
                if rec.get("fetched_at"):
                    stamps.append(rec["fetched_at"])
                n += 1
    stamps.sort()
    return {"first": stamps[0] if stamps else None,
            "last": stamps[-1] if stamps else None,
            "n_cache_files_used": n}


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--offline", action="store_true", help="캐시만 사용")
    ap.add_argument("--dry-run", action="store_true", help="질의만 출력")
    args = ap.parse_args()

    queries = build_queries()
    total = sum(len(b) for b in queries.values())
    if args.dry_run:
        for key, block in queries.items():
            print(f"[{key}]")
            for label, search in block.items():
                print(f"  {label}: {search}")
        print(f"\n질의 {total}개")
        return 0

    client = OpenFDAClient(CACHE_DIR, offline=args.offline)
    out: dict = {"analyses": {}, "metadata": {}}
    done = 0
    for st in C.STRATA:
        block = queries[st["key"]]
        counts = {}
        for label, search in block.items():
            counts[label] = client.count(search)
            done += 1
            if done % 40 == 0 or done == total:
                print(f"  {done}/{total}")
        out["analyses"][st["key"]] = {
            "stratum": {k: st[k] for k in ("key", "from", "to", "label", "note")},
            "counts": counts, "queries": block}

    out["metadata"] = {
        "n_queries": total,
        "n_strata": len(C.STRATA),
        "faers_last_updated": client.last_updated,
        "collected_at_utc": _collection_window(queries),
        "drug_field": C.DRUG_FIELD, "reaction_field": C.REACTION_FIELD,
        "config_fingerprint": _config_fingerprint(),
    }
    OUT_PATH.write_text(json.dumps(out, ensure_ascii=False, indent=1, sort_keys=True) + "\n",
                        encoding="utf-8", newline="\n")
    print(f"\n{OUT_PATH.relative_to(ROOT)} 작성: 층 {len(C.STRATA)}개, 건수 {total}개")
    for st in C.STRATA:
        c = out["analyses"][st["key"]]["counts"]
        print(f"  {st['key']} {st['label']:10s} 전체 {c['N']:>10,}  "
              + "  ".join(f"{d['key'][:4]} {c['D:' + d['key']]:>7,}" for d in C.DRUGS))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
