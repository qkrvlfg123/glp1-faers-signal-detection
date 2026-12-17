"""부작용에서 파생되는 위험을 `data/sources/derived_harms.json` 으로 만듭니다.

    python src/build_derived_source.py

**따로 만드는 이유.** 게임은 부작용을 서로 떨어진 항목으로 둡니다. 구토는 구토, 신장은
신장입니다. 그런데 허가사항은 앞의 부작용이 뒤의 부작용을 **부르는 경로**를 적습니다.
구토·설사가 탈수를 부르고 탈수가 급성 신손상을 부른다는 문장이 허가사항 안에 있습니다.
그러면 "구토와 급성 신손상이 각각 올라 있다" 와 "구토가 급성 신손상으로 이어진다" 는
서로 다른 말이고, 뒤쪽이 더 많은 것을 주장합니다. 주장이 다르면 근거도 따로 있어야 합니다.

그래서 이 파일은 **경로가 적혀 있는 것만** 모읍니다. 내가 그럴듯하게 이어 붙인 연결은
넣지 않습니다. 사슬마다 어느 조항·어느 논문인지를 달고, 방향(`bearing`)을 함께 적습니다.

연결하는 근거의 종류는 세 가지입니다.

    label:  허가사항 조항. `data/sources/wegovy_label.json` 의 인용문 이름을 가리킵니다.
    ref:    논문. 이 파일 안의 REFS 에 있습니다.
    code:   이 저장소가 계산한 값. `results/signals.csv` 를 가리킵니다.

사슬이 **게임에 있는지**도 적습니다. 게임에 없는 위험은 게임의 틀린 점이 아니라 다루지
않은 점입니다. 그 둘을 섞지 않습니다.
"""
from __future__ import annotations

import csv
import json
import sys
from pathlib import Path

for _s in (sys.stdout, sys.stderr):
    try:
        _s.reconfigure(encoding="utf-8")
    except Exception:
        pass

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "data" / "sources" / "derived_harms.json"
LABEL = ROOT / "data" / "sources" / "wegovy_label.json"
SIGNALS = ROOT / "results" / "signals.csv"

# --- 논문 -------------------------------------------------------------------
# `bearing` 은 이 저장소가 쓰는 표시입니다. supports = 게임의 전제를 받칩니다,
# qualifies = 받치지만 조건이 붙습니다, opposite = 방향이 반대입니다.
REFS = {
    "ref:ge_delay": {
        "authors": "(종설)",
        "title": "Clinical Consequences of Delayed Gastric Emptying With GLP-1 "
                 "Receptor Agonists and Tirzepatide",
        "journal": "(종설)",
        "year": 2024,
        "pmcid": "PMC11651700",
        "url": "https://www.ncbi.nlm.nih.gov/pmc/articles/PMC11651700/",
        "says": "기전이 두 갈래다. 말초 GLP-1 수용체가 활성화되면 위와 소장의 통과가 "
                "느려지고, 뇌줄기의 구역 중추(area postrema)와 고립핵(NTS)에서 수용체가 "
                "활성화되면 오심·구토가 난다. 증상의 중증도는 실제로 측정한 위 배출 지연 "
                "정도와 잘 맞지 않는다 — 그래서 중추에 작용하는 항구토제를 쓴다.",
        "bearing": "supports",
        "supports": "구토가 '위가 비는 속도' 하나로 설명되지 않는다. 중추 경로가 따로 있다",
        "limits": "종설이다. 개별 환자의 증상 정도를 예측하는 데는 쓸 수 없다.",
    },
    "ref:gallbladder_rct": {
        "authors": "He L, Wang J, Ping F, Yang N, Huang J, Li Y, Xu L, Li W, Zhang H",
        "title": "Association of Glucagon-Like Peptide-1 Receptor Agonist Use With Risk "
                 "of Gallbladder and Biliary Diseases: A Systematic Review and "
                 "Meta-analysis of Randomized Clinical Trials",
        "journal": "JAMA Intern Med",
        "year": 2022,
        "volume": "182", "pages": "513-519",
        "doi": "10.1001/jamainternmed.2022.0338",
        "pmid": "35344001",
        "url": "https://pubmed.ncbi.nlm.nih.gov/35344001/",
        "says": "무작위 시험 76건·103,371명을 모았다. 담낭·담도 질환 RR 1.37 "
                "(95% CI 1.23\u20131.52), 담석증 1.27 (1.10\u20131.47), 담낭염 1.36 "
                "(1.14\u20131.62). **체중 감량 목적 시험에서 RR 2.29** 로 당뇨 등 다른 "
                "적응증(1.27)보다 높았고, 고용량에서 1.56 이었다.",
        "bearing": "supports",
        "supports": "담석 위험이 무작위 시험 수준에서 확인된다. 체중 감량 목적일 때 더 크다",
        "limits": "담도 사건이 사전에 정한 안전성 결과가 아니었던 시험이 많아 보고가 "
                  "불완전할 수 있다. 이 약을 쓰는 사람이 영상검사를 더 받아서 생기는 "
                  "감시 편향(surveillance bias) 가능성도 논평에서 지적됐다.",
    },
    "ref:gallbladder_mech": {
        "authors": "(종설)",
        "title": "GLP-1 receptor agonists and gallbladder disease risk: insights into "
                 "molecular mechanisms and clinical implications",
        "journal": "Ther Adv Endocrinol Metab",
        "year": 2025,
        "volume": "16", "pages": "20420188251406456",
        "doi": "10.1177/20420188251406456",
        "pmid": "41459016",
        "url": "https://pubmed.ncbi.nlm.nih.gov/41459016/",
        "says": "GLP-1 신호가 콜레시스토키닌(CCK) 분비를 억제해 담낭 수축성을 떨어뜨리고, "
                "담즙이 담낭에 머무는 시간이 길어진다(담즙 정체). 담즙산 수용체 신호와 "
                "장-뇌 경로도 거론된다.",
        "bearing": "supports",
        "supports": "담석이 '빠른 감량' 때문만이 아니라 약의 작용 자체로도 설명된다",
        "limits": "**'빠른 감량이 담즙을 콜레스테롤로 과포화시킨다' 는 쪽은 논쟁 중이다.** "
                  "급속 감량 중 담즙 콜레스테롤 포화지수가 일관되게 오르지는 않는다는 "
                  "반론이 있어, 이 저장소는 과포화 경로를 단정하지 않는다.",
    },
    "ref:alopecia_review": {
        "authors": "Alsuwailem OA, Alanazi R, Almutairi HM, Asiree RH, Almutairi W, "
                   "Almutairi TM, et al.",
        "title": "Hair Loss Associated With Glucagon-Like Peptide-1 (GLP-1) Receptor "
                 "Agonist Use: A Systematic Review",
        "journal": "Cureus",
        "year": 2025,
        "doi": "10.7759/cureus.92454",
        "pmcid": "PMC12530271",
        "url": "https://www.ncbi.nlm.nih.gov/pmc/articles/PMC12530271/",
        "says": "연구 5편·성인 2,905명을 모은 체계적 문헌고찰이다. 유력한 설명은 "
                "**휴지기 탈모(telogen effluvium)** 다 — 칼로리 제한으로 모발 기질에 "
                "쓸 에너지가 모자라 성장기 모발이 휴지기로 넘어간다. 체중 감량 폭이 가장 "
                "큰 터제파타이드에서 가장 자주 보고됐고, 대개 가역적이다.",
        "bearing": "supports",
        "supports": "**기전이 체중 감량 폭에 걸려 있다.** 한국 허가사항이 적은 '큰 체중 "
                    "감소(20% 이상)에서 더 빈번' 과 같은 방향이다",
        "limits": "관찰 자료 중심이라 인과가 확정되지 않았다. 갑상선호르몬 변동이나 모낭의 "
                  "GLP-1 수용체에 약이 직접 작용하는 경로는 **미확증**이다. TriNetX 분석은 "
                  "세마글루타이드에서 위험 증가를 보지 못해 결과가 엇갈린다. "
                  "인터넷에 도는 '위험 3.25배' 류의 수치는 이 논문의 값이 아니고, 출처를 "
                  "확인하지 못해 쓰지 않는다.",
    },
    "ref:alopecia_meta": {
        "authors": "(체계적 문헌고찰 및 메타분석)",
        "title": "GLP-1 Receptor Agonists and Alopecia: A Systematic Review and "
                 "Meta-analysis of Incidence, Risk, Subtypes, and Mechanisms",
        "journal": "Skin Appendage Disord",
        "year": 2025,
        "doi": "10.1159/000553070",
        "url": "https://karger.com/sad/article/doi/10.1159/000553070",
        "says": "탈모의 발생률·위험·하위형·기전을 메타분석한 논문이 있다는 것까지 확인했다.",
        "bearing": "supports",
        "supports": "탈모를 다룬 메타분석이 존재한다",
        "limits": "**본문을 받지 못해 수치를 인용하지 않는다.** 제목과 서지사항까지만 "
                  "확인했다. 이 항목은 '있다' 는 사실만 받친다.",
    },
    "ref:periop": {
        "authors": "(종설)",
        "title": "Glucagon-like peptide-1 receptor agonists in the perioperative "
                 "period: Implications for the anaesthesiologist",
        "journal": "(종설)",
        "year": 2024,
        "pmcid": "PMC10842663",
        "url": "https://www.ncbi.nlm.nih.gov/pmc/articles/PMC10842663/",
        "says": "위 배출이 느려지면 금식을 지켰어도 위에 내용물이 남아 있을 수 있고, "
                "마취나 깊은 진정에서 그것이 폐로 넘어갈 수 있다.",
        "bearing": "supports",
        "supports": "허가사항이 적은 흡인 위험의 경로를 마취과 쪽에서 같이 적는다",
        "limits": "종설이다. 금식 시간을 얼마로 해야 하는지는 이 저장소가 다루지 않는다.",
    },
    "ref:step1": {
        "authors": "Wilding JPH, Batterham RL, Calanna S, et al.",
        "title": "Once-Weekly Semaglutide in Adults with Overweight or Obesity",
        "journal": "N Engl J Med",
        "year": 2021,
        "volume": "384", "pages": "989-1002",
        "doi": "10.1056/NEJMoa2032183",
        "url": "https://doi.org/10.1056/NEJMoa2032183",
        "says": "DXA 하위집단 140명에서 절대 제지방량은 줄었고, 체중에 대한 제지방 "
                "비율은 늘었다고 본문이 적는다. 이 저장소가 수치 208개와 인용문을 "
                "data/sources/step1_table3.json 에 담아 PDF 로 재대조하는 그 논문이다.",
        "bearing": "qualifies",
        "supports": "제지방량이 줄어든다는 쪽과, 비율로는 늘었다는 쪽을 함께 받친다",
        "limits": "킬로그램 수치는 보충자료 표 S5 에 있고 그 파일을 받지 않았다. "
                  "DXA 하위집단은 BMI 40 이하만 들어갔다.",
    },
    "ref:regain_step1ext": {
        "authors": "Wilding JPH, Batterham RL, Davies M, et al.",
        "title": "Weight regain and cardiometabolic effects after withdrawal of "
                 "semaglutide: The STEP 1 trial extension",
        "journal": "Diabetes Obes Metab",
        "year": 2022,
        "volume": "24", "pages": "1553-1564",
        "doi": "10.1111/dom.14725",
        "pmcid": "PMC9542252",
        "url": "https://dom-pubs.onlinelibrary.wiley.com/doi/10.1111/dom.14725",
        "says": "약을 끊고 1년 뒤 감량분의 약 3분의 2가 되돌아왔다. 68주에 17.3% 였던 "
                "감량이 120주에 11.6%p 되돌아와 순 5.6% 가 됐다 (연장 분석 327명).",
        "bearing": "supports",
        "supports": "약을 끊으면 체중이 되돌아온다. 게임이 다루지 않은 '끊은 뒤' 가 있다",
        "limits": "연장 단계 분석은 전부 탐색적이라고 논문이 밝힌다. 되돌아오는 속도가 "
                  "STEP 4 보다 빨랐던 것은 STEP 1 참가자가 더 많이 빠졌던 탓일 수 있다고 "
                  "저자들이 적는다.",
    },
    "ref:regain_meta": {
        "authors": "(체계적 문헌고찰 및 비선형 메타회귀)",
        "title": "Trajectory of weight regain after cessation of GLP-1 receptor "
                 "agonists: a systematic review and nonlinear meta-regression",
        "journal": "eClinicalMedicine",
        "year": 2026,
        "url": "https://www.thelancet.com/journals/eclinm/article/"
               "PIIS2589-5370(26)00043-X/fulltext",
        "says": "GLP-1 수용체 작용제를 끊은 뒤 체중이 되돌아오는 흐름을 여러 연구를 "
                "모아 본 것이다. 되돌아옴이 한 시험만의 일이 아니라는 쪽을 받친다.",
        "bearing": "supports",
        "supports": "되돌아옴이 STEP 1 하나에 그치지 않는다",
        "limits": "이 저장소는 초록 수준까지만 확인했다. 수치를 인용하지 않는다.",
    },
}

# --- 파생 사슬 ---------------------------------------------------------------
# `in_game` 은 게임이 그 사슬을 다루는지입니다. 게임에 없는 것을 틀렸다고 적지 않으려고 둡니다.
CHAINS = {
    "gi_to_aki": {
        "chain": ["오심·구토·설사", "탈수", "신 기능 악화"],
        "basis": "kr",
        "label_quotes": ["dehydration_renal", "gi_stop"],
        "us_also": ["aki_dehydration"],
        "refs": [],
        "code": ["code:vomiting", "code:acute_kidney_injury"],
        "mechanism": "두 갈래다. 말초 GLP-1 수용체가 위와 소장의 통과를 늦추고, 뇌줄기의 "
                     "구역 중추(area postrema)·고립핵에서 수용체가 활성화되어 오심·구토가 "
                     "난다. 그래서 '위가 천천히 비니까 속이 안 좋다' 하나로 설명되지 "
                     "않는다. 토하고 설사하면 체액이 빠지고, 체액이 빠지면 콩팥으로 가는 "
                     "혈류가 줄어 신 기능이 나빠진다(신전성). 허가사항이 이 마지막 칸을 "
                     "직접 적는다.",
        "mechanism_refs": ["ref:ge_delay"],
        "in_game": "절반 — 구토는 방해물로 있고 신장은 퀴즈에 있지만, 둘을 잇는 말은 없다",
        "verdict": "허가사항이 경로를 직접 적는다",
        "note": "게임에서 구토와 신장은 서로 다른 화면에 있다. 허가사항은 한 문장 안에 "
                "둔다. 물을 못 마시게 되는 것이 신장까지 가는 길이라는 말이 빠지면, "
                "구토를 '참으면 되는 불편' 으로 읽게 된다.",
    },
    "gastric_to_aspiration": {
        "chain": ["위 배출 지연", "마취·깊은 진정", "폐 흡인"],
        "basis": "kr",
        "label_quotes": ["aspiration"],
        "us_also": ["aspiration"],
        "mechanism": "위 배출이 느려지면 금식 시간을 지켰어도 위에 내용물이 남는다. "
                     "마취나 깊은 진정에서는 기도 보호 반사가 사라지므로, 남아 있던 "
                     "내용물이 폐로 넘어갈 수 있다. 약을 끊는 시점을 수술 일정에 맞춰야 "
                     "하는 이유다.",
        "mechanism_refs": ["ref:periop", "ref:ge_delay"],
        "refs": [],
        "code": [],
        "in_game": "없다",
        "verdict": "허가사항이 경로를 직접 적는다",
        "note": "수술·내시경을 앞두고 알려야 하는 위험이다. 한국 허가사항 이상반응 항에도 "
                "'위 배출 지연' 이 등재되어 있지만, 마취 시 흡인을 잇는 문장은 미국 쪽 "
                "5.10 조항에서 확인했다. 두 나라 기재가 다른 자리다.",
    },
    "weight_loss_to_gallstone": {
        "chain": ["담석증", "담낭염"],
        "basis": "kr",
        "label_quotes": ["gallstone_chole"],
        "us_also": ["gallbladder"],
        "mechanism": "두 경로가 겹친다. **약 자체**가 콜레시스토키닌(CCK) 분비를 억제해 "
                     "담낭 수축을 약하게 만들고, 담즙이 오래 머문다(담즙 정체). 거기에 "
                     "**빠른 체중 감량**이 겹친다. 무작위 시험 76건을 모은 메타분석에서 "
                     "체중 감량 목적일 때 위험이 RR 2.29 로, 당뇨 적응증(1.27)보다 "
                     "높았다. 다만 '빠른 감량이 담즙을 콜레스테롤로 과포화시킨다' 는 "
                     "쪽은 논쟁 중이라 단정하지 않는다.",
        "mechanism_refs": ["ref:gallbladder_mech", "ref:gallbladder_rct"],
        "refs": [],
        "code": ["code:cholelithiasis", "code:cholecystitis"],
        "in_game": "없다",
        "verdict": "허가사항이 직접 연결하고, 내 FAERS 계산도 같은 방향이다",
        "note": "한국 허가사항 이상반응 항에 '담석증' 이 등재되어 있고, 청소년 시험 "
                "빈도표에서는 4% 대 위약 0% 다. STEP 1 성인에서는 1.8% 대 0.6% 다.",
    },
    "loss_to_alopecia": {
        "chain": ["큰 체중 감량(20% 이상)", "모발 손실"],
        "basis": "kr",
        "label_quotes": ["alopecia", "alopecia_weightloss"],
        "us_also": ["ar_common"],
        "mechanism": "**휴지기 탈모(telogen effluvium)** 로 설명된다. 칼로리가 크게 "
                     "모자라면 몸이 모발 기질에 쓸 에너지를 줄이고, 성장기 모발이 "
                     "휴지기로 넘어가 두세 달 뒤에 한꺼번에 빠진다. 그래서 **빠지는 폭이 "
                     "클수록 더 자주 생긴다** — 한국 허가사항의 '큰 체중 감소(20% 이상)에서 "
                     "더 빈번' 과 문헌의 '감량 폭이 가장 큰 터제파타이드에서 가장 자주 "
                     "보고' 가 같은 방향이다. 대개 되돌아온다. 모낭의 GLP-1 수용체에 약이 "
                     "직접 작용한다는 쪽은 미확증이다.",
        "mechanism_refs": ["ref:alopecia_review", "ref:alopecia_meta"],
        "refs": [],
        "code": ["code:alopecia"],
        "in_game": "있다 — 탈모 방해물",
        "verdict": "한국 허가사항이 성인 수치로 받친다 (2.5% 대 위약 1.0%)",
        "note": "내가 처음에 틀린 자리다. FAERS 불균형 신호가 서지 않고 STEP 1 표 3 에 "
                "행이 없다는 두 가지만 보고 '받치지 못한다' 고 적었다. 정작 기준 문서인 "
                "한국 허가사항 이상반응 항에 모발 손실이 수치째로 올라 있었고, 체중 감소 "
                "폭이 클 때 더 빈번했다는 말까지 있었다. 미국 허가사항도 흔한 이상반응 "
                "목록에 hair loss 를 넣고, 용량이 오르면 1% → 3% → 6% 로 오른다. "
                "불균형분석에서 신호가 서지 않는 것과 허가사항에 없는 것은 다른 말이다.",
    },
    "stop_to_regain": {
        "chain": ["투약 중단", "체중 재증가"],
        "basis": "문헌",
        "label_quotes": [],
        "refs": ["ref:regain_step1ext", "ref:regain_meta"],
        "mechanism": "약을 끊으면 약이 누르고 있던 식욕과 위 배출 속도가 돌아온다. "
                     "체중이 줄면 기초대사량도 함께 줄어 있으므로, 먹는 양이 전으로 "
                     "돌아가면 전보다 쉽게 찐다. 허가사항은 끊은 뒤를 다루지 않아 "
                     "기전도 문헌 쪽에서 가져온다.",
        "mechanism_refs": ["ref:regain_step1ext"],
        "code": [],
        "in_game": "없다",
        "verdict": "문헌이 받친다. 허가사항에는 이 말이 없다",
        "note": "허가사항에서 'regain' 은 한 번도 나오지 않는다. 끊은 뒤의 일은 허가사항이 "
                "다루는 범위가 아니다. 그래서 문헌으로만 받친다.",
    },
    "loss_to_lean_mass": {
        "chain": ["체중 감량", "절대 제지방량 감소"],
        "basis": "문헌",
        "label_quotes": [],
        "refs": ["ref:step1"],
        "code": [],
        "in_game": "없다",
        "mechanism": "칼로리 결손으로 살을 빼면 지방만 빠지지 않는다. 제지방(근육·물·"
                     "장기)도 함께 빠진다. 체중이 더 많이 빠질수록 절대 제지방량도 더 "
                     "빠진다. STEP 1 에서는 지방이 더 빠르게 빠져서 **체중에 대한 제지방 "
                     "비율은 올랐다** — 절대량과 비율이 반대 방향이라 둘을 함께 적어야 한다.",
        "mechanism_refs": ["ref:step1"],
        "verdict": "STEP 1 본문이 한 문장으로 적는다. 킬로그램 수치는 확인하지 않았다",
        "note": "절대 제지방량은 줄었고 체중에 대한 비율은 늘었다고 논문 본문이 적는다. "
                "두 말이 함께 있어야 뜻이 산다. 인터넷에 도는 '감량분의 38~45%가 "
                "근육' 같은 수치는 보충자료 표 S5 에서 나온 것인데 그 파일을 받지 않았고, "
                "출처마다 분모가 달라 값이 갈린다. 그래서 수치를 적지 않는다. "
                "DXA 하위집단은 140명이고 BMI 40 이하만 들어갔다.",
    },
}


def main() -> int:
    bad = []
    if not LABEL.is_file():
        print(f"[미달] 허가사항 출처 파일이 없다: {LABEL.relative_to(ROOT)}")
        return 2
    lab = json.loads(LABEL.read_text(encoding="utf-8"))

    # 사슬이 가리키는 인용문 이름이 허가사항 출처 파일에 실제로 있는지 봅니다.
    # 이름을 내가 지어 적었으면 여기서 걸립니다. 적어 두기만 하면 조용히 틀립니다.
    for key, ch in CHAINS.items():
        for q in ch["label_quotes"]:
            where = ch["basis"] if ch["basis"] in ("us", "kr") else None
            found = any(q in lab[side]["quotes"] for side in ("us", "kr"))
            if not found:
                bad.append(f"{key} 가 가리키는 인용문 '{q}' 가 허가사항 출처에 없다")
            elif where and q not in lab[where]["quotes"]:
                other = "us" if where == "kr" else "kr"
                bad.append(f"{key} 는 기준을 {where} 로 적었는데 인용문 '{q}' 는 "
                           f"{other} 쪽에만 있다")
        for q in ch.get("us_also", []):
            if q not in lab["us"]["quotes"]:
                bad.append(f"{key} 의 us_also '{q}' 가 미국 인용문에 없다")
        for r in ch["refs"] + ch.get("mechanism_refs", []):
            if r not in REFS:
                bad.append(f"{key} 가 가리키는 문헌 '{r}' 가 REFS 에 없다")
        if not ch.get("mechanism"):
            bad.append(f"{key} 에 기전이 적혀 있지 않다")
        if ch["basis"] not in ("us", "kr", "문헌"):
            bad.append(f"{key} 의 기준 '{ch['basis']}' 를 알 수 없다")


    # code: 이름이 results/signals.csv 의 결과 이름과 같은지 봅니다. 이름을 내가 지어
    # 적었으면 여기서 걸립니다. 그리고 그 결과의 판정을 함께 담습니다. 허가사항이 경로를
    # 적는데 내 불균형분석에서는 신호가 서지 않는 자리가 있고, 그 어긋남을 숨기지 않습니다.
    outcomes = {}
    if SIGNALS.is_file():
        with SIGNALS.open(encoding="utf-8", newline="") as fh:
            for row in csv.DictReader(fh):
                if row["analysis"] == "primary" and row["drug"] == "semaglutide":
                    outcomes[row["outcome"]] = {
                        "n_reports": int(row["a"]),
                        "ror": round(float(row["ror"]), 2),
                        "status": row["status"],
                        "n_metrics_positive": int(row["n_metrics_positive"]),
                    }
    else:
        bad.append(f"{SIGNALS.relative_to(ROOT)} 가 없다")

    for key, ch in CHAINS.items():
        for c in ch["code"]:
            name = c.split(":", 1)[1]
            if name not in outcomes:
                bad.append(f"{key} 가 가리키는 결과 '{name}' 가 "
                           f"{SIGNALS.name} 에 없다")

    for key, ref in REFS.items():
        if ref["bearing"] not in ("supports", "qualifies", "opposite", "none"):
            bad.append(f"{key} 의 bearing '{ref['bearing']}' 를 알 수 없다")

    for line in bad:
        print(f"  [실패] {line}")
    if bad:
        return 1

    doc = {
        "built_by": "src/build_derived_source.py",
        "basis": "한국 허가사항 (식약처). 미국 쪽 조항은 두 나라가 갈리는 자리에만 쓰고, "
                 "그때 어느 나라 조항인지를 사슬마다 적는다.",
        "note": "부작용에서 파생되는 위험이다. 허가사항·논문이 **경로를 적어 둔 것만** "
                "넣는다. 그럴듯해 보여 내가 이어 붙인 연결은 넣지 않는다.",
        "chains": {k: dict(v, code_results={c.split(":", 1)[1]:
                                              outcomes[c.split(":", 1)[1]]
                                              for c in v["code"]})
                   for k, v in CHAINS.items()},
        "refs": REFS,
        "signals_file": str(SIGNALS.relative_to(ROOT)).replace("\\", "/"),
    }
    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text(json.dumps(doc, ensure_ascii=False, indent=1, sort_keys=True) + "\n",
                   encoding="utf-8", newline="\n")
    print(f"썼다: {OUT.relative_to(ROOT)}")
    print(f"  파생 사슬 {len(CHAINS)}개, 문헌 {len(REFS)}편")
    for key, ch in CHAINS.items():
        print(f"    {' → '.join(ch['chain'])}")
        print(f"      기준 {ch['basis']}, 게임에 {ch['in_game']}")
        print(f"      기전: {ch['mechanism'][:56]}…")
        for c in ch["code"]:
            name = c.split(":", 1)[1]
            o = outcomes[name]
            print(f"      내 계산: {name} ROR {o['ror']} ({o['status']}, "
                  f"보고 {o['n_reports']}건)")
    n_game = sum(1 for c in CHAINS.values() if c["in_game"] == "없다")
    print(f"  게임이 다루지 않는 사슬 {n_game}개 / {len(CHAINS)}개")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
