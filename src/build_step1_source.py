"""STEP 1 논문 표 3 을 PDF 에서 그대로 읽어 `data/sources/step1_table3.json` 을 만든다.

    python src/build_step1_source.py <논문 PDF 경로>

스크립트로 만드는 이유 — 수치를 손으로 옮겨 적으면 옮겨 적는 과정이 검증되지 않는다.
표의 줄을 정규식으로 끊어 넣고, 넣은 줄을 그대로 `quote` 에 함께 저장한다.
나중에 `src/verify_step1.py` 가 같은 PDF 로 전 항목을 재대조한다.

PDF 는 저작물이므로 저장소에 넣지 않는다. 그래서 이 스크립트는 CI 에서 돌지 않는다.
저장소에 남는 것은 산출된 JSON (수치 + 인용 문자열 + PDF sha256) 뿐이다.

출처: Wilding JPH et al. Once-Weekly Semaglutide in Adults with Overweight or Obesity.
N Engl J Med 2021;384:989-1002. DOI 10.1056/NEJMoa2032183. Table 3 (p.998).
"""
from __future__ import annotations

import hashlib
import json
import re
import sys
from pathlib import Path

for _s in (sys.stdout, sys.stderr):
    try:
        _s.reconfigure(encoding="utf-8")
    except Exception:
        pass

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "data" / "sources" / "step1_table3.json"

CITATION = {
    "authors": "Wilding JPH, Batterham RL, Calanna S, et al.",
    "title": "Once-Weekly Semaglutide in Adults with Overweight or Obesity",
    "journal": "N Engl J Med",
    "year": 2021,
    "volume": "384",
    "pages": "989-1002",
    "doi": "10.1056/NEJMoa2032183",
    "table": "Table 3. Adverse Events (p.998)",
    "arm_drug": "semaglutide 2.4 mg once weekly, N = 1306",
    "arm_placebo": "placebo, N = 655",
    "note": "on-treatment period. 백분율은 논문에 인쇄된 값이다 (다시 계산하지 않았다).",
}

N_DRUG, N_PLACEBO = 1306, 655

# 표에 인쇄된 줄 순서대로. 같은 이름이 두 번 나오는 행(Gastrointestinal disorders)이 있어
# 순서로 구분한다. 이름만으로 찾으면 중단 사유 행과 안전중점 행이 섞인다.
ROWS = [
    ("any_ae", "Any adverse event", "전체 이상반응"),
    ("serious_ae", "Serious adverse events", "중대한 이상반응"),
    ("discontinuation_gi", "Gastrointestinal disorders", "위장관 이상반응으로 투여 중단"),
    ("fatal", "Fatal events", "사망"),
    ("nausea", "Nausea", "오심"),
    ("diarrhea", "Diarrhea", "설사"),
    ("vomiting", "Vomiting", "구토"),
    ("constipation", "Constipation", "변비"),
    ("nasopharyngitis", "Nasopharyngitis", "코인두염"),
    ("headache", "Headache", "두통"),
    ("dyspepsia", "Dyspepsia", "소화불량"),
    ("abdominal_pain", "Abdominal pain", "복통"),
    ("uri", "Upper respiratory tract infection", "상기도 감염"),
    ("gi_disorders", "Gastrointestinal disorders", "위장관 이상반응 (안전중점)"),
    ("gallbladder", "Gallbladder-related disorders", "담낭 관련"),
    ("hepatobiliary", "Hepatobiliary disorders", "간담도"),
    ("cholelithiasis", "Cholelithiasis", "담석증"),
    ("hepatic", "Hepatic disorders", "간"),
    ("acute_pancreatitis", "Acute pancreatitis", "급성 췌장염"),
    ("cardiovascular", "Cardiovascular disorders", "심혈관"),
    ("allergic", "Allergic reactions", "알레르기 반응"),
    ("injection_site", "Injection-site reactions", "주사부위 반응"),
    ("malignant_neoplasms", "Malignant neoplasms", "악성 신생물"),
    ("psychiatric", "Psychiatric disorders", "정신질환"),
    ("acute_renal_failure", "Acute renal failure", "급성 신부전"),
    ("hypoglycemia", "Hypoglycemia", "저혈당"),
]

# 표 3 에 없는 항목. 0 이 아니라 "표에 없음"이다. 둘을 섞으면 "시험에서 안 나왔다"로 읽힌다.
ABSENT = {
    "alopecia": "탈모",
    "thyroid_neoplasm": "갑상선 종양",
    "cholecystitis": "담낭염",
    "depression": "우울",
    "suicidal_ideation": "자살생각",
    "gastroparesis": "위배출지연",
    "off_label_use": "허가외 사용",
}

NUM = r"([\d,]+)\s*\(([\d.]+)\)\s*([\d,]+)\s*([\d.]+)"
ZERO = r"0\s*[—–-]\s*[—–-]"
PAT = re.compile(r"^(?P<label>[A-Za-z][A-Za-z\s,/‐-]*?)(?:[*†‡§¶‖]+)?\s+"
                 + NUM + r"\s+(?:" + NUM + r"|(?P<zero>" + ZERO + r"))\s*$")


def pdf_text(path: Path) -> str:
    import pypdf
    return "\n".join((p.extract_text() or "") for p in pypdf.PdfReader(str(path)).pages)


def parse(text: str) -> dict:
    start = text.index("Table 3. Adverse Events")
    end = text.index("Adverse events are shown for the safety analysis population", start)
    region = text[start:end]
    found: list[tuple[str, dict]] = []
    for line in region.splitlines():
        line = line.strip()
        m = PAT.match(line)
        if not m:
            continue
        g = m.groupdict()
        drug = {"n": int(m.group(2).replace(",", "")), "pct": float(m.group(3)),
                "events": int(m.group(4).replace(",", "")),
                "per_100_person_yr": float(m.group(5))}
        if g["zero"]:
            placebo = {"n": 0, "pct": None, "events": 0, "per_100_person_yr": None}
        else:
            placebo = {"n": int(m.group(6).replace(",", "")), "pct": float(m.group(7)),
                       "events": int(m.group(8).replace(",", "")),
                       "per_100_person_yr": float(m.group(9))}
        found.append((g["label"].strip(), {"drug": drug, "placebo": placebo,
                                           "quote": re.sub(r"\s+", " ", line)}))
    return {"found": found, "region_lines": len(region.splitlines())}


def main() -> int:
    if len(sys.argv) != 2:
        print(__doc__)
        return 2
    pdf = Path(sys.argv[1])
    if not pdf.is_file():
        print(f"PDF 가 없다: {pdf}")
        return 2
    text = pdf_text(pdf)
    parsed = parse(text)
    found = parsed["found"]

    # 표에서 읽은 줄 수와 기대한 행 수가 맞는지 먼저 본다. 적게 읽혔으면 조용히 틀린 표가 나온다
    if len(found) != len(ROWS):
        print(f"행 수가 다르다: 기대 {len(ROWS)}, 읽음 {len(found)}")
        for lab, _ in found:
            print("   읽음:", lab)
        return 1

    rows = {}
    for (key, label_en, label_ko), (got_label, data) in zip(ROWS, found):
        if got_label != label_en:
            print(f"행 순서가 다르다: {key} 는 '{label_en}' 이어야 하는데 '{got_label}' 이다")
            return 1
        rows[key] = {"label_en": label_en, "label_ko": label_ko, "in_table": True, **data}

    for key, label_ko in ABSENT.items():
        assert key not in rows
        rows[key] = {"label_en": None, "label_ko": label_ko, "in_table": False,
                     "drug": None, "placebo": None,
                     "quote": "표 3 에 해당 행이 없다 (10% 이상 보고 항목도, 안전중점 항목도 아니다)"}

    out = {
        "citation": CITATION,
        "n_drug": N_DRUG,
        "n_placebo": N_PLACEBO,
        "source_pdf_sha256": hashlib.sha256(pdf.read_bytes()).hexdigest(),
        "source_pdf_bytes": pdf.stat().st_size,
        "built_by": "src/build_step1_source.py",
        "rows": rows,
    }
    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text(json.dumps(out, ensure_ascii=False, indent=1, sort_keys=True) + "\n",
                   encoding="utf-8", newline="\n")
    print(f"{OUT.relative_to(ROOT)} 작성: 표 행 {len(ROWS)}개 + 표에 없는 항목 {len(ABSENT)}개")
    print(f"  PDF sha256 {out['source_pdf_sha256'][:16]}...")
    for k in ("any_ae", "nausea", "cholelithiasis", "acute_pancreatitis", "acute_renal_failure"):
        r = rows[k]
        pl = r["placebo"]["pct"]
        print(f"  {r['label_ko']:22s} 약 {r['drug']['pct']}%  위약 "
              + (f"{pl}%" if pl is not None else f"{r['placebo']['n']}명"))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
