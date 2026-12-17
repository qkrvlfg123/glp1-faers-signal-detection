"""openFDA 에서 약물 x 이상반응 2x2 집계에 필요한 신고 건수를 수집합니다.

    python src/fetch_counts.py                 # 캐시에 없는 질의만 네트워크로 받습니다
    python src/fetch_counts.py --offline       # 캐시만 사용. 빠진 질의가 있으면 중단
    python src/fetch_counts.py --dry-run       # 질의 문자열만 출력하고 호출하지 않습니다

받는 건수는 네 종류뿐입니다 (SPEC 3절).
    N        전체 신고 건수
    n(D)     약물 D 가 적힌 신고
    n(E)     이상반응군 E 가 적힌 신고
    n(D&E)   둘 다 적힌 신고
b, c, d 칸은 analyze.py 가 뺄셈으로 만듭니다. 같은 수를 두 번 받지 않기 위해서입니다.

분석 종류 (SPEC 6절)
    primary               FAERS 전체
    recent                신고일 2023-01-01 이후
    nonglp1_background    비교군(아래 행)에서 GLP-1 4종 신고를 제외.
                          위 행(a, b)은 primary 와 같고 아래 행만 다시 받습니다.

산출: results/counts.json  (건수 + 그 건수를 받은 질의 문자열 + 수집 메타)
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

for _s in (sys.stdout, sys.stderr):      # 콘솔이 cp949 일 때 한글 출력이 깨지는 것 방지
    try:
        _s.reconfigure(encoding="utf-8")
    except Exception:
        pass

sys.path.insert(0, str(Path(__file__).resolve().parent))

import config as C
from openfda_client import (OpenFDAClient, USER_AGENT, BASE_URL,
                            q_and, q_not_field, q_or_field)

ROOT = Path(__file__).resolve().parents[1]
CACHE_DIR = ROOT / "data" / "cache"
OUT_PATH = ROOT / "results" / "counts.json"

ALL_SPAN = "receivedate:[19000101 TO 20991231]"
RECENT_SPAN = f"receivedate:[{C.RECENT_FROM} TO {C.RECENT_TO}]"
NO_GLP1 = q_not_field(C.DRUG_FIELD, [d["substance"] for d in C.DRUGS])


def drug_q(drug: dict) -> str:
    return f'{C.DRUG_FIELD}:"{drug["substance"]}"'


def event_q(outcome: dict) -> str:
    return q_or_field(C.REACTION_FIELD, outcome["pts"])


def build_queries() -> dict:
    """분석 종류별로 {라벨: 질의문자열}. 라벨이 counts.json 의 키가 된다."""
    q: dict[str, dict[str, str]] = {a: {} for a in C.ANALYSES}

    # ---- primary : FAERS 전체
    p = q["primary"]
    p["N"] = ALL_SPAN
    for d in C.DRUGS:
        p[f"D:{d['key']}"] = drug_q(d)
    for o in C.ALL_OUTCOMES:
        p[f"E:{o['group']}"] = event_q(o)
        for d in C.DRUGS:
            p[f"DE:{d['key']}:{o['group']}"] = q_and(drug_q(d), event_q(o))

    # ---- recent : 같은 구성에 신고일 제한만 더합니다
    r = q["recent"]
    r["N"] = RECENT_SPAN
    for d in C.DRUGS:
        r[f"D:{d['key']}"] = q_and(RECENT_SPAN, drug_q(d))
    for o in C.ALL_OUTCOMES:
        r[f"E:{o['group']}"] = q_and(RECENT_SPAN, event_q(o))
        for d in C.DRUGS:
            r[f"DE:{d['key']}:{o['group']}"] = q_and(RECENT_SPAN, drug_q(d), event_q(o))

    # ---- nonglp1_background : 아래 행만 다시 받습니다 (위 행은 primary 재사용)
    g = q["nonglp1_background"]
    g["N_noglp1"] = q_and(ALL_SPAN, NO_GLP1)
    for o in C.ALL_OUTCOMES:
        g[f"E_noglp1:{o['group']}"] = q_and(event_q(o), NO_GLP1)

    return q


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--offline", action="store_true", help="캐시만 사용")
    ap.add_argument("--dry-run", action="store_true", help="질의만 출력")
    ap.add_argument("--only", help="분석 종류 하나만 (primary/recent/nonglp1_background)")
    args = ap.parse_args()

    queries = build_queries()
    if args.only:
        queries = {args.only: queries[args.only]}

    total_q = sum(len(v) for v in queries.values())
    if args.dry_run:
        for analysis, qs in queries.items():
            print(f"\n## {analysis}  ({len(qs)}개)")
            for label, s in qs.items():
                print(f"  {label}\n      {s}")
        print(f"\n질의 총 {total_q}개")
        return 0

    client = OpenFDAClient(CACHE_DIR, offline=args.offline)
    counts: dict[str, dict] = {}
    done = 0
    for analysis, qs in queries.items():
        got = {}
        for label, s in qs.items():
            got[label] = client.count(s)
            done += 1
            if done % 20 == 0 or done == total_q:
                print(f"  {done}/{total_q}  (네트워크 {client.n_http} / 캐시 {client.n_cached})",
                      flush=True)
        counts[analysis] = {"counts": got, "queries": qs}

    payload = {
        "metadata": {
            "source": "openFDA Drug Adverse Event API",
            "endpoint": BASE_URL,
            "user_agent": USER_AGENT,
            "api_last_updated": client.last_updated,
            "collected_at_utc": _collection_window(queries),
            "n_queries": total_q,
            "n_http_this_run": client.n_http,
            "n_from_cache_this_run": client.n_cached,
            "drug_field": C.DRUG_FIELD,
            "reaction_field": C.REACTION_FIELD,
            "recent_span": RECENT_SPAN,
            "config_fingerprint": _config_fingerprint(),
        },
        "analyses": counts,
    }
    OUT_PATH.parent.mkdir(parents=True, exist_ok=True)
    OUT_PATH.write_text(json.dumps(payload, ensure_ascii=False, indent=2, sort_keys=True) + "\n",
                        encoding="utf-8", newline="\n")
    print(f"\n저장: {OUT_PATH.relative_to(ROOT)}")
    print(f"  FAERS 갱신일 {client.last_updated} · 질의 {total_q}개 "
          f"(네트워크 {client.n_http} / 캐시 {client.n_cached})")
    return 0


def _collection_window(queries: dict) -> dict:
    """이 파일이 쓰는 질의들의 응답이 언제 받아진 것인지.

    캐시 폴더 전체를 세지 않습니다. 폴더에는 다른 스크립트(data_checks.py)의 응답도 들어 있어서,
    그쪽이 늘어나면 이 파일이 바뀌어 재실행 비교가 깨집니다.
    """
    from openfda_client import cache_key
    stamps, n = [], 0
    for qs in queries.values():
        for search in qs.values():
            path = CACHE_DIR / f"{cache_key(search)}.json"
            if not path.exists():
                continue
            n += 1
            rec = json.loads(path.read_text(encoding="utf-8"))
            if rec.get("fetched_at"):
                stamps.append(rec["fetched_at"])
    return {"first": min(stamps) if stamps else None,
            "last": max(stamps) if stamps else None,
            "n_cache_files_used": n}


def _config_fingerprint() -> str:
    import hashlib
    src = (Path(__file__).resolve().parent / "config.py").read_bytes()
    return hashlib.sha256(src).hexdigest()[:16]


if __name__ == "__main__":
    raise SystemExit(main())
