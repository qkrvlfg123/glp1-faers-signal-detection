"""시기 보정이 실패한 이유를 좁히는 진단. 신고자 유형으로 층화해 대조 항목만 봅니다.

    python src/diagnose_comparator.py             # 캐시에 없는 질의만 받습니다
    python src/diagnose_comparator.py --offline   # 캐시만 사용

`SPEC_민감도.md` 7절. 시기 층화로는 음성 대조가 1 로 돌아오지 않았습니다.
남은 가설은 비교군과 GLP-1 신고가 **신고자 유형**에서 다르다는 것입니다.

층은 둘입니다 (`primarysource.qualification`).
    consumer      5          소비자·환자 본인
    professional  1, 2, 3    의사·약사·기타 의료전문가

대조 항목(양성 1개, 음성 2개)만 봅니다. 주된 분석을 다시 하는 것이 아닙니다.
질의 40개. 산출: results/comparator_diagnosis.json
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
import mantel_haenszel as MH
from disproportionality import cells_from_totals, ror
from fetch_counts import _config_fingerprint
from openfda_client import OpenFDAClient, q_and, q_or_field

ROOT = Path(__file__).resolve().parents[1]
CACHE_DIR = ROOT / "data" / "cache"
OUT = ROOT / "results" / "comparator_diagnosis.json"

QUAL_FIELD = "primarysource.qualification"
LAYERS = [
    {"key": "consumer", "label": "소비자 신고", "codes": ["5"]},
    {"key": "professional", "label": "의료전문가 신고", "codes": ["1", "2", "3"]},
]


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--offline", action="store_true")
    args = ap.parse_args()

    client = OpenFDAClient(CACHE_DIR, offline=args.offline)
    controls = C.CONTROLS
    blocks, n_q = {}, 0

    for layer in LAYERS:
        qual = q_or_field(QUAL_FIELD, layer["codes"])
        counts, queries = {}, {}
        queries["N"] = qual
        for d in C.DRUGS:
            queries[f"D:{d['key']}"] = q_and(qual, f'{C.DRUG_FIELD}:"{d["substance"]}"')
        for o in controls:
            ev = q_or_field(C.REACTION_FIELD, o["pts"])
            queries[f"E:{o['group']}"] = q_and(qual, ev)
            for d in C.DRUGS:
                queries[f"DE:{d['key']}:{o['group']}"] = q_and(
                    qual, f'{C.DRUG_FIELD}:"{d["substance"]}"', ev)
        for label, search in queries.items():
            counts[label] = client.count(search)
            n_q += 1
        blocks[layer["key"]] = {"layer": layer, "counts": counts, "queries": queries}
        print(f"  {layer['label']}: 전체 {counts['N']:,}")

    # 1단계 값과 비교
    import csv
    with open(ROOT / "results" / "signals.csv", encoding="utf-8", newline="") as fh:
        prim = {(r["drug"], r["outcome"]): r for r in csv.DictReader(fh)
                if r["analysis"] == "primary"}
    with open(ROOT / "results" / "strata_mh.csv", encoding="utf-8", newline="") as fh:
        time_mh = {(r["drug"], r["outcome"]): r for r in csv.DictReader(fh)}

    rows = []
    for d in C.DRUGS:
        for o in controls:
            cells, per = [], []
            for layer in LAYERS:
                c = blocks[layer["key"]]["counts"]
                t = cells_from_totals(n_drug_event=c[f"DE:{d['key']}:{o['group']}"],
                                      n_drug=c[f"D:{d['key']}"],
                                      n_event=c[f"E:{o['group']}"], n_total=c["N"])
                cells.append(t)
                per.append({"layer": layer["key"], "a": t[0], "b": t[1],
                            "c": t[2], "d": t[3],
                            "or": ror(*t)["ror"]})
            r = MH.evaluate(cells, min_cases=C.MIN_CASES, lower_cut=C.ROR_LOWER_CUT)
            p = prim[(d["key"], o["group"])]
            tm = time_mh[(d["key"], o["group"])]
            rows.append({
                "drug": d["key"], "outcome": o["group"], "kind": p["kind"],
                "ror_primary": float(p["ror"]) if p["ror"] else None,
                "or_mh_time": float(tm["or_mh"]) if tm["or_mh"] else None,
                "or_mh_qual": r["or_mh"], "qual_lower": r["lower"],
                "status_qual": r["status"], "bd_p": r["bd_p"],
                "per_layer": per})

    import statistics
    def med(key):
        v = [r[key] / r["ror_primary"] for r in rows
             if r["kind"] == "negative" and r["ror_primary"] and r[key]]
        return statistics.median(v) if v else None

    neg = [r for r in rows if r["kind"] == "negative"]
    med_qual, med_time = med("or_mh_qual"), med("or_mh_time")
    # 두 쪽 모두 같은 판정 기준(status == "signal")으로 셉니다. 한쪽만 구간 하한으로
    # 세면 건수 하한(MIN_CASES)을 못 넘은 칸이 한쪽에서만 신호로 잡혀 D2 가 어긋납니다.
    # 지금 자료에서는 두 방식의 값이 같습니다(시기 층화 1칸).
    n_sig_qual = sum(1 for r in neg if r["status_qual"] == "signal")
    n_sig_time = sum(1 for r in neg
                     if time_mh[(r["drug"], r["outcome"])]["status_mh"] == "signal")

    d1 = bool(med_qual is not None and med_time is not None
              and abs(med_qual - 1.0) < abs(med_time - 1.0))
    d2 = n_sig_qual < n_sig_time

    out = {"metadata": {"n_queries": n_q, "layers": LAYERS,
                        "qualification_field": QUAL_FIELD,
                        "faers_last_updated": client.last_updated,
                        "config_fingerprint": _config_fingerprint()},
           "neg_control_median_ratio": {"vs_primary_qual_strat": med_qual,
                                        "vs_primary_time_strat": med_time},
           "n_neg_signals": {"qual_strat": n_sig_qual, "time_strat": n_sig_time},
           "criteria": {
               "D1_closer_to_one": {"ok": d1, "기준": "신고자 층화가 시기 층화보다 1 에 가까움"},
               "D2_fewer_false_signals": {"ok": d2, "기준": "음성 대조 거짓 신호가 더 적음"}},
           "rows": rows}
    out["hypothesis_supported"] = d1 and d2
    OUT.write_text(json.dumps(out, ensure_ascii=False, indent=1, sort_keys=True) + "\n",
                   encoding="utf-8", newline="\n")

    print(f"\n질의 {n_q}개")
    print(f"\n음성 대조 중앙 변동 (1단계 대비)")
    print(f"  시기 층화     {med_time:.4f}")
    print(f"  신고자 층화   {med_qual:.4f}")
    print(f"\n음성 대조 거짓 신호   시기 {n_sig_time}칸 -> 신고자 {n_sig_qual}칸")
    # 확인되는 것은 두 층화 방식의 비교까지입니다. 신고자 구성이 교란의 전부라는 뜻도,
    # 이 층화로 보정이 된다는 뜻도 아닙니다 (0.874 는 아직 ±10% 밖이다)
    for name, v in out["criteria"].items():
        print(f"  [{'지지' if v['ok'] else '미지지'}] {name}   {v['기준']}")
    print("\n" + ("가설 지지: 신고자 층화가 시기 층화보다 음성 대조를 1 에 가깝게 만든다"
                  if out["hypothesis_supported"] else "가설 미지지"))
    print(f"{OUT.relative_to(ROOT)} 작성")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
