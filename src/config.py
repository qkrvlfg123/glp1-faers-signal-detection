"""분석 대상 정의 — 약물, 이상반응군, 임계값, 민감도 설정.

여기가 정의의 유일한 출처다. 수집·분석·그림·테스트가 모두 이 파일을 읽는다.
PT 문자열은 2026-12-04 에 openFDA 로 실제 조회해 신고 건수가 0 이 아님을 확인한 것만 남겼다.
확인 과정과 버린 후보는 docs/데이터점검.md 참고.
"""
from __future__ import annotations

# --------------------------------------------------------------------------- 약물

DRUG_FIELD = "patient.drug.activesubstance.activesubstancename.exact"

# key: 결과 파일에 쓰는 이름, substance: API 질의에 쓰는 성분명, label_ko: 그림·표 표기
DRUGS = [
    {"key": "semaglutide", "substance": "SEMAGLUTIDE", "label_ko": "세마글루타이드",
     "brands": "Ozempic, Wegovy, Rybelsus", "us_approval": "2017(당뇨) / 2021(비만)"},
    {"key": "tirzepatide", "substance": "TIRZEPATIDE", "label_ko": "터제파타이드",
     "brands": "Mounjaro, Zepbound", "us_approval": "2022(당뇨) / 2023(비만)"},
    {"key": "dulaglutide", "substance": "DULAGLUTIDE", "label_ko": "둘라글루타이드",
     "brands": "Trulicity", "us_approval": "2014(당뇨)"},
    {"key": "liraglutide", "substance": "LIRAGLUTIDE", "label_ko": "리라글루타이드",
     "brands": "Victoza, Saxenda", "us_approval": "2010(당뇨) / 2014(비만)"},
]

# --------------------------------------------------------------------------- 이상반응

REACTION_FIELD = "patient.reaction.reactionmeddrapt.exact"

# group: 결과 파일 키 / pts: 묶는 MedDRA PT(하나라도 있으면 포함) / origin: 선정 근거
OUTCOMES = [
    # 위장관 — 기획서가 방해물로 쓴 항목
    {"group": "nausea", "label_ko": "오심", "category": "위장관",
     "pts": ["NAUSEA"], "origin": "기획서(구토·오심)"},
    {"group": "vomiting", "label_ko": "구토", "category": "위장관",
     "pts": ["VOMITING"], "origin": "기획서"},
    {"group": "constipation", "label_ko": "변비", "category": "위장관",
     "pts": ["CONSTIPATION"], "origin": "기획서"},
    {"group": "diarrhoea", "label_ko": "설사", "category": "위장관",
     "pts": ["DIARRHOEA"], "origin": "임상 관심"},
    {"group": "gastric_emptying", "label_ko": "위배출지연", "category": "위장관",
     "pts": ["IMPAIRED GASTRIC EMPTYING", "DIABETIC GASTROPARESIS"],
     "origin": "임상 관심(GLP-1 기전상 직접 관련)"},
    # 피부
    {"group": "alopecia", "label_ko": "탈모", "category": "피부",
     "pts": ["ALOPECIA"], "origin": "기획서"},
    # 췌장
    {"group": "pancreatitis", "label_ko": "췌장염", "category": "췌장",
     "pts": ["PANCREATITIS", "PANCREATITIS ACUTE", "PANCREATITIS CHRONIC"],
     "origin": "기획서 + 허가사항 경고"},
    # 신장
    {"group": "acute_kidney_injury", "label_ko": "급성 신손상", "category": "신장",
     "pts": ["ACUTE KIDNEY INJURY", "RENAL FAILURE", "RENAL FAILURE ACUTE"],
     "origin": "기획서(신부전)"},
    # 담도
    {"group": "cholelithiasis", "label_ko": "담석", "category": "담도",
     "pts": ["CHOLELITHIASIS"], "origin": "임상 관심 + 허가사항"},
    {"group": "cholecystitis", "label_ko": "담낭염", "category": "담도",
     "pts": ["CHOLECYSTITIS", "CHOLECYSTITIS ACUTE", "CHOLECYSTITIS CHRONIC"],
     "origin": "임상 관심 + 허가사항"},
    # 정신건강
    {"group": "depression", "label_ko": "우울", "category": "정신건강",
     "pts": ["DEPRESSION", "DEPRESSED MOOD"], "origin": "임상 관심"},
    {"group": "suicidal_ideation", "label_ko": "자살생각", "category": "정신건강",
     "pts": ["SUICIDAL IDEATION"], "origin": "임상 관심(EMA 2023 검토 대상)"},
    # 갑상선
    {"group": "thyroid_neoplasm", "label_ko": "갑상선 종양", "category": "갑상선",
     "pts": ["THYROID NEOPLASM", "THYROID CANCER", "MEDULLARY THYROID CANCER"],
     "origin": "임상 관심(설치류 발암성 경고)"},
    # 오남용 — 기획서의 '오남용 심각' 주장에 대응
    {"group": "off_label_use", "label_ko": "허가외 사용", "category": "오남용",
     "pts": ["OFF LABEL USE", "PRODUCT USE IN UNAPPROVED INDICATION"],
     "origin": "기획서(오남용)"},
]

# 대조 항목. 분석은 같은 방식으로 돌리고 신호 집계에서만 따로 센다.
CONTROLS = [
    {"group": "ctrl_pos_nausea_vomiting", "label_ko": "[양성대조] 오심 또는 구토",
     "category": "대조", "kind": "positive",
     "pts": ["NAUSEA", "VOMITING"], "origin": "4종 모두 허가사항 기재"},
    {"group": "ctrl_neg_traffic_accident", "label_ko": "[음성대조] 교통사고",
     "category": "대조", "kind": "negative",
     "pts": ["ROAD TRAFFIC ACCIDENT"], "origin": "약리학적 관련 없음"},
    {"group": "ctrl_neg_tooth_fracture", "label_ko": "[음성대조] 치아 파절",
     "category": "대조", "kind": "negative",
     "pts": ["TOOTH FRACTURE"], "origin": "약리학적 관련 없음"},
]

ALL_OUTCOMES = OUTCOMES + CONTROLS

# --------------------------------------------------------------------------- 판정 기준 (SPEC 4절)

MIN_CASES = 3          # a >= 3
ROR_LOWER_CUT = 1.0    # ROR 95% 하한 > 1
PRR_CUT = 2.0          # PRR >= 2
CHI2_CUT = 4.0         # Yates 보정 카이제곱 >= 4
IC025_CUT = 0.0        # IC 95% 하한 > 0
Z_975 = 1.959963984540054   # 표준정규 97.5 분위수

# --------------------------------------------------------------------------- 민감도 분석 (SPEC 6절)

RECENT_FROM = "20230101"   # 'recent' 분석의 신고일 하한

# SPEC_민감도.md 2.1 — 승인 시점으로 나눈 시기 층. 결과를 보고 다시 나누지 않는다.
# S1 의 하한은 열어 둔다. 네 층이 신고 전체를 덮어야 층 합계가 1단계 합계와 같아진다.
STRATA = [
    {"key": "S1", "from": "19000101", "to": "20161231",
     "label": "~2016", "note": "세마글루타이드 승인 전 (리라글루타이드·둘라글루타이드)"},
    {"key": "S2", "from": "20170101", "to": "20201231",
     "label": "2017~2020", "note": "세마글루타이드 당뇨 적응증 승인 후"},
    {"key": "S3", "from": "20210101", "to": "20231231",
     "label": "2021~2023", "note": "위고비 비만 적응증·터제파타이드 승인"},
    {"key": "S4", "from": "20240101", "to": "20261231",
     "label": "2024~2026", "note": "최근"},
]
RECENT_TO = "20991231"

ANALYSES = ["primary", "recent", "nonglp1_background"]


def outcome_by_group(group: str) -> dict:
    for o in ALL_OUTCOMES:
        if o["group"] == group:
            return o
    raise KeyError(group)


def drug_by_key(key: str) -> dict:
    for d in DRUGS:
        if d["key"] == key:
            return d
    raise KeyError(key)
