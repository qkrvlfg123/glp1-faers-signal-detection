"""데이터 점검 — 2x2 집계를 믿기 전에 신고 자료가 어떻게 생겼는지 봅니다.

    python src/data_checks.py
    python src/data_checks.py --offline

보는 것 (SPEC 2절의 전제가 실제로 성립하는지)
    1. 연도별 신고 수       약물마다 신고가 몰린 시기. 지표 비교에 깔리는 시간 편향
    2. 신고자 자격          소비자 신고 비중. 약마다 다르면 신고 내용의 성격도 다릅니다
    3. 신고 국가            자료가 어느 나라 제도에서 나왔는지
    4. 중대성 표시          중대/비중대 구성
    5. 중복 표시            FAERS 가 중복 가능성으로 표시한 신고의 비중
    6. 결측                 위 항목의 합이 전체 신고 수에 못 미치는 만큼이 결측

산출: results/data_checks.json (실행마다 달라지는 네트워크 횟수는 화면에만 찍는다)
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
from openfda_client import OpenFDAClient, q_and

ROOT = Path(__file__).resolve().parents[1]
CACHE_DIR = ROOT / "data" / "cache"
OUT = ROOT / "results" / "data_checks.json"

YEARS = list(range(2014, 2027))
ALL_SPAN = "receivedate:[19000101 TO 20991231]"

# openFDA 코드표 (FAERS 제출 규격)
QUALIFICATION = {"1": "의사", "2": "약사", "3": "기타 보건의료인",
                 "4": "변호사", "5": "소비자·비전문가"}
SERIOUS = {"1": "중대", "2": "비중대"}


def subjects() -> list[tuple[str, str, str]]:
    """(키, 표시이름, 검색식). 전체와 약물 4종."""
    out = [("all", "FAERS 전체", ALL_SPAN)]
    for d in C.DRUGS:
        out.append((d["key"], d["label_ko"], f'{C.DRUG_FIELD}:"{d["substance"]}"'))
    return out


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--offline", action="store_true")
    args = ap.parse_args()
    client = OpenFDAClient(CACHE_DIR, offline=args.offline)

    report: dict = {"metadata": {}, "subjects": {}}
    for key, label, q in subjects():
        total = client.count(q if key == "all" else q_and(ALL_SPAN, q))
        by_year = {}
        for y in YEARS:
            span = f"receivedate:[{y}0101 TO {y}1231]"
            by_year[str(y)] = client.count(span if key == "all" else q_and(span, q))

        qual = client.terms(q, "primarysource.qualification", limit=10)
        country = client.terms(q, "occurcountry.exact", limit=10)
        serious = client.terms(q, "serious", limit=5)
        dup = client.terms(q, "duplicate", limit=5)

        def pack(terms, names=None):
            return [{"code": t["term"],
                     "label": (names or {}).get(t["term"], t["term"]),
                     "n": t["count"],
                     "pct": round(100 * t["count"] / total, 2) if total else None}
                    for t in terms]

        qual_p = pack(qual, QUALIFICATION)
        ser_p = pack(serious, SERIOUS)

        # total 은 기간 조건(ALL_SPAN)을 붙여 세고, 항목별 집계는 붙이지 않고 셉니다.
        # 질의 문자열을 바꾸면 캐시 키가 바뀌어 오프라인 재현이 깨지므로 그대로 두고,
        # 대신 분모가 뒤집히지 않았는지 확인합니다. 뒤집히면 pct 가 100 을 넘고
        # *_missing 이 음수가 됩니다.
        for name, packed in (("qualification", qual_p), ("serious", ser_p)):
            got = sum(x["n"] for x in packed)
            if got > total:
                raise SystemExit(
                    f"{label}: {name} 합계 {got:,} 가 전체 {total:,} 보다 크다. "
                    "집계 질의와 전체 질의의 조건이 어긋났다")
        report["subjects"][key] = {
            "label_ko": label,
            "search": q,
            "n_reports": total,
            "by_year": by_year,
            "n_before_2014": total - sum(by_year.values()),
            "qualification": qual_p,
            "qualification_missing": total - sum(x["n"] for x in qual_p),
            "country_top10": pack(country),
            "serious": ser_p,
            "serious_missing": total - sum(x["n"] for x in ser_p),
            "duplicate_flagged": next((t["count"] for t in dup if t["term"] == "1"), 0),
            "duplicate_pct": round(
                100 * next((t["count"] for t in dup if t["term"] == "1"), 0) / total, 2)
            if total else None,
        }
        print(f"  {label}: 신고 {total:,}건 "
              f"(소비자 신고 "
              f"{next((x['pct'] for x in qual_p if x['code'] == '5'), 0)}%, "
              f"중복 표시 {report['subjects'][key]['duplicate_pct']}%)")

    report["metadata"] = {
        "api_last_updated": client.last_updated,
        "years_covered": [YEARS[0], YEARS[-1]],
        "qualification_codes": QUALIFICATION,
        "serious_codes": SERIOUS,
        "note": "건수는 모두 신고(report) 단위다. 환자 수도 복용자 수도 아니다.",
        # 이번 실행에서 네트워크를 몇 번 탔는지는 적지 않습니다. 처음 받은 실행은 89/1,
        # 캐시만 쓴 실행은 0/90 이라 파일이 달라지고 재실행 비교가 깨집니다 (D11 과 같은 처리).
        # 그 값은 화면에만 찍습니다.
    }
    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text(json.dumps(report, ensure_ascii=False, indent=2, sort_keys=True) + "\n",
                   encoding="utf-8", newline="\n")
    print(f"\n저장: results/data_checks.json "
          f"(네트워크 {client.n_http} / 캐시 {client.n_cached})")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
