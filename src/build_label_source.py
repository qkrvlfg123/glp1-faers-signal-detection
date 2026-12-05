"""허가사항에서 게임 문항 판정에 쓴 문장을 뽑아 출처 파일로 저장한다.

    python src/build_label_source.py <WEGOVY US PI 경로.pdf>

산출
    data/sources/wegovy_label.json

`build_step1_source.py` 가 논문 표에 대해 하는 일을 허가사항에 대해 한다.
`docs/게임내용.md` 2.1 절의 판정 근거가 산문으로만 적혀 있어, 어느 조항인지 따라갈 수
없었다. 실제로 한 건이 틀려 있었다 — 1번 근거의 BMI 수치는 미국 허가사항의 **효능효과**가
아니라 **임상시험 등록기준(14절)** 에 나오는 숫자였다(D33).

두 나라 허가사항을 함께 넣는다. 게임은 한국 팀이 만들었으니 형식상 적용되는 것은 한국
허가사항이고, 미국 허가사항은 전문을 받아 해시까지 확인할 수 있어 대조에 쓴다.

    미국  PDF 에서 **기계가 뽑는다.** 인용문이 PDF 안에 그대로 있는지 매번 확인한다.
    한국  약학정보원(health.kr) 이 옮긴 식약처 허가사항을 **사람이 읽어 적었다.**
          1차 출처(의약품안전나라)가 아니고 해시도 없다. 그 한계를 파일에 적는다.

종료코드 0 = 생성, 1 = 인용문을 PDF 에서 찾지 못함, 2 = 파일 없음.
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
OUT = ROOT / "data" / "sources" / "wegovy_label.json"

# --- 미국 허가사항에서 뽑을 문장 -------------------------------------------
# 각 항목: 조항, PDF 안에 그대로 있어야 하는 영문 인용문, 그 문장이 받치는 것.
US_QUOTES = {
    "indication": {
        "section": "1 INDICATIONS AND USAGE",
        "quote": "WEGOVY injection is indicated in combination with a reduced calorie diet "
                 "and increased physical activity:",
        "supports": "적응증은 체중 관련 상태에 한정된다. 미용 목적은 그 밖이다",
    },
    "adjunct": {
        "section": "1 INDICATIONS AND USAGE",
        "quote": "To reduce excess body weight and maintain weight reduction long term in:",
        "supports": "식이·운동과 **함께** 쓰는 약이다 (단독 요법이 아니다)",
    },
    "comorbid": {
        "section": "1 INDICATIONS AND USAGE",
        "quote": "Adults with overweight in the presence of at least one weight-related "
                 "comorbid condition.",
        "supports": "과체중은 동반질환이 있을 때만 적응증이다. **효능효과 조항에 BMI 수치는 없다**",
    },
    "escalation_start": {
        "section": "2.2 Recommended Dosage for WEGOVY Injection",
        "quote": "The recommended starting dosage of WEGOVY injection is 0.25 mg administered "
                 "subcutaneously once weekly.",
        "supports": "0.25 mg 에서 시작한다",
    },
    "escalation_delay": {
        "section": "2.2 Recommended Dosage for WEGOVY Injection",
        "quote": "If patients do not tolerate a dose during dosage escalation, consider delaying "
                 "dosage escalation for 4 weeks.",
        "supports": "못 견디면 증량을 미룬다 (참고 올리는 약이 아니다)",
    },
    "maintenance": {
        "section": "2.2 Recommended Dosage for WEGOVY Injection",
        "quote": "The maintenance dosage of WEGOVY injection for weight reduction in adults and "
                 "pediatric patients aged 12 years and older is either 2.4 mg (recommended) or "
                 "1.7 mg once weekly.",
        "supports": "권장 유지 용량은 2.4 mg 이다. 1.7 mg 도 유지 용량으로 인정된다",
    },
    # 경구제(WEGOVY tablets) 복용법. 주사제와 별개다.
    # 카페인 방해물을 조사하다 찾았다. 주사제에는 카페인·흡연 관련 기재가 아예 없고,
    # 경구제에는 복용 후 30분간 **모든 음료**를 금하는 조항이 있다. 커피가 거기에 걸린다.
    # "카페인이 해롭다" 가 아니라 "복용 직후 물 말고는 안 된다" 는 뜻이다.
    "oral_water": {
        "section": "2.1 Important Monitoring and Administration Instructions",
        "quote": "Do not take with other liquids besides water",
        "supports": "경구제는 물로만 복용한다 (커피를 포함한 다른 음료로 복용하지 않는다)",
    },
    "oral_wait30": {
        "section": "2.1 Important Monitoring and Administration Instructions",
        "quote": "After taking a WEGOVY tablet, wait at least 30 minutes before eating food, "
                 "drinking beverages or taking other oral medications",
        "supports": "경구제 복용 후 30분간 음식과 음료를 피한다. 주사제에는 이 조항이 없다",
    },
    "prescription": {
        "section": "17 PATIENT COUNSELING INFORMATION",
        "quote": "WEGOVY injection is a prescription medicine used with a reduced-calorie diet "
                 "and increased physical activity to:",
        "supports": "전문의약품이다",
    },
}

# 증량 표(Table 1). PDF 에서 표는 줄이 흩어져 인용문으로 잡기 어렵다.
# 주차와 용량이 그 차례로 PDF 본문에 나오는지만 확인한다.
US_TABLE1 = [("1 through 4", "0.25 mg"), ("5 through 8", "0.5 mg"),
             ("9 through 12", "1 mg"), ("13 through 16", "1.7 mg")]

# --- 허가사항에 **없는** 말 ---------------------------------------------------
# 게임은 담배·카페인·기름진 음식을 피해야 할 것으로 둔다. 허가사항이 그렇게 적는지 보려고
# 전문을 훑었더니 이 낱말이 한 번도 나오지 않았다. 없다는 것도 근거라서 세어 둔다.
# 기계가 매번 다시 세므로, 다음 판에서 조항이 생기면 대조가 멈춘다.
US_ABSENT = ["caffeine", "smoking", "tobacco", "nicotine", "high-fat", "high fat"]

# 'alcohol' 은 5번 나오는데 **전부 딴 뜻**이다. MASH 의 옛 이름(nonalcoholic
# steatohepatitis)과 비알코올성 지방간(NAFLD), 그리고 주사 전에 쓰는 알코올 솜이다.
# 음주에 관한 주의는 아니다. 낱말이 있다는 것만으로 근거를 삼지 않으려고 횟수를 박아 둔다.
US_COUNTS = {"alcohol": 5}

# --- 한국 허가사항 (사람이 읽어 적었다) --------------------------------------
KR = {
    "source": "약학정보원 health.kr — 식품의약품안전처 허가사항을 옮긴 2차 자료",
    "urls": ["https://health.kr/drug/2023042800007", "https://health.kr/drug/2023042800003"],
    "products": ["위고비프리필드펜0.25 / 0.5 (품목기준코드 202301388)",
                 "위고비프리필드펜2.4mg (품목기준코드 202301384)"],
    "company": "노보노디스크제약",
    "approved": "2023-04-27",
    "classification": "전문의약품",
    "read_by": "hand",
    "accessed": "2026-12-05",
    "limits": "1차 출처(의약품안전나라)가 아니다. sha256 이 없어 기계로 다시 대조하지 못한다. "
              "개정일이 쪽에 적혀 있지 않아 어느 판인지 확정하지 못했다.",
    "quotes": {
        "indication_bmi": {
            "text": "초기 체질량지수(BMI) 30 kg/m2 이상인 비만, 또는 27 kg/m2 이상 30 kg/m2 미만이면서 "
                    "한 가지 이상의 체중 관련 동반질환[예, 이상혈당증(당뇨병 전단계 또는 제2형 당뇨병), "
                    "고혈압, 이상지질혈증, 폐쇄성 수면 무호흡 또는 심혈관 질환]이 있는 과체중",
            "supports": "**BMI 수치는 한국 허가사항의 효능효과에 있다.** 미국 쪽 효능효과에는 없다",
        },
        "adjunct": {
            "text": "저열량 식이 및 신체 활동 증가에 대한 보조요법",
            "supports": "식이·운동과 함께 쓴다",
        },
        "maintenance": {
            "text": "주 1회 0.25 mg으로 시작하여 주 1회 유지 용량인 2.4 mg에 도달한다.",
            "supports": "한국 허가사항은 유지 용량을 **2.4 mg 하나로** 적는다. "
                        "미국 1/2026 판처럼 1.7 mg 을 대안으로 두지 않는다",
        },
        "escalation": {
            "text": "1~4주차 0.25 mg / 5~8주차 0.5 mg / 9~12주차 1 mg / 13~16주차 1.7 mg / 유지용량 2.4 mg",
            "supports": "4주 간격 증량, 16주에 걸쳐 유지 용량에 도달한다",
        },
        "max": {
            "text": "주 1회 2.4 mg을 초과하지 않는다. 중대한 위장관 증상이 있으면 증량을 지연하거나 "
                    "이전 용량으로 낮춘다.",
            "supports": "참고 올리는 약이 아니다",
        },
    },
}

# --- 문항과 근거의 연결 ------------------------------------------------------
CLAIM_MAP = {
    "quiz1": ["us:indication", "us:comorbid", "kr:indication_bmi", "us:prescription"],
    "quiz2": ["us:escalation_start", "us:maintenance", "kr:maintenance", "kr:escalation"],
    "quiz3": ["us:indication", "us:adjunct", "kr:adjunct"],
    "quiz4": ["us:prescription"],
    "quiz5": ["us:escalation_start", "us:maintenance", "kr:escalation", "kr:maintenance"],
    "quiz6": ["us:escalation_delay", "kr:max"],
}


def pdf_text(path: Path) -> str:
    from pypdf import PdfReader
    t = "\n".join((pg.extract_text() or "") for pg in PdfReader(str(path)).pages)
    return re.sub(r"\s+", " ", t)


def main() -> int:
    if len(sys.argv) != 2:
        print(__doc__)
        return 2
    pdf = Path(sys.argv[1])
    if not pdf.is_file():
        print(f"[미달] PDF 가 없다: {pdf}")
        return 2

    raw = pdf.read_bytes()
    text = pdf_text(pdf)

    bad = []
    for key, item in US_QUOTES.items():
        if re.sub(r"\s+", " ", item["quote"]) not in text:
            bad.append(f"미국 인용문 {key} 를 PDF 에서 찾지 못했다")
    for weeks, dose in US_TABLE1:
        if f"{weeks} {dose}" not in text:
            bad.append(f"증량 표의 '{weeks} {dose}' 를 찾지 못했다")
    low = text.lower()
    for term in US_ABSENT:
        if term in low:
            bad.append(f"'{term}' 가 허가사항에 나온다 — 기재 없음을 전제로 적은 판정을 다시 봐야 한다")
    for term, want in US_COUNTS.items():
        got = low.count(term)
        if got != want:
            bad.append(f"'{term}' 횟수가 {want} 가 아니라 {got} 다 — 쓰임을 다시 읽어야 한다")
    m = re.search(r"Revised: (\d+/\d{4})", text)
    if not m:
        bad.append("개정일(Revised:)을 찾지 못했다")
    for line in bad:
        print(f"  [실패] {line}")
    if bad:
        return 1

    doc = {
        "built_by": "src/build_label_source.py",
        "note": "게임 문항 판정에 쓴 허가사항 문장이다. 미국 쪽은 PDF 에서 기계가 뽑고 "
                "src/verify_label.py 가 같은 PDF 로 다시 대조한다. 한국 쪽은 사람이 읽어 적었다.",
        "us": {
            "document": "WEGOVY (semaglutide) injection and tablets, US Prescribing Information",
            "revised": m.group(1),
            "source_pdf_bytes": len(raw),
            "source_pdf_sha256": hashlib.sha256(raw).hexdigest(),
            "downloaded_from": "accessdata.fda.gov/drugsatfda_docs/label/2026/215256s030lbl.pdf",
            "read_by": "machine",
            "quotes": US_QUOTES,
            "table1_escalation": [{"weeks": w, "dose": d} for w, d in US_TABLE1],
            "absent_terms": US_ABSENT,
            "term_counts": US_COUNTS,
            "absent_note": "허가사항 전문에 이 낱말이 한 번도 없다. 게임이 담배·카페인을 "
                           "피해야 할 것으로 둔 전제를 허가사항은 받치지 않는다. "
                           "'alcohol' 5회는 전부 MASH·NAFLD 의 'non-alcoholic' 과 알코올 솜이다.",
        },
        "kr": KR,
        "claim_map": CLAIM_MAP,
    }
    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text(json.dumps(doc, ensure_ascii=False, indent=1, sort_keys=True) + "\n",
                   encoding="utf-8", newline="\n")
    print(f"썼다: {OUT.relative_to(ROOT)}")
    print(f"  미국 인용문 {len(US_QUOTES)}개 (개정 {m.group(1)}, sha256 "
          f"{doc['us']['source_pdf_sha256'][:16]}…), 증량 표 {len(US_TABLE1)}줄")
    print(f"  한국 인용문 {len(KR['quotes'])}개 (사람이 읽음, 해시 없음)")
    print(f"  문항 {len(CLAIM_MAP)}개에 근거를 연결")
    print(f"  기재 없음 확인 {len(US_ABSENT)}개: {', '.join(US_ABSENT)}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
