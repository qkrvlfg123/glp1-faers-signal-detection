"""한 번만 읽은 수를 출처 파일로 고정합니다 → `data/sources/field_probe.json`.

    python src/build_field_probe_source.py

**왜 필요한가.** `docs/데이터점검.md` 는 머리에서 "수치는 전부
`results/data_checks.json` 에 있고 `src/data_checks.py` 로 다시 만들 수 있습니다" 고
적었습니다. **그런데 2절·2.1절의 field 비교 수치와 `docs/대조.md` 3.1절의 brand_name
상위 건수는 그 파일에 없고 그 스크립트가 만들지도 않습니다.** 캐시에도 없습니다. 지표를
계산하기 전에 field 를 고르려고 한 번씩 던진 질의이고, 고른 뒤에는 다시 던지지 않았습니다.

**왜 다시 질의해서 채우지 않나.** 저장소의 모든 수는 FAERS 갱신일 **2026-10-28** 시점에
맞춰져 있습니다. 지금 같은 질의를 던지면 그 뒤로 쌓인 신고까지 세어 다른 수가 나옵니다. 그
수를 넣으면 **한 표 안에서 기준일이 둘로 갈립니다.** 그래서 질의 자체를 글자 그대로
적어 두고, **읽은 날**과 **되풀이할 수 없다는 사실**을 함께 적는 쪽을 골랐습니다.

읽는 사람은 적어 둔 질의를 그대로 던져 **오늘 값**을 볼 수 있습니다. 같은 수가 나오지
않는 것이 정상이고, 그 이유가 이 파일에 적혀 있습니다.
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

for _s in (sys.stdout, sys.stderr):
    try:
        _s.reconfigure(encoding="utf-8")
    except Exception:
        pass

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "data" / "sources" / "field_probe.json"
BASE = "https://api.fda.gov/drug/event.json?search="

DOC = {
    "reproducible_offline": False,
    "why_not": (
        "캐시에 없다. field 를 고르려고 지표 계산 전에 한 번씩 던진 질의이고, 고른 "
        "뒤에는 다시 던지지 않았다. 지금 다시 던지면 2026-10-28 이후에 쌓인 신고까지 "
        "세어 다른 수가 나오므로, 그 수로 바꾸면 한 표 안에서 기준일이 둘로 갈린다."
    ),
    "read_on": "2026-12-04",
    "faers_last_updated": "2026-10-28",
    "how_to_recheck": (
        "아래 각 항목의 query 를 그대로 던지면 오늘 값이 나온다. count 와 다른 것이 "
        "정상이다. 같은 수를 기대하지 말 것이다."
    ),
    "used_in": ["docs/데이터점검.md 2절·2.1절", "docs/대조.md 3.1절"],
    "items": [],
}


def add(doc_ref, field, term, count, note=""):
    DOC["items"].append({
        "doc": doc_ref,
        "field": field,
        "term": term,
        "count": count,
        "query": f'{BASE}{field}:"{term}"&limit=1',
        "note": note,
    })


# --- 데이터점검 2절 — field 에 따라 건수가 달라집니다
for term, n in (("SEMAGLUTIDE", 78023), ("TIRZEPATIDE", 0)):
    add("데이터점검 2", "patient.drug.openfda.substance_name.exact", term, n,
        "openfda 주석은 NDC 매칭이 된 신고에만 붙는다. 터제파타이드는 0 이 나온다.")
for term, n in (("SEMAGLUTIDE", 7615), ("TIRZEPATIDE", 3573)):
    add("데이터점검 2", "patient.drug.medicinalproduct.exact", term, n,
        "신고서에 적힌 상품명 칸이라, 성분명으로 적은 신고만 걸린다.")

# --- 데이터점검 2.1 — 완전일치로 빠지는 복합제
#     `.exact` 쪽 값은 results/counts.json 에 있어 다시 계산됩니다. 여기 넣는 것은
#     토큰 일치(`.exact` 없이) 쪽 값뿐입니다.
for term, n in (("SEMAGLUTIDE", 111228), ("TIRZEPATIDE", 181240),
                ("DULAGLUTIDE", 89477), ("LIRAGLUTIDE", 38420)):
    add("데이터점검 2.1", "patient.drug.activesubstance.activesubstancename", term, n,
        "`.exact` 를 뗀 토큰 일치다. 복합제 신고까지 걸린다.")

# --- 대조 3.1 — brand_name 은 병용약까지 셉니다
for term, n in (("OZEMPIC", 70688), ("METFORMIN HYDROCHLORIDE", 12505),
                ("METFORMIN", 9938), ("RYBELSUS", 7732)):
    DOC["items"].append({
        "doc": "대조 3.1",
        "field": "patient.drug.openfda.brand_name.exact",
        "term": term,
        "count": n,
        "query": (f'{BASE}patient.drug.activesubstance.activesubstancename.exact:'
                  f'"SEMAGLUTIDE"&count=patient.drug.openfda.brand_name.exact'),
        "note": ("세마글루타이드 신고를 brand_name 으로 센 상위 네 개다. 메트포르민이 "
                 "올라오는 것이 그 field 를 쓰지 않은 이유다 — 병용약까지 센다."),
    })

OUT.parent.mkdir(parents=True, exist_ok=True)
OUT.write_text(json.dumps(DOC, ensure_ascii=False, indent=1, sort_keys=True) + "\n",
               encoding="utf-8", newline="\n")
print(f"{OUT.relative_to(ROOT).as_posix()} — 항목 {len(DOC['items'])}개")
