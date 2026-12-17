"""허가 범위 밖 처방이 얼마나 되는지를 `data/sources/prescribing_reality.json` 으로 만듭니다.

    python src/build_prescribing_source.py

**따로 만드는 이유.** 게임 1번 문항은 "비만이 아니어도 살 빼려면 맞아도 된다" 를 X 로 둡니다.
판정은 허가사항으로 끝납니다. 허가 범위가 아닙니다. 그런데 **실제로 허가 범위 밖에서 얼마나
맞는지**는 다른 질문이고, 그 수가 게임이 다루는 문제의 크기를 가늠하는 근거가 됩니다. 발표 자료도
"비만 기준 미달 처방 68.9%" 라는 수를 들었습니다.

**그 수의 출처는 찾았습니다. 약이 달랐습니다.** 68.9% 는 한국보건사회연구원 보고서의 표 5-7
**'경구용 식욕억제제 첫 복용 시 BMI'** 에서 옵니다. 그 표에서 BMI 27 미만이 68.9% 이고,
가장 큰 구간은 **BMI 23 미만 31.1%**입니다. 그런데 그 표는 **위고비의 것이 아닙니다** —
보고서 자신이 위고비를 GLP-1 유사체로 따로 분류합니다. 수와 기준은 맞고, 약이 틀렸습니다.

**위고비의 BMI 분포는 여전히 찾지 못했습니다.** 이 파일의 일부는 **없다는 기록**입니다. 찾지
못한 것을 찾은 것처럼 적지 않으려고, 무엇을 어디까지 확인했고 왜 막혔는지를 남깁니다.

막힌 이유가 우연이 아닙니다. **처방 자료에 BMI 가 없습니다.** 한국의 처방 통계(심평원 DUR)는
건수를 세고 BMI 를 담지 않습니다. 미국의 대규모 전자의무기록 연구는 **적격자를 BMI 27 이상
으로 정의한 뒤** 그 안에서 분석하므로, BMI 27 미만 집단은 분석 틀 밖에 있어 비율이
산출되지 않습니다. 그래서 "위고비를 BMI 27 미만인 사람이 쓴 비율" 은 자료가 없어서 모르는
것이지, 작아서 보고되지 않는 것이 아닙니다. 이 구별을 적어 두는 것이 이 파일의 목적입니다.

`kind` 가 자료의 급을 나타냅니다.

    primary    1차 자료 (동료평가 논문, 규제기관 문서)
    secondary  2차 자료 (보도, 의원실 분석) — 1차 자료를 가리키지만 그 자체는 아닙니다
    absent     찾지 못했다는 기록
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
OUT = ROOT / "data" / "sources" / "prescribing_reality.json"

ITEMS = {
    # --- 찾았습니다. 약이 다릅니다 --------------------------------------------------
    "kr_appetite_suppressant_bmi": {
        "kind": "primary",
        "question": "68.9% 는 어디서 온 수인가 하는 것, 그리고 그 분포에서 가장 큰 구간",
        "searched": "팀이 모아 둔 '위고비 자료' 폴더의 논문 4편 전문",
        "result": "찾았다. 한국보건사회연구원 연구보고서 **표 5-7 '경구용 식욕억제제 첫 "
                  "복용 시 BMI'** 다. 다섯 구간의 빈도와 비율이 그대로 실려 있고, 아래 "
                  "세 구간을 더하면 **68.9%** 가 된다. 가장 큰 구간은 **BMI 23 미만 "
                  "31.1%** 로, 비만이라 하기 어려운 사람이 제일 많이 복용했다.",
        "table": {
            "표": "표 5-7 (보고서 158쪽)",
            "구간": [
                {"구간": "23 미만", "빈도": 80, "비율": 31.1},
                {"구간": "23 이상, 25 미만", "빈도": 59, "비율": 23.0},
                {"구간": "25 이상, 27 미만", "빈도": 38, "비율": 14.8},
                {"구간": "27 이상, 30 미만", "빈도": 48, "비율": 18.7},
                {"구간": "30 이상", "빈도": 32, "비율": 12.5},
            ],
            "n": 257,
        },
        "citation": "박은자, 배정은, 전진아, 박실비아. 의약품 남용에 대한 국민의 인식과 "
                    "정책과제: 다이어트약을 중심으로. 한국보건사회연구원 연구보고서 "
                    "2025-51. 2025년 12월. ISBN 979-11-7252-126-4.",
        "doi": "10.23060/kihasa.a.2025.51",
        "bearing": "qualifies",
        "limits": "**약이 다르다.** 이 표는 경구용 식욕억제제(펜터민·펜디메트라진·"
                  "마진돌·큐시미아·콘트라브) 복용 경험자의 것이다. 보고서 자신이 표 5-1 "
                  "에서 위고비를 **GLP-1 유사체**로 따로 분류하고 식욕억제제와 구분한다. "
                  "식욕억제제는 대부분 향정신성의약품(의료용 마약류)이고 위고비는 아니다. "
                  "**처방 기록이 아니라 설문이다** — 2022~2025년 복용 경험자 257명이 "
                  "**첫 복용 시점의 BMI 를 기억해 적은 값**이라 회상 편향이 있고, 분모는 "
                  "처방 전체가 아니라 복용 경험자다. 이 조사에서 주사제 비만치료제를 "
                  "쓰는 사람은 13명(5.1%)뿐이고 그들의 BMI 분포는 따로 없다.",
        "note": "허가 기준 자체는 두 약이 같다 — 경구용 식욕억제제도 BMI 30 이상, 또는 "
                "위험인자가 있는 27 이상이 기준이다(보고서 8쪽). 그래서 '27 을 못 넘는 "
                "사람이 68.9%' 라는 셈은 이 약에 대해서는 맞다. 틀린 것은 **그 수를 "
                "위고비의 수로 옮긴 것**이다.",
    },
    # --- 찾지 못한 것 ---------------------------------------------------------
    "kr_bmi_under27_share": {
        "kind": "absent",
        "question": "한국에서 **위고비**가 BMI 27 미만인 사람에게 나간 비율",
        "searched": "식약처 공개 자료, 심평원 자료를 분석한 국회 보도, 국내외 논문",
        "result": "없다. 처방 건수는 공개되지만 **BMI 별 분포가 없다.**",
        "why": "처방 통계(심평원 DUR)는 건수를 세는 자료이고 BMI 를 담지 않는다. 비대면 "
               "진료에서는 환자가 키와 몸무게를 직접 입력하므로, BMI 가 기록된다 해도 "
               "검증된 값이 아니다.",
        "note": "발표 자료의 68.9% 는 출처를 찾았으나 **경구용 식욕억제제의 수**였다 "
                "(`kr_appetite_suppressant_bmi`). 위고비의 같은 수는 여전히 없다.",
    },
    "us_bmi_under27_share": {
        "kind": "absent",
        "question": "미국에서 세마글루타이드가 BMI 27 미만인 사람에게 나간 비율",
        "searched": "Epic Cosmos·Truveta 기반 대규모 전자의무기록 연구, JAMA 등재 논문",
        "result": "없다. BMI 구간별 표가 있는 연구를 찾지 못했다.",
        "why": "이 연구들은 **적격자를 BMI 27 이상(또는 30 이상)으로 먼저 정의한 뒤** 그 "
               "안에서 처방률을 센다. BMI 27 미만 집단은 분석 틀 밖에 있어 분자도 분모도 "
               "되지 않는다. 설계가 그 질문에 답하도록 되어 있지 않다.",
        "note": "같은 틀의 연구에서 **적격자 중 처방을 받은 사람은 3%** 였다 — 질문의 "
                "방향이 '너무 많이 쓴다' 가 아니라 '적격자가 못 쓴다' 쪽으로 서 있다.",
    },
    "dk_bmi_under27_share": {
        "kind": "absent",
        "question": "덴마크 설문에서 BMI 27 미만 사용자 비율",
        "searched": "Sørensen 등의 약국 기반 설문 (덴마크, 2023년 9–12월, 29개 약국)",
        "result": "약 1% 라는 값이 검색 요약에 나왔으나 **원문에서 확인하지 못했다.**",
        "why": "요약을 제공한 쪽이 해당 대목이 원문에서 깨져 있다고 적었다. 본문을 받아 "
               "확인하지 못했다.",
        "note": "**그래서 이 수치를 쓰지 않는다.** 확인하지 못한 값을 '약 1%' 로 옮겨 "
                "적으면, 분모도 표본 성격도 모르는 수가 근거처럼 굴러다니게 된다.",
    },

    # --- 찾은 것: 적응증 기준의 허가 외 사용 ----------------------------------
    "dk_offlabel_by_indication": {
        "kind": "primary",
        "question": "허가 외 사용이 실제로 얼마나 되는가 (적응증 기준)",
        "result": "덴마크에서 2022년 세마글루타이드(오젬픽) **신규 사용자의 약 3분의 1이 "
                  "2형 당뇨병이 없었다.** 당뇨약을 체중 감량 목적으로 쓴 것이다.",
        "citation": {
            "title": "Semaglutide (Ozempic) Use in Denmark 2018 Through 2023 — User "
                     "Trends and Off-Label Prescribing for Weight Loss",
            "journal": "Clin Epidemiol",
            "year": 2024,
            "volume": "16",
            "doi": "10.2147/CLEP.S456170",
            "pmid": "38685990",
            "url": "https://pubmed.ncbi.nlm.nih.gov/38685990/",
        },
        "bearing": "supports",
        "supports": "허가 범위를 벗어난 사용이 실제로 흔하다는 쪽을 받친다. 게임이 1번 "
                    "문항으로 짚은 문제가 작지 않다",
        "limits": "**BMI 기준이 아니라 적응증 기준이다.** '2형 당뇨병이 없다' 는 것이 "
                  "'BMI 가 27 미만이다' 를 뜻하지 않는다. 비만 환자가 오젬픽을 쓴 경우도 "
                  "여기 들어간다. 그리고 덴마크 자료라서 한국에 그대로 옮길 수 없다.",
    },

    # --- 찾은 것: 한국의 처방 규모와 구조적 빈틈 -------------------------------
    "kr_prescription_volume": {
        "kind": "secondary",
        "question": "한국에서 얼마나 처방되는가",
        "result": "2020년 1월–2025년 6월에 삭센다 721,310건, 위고비 395,384건, "
                  "**합계 1,116,694건**이 처방됐고, 같은 기간 부작용 보고는 1,708건이다.",
        "counts": {"삭센다": 721310, "위고비": 395384, "합계": 1116694,
                   "부작용 보고": 1708},
        "source": "국회의원실이 건강보험심사평가원 DUR 자료를 분석한 결과를 보도한 기사들",
        "urls": ["https://zdnet.co.kr/view/?no=20250902104240",
                 "http://www.doctorstimes.com/news/articleView.html?idxno=234200"],
        "bearing": "qualifies",
        "supports": "규모를 알려 준다 — 백만 건 단위다",
        "limits": "**2차 자료다.** 심평원·국회 원자료를 받아 대조하지 않았다. 다만 "
                  "보도된 수의 **내부 합은 맞는다** — "
                  "721,310 + 395,384 = 1,116,694 로 차이가 0 이다. 기사가 '등' 이라고 "
                  "적어 다른 품목이 더 있는 것처럼 읽히지만, 합이 정확히 맞으므로 이 두 "
                  "품목이 전부다. 그리고 **BMI 별 분포가 없다** — 이 자료로는 "
                  "허가 범위 밖 비율을 셀 수 없다.",
    },
    "kr_bmi_verification_gap": {
        "kind": "secondary",
        "question": "허가 기준이 처방 단계에서 실제로 걸러지는가",
        "result": "비대면 진료에서는 **환자가 키와 몸무게를 직접 입력**한다. 수치를 바꿔 "
                  "적어도 확인하기 어렵다는 지적이 있다.",
        "source": "비대면 처방을 다룬 보도",
        "urls": ["https://zdnet.co.kr/view/?no=20241104171536"],
        "bearing": "supports",
        "supports": "게임 1번 문항이 가리키는 문제가 '모르고 맞는다' 보다 '걸러지지 "
                    "않는다' 쪽이라는 것을 보여 준다",
        "limits": "2차 자료다. 플랫폼마다 절차가 다를 수 있고, 한 플랫폼은 집계 방식이 "
                  "바뀐 것이라고 반박했다.",
    },
    "kr_mfds_action": {
        "kind": "primary",
        "question": "규제기관이 무엇을 하고 있는가",
        "result": "식약처가 비만치료용 세마글루타이드·리라글루티드·터제파타이드 제제를 "
                  "**'오·남용우려의약품' 으로 지정**하는 규정 개정을 추진했다. 지정되면 "
                  "의약분업 예외지역 약국에서도 처방전 없이 팔 수 없다.",
        "source": "식약처 행정예고를 다룬 보도",
        "urls": ["https://www.newsthevoice.com/news/articleView.html?idxno=46151"],
        "bearing": "supports",
        "supports": "허가 범위 밖 사용이 규제기관이 조치할 만큼의 문제로 인정됐다",
        "limits": "행정예고 단계를 보도로 확인했다. 관보·고시 원문을 받아 대조하지 않았고, "
                  "최종 지정 여부와 시행일을 확인하지 않았다.",
    },
}


def main() -> int:
    bad = []
    kinds = {"primary", "secondary", "absent"}
    for key, item in ITEMS.items():
        if item["kind"] not in kinds:
            bad.append(f"{key} 의 kind '{item['kind']}' 를 알 수 없다")
        if not item.get("question") or not item.get("result"):
            bad.append(f"{key} 에 질문이나 결과가 없다")
        if item["kind"] == "absent":
            # 없다는 기록에는 **왜 막혔는지**가 있어야 합니다. 그게 없으면 그냥 안 찾은 것입니다.
            if not item.get("why") or not item.get("searched"):
                bad.append(f"{key} 는 absent 인데 찾은 곳이나 막힌 이유가 없다")
        else:
            if not item.get("bearing") or not item.get("limits"):
                bad.append(f"{key} 에 방향이나 한계가 없다")
            if item["kind"] == "primary" and not (item.get("citation") or item.get("urls")):
                bad.append(f"{key} 는 primary 인데 찾아갈 자리가 없다")
    # 옮겨 적은 표는 산술로 확인합니다. 빈도가 n 과 맞는지, 비율이 빈도에서 나오는지,
    # 27 미만 세 구간을 더해 정말 68.9% 가 되는지. 셋 중 하나라도 틀리면 옮기다 틀린 것입니다.
    tb = ITEMS["kr_appetite_suppressant_bmi"]["table"]
    bands, n = tb["구간"], tb["n"]
    if sum(b["빈도"] for b in bands) != n:
        bad.append(f"표 5-7 빈도 합이 n 과 다르다: {sum(b['빈도'] for b in bands)} != {n}")
    for b in bands:
        pct = round(b["빈도"] / n * 100, 1)
        if abs(pct - b["비율"]) > 0.05:
            bad.append(f"표 5-7 '{b['구간']}' 비율이 빈도에서 안 나온다: {pct} != {b['비율']}")
    under = [b for b in bands if b["구간"] in ("23 미만", "23 이상, 25 미만",
                                              "25 이상, 27 미만")]
    share = round(sum(b["빈도"] for b in under) / n * 100, 1)
    if share != 68.9:
        bad.append(f"27 미만 세 구간 합이 68.9% 가 아니다: {share}")
    biggest = max(bands, key=lambda b: b["빈도"])
    if biggest["구간"] != "23 미만":
        bad.append(f"가장 큰 구간이 '23 미만' 이 아니다: {biggest['구간']}")

    # 2차 자료라 원자료로 대조하지 못합니다. 그러면 적어도 **보도된 수끼리의 산술**은
    # 맞는지 봅니다. 처음에 "합이 총계보다 작아 다른 품목이 더 있다" 고 적었는데, 더해 보니
    # 차이가 0 이었습니다. 보도 문구의 '등' 을 읽고 확인 없이 쓴 탓입니다.
    cnt = ITEMS["kr_prescription_volume"].get("counts", {})
    parts = sum(v for k, v in cnt.items() if k not in ("합계", "부작용 보고"))
    if not cnt:
        bad.append("처방 건수에 counts 가 없어 산술을 확인할 수 없다")
    elif parts != cnt["합계"]:
        bad.append(f"처방 건수 내부 합이 맞지 않는다: {parts:,} != {cnt['합계']:,}")

    for line in bad:
        print(f"  [실패] {line}")
    if bad:
        return 1

    n_absent = sum(1 for i in ITEMS.values() if i["kind"] == "absent")
    doc = {
        "built_by": "src/build_prescribing_source.py",
        "basis": "한국 허가사항 (식약처) — 허가 범위의 정의는 거기서 온다. 이 파일은 그 "
                 "범위 **밖에서 얼마나 쓰이는지**를 다룬다.",
        "note": "허가 범위 밖 처방이 얼마나 되는지를 모은 파일이다. **절반이 '없다' 는 "
                "기록이다.** BMI 별 처방 비율은 공개 자료에 없고, 그것은 자료가 BMI 를 "
                "담지 않기 때문이다. 찾지 못한 것을 찾은 것처럼 적지 않으려고 무엇을 "
                "어디까지 확인했는지 남긴다.",
        "read_by": "hand",
        "accessed": "2026-12-06",
        "items": ITEMS,
        "summary": {
            "bmi_under_27_share": "**위고비는** 모른다. 자료가 없다 (기록 3건). 발표 "
                              "자료의 68.9% 는 **경구용 식욕억제제**의 수였다 — "
                              "한국보건사회연구원 보고서 표 5-7, BMI 27 미만 68.9%, "
                              "가장 큰 구간은 23 미만 31.1% (n=257, 자기기입 설문).",
            "offlabel_by_indication": "덴마크 2022년 신규 사용자의 약 1/3 이 2형 당뇨병 "
                                      "없음 (적응증 기준, BMI 기준 아님).",
            "kr_volume": "2020-01–2025-06 합계 1,116,694건, 부작용 보고 1,708건 "
                         "(2차 자료, 내부 합 확인됨).",
        },
    }
    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text(json.dumps(doc, ensure_ascii=False, indent=1, sort_keys=True) + "\n",
                   encoding="utf-8", newline="\n")
    print(f"썼다: {OUT.relative_to(ROOT)}")
    for key, item in ITEMS.items():
        mark = {"primary": "1차", "secondary": "2차", "absent": "없음"}[item["kind"]]
        print(f"  [{mark}] {key}")
        print(f"         {item['result'][:76]}")
    print(f"  항목 {len(ITEMS)}개 — 그중 **찾지 못했다는 기록 {n_absent}건**")
    print(f"  처방 건수 내부 합 확인: {parts:,} = {cnt['합계']:,} (차이 0)")
    print(f"  표 5-7 확인: 빈도 합 {n}, 27 미만 {share}%, 최대 구간 "
          f"'{biggest['구간']}' {biggest['비율']}%")
    print("  BMI 27 미만 처방 비율: 공개 자료에 없다. 처방 자료가 BMI 를 담지 않는다.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
