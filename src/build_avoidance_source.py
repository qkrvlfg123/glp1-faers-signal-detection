"""게임의 방해물 6종이 무엇에 기대고 있는지를 출처 파일로 저장합니다.

    python src/build_avoidance_source.py

산출
    data/sources/avoidance_refs.json

**따로 만드는 이유.** 발표 자료가 회피 요소 4종(기름진 음식·술·담배·카페인)의 근거로 든 것은
상업 건강 서비스의 블로그 글이었습니다. 블로그가 아무것도 없이 쓴 것은 아닐 테니, 같은 말을 하는
동료평가 자료나 학회 권고를 찾아 그쪽으로 바꿔 달았습니다.

**찾아 보니 네 항목이 같지 않았습니다.**

    기름진 음식  학회 권고와 전문가 합의가 실제로 그렇게 권고합니다. 다만 근거는 생리학과
                 합의 수준이고, GLP-1 사용자를 대상으로 한 식사 조절 무작위 시험은 없습니다.
    술           **방향이 반대인 무작위 시험이 셋 있습니다.** 세마글루타이드가 음주를 줄이는
                 쪽으로 쓰이고 있습니다. "술이 약을 방해한다" 는 전제를 받치는 자료는 찾지 못했습니다.
    담배         받치는 자료를 찾지 못했습니다. 허가사항에 흡연 관련 기재가 없고, 2a상 시험은
                 흡연량에 유의한 효과를 보이지 못했습니다.
    카페인       주사제에는 근거가 없습니다. 다만 **경구제 복용법**에는 복용 후 30분간 모든 음료를
                 금하는 조항이 있습니다. 커피가 그 조항에 걸립니다. 카페인이 해롭다는 뜻은 아닙니다.

그래서 이 파일은 "근거를 모은 파일" 이 아니라 **"무엇에 기대고 무엇에 기대지 못하는지를 적은
파일"** 입니다. `bearing` 항목이 방향을 적습니다.

    supports   게임의 전제를 받칩니다
    opposite   방향이 반대다 (전제를 받치지 않습니다)
    qualifies  받치는 자료의 한계를 적습니다
    none       해당 자료에 기재가 없습니다

**사람이 읽어 적었습니다.** 논문 PDF 를 전부 받지는 않았고, 초록·본문 요약과 서지사항을 확인해
적었습니다. DOI·PMID 를 남겨 누구나 원문으로 갈 수 있게 했습니다. 해시가 없어 기계로 다시 대조하지
못합니다: `verify_step1.py` 가 STEP 1 에 하는 수준이 아닙니다. 그 한계를 파일에 적습니다.

종료코드 0 = 생성.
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
OUT = ROOT / "data" / "sources" / "avoidance_refs.json"

# --- 문헌 ---------------------------------------------------------------------
REFS = {
    "gi_consensus": {
        "citation": "Gorgojo-Martínez JJ, Mezquita-Raya P, Carretero-Gómez J, et al. "
                    "Clinical Recommendations to Manage Gastrointestinal Adverse Events in "
                    "Patients Treated with GLP-1 Receptor Agonists: A Multidisciplinary Expert "
                    "Consensus. J Clin Med. 2023;12(1):145.",
        "doi": "10.3390/jcm12010145",
        "pmcid": "PMC9821052",
        "says": "오심을 줄이는 식사 조언으로 고지방 식사와 대용량 식사를 피하고, 천천히 먹고 "
                "배가 차기 전에 멈추라고 권고한다.",
        "evidence": "다학제 전문가 합의 (무작위 시험이 아니다)",
        "bearing": "supports",
    },
    "nutrition_advisory": {
        "citation": "Nutritional priorities to support GLP-1 therapy for obesity: a joint "
                    "Advisory from the American College of Lifestyle Medicine, the American "
                    "Society for Nutrition, the Obesity Medicine Association, and The Obesity "
                    "Society. Am J Clin Nutr. 2025. PII S0002-9165(25)00240-0.",
        "url": "https://ajcn.nutrition.org/article/S0002-9165(25)00240-0/fulltext",
        "says": "치료 첫 며칠은 소량을 자주 먹고 기름진 음식을 피하면 증상이 줄어든다고 적는다. "
                "설사에는 대용량 또는 고지방 식사를 피하는 것이 도움이 된다고 적는다.",
        "evidence": "4개 학회 공동 권고",
        "bearing": "supports",
    },
    "diet_rct_review": {
        "citation": "Paulo R, et al. Dietary Strategies and Nutritional Management in Patients "
                    "Receiving GLP-1 and Dual GIP/GLP-1 Receptor Agonists as Adjuncts to "
                    "Lifestyle Interventions: A Systematic Review of Randomised Clinical "
                    "Trials. Diabetes Obes Metab. 2026.",
        "doi": "10.1111/dom.70779",
        "pmcid": "PMC13244000",
        "says": "GLP-1·이중작용제가 오심·설사·변비·구토를 일관되게 늘린다. 다만 GLP-1 을 쓰는 "
                "사람을 대상으로 한 식사 조절 무작위 시험은 부족하다고 적는다.",
        "evidence": "무작위 시험 체계적 문헌고찰",
        "bearing": "qualifies",
    },
    "aud_jama": {
        "citation": "Hendershot CS, Bremmer MP, Paladino MB, et al. Once-Weekly Semaglutide in "
                    "Adults With Alcohol Use Disorder: A Randomized Clinical Trial. "
                    "JAMA Psychiatry. 2025.",
        "doi": "10.1001/jamapsychiatry.2024.4789",
        "pmid": "39937469",
        "says": "9주간 저용량 세마글루타이드가 실험실 음주량과 음주 갈망, 음주일당 잔 수를 "
                "줄였다. 달력일당 잔 수에는 유의한 효과가 없었다.",
        "evidence": "무작위 시험 (소규모, 9주)",
        "bearing": "opposite",
    },
    "aud_lancet": {
        "citation": "Once-weekly semaglutide versus placebo in patients with alcohol use "
                    "disorder and comorbid obesity (SEMALCO): a randomised, double-blind, "
                    "placebo-controlled trial. Lancet. 2026. PII S0140-6736(26)00305-3.",
        "url": "https://www.thelancet.com/journals/lancet/article/PIIS0140-6736(26)00305-3/fulltext",
        "says": "2.4 mg 를 26주 투여해 과음일수와 WHO 음주 위험 수준을 낮췄다.",
        "evidence": "무작위 시험 (단일기관, 26주)",
        "bearing": "opposite",
    },
    "aud_oral": {
        "citation": "Oral Semaglutide for Alcohol Use Disorder: A Randomized Clinical Trial. "
                    "Am J Psychiatry. 2026.",
        "doi": "10.1176/appi.ajp.20260003",
        "pmcid": "PMC13567346",
        "says": "중등도~중증 알코올사용장애 성인 50명에서 8주 투여가 음주일당 잔 수와 갈망, "
                "대마 사용일을 줄였다.",
        "evidence": "무작위 2상 시험 (n=50, 8주)",
        "bearing": "opposite",
    },
    "smoking_rct": {
        "citation": "Once-Weekly Semaglutide in Adults With Daily Cigarette Use: A Randomized "
                    "Clinical Trial. JAMA Netw Open. 2026.",
        "doi": "10.1001/jamanetworkopen.2026.14898",
        "says": "참가자 24명 2a상. 실험실 흡연량과 흡연 저항에서 일차 분석상 유의한 효과가 "
                "없었다. 니코틴 갈망과 체중은 줄었다.",
        "evidence": "무작위 시험 (n=24, 2a상)",
        "bearing": "opposite",
    },
}

# --- 이 저장소가 직접 계산한 것 -----------------------------------------------
CODE = {
    "vomiting": {
        "says": "구토가 약물 4종 모두에서 신호로 섰다 (ROR 2.42~4.58). 오심도 4/4 다.",
        "file": "results/signals.csv",
        "bearing": "supports",
    },
    "alopecia": {
        "says": "탈모는 세마글루타이드에서 세 지표가 엇갈렸다 (ROR 1.13, IC 양수, PRR "
                "미달 — 보고 1,169건). 네 약을 통틀면 ROR 0.52~1.84 로 갈린다. "
                "STEP 1 표 3 에는 행 자체가 없다.",
        "file": "results/signals.csv",
        "bearing": "none",
        "limits": "**이 값만으로 '근거 없음' 이라고 적었던 것이 틀렸다.** 불균형분석에서 "
                  "신호가 서지 않는 것과 허가사항에 기재가 없는 것은 다른 말이다. "
                  "기준 문서인 한국 허가사항에는 모발 손실이 수치째로 올라 있다 "
                  "(kr:alopecia, kr:alopecia_weightloss).",
    },
}

# --- 방해물과 근거의 연결 ------------------------------------------------------
# `kr:` 과 `us:` 는 data/sources/wegovy_label.json 의 허가사항 인용문입니다.
# 기준은 한국 허가사항이고 미국 쪽은 대조용입니다 (D37).
OBSTACLES = {
    "구토": {
        "asset": "obst_green_fin",
        "kind": "부작용",
        "premise": "위고비의 대표 부작용이다",
        "verdict": "받친다",
        "refs": ["code:vomiting", "ref:diet_rct_review"],
    },
    "탈모": {
        "asset": "obst_gray_fin",
        "kind": "부작용",
        "premise": "위고비의 대표 부작용이다",
        "verdict": "받친다 (허가사항)",
        "refs": ["kr:alopecia", "kr:alopecia_weightloss", "us:ar_common",
                 "code:alopecia"],
        "corrected": "2026-12-06. 앞서 '받치지 못한다' 로 적었다. FAERS 불균형 신호와 "
                     "STEP 1 표 3 만 보고, 정작 기준 문서인 허가사항을 보지 않았다. "
                     "한국 허가사항은 모발 손실을 성인 2.5% 대 위약 1.0% 로 적고, 체중 "
                     "감소가 20% 이상인 환자에서 더 빈번했다고 덧붙인다. 미국 허가사항도 "
                     "흔한 이상반응 목록에 hair loss 를 넣고 용량에 따라 1→3→6% 로 "
                     "오른다. 게임이 맞았고 내가 틀렸다. (D38)",
    },
    "기름진 음식": {
        "asset": "obst_fat_fin",
        "kind": "회피 요소",
        "premise": "약 기전과 충돌한다",
        "verdict": "받친다 (권고·합의 수준)",
        "refs": ["ref:gi_consensus", "ref:nutrition_advisory", "ref:diet_rct_review"],
    },
    "술": {
        "asset": "obst_yellow_fin",
        "kind": "회피 요소",
        "premise": "약 기전과 충돌한다",
        "verdict": "방향이 반대인 근거가 있다",
        "refs": ["ref:aud_jama", "ref:aud_lancet", "ref:aud_oral"],
    },
    "담배": {
        "asset": "obst_cig_fin",
        "kind": "회피 요소",
        "premise": "약 기전과 충돌한다",
        "verdict": "받치지 못한다",
        "refs": ["ref:smoking_rct"],
    },
    "카페인": {
        "asset": "obst_brown_fin",
        "kind": "회피 요소",
        "premise": "약 기전과 충돌한다",
        "verdict": "주사제는 받치지 못한다 (경구제 복용법은 별개)",
        "refs": ["us:oral_water", "us:oral_wait30"],
    },
}


def main() -> int:
    doc = {
        "built_by": "src/build_avoidance_source.py",
        "note": "게임 방해물 6종이 무엇에 기대는지를 적은 파일이다. 발표 자료가 들었던 블로그 글을 "
                "동료평가 자료·학회 권고·허가사항으로 바꿔 달았다. bearing 이 방향을 적는다: "
                "supports(받친다) / opposite(방향이 반대) / qualifies(한계) / none(기재 없음).",
        "read_by": "hand",
        "accessed": "2026-12-05",
        "limits": "논문 PDF 를 전부 받지는 않았다. 서지사항과 초록·본문 요약을 사람이 읽어 적었고 "
                  "sha256 이 없다. 그래서 기계로 다시 대조하지 못한다 — STEP 1 과 미국 허가사항에 "
                  "한 수준이 아니다. DOI·PMID 를 남겼으니 원문으로 확인할 수 있다.",
        "refs": REFS,
        "code": CODE,
        "obstacles": OBSTACLES,
    }
    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text(json.dumps(doc, ensure_ascii=False, indent=1, sort_keys=True) + "\n",
                   encoding="utf-8", newline="\n")
    print(f"썼다: {OUT.relative_to(ROOT)}")
    for name, item in OBSTACLES.items():
        print(f"  {name:8s} {item['verdict']:28s} {' '.join(item['refs'])}")
    kinds: dict[str, int] = {}
    for r in REFS.values():
        kinds[r["bearing"]] = kinds.get(r["bearing"], 0) + 1
    print(f"  문헌 {len(REFS)}개 — " + ", ".join(f"{k} {v}" for k, v in sorted(kinds.items())))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
