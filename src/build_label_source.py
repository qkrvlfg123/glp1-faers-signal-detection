"""허가사항에서 게임 문항 판정에 쓴 문장을 뽑아 출처 파일로 저장한다.

    python src/build_label_source.py <WEGOVY SPL 경로.xml> <의약품안전나라 xml 폴더>

산출
    data/sources/wegovy_label.json

`build_step1_source.py` 가 논문 표에 대해 하는 일을 허가사항에 대해 한다.
`docs/게임내용.md` 2.1 절의 판정 근거가 산문으로만 적혀 있어, 어느 조항인지 따라갈 수
없었다. 실제로 한 건이 틀려 있었다 — 1번 근거의 BMI 수치는 미국 허가사항의 **효능효과**가
아니라 **임상시험 등록기준(14절)** 에 나오는 숫자였다(D33).

두 나라 허가사항을 함께 넣는다. 게임은 한국 팀이 만들었으니 형식상 적용되는 것은 한국
허가사항이고, 미국 허가사항은 1.7 mg 조항처럼 갈리는 자리가 있어 함께 둔다.
**둘 다 기계가 원문에서 뽑고, 인용문이 원문 안에 그대로 있는지 매번 확인한다.**

    미국  DailyMed 가 주는 FDA 구조화 라벨(SPL) XML. 판 번호와 개정일이 파일 안에 있다.
          처음에는 accessdata.fda.gov 의 PI PDF(개정 1/2026)를 썼다. 2026년 12월에 다시
          보니 **그 판이 더 이상 현재판이 아니었다** — SPL 19판, 개정 06/2026 이 올라와 있고
          최대 용량에 7.2 mg 이 생겼다. PDF 는 판이 바뀌면 다른 주소에 올라가 추적이 어렵고,
          SPL 은 품목마다 주소(setid)가 고정이라 같은 자리에서 현재판을 받을 수 있다(D36).
    한국  식약처 의약품안전나라(nedrug.mfds.go.kr)가 조항별로 주는 XML.
          효능효과 EE, 용법용량 UD. 받는 자리는 아래 KR_URLS 에 적어 두었다.

처음에는 한국 쪽을 약학정보원(health.kr)에서 **사람이 읽어 적었다.** 그때 적은 다섯 문장 중
**셋이 원문이 아니라 내 요약**이었다. 뜻은 맞았지만 인용문이라고 적어 둔 것이 인용문이 아니었다
(D35, 트러블슈팅 29번). 1차 출처를 받아 전부 원문으로 바꿨다.

종료코드 0 = 생성, 1 = 인용문을 원문에서 찾지 못함, 2 = 파일 없음.
"""
from __future__ import annotations

import hashlib
import html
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
        # 06/2026 판에서 글머리 대문자가 소문자로 바뀌었다. 뜻은 같고 글자가 다르다.
        # 대소문자까지 보기 때문에 이 한 글자로 대조가 실패했다(트러블슈팅 30번).
        "quote": "to reduce excess body weight and maintain weight reduction long term in:",
        "supports": "식이·운동과 **함께** 쓰는 약이다 (단독 요법이 아니다)",
    },
    "comorbid": {
        "section": "1 INDICATIONS AND USAGE",
        "quote": "adults with overweight in the presence of at least one weight-related "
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
        "section": "2.2 Recommended Dosage for WEGOVY Injection — Weight Reduction in Adults",
        "quote": "The maintenance dosage of WEGOVY for weight reduction in adults is either "
                 "1.7 mg or 2.4 mg (recommended) injected subcutaneously once weekly.",
        "supports": "권장 유지 용량은 2.4 mg 이다. 1.7 mg 도 유지 용량으로 인정된다",
    },
    # 06/2026 판에서 새로 생긴 조항. **2.4 mg 이 더 이상 상한이 아니다.**
    # 2.4 mg 을 4주 이상 견디고 추가 감량이 임상적으로 필요하면 7.2 mg(WEGOVY HD)까지 올린다.
    # 게임 2번 문항이 "최대 용량인 2.4mg" 이라고 적은 부분이 이 판에서는 사실과 다르다.
    # 한국 허가사항은 여전히 2.4 mg 이 상한이다 — 나라가 갈린다(D36).
    "max_hd": {
        "section": "2.2 Recommended Dosage for WEGOVY Injection — Weight Reduction in Adults",
        "quote": "the dosage may be increased to a maximum dosage of 7.2 mg subcutaneously "
                 "once weekly",
        "supports": "미국 06/2026 판에서 상한은 7.2 mg 이다. 2.4 mg 은 권장 유지 용량이지 상한이 아니다",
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
# SPL 에는 환자용 설명서가 함께 들어 있어 같은 문장이 여러 번 나온다. 그래서 11회다.
US_COUNTS = {"alcohol": 11}

# 받는 자리. 품목마다 setid 가 고정이라 이 주소에서 늘 현재판이 나온다.
US_SPL = {
    "document": "WEGOVY (semaglutide) injection and tablets — FDA Structured Product Labeling",
    "setid": "ee06186f-2aa3-4990-a760-757579d8f77b",
    "labeler": "Novo Nordisk Pharmaceuticals",
    "url": "https://dailymed.nlm.nih.gov/dailymed/services/v2/spls/"
           "ee06186f-2aa3-4990-a760-757579d8f77b.xml",
    "history_url": "https://dailymed.nlm.nih.gov/dailymed/services/v2/spls/"
                   "ee06186f-2aa3-4990-a760-757579d8f77b/history.json",
    "read_by": "machine",
    "accessed": "2026-12-06",
}

# 2026-12-05 까지 이 저장소가 쓴 판. 기록으로 남긴다 — 어느 판을 보고 판정했는지가
# 판정의 일부이기 때문이다. 아래 세 인용문이 06/2026 판에서 달라졌다.
US_PRIOR = {
    "document": "WEGOVY US PI (PDF), Revised 1/2026, Reference ID 5736871, 56쪽",
    "url": "accessdata.fda.gov/drugsatfda_docs/label/2026/215256s030lbl.pdf",
    "sha256": "80c398a0f300612012e60126d3dc82204bf38f22d0dc54c38662a1932e4ada66",
    "bytes": 1387140,
    "used_until": "2026-12-05",
    "changed": {
        "adjunct": "글머리 대문자가 소문자로 바뀌었다 (뜻은 같다)",
        "comorbid": "글머리 대문자가 소문자로 바뀌었다 (뜻은 같다)",
        "maintenance": "성인 체중 감량 조항이 심혈관 위험 감소 조항과 갈라지고 문장이 다시 쓰였다",
        "max_hd": "없던 조항이 생겼다 — 7.2 mg(WEGOVY HD)까지 증량",
    },
}

# --- 한국 허가사항 (식약처 원문에서 기계가 뽑는다) -----------------------------
# 받는 자리. 조항별로 PDF·XML·HTML 을 주는데 XML 을 쓴다. 조항 제목이 태그로 들어 있어
# 어느 조항의 문장인지 기계가 알 수 있다.
KR_URLS = {
    "EE": "https://nedrug.mfds.go.kr/pbp/cmn/xml/drb/202301384/EE",
    "UD": "https://nedrug.mfds.go.kr/pbp/cmn/xml/drb/202301384/UD",
}

# 각 항목: 어느 조항 파일인지, 원문에 그대로 있어야 하는 문장, 그 문장이 받치는 것.
KR_QUOTES = {
    "adjunct": {
        "file": "EE",
        "section": "효능효과 — 성인",
        "quote": "이 약은 아래와 같은 환자의 체중 감량 및 체중 유지를 포함한 체중 관리를 위해 "
                 "칼로리 저감 식이요법 및 신체 활동 증대의 보조요법으로 투여한다.",
        "supports": "식이·운동의 **보조요법**이다. 약만 쓰는 치료가 아니다",
    },
    "indication_bmi": {
        "file": "EE",
        "section": "효능효과 — 성인",
        "quote": "초기 체질량지수 (BMI)가 30 kg/m2 이상인 비만 환자, 또는",
        "supports": "**BMI 수치는 한국 허가사항의 효능효과에 있다.** 미국 쪽 효능효과에는 없다",
    },
    "indication_comorbid": {
        "file": "EE",
        "section": "효능효과 — 성인",
        "quote": "한 가지 이상의 체중 관련 동반질환[예, 이상혈당증 (당뇨병 전단계 "
                 "(pre-diabetes) 또는 제2형 당뇨병), 고혈압, 이상지질혈증, 폐쇄성 수면 무호흡 "
                 "또는 심혈관 질환]이 있으면서 초기 체질량지수 (BMI)가 27 kg/m2 이상 "
                 "30 kg/m2 미만인 과체중 환자",
        "supports": "과체중은 동반질환이 있을 때만 적응증이다. 동반질환 목록까지 적혀 있다",
    },
    "indication_cv": {
        "file": "EE",
        "section": "효능효과 — 성인",
        "quote": "이 약은 확증된 심혈관계 질환이 있으면서 초기 체질량지수 (BMI)가 27 kg/m2 "
                 "이상인 과체중 또는 비만 환자에서 주요 심혈관계 사건 (심혈관계 질환 사망, "
                 "비치명적 심근경색 또는 비치명적 뇌졸중)의 위험을 감소시키기 위해 투여한다.",
        "supports": "또 하나의 적응증도 심혈관 위험 감소다. 적응증이 모두 의학적 상태에 걸려 있다",
    },
    "maintenance": {
        "file": "UD",
        "section": "용법용량 — 성인",
        "quote": "주 1회 0.25 mg으로 시작하여 주 1회 유지 용량인 2.4 mg에 도달한다.",
        "supports": "한국 허가사항은 유지 용량을 **2.4 mg 하나로** 적는다. "
                    "미국 1/2026 판처럼 1.7 mg 을 대안으로 두지 않는다",
    },
    "escalation": {
        "file": "UD",
        "section": "용법용량 — 성인",
        "quote": "투여 용량은 16주 동안 유지 용량인 주 1회 2.4 mg까지 단계적으로 증량한다",
        "supports": "16주에 걸쳐 올린다. 올리는 것이 목표가 아니라 유지 용량에 닿는 과정이다",
    },
    "delay": {
        "file": "UD",
        "section": "용법용량 — 성인",
        "quote": "중대한 위장관 증상이 있는 경우, 증상이 개선될 때까지 용량 증량을 연기하거나 "
                 "이전 용량으로 낮추는 것을 고려한다.",
        "supports": "참고 올리는 약이 아니다. 증상이 있으면 증량을 미루거나 용량을 낮춘다",
    },
    "max": {
        "file": "UD",
        "section": "용법용량 — 성인",
        "quote": "주 1회 2.4 mg을 초과하여 투여하는 것은 권장되지 않는다.",
        "supports": "2.4 mg 이 상한이다. 더 올리는 것은 권장되지 않는다",
    },
}

# 증량 표(표 2). 주차와 용량이 짝으로 원문에 있는지만 본다.
KR_TABLE2 = [("1~4주차", "0.25 mg"), ("5~8주차", "0.5 mg"),
             ("9~12주차", "1 mg"), ("13~16주차", "1.7 mg"), ("유지용량", "2.4 mg")]

KR_META = {
    "source": "식품의약품안전처 의약품안전나라 (nedrug.mfds.go.kr) — 1차 출처",
    "product": "위고비프리필드펜2.4(세마글루티드)",
    "item_seq": "202301384",
    "company": "노보노디스크제약(주)",
    "approved": "2023-04-27",
    "classification": "전문의약품",
    "read_by": "machine",
    "accessed": "2026-12-05",
    "limits": "조항 XML 에 개정일이 없어 어느 판인지 확정하지 못했다. 쪽의 '변경이력' 은 "
              "받지 못했다. 0.25~1.7 mg 함량은 별개 품목이라 이 쪽의 허가사항이 아니다 — "
              "다만 증량 표가 2.4 mg 품목의 용법용량 안에 그대로 들어 있어 그 표를 쓴다.",
}

# --- 문항과 근거의 연결 ------------------------------------------------------
CLAIM_MAP = {
    "quiz1": ["us:indication", "us:comorbid", "us:prescription",
              "kr:indication_bmi", "kr:indication_comorbid", "kr:indication_cv"],
    "quiz2": ["us:escalation_start", "us:maintenance", "us:max_hd",
              "kr:maintenance", "kr:escalation", "kr:max"],
    "quiz3": ["us:indication", "us:adjunct", "kr:adjunct"],
    "quiz4": ["us:prescription"],
    "quiz5": ["us:escalation_start", "us:maintenance", "kr:escalation", "kr:maintenance"],
    "quiz6": ["us:escalation_delay", "kr:delay", "kr:max"],
}


def pdf_text(path: Path) -> str:
    from pypdf import PdfReader
    t = "\n".join((pg.extract_text() or "") for pg in PdfReader(str(path)).pages)
    return re.sub(r"\s+", " ", t)


def spl_text(path: Path) -> str:
    """FDA 구조화 라벨(SPL) XML 에서 글만 남긴다. 규칙은 xml_text 와 같다."""
    return xml_text(path)


def xml_text(path: Path) -> str:
    """의약품안전나라 조항 XML 에서 글만 남긴다.

    태그를 두 갈래로 나눠 지운다. <sup> 같은 글자 속 태그는 **붙여서** 지우고,
    <p>·<td> 같은 칸 태그는 **빈칸으로** 바꾼다. 한 가지로 처리하면 둘 중 하나가 깨진다.
    전부 빈칸으로 바꾸면 `kg/m<sup>2</sup>` 가 "kg/m 2" 가 되어 원문과 달라지고,
    전부 붙여서 지우면 표의 `1~4주차</p><td><p>0.25 mg` 이 "1~4주차0.25 mg" 이 되어
    주차와 용량이 짝인지 볼 수 없다.
    """
    t = path.read_bytes().decode("utf-8")
    t = re.sub(r"<!\[CDATA\[(.*?)\]\]>", lambda m: m.group(1), t, flags=re.S)
    t = re.sub(r"</?(?:sup|sub|span|b|i|strong|em|u)\b[^>]*>", "", t)
    t = re.sub(r"<[^>]+>", " ", t)
    t = html.unescape(t).replace("\u00a0", " ")
    return re.sub(r"\s+", " ", t).strip()


def main() -> int:
    if len(sys.argv) != 3:
        print(__doc__)
        return 2
    spl, kr_dir = Path(sys.argv[1]), Path(sys.argv[2])
    if not spl.is_file():
        print(f"[미달] SPL XML 이 없다: {spl}")
        print(f"       받는 자리: {US_SPL['url']}")
        return 2
    kr_files = {k: kr_dir / f"{k}.xml" for k in KR_URLS}
    for k, p in kr_files.items():
        if not p.is_file():
            print(f"[미달] 한국 허가사항 {k}.xml 이 없다: {p}")
            print(f"       받는 자리: {KR_URLS[k]}")
            return 2

    raw = spl.read_bytes()
    text = spl_text(spl)
    ver = re.search(r'<versionNumber value="(\d+)"', raw.decode("utf-8"))
    eff = re.search(r'<effectiveTime value="(\d{8})"', raw.decode("utf-8"))
    kr_text = {k: xml_text(p) for k, p in kr_files.items()}

    bad = []
    for key, item in KR_QUOTES.items():
        if re.sub(r"\s+", " ", item["quote"]) not in kr_text[item["file"]]:
            bad.append(f"한국 인용문 {key} 를 {item['file']}.xml 에서 찾지 못했다")
    for weeks, dose in KR_TABLE2:
        if f"{weeks} {dose}" not in kr_text["UD"]:
            bad.append(f"한국 증량 표의 '{weeks} {dose}' 를 찾지 못했다")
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
    m = re.search(r"Revised:?\s*(\d+/\d{4})", text)
    if not m:
        bad.append("개정일(Revised:)을 찾지 못했다")
    if not ver or not eff:
        bad.append("SPL 판 번호나 발효일을 찾지 못했다")
    for line in bad:
        print(f"  [실패] {line}")
    if bad:
        return 1

    doc = {
        "built_by": "src/build_label_source.py",
        "note": "게임 문항 판정에 쓴 허가사항 문장이다. 미국 쪽은 PDF 에서 기계가 뽑고 "
                "src/verify_label.py 가 같은 PDF 로 다시 대조한다. 한국 쪽은 사람이 읽어 적었다.",
        "us": {
            **US_SPL,
            "revised": m.group(1),
            "spl_version": ver.group(1),
            "effective_time": eff.group(1),
            "source_bytes": len(raw),
            "source_sha256": hashlib.sha256(raw).hexdigest(),
            "prior_version": US_PRIOR,
            "quotes": US_QUOTES,
            "table1_escalation": [{"weeks": w, "dose": d} for w, d in US_TABLE1],
            "absent_terms": US_ABSENT,
            "term_counts": US_COUNTS,
            "absent_note": "허가사항 전문에 이 낱말이 한 번도 없다. 게임이 담배·카페인을 "
                           "피해야 할 것으로 둔 전제를 허가사항은 받치지 않는다. "
                           "'alcohol' 5회는 전부 MASH·NAFLD 의 'non-alcoholic' 과 알코올 솜이다.",
        },
        "kr": dict(KR_META, urls=KR_URLS, quotes=KR_QUOTES,
                   table2_escalation=[{"weeks": w, "dose": d} for w, d in KR_TABLE2],
                   source_files=[{"name": f"{k}.xml", "url": KR_URLS[k],
                                  "bytes": p.stat().st_size,
                                  "sha256": hashlib.sha256(p.read_bytes()).hexdigest()}
                                 for k, p in sorted(kr_files.items())]),
        "claim_map": CLAIM_MAP,
    }
    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text(json.dumps(doc, ensure_ascii=False, indent=1, sort_keys=True) + "\n",
                   encoding="utf-8", newline="\n")
    print(f"썼다: {OUT.relative_to(ROOT)}")
    print(f"  미국 인용문 {len(US_QUOTES)}개 (SPL {ver.group(1)}판, 개정 {m.group(1)}, "
          f"발효 {eff.group(1)}, sha256 {doc['us']['source_sha256'][:16]}…), "
          f"증량 표 {len(US_TABLE1)}줄")
    print(f"  한국 인용문 {len(KR_QUOTES)}개 (식약처 원문에서 기계가 뽑음), "
          f"증량 표 {len(KR_TABLE2)}줄")
    for k, p in sorted(kr_files.items()):
        print(f"    {k}.xml {p.stat().st_size}바이트 "
              f"sha256 {hashlib.sha256(p.read_bytes()).hexdigest()[:16]}…")
    print(f"  문항 {len(CLAIM_MAP)}개에 근거를 연결")
    print(f"  기재 없음 확인 {len(US_ABSENT)}개: {', '.join(US_ABSENT)}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
