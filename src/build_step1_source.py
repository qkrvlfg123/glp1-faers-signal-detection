"""STEP 1 논문 표 3 을 PDF 에서 그대로 읽어 `data/sources/step1_table3.json` 을 만듭니다.

    python src/build_step1_source.py <논문 PDF 경로>

스크립트로 만드는 이유 — 수치를 손으로 옮겨 적으면 옮겨 적는 과정이 검증되지 않습니다.
표의 줄을 정규식으로 끊어 넣고, 넣은 줄을 그대로 `quote` 에 함께 저장합니다.
나중에 `src/verify_step1.py` 가 같은 PDF 로 전 항목을 재대조합니다.

PDF 는 저작물이므로 저장소에 넣지 않습니다. 그래서 이 스크립트는 CI 에서 돌지 않습니다.
저장소에 남는 것은 산출된 JSON (수치 + 인용 문자열 + PDF sha256) 뿐입니다.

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
# 순서로 구분합니다. 이름만으로 찾으면 중단 사유 행과 안전중점 행이 섞입니다.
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

# 표 3 에 없는 항목. 0 이 아니라 "표에 없음"입니다. 둘을 섞으면 "시험에서 안 나왔다"로 읽힙니다.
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


# --- BMI 구간별 분포 (표 1) ---------------------------------------------------
# 게임 1번 문항이 BMI 기준을 다루고, 한국 허가사항 효능효과도 BMI 로 적혀 있습니다.
# 그러면 그 근거가 된 임상시험의 사람들이 어느 BMI 였는지가 판정의 일부가 됩니다.
# 평균 37.8 이고, 허가 하한 구간(BMI 30 미만)에 있던 사람은 6.2% 뿐입니다.
BMI_DIST = [("<30", "81 (6.2)", "36 (5.5)"),
            ("≥30 to <35", "436 (33.4)", "207 (31.6)"),
            ("≥35 to <40", "406 (31.1)", "208 (31.8)"),
            ("≥40", "383 (29.3)", "204 (31.1)")]
BMI_MEAN = "Mean 37.8±6.7 38.0±6.5"
ENROLL_QUOTE = ("either a BMI of 30 or greater or a BMI of 27 or greater with one or "
                "more treated or untreated weight-related coexist- ing conditions")

# --- 체중 감량 목표 달성 비율 -------------------------------------------------
# **분모를 조심합니다.** 논문이 쓴 비율의 분모는 68주에 자료가 있던 사람(1212·577)이고
# 무작위배정 인원(1306·655)이 아닙니다. 같은 분자를 두 분모로 나눠 둘 다 적습니다.
# 하나만 적으면 어느 쪽 비율인지 알 수 없고, 무작위배정 기준 비율이 더 낮습니다.
THRESH = [("5% or more", 1047, "86.4", 182, "31.5"),
          ("10% or more", 838, "69.1", 69, "12.0"),
          ("15% or more", 612, "50.5", 28, "4.9")]
THRESH_DENOM = {"drug": 1212, "placebo": 577}
THRESH_DENOM_QUOTE = ("the numbers of participants for whom data were available at the "
                      "week 68 visit")

# --- 체성분 (DXA 하위집단) ----------------------------------------------------
# 절대 제지방량은 줄었고 비율은 늘었습니다. 두 말이 같이 있어야 뜻이 삽니다.
# 킬로그램 수치는 보충자료 표 S5 에 있고 그 파일은 받지 않았습니다. 그래서 적지 않습니다.
# 쪽 넘김 때문에 문장이 'ab-' 와 'solute' 로 끊겨 있어 두 토막으로 대조합니다.
LEAN_QUOTES = ["Although total lean body mass decreased in ab",
               "solute terms (kg), the proportion of lean body mass relative to total "
               "body mass increased with semaglutide"]
DXA_QUOTE = "DXA subpopulation (140 participants)"

# 위장관 이상반응으로 투약을 중단한 비율.
GI_STOP_QUOTE = ("discontinued treatment owing to gastrointestinal events "
                 "(59 [4.5%] vs. 5 [0.8%])")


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

    # 표에서 읽은 줄 수와 기대한 행 수가 맞는지 먼저 봅니다. 적게 읽혔으면 조용히 틀린 표가 나옵니다
    if len(found) != len(ROWS):
        print(f"행 수가 다르다: 기대 {len(ROWS)}, 읽음 {len(found)}")
        for lab, _ in found:
            print("   읽음:", lab)
        return 1


    # --- 표 3 밖의 수치. 한 글자도 안 맞으면 멈춥니다 -----------------------------
    flat = re.sub(r"\s+", " ", text)
    miss = []
    for band, drug, plac in BMI_DIST:
        want = f"{band} {drug} {plac}"
        if want not in flat:
            miss.append(f"BMI 구간 '{want}'")
    if BMI_MEAN not in flat:
        miss.append(f"BMI 평균 '{BMI_MEAN}'")
    for name, q in [("등록 기준", ENROLL_QUOTE), ("분모 각주", THRESH_DENOM_QUOTE),
                    ("DXA 인원", DXA_QUOTE), ("위장관 중단", GI_STOP_QUOTE)]:
        if re.sub(r"\s+", " ", q) not in flat:
            miss.append(f"{name} 인용문")
    for q in LEAN_QUOTES:
        if q not in flat:
            miss.append(f"제지방 인용문 '{q[:34]}'")
    for lv, n_d, p_d, n_p, p_p in THRESH:
        head = f"{lv} ({n_d} participants [{p_d}%]" if lv.startswith("5%") \
            else f"{lv} ({n_d} [{p_d}%]"
        want = f"{head} vs. {n_p} [{p_p}%])"
        if want not in flat:
            miss.append(f"달성 비율 '{want}'")
    if miss:
        for line in miss:
            print(f"  [실패] {line} 를 PDF 에서 찾지 못했다")
        return 1

    # 논문이 쓴 비율의 분모는 68주 자료가 있던 사람입니다. 무작위배정 기준으로도 계산해 둡니다.
    thresholds = []
    for lv, n_d, p_d, n_p, p_p in THRESH:
        thresholds.append({
            "level": lv,
            "drug_n": n_d, "placebo_n": n_p,
            "drug_pct_as_published": p_d, "placebo_pct_as_published": p_p,
            "drug_pct_of_randomized": round(100 * n_d / N_DRUG, 1),
            "placebo_pct_of_randomized": round(100 * n_p / N_PLACEBO, 1),
        })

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

        "bmi": {
            "mean_quote": BMI_MEAN,
            "enrollment_quote": ENROLL_QUOTE,
            "distribution": [{"band": b, "drug": d, "placebo": p}
                             for b, d, p in BMI_DIST],
            "note": "허가 효능효과의 하한 구간(BMI 30 미만)에 있던 사람은 위고비군의 "
                    "6.2% 뿐이다. 평균은 37.8 이다. 이 시험의 결과를 BMI 27~30 "
                    "구간에 그대로 옮기는 것은 근거를 넘는 일이다.",
        },
        "thresholds": {
            "rows": thresholds,
            "denominator_published": THRESH_DENOM,
            "denominator_quote": THRESH_DENOM_QUOTE,
            "note": "논문이 쓴 비율의 분모는 68주 방문 자료가 있던 사람(위고비 1212, "
                    "위약 577)이고 무작위배정 인원(1306, 655)이 아니다. 무작위배정 "
                    "기준으로 다시 나누면 비율이 모두 낮아진다. 둘을 함께 적는다.",
        },
        "body_composition": {
            "dxa_quote": DXA_QUOTE,
            "lean_quotes": LEAN_QUOTES,
            "note": "절대 제지방량은 줄었고, 체중에 대한 비율은 늘었다. 두 말이 함께 "
                    "있어야 뜻이 산다. 킬로그램 수치는 보충자료 표 S5 에 있고 그 파일은 "
                    "받지 않아 적지 않는다.",
        },
        "gi_discontinuation_quote": GI_STOP_QUOTE,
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
