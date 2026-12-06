"""부작용에서 파생되는 위험을 `data/sources/derived_harms.json` 으로 만든다.

    python src/build_derived_source.py

**따로 만드는 이유.** 게임은 부작용을 서로 떨어진 항목으로 둔다. 구토는 구토, 신장은
신장이다. 그런데 허가사항은 앞의 부작용이 뒤의 부작용을 **부르는 경로**를 적는다.
구토·설사가 탈수를 부르고 탈수가 급성 신손상을 부른다는 문장이 허가사항 안에 있다.
그러면 "구토와 급성 신손상이 각각 올라 있다" 와 "구토가 급성 신손상으로 이어진다" 는
서로 다른 말이고, 뒤쪽이 더 많은 것을 주장한다. 주장이 다르면 근거도 따로 있어야 한다.

그래서 이 파일은 **경로가 적혀 있는 것만** 모은다. 내가 그럴듯하게 이어 붙인 연결은
넣지 않는다. 사슬마다 어느 조항·어느 논문인지를 달고, 방향(`bearing`)을 함께 적는다.

연결하는 근거의 종류는 세 가지다.

    label:  허가사항 조항. `data/sources/wegovy_label.json` 의 인용문 이름을 가리킨다.
    ref:    논문. 이 파일 안의 REFS 에 있다.
    code:   이 저장소가 계산한 값. `results/signals.csv` 를 가리킨다.

사슬이 **게임에 있는지**도 적는다. 게임에 없는 위험은 게임의 틀린 점이 아니라 다루지
않은 점이다. 그 둘을 섞지 않는다.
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
# `bearing` 은 이 저장소가 쓰는 표시다. supports = 게임의 전제를 받친다,
# qualifies = 받치지만 조건이 붙는다, opposite = 방향이 반대다.
REFS = {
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
# `in_game` 은 게임이 그 사슬을 다루는지다. 게임에 없는 것을 틀렸다고 적지 않으려고 둔다.
CHAINS = {
    "gi_to_aki": {
        "chain": ["오심·구토·설사", "탈수", "급성 신손상"],
        "basis": "kr",
        "label_quotes": ["dehydration_renal", "gi_stop"],
        "us_also": ["aki_dehydration"],
        "refs": [],
        "code": ["code:vomiting", "code:acute_kidney_injury"],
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
        "refs": [],
        "code": [],
        "in_game": "없다",
        "verdict": "허가사항이 경로를 직접 적는다",
        "note": "수술·내시경을 앞두고 알려야 하는 위험이다. 한국 허가사항 이상반응 항에도 "
                "'위 배출 지연' 이 등재되어 있지만, 마취 시 흡인을 잇는 문장은 미국 쪽 "
                "5.10 조항에서 확인했다. 두 나라 기재가 다른 자리다.",
    },
    "weight_loss_to_gallstone": {
        "chain": ["빠른 체중 감량", "담석증·담낭염"],
        "basis": "kr",
        "label_quotes": ["gallstone_chole"],
        "us_also": ["gallbladder"],
        "refs": [],
        "code": ["code:cholelithiasis", "code:cholecystitis"],
        "in_game": "없다",
        "verdict": "허가사항이 직접 연결하고, 내 FAERS 계산도 같은 방향이다",
        "note": "한국 허가사항 이상반응 항에 '담석증' 이 등재되어 있고, 청소년 시험 "
                "빈도표에서는 4% 대 위약 0% 다. STEP 1 성인에서는 1.8% 대 0.6% 다.",
    },
    "loss_to_alopecia": {
        "chain": ["큰 체중 감량 (20% 이상)", "모발 손실"],
        "basis": "kr",
        "label_quotes": ["alopecia", "alopecia_weightloss"],
        "us_also": ["ar_common"],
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
        "refs": [],
        "code": [],
        "in_game": "없다",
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

    # 사슬이 가리키는 인용문 이름이 허가사항 출처 파일에 실제로 있는지 본다.
    # 이름을 내가 지어 적었으면 여기서 걸린다. 적어 두기만 하면 조용히 틀린다.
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
        for r in ch["refs"]:
            if r not in REFS:
                bad.append(f"{key} 가 가리키는 문헌 '{r}' 가 REFS 에 없다")
        if ch["basis"] not in ("us", "kr", "문헌"):
            bad.append(f"{key} 의 기준 '{ch['basis']}' 를 알 수 없다")


    # code: 이름이 results/signals.csv 의 결과 이름과 같은지 본다. 이름을 내가 지어
    # 적었으면 여기서 걸린다. 그리고 그 결과의 판정을 함께 담는다 — 허가사항이 경로를
    # 적는데 내 불균형분석에서는 신호가 서지 않는 자리가 있고, 그 어긋남을 숨기지 않는다.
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
