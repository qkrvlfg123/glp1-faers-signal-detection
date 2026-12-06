# GLP-1 수용체작용제 이상반응 신호 탐지 — 공개 FAERS 데이터 검증

미국 FDA 이상사례 신고 데이터(FAERS)를 openFDA API 로 받아, GLP-1 수용체작용제 4종의 이상반응
**불균형 신호**를 ROR · PRR · IC 세 지표로 계산하고 지표 간 일치 여부까지 확인한 저장소.

**게임에서 출발해 자료로 확인하기까지의 과정을 처음부터 읽으려면
[`docs/이야기.md`](docs/이야기.md) 로 간다.**

출발점은 복약안전 게임 **WE GO RUSH** 다. 기획서 요약은 [`docs/WeGoRush_기획요약.md`](docs/WeGoRush_기획요약.md),
배포된 실행 파일에서 읽은 알고리즘 순서도·퀴즈 6문항·개선 기획은
[`docs/게임내용.md`](docs/게임내용.md) 에 있다 (순서도: `figures/fig10_game_flow.png`).
그 기획서는 위고비의 "부작용 발생률 89.7%", "비만 기준 미달 처방 68.9%"를 근거로 오남용 위험을 말했지만
출처가 적혀 있지 않다. **그 숫자를 확인할 수 있는 질문으로 바꿔 계산하고, 89.7% 와 같은 값이
어디서 나온 수치인지 찾아 함께 적었다.**

**핵심 결과: FAERS 신고 21,054,159건(갱신 2026-10-28)에서 약물 4종 × 이상반응군 14개 = 56개 조합을 계산해
세 지표가 모두 충족된 신호 35개 산출. 췌장염·담석·위배출지연은 네 약 모두에서 신호가 섰고,
기획서가 든 탈모는 0/4, 신부전은 1/4 에 그침. 음성 대조 8칸에서는 신호 0개**

| 항목 | 내용 |
|---|---|
| 데이터 | openFDA Drug Adverse Event API (FAERS 공개본). 신고 21,054,159건, DB 갱신 2026-10-28 |
| 대상 | 세마글루타이드 · 터제파타이드 · 둘라글루타이드 · 리라글루타이드 (성분명 기준) |
| 비교군 | 해당 약물이 없는 모든 신고 (FAERS 전체) |
| 방법 | 불균형분석 — ROR, PRR + Yates 카이제곱, IC(BCPNN). 각 95% 구간 |
| 검증 | 양성·음성 대조, 민감도 3종, 테스트 62개, 역방향 시험 92개, 판정 불변 시험 6개, 재실행 바이트 일치 14개 파일, 환경 간 값 대조 21,676개, 게임 대조 75개, 허가사항 인용문 30개 |
| 판정 기준 | **한국 허가사항** (식약처). 게임이 한국에서 한국어로 만들어졌고 한국 환자를 상정하므로. 미국 허가사항은 대조용 — 두 나라가 갈리는 자리를 드러내는 데 쓴다 ([D37](DECISIONS.md)) |
| 도구 | Python 표준 라이브러리 (수집·계산·테스트), matplotlib (그림), scipy (검산용) |

- 수치 옆의 **(코드)** 는 이 저장소의 스크립트와 `results/` 의 파일로 확인되는 값,
  **(기록)** 은 기획서에만 있고 출처를 확인할 수 없는 값이다. (기록) 값은 사실로 쓰지 않는다.
- 수집 전에 정한 규칙은 [`SPEC.md`](SPEC.md), 중간에 내린 판단은 [`DECISIONS.md`](DECISIONS.md),
  원자료를 들여다본 결과는 [`docs/데이터점검.md`](docs/데이터점검.md) 에 있다.
- API 응답을 `data/cache/` 에 커밋해 두어 **네트워크 없이 같은 수치가 그대로 재현된다.**

> **해석 주의** — FAERS 는 자발신고 자료다. 여기서 나오는 신호는 "다른 약 신고에 비해 이 조합이 더 자주
> 신고됐다"까지만 뜻한다. **인과관계가 아니고, 발생률도 아니며, 약물 간 안전성 우열의 근거도 아니다.**
> 복약 판단에 쓸 수 없다.

---

## 목차

- [0. 요약](#0-요약)
- [1. 배경 — 기획서의 주장을 확인 가능한 질문으로](#1-배경--기획서의-주장을-확인-가능한-질문으로)
- [2. 데이터](#2-데이터)
- [3. 방법](#3-방법)
- [4. 결과](#4-결과)
- [5. 방법 자체의 점검](#5-방법-자체의-점검)
- [6. 한계](#6-한계)
- [7. 재현 방법](#7-재현-방법)
- [8. 기획서 문항에 근거를 붙인 표](#8-기획서-문항에-근거를-붙인-표)
- [9. 시기 보정을 시도하고 실패한 기록](#9-시기-보정을-시도하고-실패한-기록)
- [부록 A. 폴더 구조](#부록-a-폴더-구조)
- [부록 B. 수치와 파일의 대응](#부록-b-수치와-파일의-대응)
- [참고문헌](#참고문헌)

---

## 0. 요약

**결론 다섯 가지** (전부 (코드))

1. **위장관 이상반응은 네 약 모두에서 일관된 신호.** 오심·구토·변비·설사가 4/4 이고,
   위배출지연은 세마글루타이드 ROR 94.68 로 전체에서 가장 큰 값이다. GLP-1 의 위배출 지연 기전과 방향이 맞는다.
2. **췌장염·담석은 네 약 모두 신호, 담낭염은 2/4.** 췌장염 ROR 은 리라글루타이드 15.80, 둘라글루타이드 6.04,
   세마글루타이드 5.76, 터제파타이드 2.85 다. 허가사항의 경고와 어긋나지 않는다.
3. **기획서가 든 탈모는 신호가 서지 않는다(0/4).** 세마글루타이드 ROR 1.13 으로 ROR 하한은 1을 넘지만
   PRR 기준(≥ 2)에 못 미쳐 세 지표가 어긋난다. 둘라글루타이드는 0.52 로 오히려 적게 신고됐다.
4. **기획서가 든 신부전은 1/4.** 리라글루타이드만 2.06 으로 신호가 서고, 나머지 셋은 서지 않는다.
   터제파타이드 0.30 은 "덜 생긴다"가 아니라 **그 약 신고의 82%가 '비중대'** 라는 신고 구성의 결과로 읽어야 한다.
5. **정신건강 항목은 신호 없음(우울 0/4, 자살생각 0/4).** 세마글루타이드에서만 1.61 / 1.72 로 1을 넘지만
   세 지표가 어긋나고, 다른 세 약에서는 1 아래다.

**방법 쪽에서 확인한 두 가지** (전부 (코드))

- **음성 대조 8칸(교통사고·치아 파절 × 4약물) 전부 신호 없음, 양성 대조 4칸 전부 신호.**
  방법이 아무 조합에나 신호를 세우지는 않는다.
- **신고일을 2023년 이후로 좁히면 ROR 이 전반적으로 1.17~1.42배 올라가는데, 음성 대조까지 같이 올라간다.**
  좁힌 기간에서 커진 값을 "최근 위험이 커졌다"로 읽으면 안 된다는 뜻이다.

![그림 1](figures/fig1_forest_primary.png)

---

## 1. 배경 — 기획서의 주장을 확인 가능한 질문으로

[`docs/WeGoRush_기획요약.md`](docs/WeGoRush_기획요약.md) 는 위고비 복약안전을 다룬 게임 기획서다.
기획 배경에 다음 숫자가 쓰여 있다.

- "부작용 발생률 89.7%(구토·변비·탈모 ~ 췌장염·신부전)" **(기록)**
- "비만 기준 미달 처방 68.9%, 불법·대리 처방 등 오남용 심각" **(기록)**

두 값 모두 기획서에 출처가 없다. 다만 **89.7% 와 일치하는 공개 수치가 있다.**

STEP 1 임상시험(68주, 무작위배정) 표 3 의 "전체 이상반응" 행이다 — 세마글루타이드 2.4mg 군
1,171/1,306명(89.7%). **같은 표의 위약군은 566/655명(86.4%)** 이고, 논문 본문도 이렇게 적었다 (코드:
`data/sources/step1_table3.json`).

> Similar percentages of participants in the semaglutide and placebo groups reported adverse
> events (89.7% and 86.4%, respectively).

즉 그 값은 "어떤 이상반응이든 하나라도 보고한 사람의 비율"이고 위약과의 차이는 3.3%p 다.
기획서가 그 숫자에 묶어 적은 구토·변비·탈모·췌장염·신부전의 비율과는 다른 수치다.
항목별 비율은 같은 표에 따로 있고, 탈모는 그 표에 아예 없다 (8절).

그래서 이 저장소는 두 갈래로 답한다.

| 기획서의 주장 (기록) | 이 저장소가 답하는 질문 (코드) | 답할 수 없는 부분 |
|---|---|---|
| 부작용 발생률 89.7% | (FAERS) 그 이상반응들이 **다른 약보다 더 자주 신고되는지** | 발생률. 복용자 수(분모)가 FAERS 에 없다 |
| 부작용 발생률 89.7% | (임상시험) **참여자 중 몇 %에게 나타났고 위약과 얼마나 다른가** | 시험에 참여하지 않은 사람, 장기·실사용 |
| 구토·변비·탈모·췌장염·신부전이 위험 | 각 항목의 신호 여부, 네 약 중 어디에 서는지 | 그 이상반응이 약 때문인지(인과) |
| 오남용 심각 | `OFF LABEL USE` 로 신고된 비율이 다른 약보다 높은지 | 실제 처방 중 오남용 비율 |

마지막 줄은 대리지표라는 한계가 크다. `OFF LABEL USE` 는 신고자가 그렇게 적었을 때만 붙는 용어이고,
처방이 실제로 허가범위를 벗어났는지와는 다른 이야기다([D14](DECISIONS.md)).

### 게임이 플레이어에게 직접 가르치는 내용

위 표는 기획서 문장을 다룬다. 그런데 배포된 실행 파일에는 기획서에 없는 **O/X 퀴즈 6문항**이 들어 있고,
플레이어가 실제로 배우는 의학 정보는 그쪽이다. 문항 전문과 게임이 매긴 정답, 그 확인 결과는
[`docs/게임내용.md`](docs/게임내용.md) 2절에 있다.

여섯 중 다섯은 허가사항과 맞고, **한 문항이 어긋난다.** "최대 용량인 2.4mg까지 사용하는 것이 목표이다"
를 게임은 X 로 채점하지만, 허가사항(미국 SPL 19판 2.2절·한국 용법용량)은 체중 감량 유지 용량을
"either 2.4 mg (recommended) or 1.7 mg once weekly" 로 적는다. 2.4 mg 가 권장 쪽이다.
원문 인용과 PDF sha256 은 [`docs/게임내용.md`](docs/게임내용.md) 2.2 절에 있고,
주장 하나하나가 어느 자료의 어느 자리에서 왔고 그 자료를 어떻게 다듬었는지는
[`docs/게임근거.md`](docs/게임근거.md) 에 모았다.
**이 문항은 실제로 고쳤다.** 문장을 "0.25mg에서 시작해 4주 간격으로 올리고, 권장 유지 용량은 2.4mg이다."
로 바꾸고 정답을 O 로 돌린 실행 파일을 만들었다. 바뀐 자리는 그림 한 장의 글과 바이트코드 한 바이트뿐이고,
무엇이 안 바뀌었는지까지 대조했다 (같은 문서 4절).
방해물 쪽에서는 구토가 자발신고 4/4 로 받쳐지는 반면 **탈모는 0/4 이고 임상시험 표에도 없다**(4절·8절).

---

## 2. 데이터

| 항목 | 값 |
|---|---|
| 출처 | openFDA Drug Adverse Event API `https://api.fda.gov/drug/event.json` |
| DB 갱신일 | 2026-10-28 (API 가 알려주는 값, `results/metadata.json`) |
| 수집일 | 2026-12-04 |
| 전체 신고 | 21,054,159건 |
| 질의 수 | 2×2 집계 198개 + 데이터 점검 89개 + 층별 2×2 360개 + 신고자 유형 진단 40개 = 687개 (모두 `data/cache/` 에 보존) |
| 세는 단위 | **신고(report) 1건.** 환자 수도 복용자 수도 아니다 |

### 2.1 대상 약물 — 성분명으로 찾는다

| 약물 | 주요 상품 | 신고 건수 | 미국 승인 |
|---|---|---|---|
| 세마글루타이드 | Ozempic, Wegovy, Rybelsus | 111,027 | 2017(당뇨) / 2021(비만) |
| 터제파타이드 | Mounjaro, Zepbound | 181,060 | 2022(당뇨) / 2023(비만) |
| 둘라글루타이드 | Trulicity | 89,477 | 2014(당뇨) |
| 리라글루타이드 | Victoza, Saxenda | 36,730 | 2010(당뇨) / 2014(비만) |

필드는 `patient.drug.activesubstance.activesubstancename.exact` 를 쓴다.
흔히 쓰는 `openfda.substance_name` 은 FDA 가 사후에 붙이는 주석이라 **터제파타이드에서 0건**이 나온다.
세 필드를 비교한 표는 [`docs/데이터점검.md`](docs/데이터점검.md) 2절, 선택 근거는 [D1](DECISIONS.md).

### 2.2 이상반응군 14개

MedDRA preferred term(PT)을 임상적으로 같은 사건끼리 묶었다. 전체 목록은 [`src/config.py`](src/config.py).

| 분류 | 군 | 묶은 PT | 넣은 이유 |
|---|---|---|---|
| 위장관 | 오심 / 구토 / 변비 / 설사 | 각 1개 | 기획서 + 임상 관심 |
| 위장관 | 위배출지연 | `IMPAIRED GASTRIC EMPTYING`, `DIABETIC GASTROPARESIS` | GLP-1 기전과 직접 관련 |
| 피부 | 탈모 | `ALOPECIA` | 기획서 |
| 췌장 | 췌장염 | `PANCREATITIS` 외 2개 | 기획서 + 허가사항 경고 |
| 신장 | 급성 신손상 | `ACUTE KIDNEY INJURY`, `RENAL FAILURE` 외 1개 | 기획서(신부전) |
| 담도 | 담석 / 담낭염 | `CHOLELITHIASIS` / `CHOLECYSTITIS` 외 2개 | 임상 관심 + 허가사항 |
| 정신건강 | 우울 / 자살생각 | `DEPRESSION`+`DEPRESSED MOOD` / `SUICIDAL IDEATION` | 임상 관심 (EMA 2023 검토 대상) |
| 갑상선 | 갑상선 종양 | `THYROID NEOPLASM` 외 2개 | 설치류 발암성 경고 |
| 오남용 | 허가외 사용 | `OFF LABEL USE` 외 1개 | 기획서(오남용) |

PT 이름은 추측하지 않고 전부 단건 조회해 0건이 아님을 확인했다.
`DIARRHEA`·`GASTROPARESIS`·`MEDULLARY THYROID CARCINOMA` 는 조회 결과 0건이라 실제 쓰이는 이름으로 바꿨다
([`docs/데이터점검.md`](docs/데이터점검.md) 3절).

---

## 3. 방법

### 3.1 2×2 표

| | 이상반응 E 있음 | E 없음 |
|---|---|---|
| **약물 D 있음** | a | b |
| **D 없음** | c | d |

API 에서 받는 건수는 네 가지뿐이다 — `N`(전체), `n(D)`, `n(E)`, `n(D&E)`.
나머지는 `b = n(D) − a`, `c = n(E) − a`, `d = N − a − b − c` 로 만든다.
같은 수를 두 번 받지 않기 위해서이고, 음수 칸이 생기면 조건을 잘못 섞은 것이므로 즉시 멈춘다.

### 3.2 세 지표와 신호 기준

| 지표 | 식 | 95% 구간 | 신호 기준 |
|---|---|---|---|
| ROR | (a/b)/(c/d) | ln ROR ± 1.96·√(1/a+1/b+1/c+1/d) | 하한 > 1, a ≥ 3 |
| PRR | (a/(a+b))/(c/(c+d)) | ln PRR ± 1.96·√(1/a−1/(a+b)+1/c−1/(c+d)) | PRR ≥ 2, a ≥ 3, χ²(Yates) ≥ 4 |
| IC | log₂(p(D,E)/(p(D)p(E))), 감마 사전분포 | IC ± 1.96·√V(IC) | IC025 > 0 |

- 임계값은 **데이터를 보기 전** [`SPEC.md`](SPEC.md) 에 적었고, 결과를 본 뒤 바꾸지 않았다.
- 세 기준의 엄격함이 다르다. ROR 하한 > 1 은 "1보다 크면" 되고 PRR ≥ 2 는 "2배 이상"을 요구한다.
  그래서 **주 판정은 세 지표를 모두 충족할 때로 두고**, 일부만 충족한 조합은 `discordant` 로 따로 센다([D6](DECISIONS.md)).
- IC 는 사전분포가 들어가 신고가 적은 칸에서 1(= IC 0) 쪽으로 당겨진다. 작은 칸의 과대값을 억제하는 성질이다.
- 식과 출처는 [`src/disproportionality.py`](src/disproportionality.py) docstring 에 적었다.

### 3.3 대조와 민감도

| 종류 | 내용 | 확인하려는 것 |
|---|---|---|
| 양성 대조 | 오심 또는 구토 (네 약 모두 허가사항 기재) | 알려진 것의 신호 여부 |
| 음성 대조 | 교통사고, 치아 파절 | 무관한 것에 신호가 서지 않는지 |
| 민감도 `recent` | 신고일 2023-01-01 이후로 제한 | 유명세에 결과가 흔들리는지 |
| 민감도 `nonglp1_background` | 비교군에서 GLP-1 4종을 제외 | 같은 계열이 섞여 희석되는 정도 |

---

## 4. 결과

### 4.1 전체

주 분석 56개 조합(약물 4 × 이상반응군 14)의 판정. **(코드)** `results/summary.json`

| 판정 | 뜻 | 개수 |
|---|---|---|
| 신호 | 세 지표 모두 충족 | **35** |
| 불일치 | 일부 지표만 충족 | 10 |
| 신호 없음 | 세 지표 모두 미충족 | 11 |
| 건수 부족 | a < 3 | 0 |

![그림 2](figures/fig2_ror_heatmap.png)

이상반응군별 ROR 과 신호가 선 약물 수. **(코드)** `results/signals.csv`

| 이상반응군 | 세마글루타이드 | 터제파타이드 | 둘라글루타이드 | 리라글루타이드 | 신호 |
|---|---|---|---|---|---|
| 위배출지연 | **94.68** | **18.05** | **40.13** | **26.95** | 4/4 |
| 변비 | **6.06** | **4.31** | **2.67** | **3.21** | 4/4 |
| 구토 | **4.58** | **2.42** | **3.16** | **3.34** | 4/4 |
| 오심 | **4.23** | **3.18** | **3.47** | **3.54** | 4/4 |
| 설사 | **2.74** | **2.12** | **2.37** | **2.13** | 4/4 |
| 췌장염 | **5.76** | **2.85** | **6.04** | **15.80** | 4/4 |
| 담석 | **5.75** | **2.96** | **2.00** | **6.87** | 4/4 |
| 갑상선 종양 | **2.66** | 1.25 | **2.23** | **6.67** | 3/4 |
| 담낭염 | **5.49** | 1.94 | 1.53 | **4.49** | 2/4 |
| 허가외 사용 | **2.60** | 1.12 | 0.45 | 1.21 | 1/4 |
| 급성 신손상 | 0.96 | 0.30 | 0.86 | **2.06** | 1/4 |
| 우울 | 1.61 | 0.89 | 0.62 | 1.19 | 0/4 |
| 자살생각 | 1.72 | 0.64 | 0.24 | 0.94 | 0/4 |
| 탈모 | 1.13 | 1.84 | 0.52 | 0.98 | 0/4 |

굵은 값이 세 지표를 모두 충족한 조합이다. 신뢰구간·PRR·IC·신고 건수는 `results/signals.csv` 에 있다.

### 4.2 기획서가 든 부작용 다섯 개

![그림 6](figures/fig6_wegorush_claims.png)

| 기획서가 든 항목 (기록) | 검증 결과 (코드) | 읽는 법 |
|---|---|---|
| 구토 | **4/4 신호** (ROR 2.42~4.58) | 네 약 모두 일관. 허가사항에도 기재된 이상반응 |
| 변비 | **4/4 신호** (2.67~6.06) | 같음 |
| 췌장염 | **4/4 신호** (2.85~15.80) | 허가사항 경고와 방향 일치. 다만 신고 건수는 약당 1,845~2,244건 |
| 탈모 | **0/4** | 세마글루타이드 1.13, 터제파타이드 1.84 로 ROR 은 1을 넘지만 PRR 기준 미달. 둘라글루타이드는 0.52 |
| 신부전 | **1/4** (리라글루타이드 2.06) | 세마글루타이드 0.96, 둘라글루타이드 0.86, 터제파타이드 0.30 |

기획서는 다섯 항목을 한 덩어리로 "부작용 발생률 89.7%" 안에 넣었다 **(기록)**.
공개 데이터로 보면 **위장관·췌장 쪽은 일관된 신호가 있고, 탈모와 신부전은 그렇지 않다** **(코드)**.
같은 묶음으로 다룰 근거가 데이터에는 없다.

오남용 주장에 대응하는 `OFF LABEL USE` 는 세마글루타이드에서만 신호가 선다(2.60).
터제파타이드 1.12, 리라글루타이드 1.21, 둘라글루타이드 0.45 다.
비만 적응증으로 널리 알려진 약에서만 값이 올라간다는 점은 주장과 방향이 맞지만,
이 PT 는 신고자가 그렇게 적었을 때만 붙으므로 처방 실태의 측정값이 아니다.

### 4.3 지표 간 일치

![그림 3](figures/fig3_metric_agreement.png)

- ROR 과 PRR 은 거의 같은 선 위에 있다. 분모가 다르지만 b, d 가 매우 커서 차이가 작다.
- 갈리는 구간이 ROR 1~2 사이다. 10개 조합이 여기에 들어가 `discordant` 가 됐다.
  탈모(세마글루타이드·터제파타이드), 우울·자살생각(세마글루타이드), 담낭염(터제파타이드·둘라글루타이드),
  갑상선 종양(터제파타이드), 허가외 사용(터제파타이드·리라글루타이드), 우울(리라글루타이드)이다.
- **지표를 하나만 썼다면 이 10개가 전부 "신호"로 보고됐을 것이다.** 세 지표를 같이 본 이유다.

### 4.4 약물별

| 약물 | 신고 건수 | 신호 / 검증 조합 | 불일치 | ROR 상위 3개 |
|---|---|---|---|---|
| 세마글루타이드 | 111,027 | 10 / 14 | 3 | 위배출지연 94.7, 변비 6.1, 췌장염 5.8 |
| 터제파타이드 | 181,060 | 7 / 14 | 4 | 위배출지연 18.0, 변비 4.3, 오심 3.2 |
| 둘라글루타이드 | 89,477 | 8 / 14 | 1 | 위배출지연 40.1, 췌장염 6.0, 오심 3.5 |
| 리라글루타이드 | 36,730 | 10 / 14 | 2 | 위배출지연 27.0, 췌장염 15.8, 담석 6.9 |

**이 표로 약물 간 순위를 매길 수 없다.** 네 약은 신고 시기도, 신고자 구성도, 중대성 구성도 다르다(4.6절).

### 4.5 민감도

![그림 5](figures/fig5_sensitivity.png)

| 분석 | 판정이 바뀐 조합 | ROR 비 중앙값 | 음성 대조의 동반 상승 |
|---|---|---|---|
| `recent` (2023년 이후) | **18개** | 1.17 ~ 1.42배 | 세마·터제·리라 2/2, 둘라 1/2 |
| `nonglp1_background` | **0개** | 1.02배 | 아니오 |

- 비교군에서 GLP-1 계열을 빼도 결과가 사실상 바뀌지 않는다(중앙값 1.02배). 희석은 무시할 수준이다.
- 기간을 2023년 이후로 좁히면 18개 조합의 판정이 바뀐다. 세마글루타이드의 우울(1.61 → 2.51)과
  자살생각(1.72 → 2.51)이 '신호'로 올라서는 것이 눈에 띈다.
- **그러나 같은 조건에서 음성 대조도 올라간다.** 세마글루타이드의 치아 파절 ROR 이 0.88 → 1.41,
  교통사고가 1.04 → 1.21 이다. 약과 무관한 항목이 같이 움직였으므로, 올라간 값을 위험 증가로 읽을 수 없다.
- 이것이 이 저장소가 **주 분석을 FAERS 전체로 유지하고, 기간 제한 결과를 결론에 쓰지 않는** 이유다.

### 4.6 신고 자료의 구성

![그림 7](figures/fig7_reporting_profile.png)

| | FAERS 전체 | 세마글루타이드 | 터제파타이드 | 둘라글루타이드 | 리라글루타이드 |
|---|---|---|---|---|---|
| 소비자 신고 비중 | 45.96% | 67.58% | 90.57% | 81.81% | 58.41% |
| '중대' 신고 비중 | 57.3% | 50.4% | 18.3% | 26.4% | 53.8% |
| 중복 표시 비율 | 57.63% | 21.11% | 6.02% | 56.46% | 74.92% |
| 미국 신고 비중 | 57.1% | 76.3% | 86.9% | 89.9% | 73.2% |

약마다 구성이 이만큼 다르다. 특히 터제파타이드는 신고의 91%가 소비자 신고이고 82%가 '비중대'다.
급성 신손상 ROR 0.30 은 이 구성을 빼고 읽을 수 없는 값이다.
자세한 점검은 [`docs/데이터점검.md`](docs/데이터점검.md).

---

## 5. 방법 자체의 점검

결과를 믿기 전에 방법이 제대로 동작하는지 확인한 기록. 전부 저장소 안에서 다시 돌려 볼 수 있다.

![그림 4](figures/fig4_controls.png)

| 점검 | 방법 | 결과 |
|---|---|---|
| 알려진 것의 신호 여부 | 양성 대조 4칸 (오심 또는 구토 × 4약물) | **4/4 신호** (ROR 3.02~4.19) |
| 무관한 것의 신호 여부 | 음성 대조 8칸 (교통사고·치아 파절 × 4약물) | **0/8 신호** (ROR 0.29~1.22) |
| 계산의 정확성 | 손으로 푼 2×2 와 대조, 독립일 때 ROR=PRR=1·IC≈0 | `tests/test_disproportionality.py` 27개 통과 |
| 난수 혼입 여부 | 난수를 쓰는 자리가 없다(지표는 닫힌형). 해시 시드를 바꿔 재실행 | `PYTHONHASHSEED` 를 424242·0·1·12345·999999 로 바꿔도 결과 동일 (D16) |
| 카이제곱 p 의 정확성 | 표준 라이브러리 구현을 scipy 와 대조 | 204개 비교, 최대 차이 **4.2e-15** |
| 테스트가 실제로 잡는지 | 92곳을 일부러 어긋나게 바꿔 FAIL 확인 (네 시험 합) | **92/92 잡힘**, 덮지 못하는 범위는 따로 출력 |
| 과민한 검사가 아닌지 | 판정이 바뀌면 안 되는 변경 6가지를 넣어 통과 확인 | **6/6 그대로** (seed 4개, 환경 유래 2개) |
| 같은 환경에서 두 번 돌린 결과 | 캐시만으로 전체 재실행 후 sha256 비교 | 결과 파일 14개 **바이트 일치** |
| 다른 환경에서 돌린 결과 | 커밋된 산출물과 값 단위 대조 (Windows·3.14 → ubuntu·3.12) | **21,601개 그대로 일치**, 73개는 상대오차 ≤ 4.3e-16, 환경 유래 2자리 (7절) |
| 수치의 출처 | counts.json 의 모든 건수를 캐시 응답과 대조 | 198개 전부 일치 |
| 문서 문체 | 의문형 종결과 용언 명사형 종결을 기계가 본다 | **걸린 줄 없음** (`tests/check_style.py`), 역방향 14/14 (잡아야 할 6개 + 잡으면 안 되는 8개) |
| 게임 내용의 출처 | 실행 파일·허가사항·문헌에서 뽑은 출처 파일과 문서·순서도를 대조 | **75개 전부 일치** (`src/verify_gameflow.py`), 역방향 49/49 잡힘 |
| 허가사항 인용의 정확성 | 저장한 인용문 30개가 원문 안에 글자 그대로 있는지 | **30/30 그대로** (미국 14 · 한국 16) + 증량 표 9줄 + 이상반응 등재 용어 6개 + 탈모 용량-반응 표, 미국 SPL 19판·개정 06/2026 (`src/verify_label.py`) |
| STEP 1 표 밖의 수치 | BMI 구간 분포·목표 달성 비율·체성분 인용문을 PDF 로 재대조하고, 무작위배정 기준 비율을 다시 계산 | **전부 일치** (`src/verify_step1.py`, PDF 필요) |
| 파생 사슬의 근거 | 사슬이 가리키는 인용문·문헌·계산 결과 이름이 실제로 있는지, 기전마다 근거가 달려 있는지 | **6개 사슬 전부 연결됨**, 문헌 9편 (`src/verify_gameflow.py`) |
| 찾지 못한 것의 기록 | '없다' 는 항목에 찾은 곳과 막힌 이유가 적혀 있는지 | **3건 전부 적혀 있다** (`data/sources/prescribing_reality.json`) |
| 옮겨 적은 표의 산술 | 빈도 합이 n 과 같은지, 비율이 빈도에서 나오는지, 부분합이 보고된 값이 되는지 | **표 5-7 네 가지 전부 맞는다** (`src/verify_gameflow.py`) |
| 허가사항에 **없다**는 주장 | `caffeine`·`smoking`·`tobacco`·`nicotine`·`high-fat` 이 전문에 0회인지 | **6개 전부 0회**, `alcohol` 11회는 전부 MASH·NAFLD 의 `non-alcoholic` 과 주사 전 알코올 솜 (`src/verify_label.py`) |
| 고친 게임이 의도한 곳만 달라졌는지 | 원본과 고친 실행 파일을 다시 읽어 대조 | **13개 전부 맞음**, 바뀐 항목 179개 중 2개, 역방향 4/4 잡힘 |

역방향 시험(`tests/selftest_mutations.py`)은 ROR 식에 1.01 을 곱하거나, 결과 CSV 의 값을 바꾸거나,
캐시 파일 하나를 지우거나, README 의 ROR 숫자를 바꾸는 등 24가지를 시도해 모두 FAIL 로 잡히는지 확인한다.
잡히지 않는 범위(PT 선정의 타당성, openFDA 건수의 정확성, 그림의 모양)는 같이 출력한다.

잡히는 사례만 모으면 "전부 잡는 검사"와 구별이 안 되므로, 판정이 바뀌면 안 되는 변경도
함께 넣는다. 파이썬 버전 기록이 달라지거나 scipy 가 없는 환경이 되는 것은 통과해야 한다
([D28](DECISIONS.md)). 세는 방식 자체에서 거짓 통과 2건이 나온 적이 있다
([트러블슈팅 19](docs/트러블슈팅.md)).

---

## 6. 한계

**자료 자체의 한계**

1. **자발신고라 인과를 말할 수 없다.** 신호는 "더 많이 신고됐다"이지 "더 많이 일어났다"가 아니다.
2. **FAERS 로는 발생률을 계산할 수 없다.** 복용자 수라는 분모가 없다. 기획서의 "89.7%" 같은 값은
   FAERS 로 확인할 수 있는 종류의 수치가 아니다. 발생률이 필요한 질문은 8절처럼 무작위배정
   시험 표를 따로 근거로 써야 하고, 그 수치도 시험 참여자 기준이라 실사용에 그대로 옮길 수 없다.
3. **유명세가 신고를 끌어올린다.** 언론·소송·SNS 로 주목받은 약은 같은 사건도 더 많이 신고된다
   (notoriety bias, Weber effect). 4.5절의 음성 대조 상승이 그 흔적이다.
   세마글루타이드는 이 편향이 특히 문제가 되는 약으로 문헌에 거듭 지적된다. 공황발작 신호를
   다룬 연구는 규제기관 발표(2023년 7월) 전에는 신호가 없었고 그 뒤 급격히 올라갔다고 보고했고
   (Melamed 외, 2026), 임신 결과 연구는 체중 관리 용도의 빠른 확산과 광범위한 언론 보도가
   신고를 자극했을 것이라고 적었다 (2025).
4. **신고 환경이 약마다 다르다.** 소비자 신고 비중 58~91%, 중대 신고 비중 18~54%, 중복 표시 6~75%.
   ROR 차이의 일부는 약이 아니라 이 차이에서 온다.
5. **같은 환자의 후속 보고를 묶을 수 없다.** 공개 데이터에 환자 식별자가 없다.
6. **경쟁 편향·차폐(competition bias, masking).** 비교군이 FAERS 전체라, 어떤 약에 신고가
   몰리면 다른 조합의 ROR 이 내려간다. 차폐 정도를 재는 지표(masking ratio)와 보정 방법이
   문헌에 있으나 (Comin 외, 2016) **이 저장소는 어느 것도 적용하지 않았다.** 불균형분석의
   편향을 정리한 2025년 종설은 이 방법이 신호 탐지에서 결정적이 아니라 보조적 역할이라고 적는다.
7. **집단 수준으로 주목이 번진다.** 한 약이 주목받으면 같은 계열의 비교 약물 신고도 뒤따라
   오른다. GLP-1 계열에서 2024년 중반 이후 터제파타이드·리라글루타이드 신고가 함께 오른 양상이
   보고되었다. 이 저장소는 네 약을 서로 비교하는데, 그 비교가 이 파급으로 약해진다.
8. **적응증을 보정하면 신호가 줄어든다.** 이 저장소의 비교군은 "그 약이 없는 모든 신고" 이고
   보정이 없다. 같은 자료로 나이·성별·적응증을 보정한 연구에서는 보정 전 세마글루타이드 신호가
   보정 뒤 유의하지 않게 줄었다 (Melamed 외, 2026). 10번과 같은 한계이고, 그 크기가 작지 않다.
9. **중복 신고 처리가 결론을 바꾼다.** 중복 표시를 지우지 않기로 했는데([데이터점검](docs/데이터점검.md) 8절),
   GLP-1 계열 FAERS 를 2021\~2024년 구간에서 중복 군집 처리와 함께 분석한 연구는 그 처리가
   **어느 신호가 믿을 만한지를 실제로 바꿨다**고 보고했다 (2025). 이 저장소의 선택은 보수적인
   쪽이 아니라 **확인되지 않은 쪽**이다.

**이 분석의 선택에서 오는 한계**

10. **조합 56개를 한 번에 훑었다.** 다중비교 보정을 하지 않았으므로([D7](DECISIONS.md)),
   개별 신호 하나를 "발견"으로 읽으면 안 된다. 여러 약·여러 지표에서 같은 방향으로 나타나는 양상만 의미가 있다.
11. **이상반응군을 묶는 기준이 판단이다.** 어떤 PT 를 넣고 빼는지에 따라 ROR 이 움직인다.
   묶은 목록을 전부 공개해 두었으나, 묶음 자체가 옳다는 보장은 없다.
12. **기간 제한 분석의 기준일(2023-01-01)이 임의다.** 선을 바꾸면 결과가 바뀐다. 그래서 결론에 쓰지 않았다.
13. **적응증·용량·병용약으로 층화하지 못했다.** 당뇨 치료용과 비만 치료용을 구분하지 못한다.
    기획서의 관심사는 비만 치료용(위고비)인데, 세마글루타이드 신고에는 Ozempic·Rybelsus 가 함께 들어 있다.
14. **`OFF LABEL USE` 는 오남용의 측정값이 아니다.** 신고자가 그렇게 적은 비율일 뿐이다([D14](DECISIONS.md)).
15. **DB 갱신일(2026-10-28) 시점의 단면이다.** 나중에 다시 받으면 수치가 달라진다.
    그래서 응답 캐시를 저장소에 함께 두었다.
16. **시기 교란을 보정하지 못했다.** 9절에 적은 대로 시기 층화와 신고자 유형 층화를
    모두 시도했고, 둘 다 음성 대조를 1 에서 더 멀어지게 만들어 쓰지 않았다.
    1단계 수치는 보정되지 않은 전체 기간 값이고, 음성 대조가 1 근처라는 사실은
    교란이 없다는 뜻도 상쇄된 것이라는 뜻도 될 수 있어 구분이 안 된다.
    해결하려면 신고 연도별 FAERS 전체 구성을 분모에 반영하는 방식이 필요한데,
    공개 API 의 집계 응답으로는 층별 2×2 를 안정적으로 만들 수 없었다.

17. **MedDRA 판에 기댄다.** PT 이름은 MedDRA 판마다 바뀌고, openFDA 는 어느 판으로 부호화된
    신고인지 알려 주지 않는다. 설정한 PT 27개가 모두 0건이 아님은 확인했으나([데이터점검](docs/데이터점검.md) 3절),
    과거 신고가 다른 이름으로 부호화되어 빠졌을 가능성은 확인할 수 없다.
18. **판정이 허가사항의 판에 걸려 있다.** 게임 문항 판정은 허가사항을 근거로 하는데 그 문서가
    바뀐다. 실제로 미국 허가사항은 2026년 6월에 개정되어 **상한이 2.4 mg 에서 7.2 mg 으로**
    올라갔다. 처음 판정에 쓴 1/2026 판은 반년 만에 지난 판이 되었다([D36](DECISIONS.md)).
    그래서 판 번호·발효일·sha256 을 출처 파일에 박고, 앞서 쓴 판에서 달라진 자리를 함께 적는다.
19. **공개 API 가 최신 라벨을 주지 않는다.** openFDA 라벨 엔드포인트에서 WEGOVY 를 조회하면
    2024년 4월 판(SPL 6판, 재포장업체 기재)이 나온다. 2026년 12월 현재판은 19판이다.
    같은 기관의 API 끼리도 갱신 속도가 다르다는 뜻이라, 라벨은 DailyMed 의 품목 주소(setid)에서
    직접 받는다.

20. **불균형분석은 이미 라벨에 오른 반응을 잡지 못한다.** 탈모가 그 예다. 한국 허가사항은
    모발 손실을 성인 2.5% 대 위약 1.0% 로 적는데, 내 FAERS 계산에서는 세 지표가 엇갈려
    신호가 서지 않는다(ROR 1.13). 급성 신손상도 허가사항이 경로를 적지만 ROR 0.96 이다.
    자발신고는 이미 알려진 반응을 "새 신호" 로 세우지 않는다. **신호의 침묵을 기재가 없는
    것으로 읽으면 안 된다** — 실제로 그렇게 읽어 한 번 틀렸다([D38](DECISIONS.md)).
21. **비율의 분모가 자료마다 다르다.** STEP 1 의 체중 감량 목표 달성 비율은 68주 방문
    자료가 있던 사람(1,212·577)을 분모로 쓴다. 무작위배정 인원(1,306·655)으로 다시 나누면
    5% 이상 감량이 86.4% 에서 **80.2%** 로 내려간다. 위장관 이상반응으로 중단한 성인이
    4.5% 라서 탈락이 적지 않다. 이 저장소는 두 비율을 함께 담지만, 원문 비율을 그대로
    인용한 다른 글과 수가 어긋나 보일 수 있다.
22. **임상시험의 BMI 분포가 허가 범위를 고르게 덮지 않는다.** STEP 1 참가자의 평균 BMI 는
    37.8 이고, 허가 하한 구간(BMI 30 미만)에 있던 사람은 6.2% 뿐이다. BMI 27\~30 구간에
    이 결과를 그대로 옮기는 것은 근거를 넘는 일이다.
23. **두 나라 허가사항의 기재가 서로 다르다.** 비동맥 전방 허혈성 시신경병증은 한국
    허가사항에 있고 미국 SPL 19판에는 없다. 반대로 7.2 mg 상한은 미국에만 있다. 기준을
    한국으로 정했으므로([D37](DECISIONS.md)) 판정은 한국 기재를 따르지만, 미국 쪽만 보고
    쓴 글과는 결론이 갈릴 수 있다.

24. **위고비가 허가 범위 밖에서 쓰이는 비율을 셀 수 없다.** BMI 27 미만인 사람이 위고비를
    쓴 비율은 공개 자료에 없다. 한국의 처방 통계(심평원 DUR)는 건수를 세고 **BMI 를 담지
    않으며**, 미국의 대규모 전자의무기록 연구는 적격자를 BMI 27 이상으로 먼저 정의한 뒤
    분석하므로 그 아래 구간은 분자도 분모도 되지 않는다. 그래서 이 수는 **자료가 없어서
    모르는 것**이고, 작아서 보고되지 않는 것이 아니다.
25. **68.9% 는 위고비의 수가 아니다.** 발표 자료가 든 "비만 기준 미달 처방 68.9%" 의 출처는
    한국보건사회연구원 연구보고서 2025-51 **표 5-7 「경구용 식욕억제제 첫 복용 시 BMI」**
    이고, 27 미만 세 구간을 더하면 (80+59+38)/257 = 68.9% 가 정확히 나온다. 가장 큰 구간은
    **BMI 23 미만 31.1%** 다. 그런데 **약이 다르다** — 보고서 자신이 표 5-1 에서 위고비를
    GLP-1 유사체로 따로 분류하고, 식욕억제제(대부분 향정신성의약품)와 구분한다. 허가
    기준은 두 약이 같지만(BMI 30 이상 또는 위험인자 있는 27 이상), 수를 약 사이에 옮길
    수는 없다. 또 **처방 기록이 아니라 설문이다** — 복용 경험자 257명이 첫 복용 시점의
    BMI 를 기억해 적은 값이라 회상 편향이 있고, 분모는 처방 전체가 아니다. 이 저장소는
    68.9% 를 **경구용 식욕억제제의 수로만** 쓴다 (D41).
26. **처방 실태 자료의 급이 낮다.** 한국 처방 건수·비대면 입력 문제는 의원실의 심평원 자료
    분석을 보도한 기사에서 왔다. **2차 자료다** — 심평원·국회 원자료를 받아 대조하지 않았다.
    항목마다 급(`primary`/`secondary`/`absent`)을 적어 두었다.
27. **기전은 설명이고 측정이 아니다.** 파생 사슬마다 왜 그렇게 되는지를 적었지만, 그것으로
    개별 환자의 위험을 예측할 수 없다. 담석의 콜레스테롤 과포화 경로와 모낭의 GLP-1 수용체
    직접 작용은 **아직 확정되지 않아** 단정하지 않았다. 위 배출 지연 종설은 증상의 중증도가
    측정한 지연 정도와 잘 맞지 않는다고 적는다.

**하지 않은 것** — 인과 추론, 발생률 추정, 약물 간 안전성 순위, 임상 권고.
차폐 보정, 적극 비교군(active comparator) 분석, 중복 군집 제거, 다중비교 보정도 하지 않았다.
위 6\~9번이 그 결과다. 한국 허가사항의 **개정일**도 확인하지 못했다 — 조항 XML 에 날짜가
없고 쪽의 "변경이력" 은 받지 못했다. 미국 쪽 보충자료(STEP 1 표 S5)도 받지 않아 제지방량의
킬로그램 수치는 적지 않는다.

---

## 7. 재현 방법

**필요한 것** — Python 3.9 이상. 올려 쓰는 기능은 `functools.cache`(3.9) 하나이고,
`X | None` 표기는 전부 주석 위치라 `from __future__ import annotations` 로 처리된다.
개발은 3.14, CI 는 3.12 에서 돌린다.
수집·분석·테스트는 표준 라이브러리만으로 돌아간다. 아래 셋은 추가 패키지가 필요하다.

| 추가 패키지 | 쓰는 곳 | 없으면 |
|---|---|---|
| matplotlib | `src/make_figures*.py` | 그림을 다시 그리지 못한다 (PNG 는 저장소에 있다) |
| numpy, scipy | `src/validate_mh.py`, `analyze.py` 의 카이제곱 대조 | 검산을 건너뛴다 (종료코드 2) |
| pypdf | `src/build_step1_source.py`, `verify_step1.py` | 논문 PDF 대조를 건너뛴다 (PDF 자체가 저장소에 없다) |

```bash
git clone <this repo>
cd glp1-faers-signal-detection
pip install -r requirements.txt          # 그림·검산·PDF 대조에만 필요

# 1) 수집 — data/cache/ 가 있으므로 네트워크를 타지 않는다
python -I src/fetch_counts.py --offline

# 2) 분석 — results/ 의 JSON·CSV 생성
python -I src/analyze.py

# 3) 그림 — figures/ 의 PNG (matplotlib 필요, -I 없이 실행)
python src/make_figures.py            # fig1~fig7
python src/make_figures_strata.py     # fig8~fig9
python src/make_figure_gameflow.py    # fig10 게임 순서도

# 4) 검증
python -I tests/test_disproportionality.py     # 계산·결과 회귀 테스트 27개
python -I tests/selftest_mutations.py          # 역방향 시험 24개 + 판정 불변 2개
python src/validate_mh.py                      # 합산식 검산 M1~M5 (numpy·scipy 필요, -I 없이)
python -I src/check_rerun.py                   # 같은 환경에서 재실행 바이트 일치
python src/check_portable.py                   # 다른 환경에서 값 일치 (git 저장소 필요)
python src/verify_gameflow.py                  # 게임 출처·근거·순서도 대조 75개 (-I 없이)
python tests/selftest_gameflow_mutations.py    # 위 대조의 역방향 시험 49개 (-I 없이)
python -I tests/check_style.py                 # 문서·주석 문체 검사
python -I tests/check_style.py --selftest      # 그 검사의 역방향 시험 14개
python -I src/verify_label.py <미국 SPL xml> <한국 조항 xml 폴더>   # 인용문 30개 재대조 (원문 필요)
python -I src/build_derived_source.py          # 파생 사슬 + 기전 출처 파일
python -I src/build_prescribing_source.py      # 허가 범위 밖 처방 (절반이 '없다' 는 기록)

# 5) 게임 고치기 — 실행 파일과 파이썬 3.10 이 있을 때만 (저장소에 실행 파일은 없다)
py -3.10 src/patch_game.py          <원본 exe> <결과 exe>
py -3.10 src/verify_patched_game.py <원본 exe> <결과 exe> --selftest
```

마지막 둘만 `-I` 를 붙이지 않는다. `-I` 는 사용자 site-packages 를 무시해 matplotlib 을
찾지 못하고, 그러면 순서도 쪽 대조 13개가 건너뛰어진다.

### 환경이 다르면 어디까지 같은지

같은 기계에서 두 번 돌리면 결과 파일 14개의 **바이트가 같다**(`src/check_rerun.py`).
다른 운영체제·다른 파이썬에서 돌리면 바이트는 같지 않다. 측정해 보면 달라지는 자리는
세 곳뿐이고, 모두 수치가 아니다.

실제로 측정한 결과다. 개발 환경(Windows·python 3.14.5)에서 커밋한 산출물을
CI(ubuntu·python 3.12.16)에서 다시 만들어 값 21,676개를 대조했다.

| 자리 | 개수 | 내용 |
|---|---|---|
| 그대로 같음 | 21,601 | 건수·ROR·PRR·IC·`OR_MH`·구간·판정 전부 |
| 상대오차 안 | 73 | 카이제곱 p 값. 최대 **4.3e-16** (`signals.json` 의 `chi2_p`) |
| 환경 유래 | 2 | `metadata.json` 의 `python`(3.14.5 → 3.12.16), `crosscheck_chi2_p_vs_scipy` 의 `worst_at` |

73개가 끝자리에서 갈리는 이유는 `exp`·`log`·`lgamma` 가 플랫폼 libm 마다 다르기 때문이고,
그 차이가 쌓이는 자리가 1e-200 수준의 꼬리다. `worst_at` 이 바뀐 것도 같은 이유다 —
scipy 와의 최대 차이가 4.163336342344337e-15 로 **양쪽에서 똑같고**, 그 값을 기록한 칸만
다르다(끝자리가 같은 값이 여럿일 때 어느 칸이 최대로 뽑히는지가 환경에 달렸다).

`src/check_portable.py` 는 이 자리들만 환경 유래로 분류하고 **나머지 전부는 정확히 같기를
요구한다**. 신호 판정(`status`·`signal_*`·`heterogeneous`)은 오차 허용이 없다.
꼬리 p 값에 허용하는 상대오차는 1e-6, 그 밖의 실수는 1e-12 다. 실제로 측정된 최대 차이
4.3e-16 은 엄격한 쪽 기준(1e-12)보다도 2,000배 이상 작다 — 허용치를 측정값에 맞춰
느슨하게 잡은 것이 아니다.

이 도구가 느슨해지지 않았는지는 역방향으로 확인한다. ROR 식을 바꾸면 값 불일치로,
`PRR_CUT` 을 바꾸면 판정 불일치로 잡힌다. 반대로 파이썬 버전 기록을 바꾸거나 scipy 를
없는 것처럼 만들면 통과한다(`tests/selftest_mutations.py` 의 판정 불변 사례).

최신 FAERS 로 다시 받으려면 `data/cache/` 를 비우고 `python -I src/fetch_counts.py` 를 실행한다.
API 키 없이 분당 240회·일 1,000회 제한이 있고, `fetch_counts.py` 는 질의 198개·약 3분이다. `data_checks.py` 89개, `fetch_strata.py` 360개, `diagnose_comparator.py` 40개를 더하면 687개다.
**다시 받으면 수치가 달라진다.** FAERS 가 매일 누적되기 때문이고, 그때의 DB 갱신일이
`results/metadata.json` 에 기록된다.

데이터 점검표를 다시 만들려면 `python -I src/data_checks.py` 를 실행한다.

---

## 8. 기획서 문항에 근거를 붙인 표

1단계(1~7절)는 FAERS 신호 탐지다. 발생률 문항은 그것으로 만들 수 없어서
무작위배정 시험 표를 두 번째 근거로 넣고, 기획서의 O/X 6문제에 근거를 붙였다.
규칙은 코드보다 먼저 [`SPEC_문항.md`](SPEC_문항.md) 에 적었다.

| 근거 | 답하는 것 | 답하지 못하는 것 |
|---|---|---|
| FAERS 자발신고 | 다른 약 신고보다 자주 올라오는지 | 발생률, 확률, 인과 |
| STEP 1 표 3 | 참여자 중 몇 %인지, 위약과의 차이 | 시험 밖 인구, 장기·실사용 |

**정답은 적지 않고 계산한다.** [`src/quiz_config.py`](src/quiz_config.py) 에는 주장 문장과
판정 규칙만 있고, O/X 는 규칙을 데이터에 적용한 값이다. 임계값은 SPEC 에 먼저 박았다
(차이 10%p 이상, 비 2배 이상). 데이터가 바뀌면 정답이 바뀌거나 생성이 멈춘다.

| 문항 | 정답 | 근거 |
|---|---|---|
| 이상반응 보고 비율이 위약군보다 크게 높았다 | **X** | 89.7% 대 86.4%, 차이 3.3%p |
| 오심은 위약군의 2배 이상이었다 | **O** | 44.2% 대 17.4% (2.54배) |
| 탈모는 STEP 1 이상반응 표에 오른 항목이다 | **X** | 표 3 에 오르지 않았다. FAERS 신호도 4종 중 0종 |
| 급성 신부전이 위약군보다 많았다 | **X** | 3명(0.2%) 대 2명(0.3%) |
| 담석증은 위약군의 2배 이상이었다 | **O** | 1.8% 대 0.6% (3.00배). FAERS 신호 4종 중 4종 |
| 허가외 사용 신고가 4종 모두에서 잦다 | **X** | 4종 중 1종(세마글루타이드)만 신호 |

문항표 본문은 [`docs/퀴즈문항.md`](docs/퀴즈문항.md), 기계가 읽는 형태는
`results/quiz_items.json` 과 `results/quiz_items.csv` 다.

**문항에 쓰지 못하게 막은 표현** (`SPEC_문항.md` 5절). 생성 단계에서 걸리면 파일을 쓰지 않는다.

| 금지 | 이유 |
|---|---|
| `유발`, `일으키`, `부작용률`, `위험을 높인` | 관찰값을 인과로 읽게 한다 |
| FAERS 근거 문장의 `발생률`, `확률`, `명 중`, `%` | FAERS 에는 분모가 없다 |
| 임상시험 근거 문장에 위약군 수치 없음 | 위약값 없는 %는 약 때문인 양 읽힌다 |

출처 표는 논문 PDF 에서 스크립트로 읽어 넣었고(`src/build_step1_source.py`),
같은 PDF 로 숫자 208개와 인용문 26개를 다시 대조했다(`src/verify_step1.py`,
기록은 [`docs/출처대조.md`](docs/출처대조.md)). PDF 는 저작물이라 저장소에 넣지 않고
sha256 만 남겼다. 표에 없는 항목은 0 이 아니라 `null` 이다 — "나타나지 않았다"가 아니라
"표 3 에 행이 없다"는 뜻이다([D20](DECISIONS.md)).

---

## 9. 시기 보정을 시도하고 실패한 기록

4.5절의 `recent` 민감도에서 ROR 이 올라갔는데 **음성 대조도 같이 올라갔다.** 그 상승이
약물-이상반응 관계가 아니라 자료 구성 탓이라는 뜻이어서 결론에서 뺐다.
그걸 제대로 보정해 보려고 시기를 층으로 나눠 Mantel-Haenszel 로 합산했다
(규칙은 코드보다 먼저 [`SPEC_민감도.md`](SPEC_민감도.md) 에 적었다).

**결과는 실패다.** 성공 기준을 먼저 박아 두었고 그 기준에 미달했다.

| 기준 | 내용 | 결과 |
|---|---|---|
| C1 | 음성 대조 8칸 모두 신호 아님 | **미달** — 세마글루타이드×교통사고가 신호로 잡힘 (MH 1.240, 하한 1.088) |
| C2 | 음성 대조 중앙 변동 0.90~1.10 | **미달** — 1.165 |
| C3 | `recent` 로 재면 1.10 초과 | 통과 — 1.164 |
| C4 | 양성 대조 4칸 모두 신호 | 통과 |
| C5 | 층 합계 = 1단계 합계 | 통과 — 68칸 전부 일치 |

C2(1.165)가 C3(1.164)와 거의 같다. **층으로 나눈 것이 기간을 자른 것과 다르지 않았다.**

### 실패한 이유

시기는 교란 요인이 아니라 **상쇄 요인**이었다. 세마글루타이드 × 교통사고(음성 대조)를 보면
층마다 교차비가 전부 1 을 넘는데, 층을 나누기 전 값만 1.037 로 1 근처다.

| 층 | a | 층 교차비 |
|---|---|---|
| ~2016 | 1 | 11.63 |
| 2017~2020 | 15 | 1.204 |
| 2021~2023 | 54 | 1.474 |
| 2024~2026 | 159 | 1.172 |
| **합산 (MH)** | 229 | **1.240** |
| 층 나누기 전 | 229 | 1.037 |

교통사고 신고 비중은 줄고(0.260% → 0.173%) GLP-1 신고 비중은 늘어(0.23% → 6.99%),
두 변화가 우연히 지워져 1단계 값이 1 에 가까웠던 것이다. 층화는 그 상쇄를 걷어내
**원래 있던 편향을 드러냈다.** 보정이 아니라 노출이다 (`figures/fig9_strata_or.png`).

56칸 중 51칸에서 Breslow-Day 가 유의했다(p < 0.05). 층마다 교차비가 다르므로
합산값 하나로 말할 수 없다는 뜻이기도 하다.

### 교란이 어디 있는지만 좁혔다

남은 가설은 비교군과 GLP-1 신고가 **신고자 유형**에서 다르다는 것이었다
(4.6절: GLP-1 소비자 신고 비중 58~91%). 대조 항목만 신고자 유형으로 층화해 확인했다.

| 층화 기준 | 음성 대조 중앙 변동 | 음성 대조 거짓 신호 |
|---|---|---|
| 시기 (4층) | 1.165 | 1칸 |
| 신고자 유형 (2층) | **0.874** | **0칸** |

신고자 쪽이 1 에 더 가깝고 거짓 신호도 없앴다. 다만 **0.874 도 ±10% 밖이다.**
신고자 구성이 교란의 일부지만 전부는 아니다. 이건 교란의 위치를 좁힌 것이지 해결이 아니다.

### 이 절이 1단계 결론에 주는 영향

**1단계 결론은 그대로 둔다.** 다만 그 이유를 정확히 적어 둔다.

crude 를 쓰는 이유는 **보정값을 쓸 수 없기 때문**이다. 시기 층화는 음성 대조를
1 에서 더 멀리 밀어냈다(중앙 변동 1.165, 거짓 신호 1칸). 신고자 유형 층화는 그보다
낫지만(0.874, 0칸) 여전히 ±10% 밖이고, 대조 항목 12칸만 돌린 진단이라 56개 조합의
보정값이 아니다. 교란을 줄이려고 만든 값이 교란 점검을 더 나쁘게 통과하면 쓸 수 없다.

**crude 가 음성 대조를 통과한 것은 시기 편향이 없다는 근거가 아니다.** 이 점을 뒤집어
읽지 않도록 적어 둔다. 전체 기간 값에서 음성 대조가 1 근처인 상태는 시기 교란이
없어서일 수도 있고, 시기별로 반대 방향인 편향이 합쳐져 상쇄된 상태일 수도 있다.
층으로 나눠 보면 교차비가 층마다 갈린다 — 음성 대조 8칸 중 4칸에서 Breslow-Day 가
동질성을 기각한다(티르제파티드·교통사고 p = 4.3e-24, 리라글루티드·교통사고 p = 2.6e-07).
층마다 값이 다른데 전체 기간 값 하나가 1 근처라면, 교란이 없는 상태와 상쇄된 상태 중
어느 쪽인지 그 값으로는 구분할 수 없다.

그러므로 1단계 수치는 **시기 교란을 보정하지 못한 값**으로 읽어야 한다. 이 한계는
6절 13번으로 남겨 두었다. 4.5절에서 `recent` 결과를 결론에서 뺀 판단은 이 절과
같은 방향이다 — 기간을 자르든 층으로 나누든 시기를 건드리면 음성 대조가 움직이고,
그 움직임을 설명할 방법이 지금 없다.

### 합산식을 직접 구현했으므로 따로 검산했다

statsmodels 를 쓸 수 없어 **참값을 넣고 만든 자료에서 그 값이 돌아오는지**로 확인했다
(`src/validate_mh.py`, seed 20261204, 20,000회).

| 기준 | 값 | 허용 |
|---|---|---|
| M1 `ln(OR_MH)` 편향 | −0.0022 | \|편향\| < 0.01 |
| M2 RBG 표준오차 / 표본표준편차 | 1.0113 | 0.97~1.03 |
| M3 95% 구간 포함률 | 0.9528 | 0.94~0.96 |
| M4 동질일 때 Breslow-Day 기각률 | 0.0513 | 0.04~0.06 |
| M5 이질일 때 기각률 (역방향) | 1.0000 | > 0.80 |

이 저장소에서 난수를 쓰는 유일한 곳이고, 그래서 seed 를 박았다([D16](DECISIONS.md), [D25](DECISIONS.md)).

**이 검산은 CI 에서 매번 다시 돌린다.** 처음에는 결과 파일만 커밋해 두고 테스트가 그 값을
읽어 범위만 보게 해 두었는데, 그러면 "합산식이 맞다"의 근거가 저장된 파일 하나에 걸린다.
보정 실패 판정이 이 검산에 기대고 있어서, 판정의 근거를 매번 다시 만들도록 바꿨다
([D26](DECISIONS.md)). 20,000회 반복이 3~4초다.

**seed 를 바꿔도 M1~M5 판정은 그대로다.** seed 하나에서만 통과하는 검산은 식이 맞다는 근거가
되지 못한다. `tests/selftest_strata_mutations.py` 가 seed 1 · 777 · 20261205 · 99991 로 돌려
확인한다. 값은 흔들리되 (M1 −0.0011~−0.0023, M3 0.9487~0.9517) 네 경우 모두 허용 범위 안이다.
같은 자리에서 합산식을 고장 내면 다른 seed 에서도 M1·M3 가 범위를 벗어나므로, 이 확인이
빈 검사가 아니다.

---

## 부록 A. 폴더 구조

```
SPEC.md                         수집 전에 정한 목표·규칙·판정 기준 (1단계)
SPEC_문항.md                     문항 판정 규칙·임계값·금지 표현 (2단계)
SPEC_민감도.md                   시기 층 경계·성공 기준·검산 기준 (3단계)
SPEC_게임.md                     실행 파일 복원·대조·수정 규칙 (4단계, 뒤늦게 쓴 기록 포함)
DECISIONS.md                    판단 기록 41건 (버린 대안 포함)
docs/
  WeGoRush_기획요약.md           이 분석의 출발점이 된 게임 기획서 (docx 요약)
  게임내용.md                    실행 파일에서 읽은 알고리즘·내용 분석·개선 기획·고친 기록
  게임근거.md                    게임 주장별 출처·전처리 추적표와 확인하지 못한 것
  이야기.md                      게임에서 출발해 자료를 모으고 다듬어 확인한 과정
  데이터점검.md                  원자료 점검 (식별 필드, 결측, 신고 구성)
  출처대조.md                    STEP 1 표 3 을 논문과 대조한 기록
  퀴즈문항.md                    문항 6개·정답·근거 (생성물, 손으로 고치지 않음)
  트러블슈팅.md                  막혔던 지점 35가지와 조치
src/
  config.py                     약물·이상반응군·임계값 정의 (유일한 출처)
  openfda_client.py             API 호출, 응답 캐시, 404=0건 처리
  fetch_counts.py               2x2 집계 수집 → results/counts.json
  disproportionality.py         ROR·PRR·IC 계산 (표준 라이브러리만)
  analyze.py                    신호 판정·민감도 비교 → results/*.json|csv
  data_checks.py                신고 구성 점검 → results/data_checks.json
  make_figures.py               그림 7장
  make_figure_gameflow.py       게임 상태 전이 순서도 (fig10, 노드·간선은 스크립트 안의 자료)
  check_rerun.py                같은 환경 재실행 바이트 일치 (해시 시드를 바꿔 재실행)
  check_portable.py             다른 환경 값 일치 (커밋된 산출물과 값 단위 대조)
  build_step1_source.py         논문 PDF 에서 표 3 을 읽어 data/sources/ 작성
  verify_step1.py               저장된 표를 같은 PDF 로 재대조
  build_gameflow_source.py      실행 파일에서 상수·정답·상태를 뽑아 data/sources/ 작성
  verify_gameflow.py            출처 파일 vs docs/게임내용.md vs 순서도 vs 허가사항 근거 (CI)
  (tests)check_style.py         문서·주석의 의문형·용언 명사형 종결 검사 (CI)
  build_label_source.py         허가사항 PDF 에서 판정 근거 인용문을 뽑아 data/sources/ 작성
  build_avoidance_source.py     방해물 6종이 기대는 문헌·허가사항 조항과 그 방향을 작성
  build_derived_source.py       부작용에서 파생되는 위험 — 허가사항·문헌이 경로를 적은 것만
  build_prescribing_source.py   허가 범위 밖 처방이 얼마나 되는지, 그리고 못 찾은 것
  verify_label.py               저장된 인용문을 같은 PDF 로 재대조
  patch_game.py                 2번 문항을 고친 실행 파일 생성 (원본은 읽기만 한다)
  verify_patched_game.py        원본과 대조 13개 + 역방향 4개 (--selftest)
  quiz_config.py                문항 문장과 판정 규칙 (정답은 없다)
  make_quiz_items.py            정답 산출 + 금지 표현 검사 → results/quiz_items.*
  mantel_haenszel.py            층 합산·RBG 구간·Breslow-Day (표준 라이브러리만)
  validate_mh.py                위 식의 몬테카를로 검산 (seed 20261204)
  fetch_strata.py               층별 2x2 수집 (질의 360개)
  analyze_strata.py             층 합산·C1~C5 판정
  diagnose_comparator.py        신고자 유형 층화 진단 (질의 40개)
  make_figures_strata.py        그림 8~9
tests/
  test_disproportionality.py    계산·결과·README 회귀 테스트 27개
  selftest_mutations.py         위 테스트의 역방향 시험 24개 + 판정 불변 2개
  test_quiz_items.py            문항·정답·출처 회귀 테스트 17개
  selftest_quiz_mutations.py    위 테스트의 역방향 시험 20개
  test_strata.py                층 합산·검산·실패 기록 테스트 18개
  selftest_strata_mutations.py  위 테스트의 역방향 시험 18개 + seed 불변 4개
  selftest_gameflow_mutations.py 게임 대조의 역방향 시험 17개 + 사본 점검 1개
data/
  cache/                        openFDA 응답 687개 (질의 문자열·건수·수집시각)
  sources/step1_table3.json     STEP 1 표 3 (수치 + 인용문 + PDF sha256)
  sources/wegorush_flow.json    게임 상수·퀴즈 정답·상태 대입 (원본 줄 번호 + exe sha256)
  sources/wegovy_label.json     허가사항 인용문 미국 10개·한국 8개 (둘 다 원문 + sha256 + 앞 판 기록)
  sources/avoidance_refs.json   방해물 6종 ↔ 문헌 7편·허가사항 조항, 방향(받침/반대/한계)
  sources/derived_harms.json    파생 사슬 6개 ↔ 허가사항 조항·문헌·내 계산 결과 + 기전
  sources/prescribing_reality.json  허가 범위 밖 처방 8항목 (그중 3건은 '없다' 는 기록)
results/                        counts / signals / summary / sensitivity / metadata /
                                data_checks / quiz_items / strata_* /
                                mh_validation / comparator_diagnosis
figures/                        fig1~fig9 (분석), fig10 (게임 순서도)
```

## 부록 B. 수치와 파일의 대응

| README 의 수치 | 나오는 곳 |
|---|---|
| 전체 신고 21,054,159건, 갱신 2026-10-28 | `results/metadata.json` → `collection` |
| 조합 56개, 신호 35개, 불일치 10개 | `results/summary.json` → `n_cells_primary_study`, `n_signal_all3`, `n_discordant` |
| 이상반응군별 ROR 표 (4.1) | `results/signals.csv` (analysis=primary) |
| 약물별 요약 (4.4) | `results/summary.json` → `by_drug` |
| 민감도 비교 (4.5) | `results/sensitivity_changes.csv`, `summary.json` → `shift_vs_primary` |
| 신고 구성 (4.6) | `results/data_checks.json` |
| 카이제곱 검산 4.2e-15 | `results/metadata.json` → `crosscheck_chi2_p_vs_scipy` |
| 모든 건수의 출처 질의 | `results/counts.json` → `analyses.*.queries`, `data/cache/*.json` |
| 89.7% / 86.4%, 항목별 비율 (1절·8절) | `data/sources/step1_table3.json` → `rows.*` |
| 문항 6개의 정답과 근거 (8절) | `results/quiz_items.json` → `items` |
| C1~C5 판정, 음성 대조 변동 (9절) | `results/strata_summary.json` → `criteria` |
| 층별 교차비 표 (9절) | `results/strata_mh.json` → `rows[].per_stratum` |
| M1~M5 검산값, seed (9절) | `results/mh_validation.json` → `checks` |
| 신고자 층화 0.874 (9절) | `results/comparator_diagnosis.json` |

`tests/test_disproportionality.py` 의 README 대조 테스트가 이 대응을 자동으로 확인한다.
README 의 숫자를 고치면 테스트가 FAIL 한다. 문항 쪽은 `tests/test_quiz_items.py` 가
`docs/퀴즈문항.md`·`results/quiz_items.csv`·`results/quiz_items.json` 세 산출물의 일치를 본다.

## 참고문헌

- 박은자, 배정은, 전진아, 박실비아. **의약품 남용에 대한 국민의 인식과 정책과제: 다이어트약을 중심으로.** 한국보건사회연구원 연구보고서 2025-51. 2025년 12월. ISBN 979-11-7252-126-4. [doi:10.23060/kihasa.a.2025.51](https://doi.org/10.23060/kihasa.a.2025.51) — **표 5-7**이 발표 자료의 68.9% 의 출처다(경구용 식욕억제제 첫 복용 시 BMI, n=257). 27 미만 세 구간 합 (80+59+38)/257 = 68.9%, 최대 구간은 **23 미만 31.1%**. **위고비가 아니라 경구용 식욕억제제의 수**이고, 처방 기록이 아니라 자기기입 설문이다.
- He L, Wang J, Ping F, Yang N, Huang J, Li Y, Xu L, Li W, Zhang H. **Association of Glucagon-Like Peptide-1 Receptor Agonist Use With Risk of Gallbladder and Biliary Diseases: A Systematic Review and Meta-analysis of Randomized Clinical Trials.** JAMA Intern Med. 2022;182(5):513-519. [doi:10.1001/jamainternmed.2022.0338](https://doi.org/10.1001/jamainternmed.2022.0338) · PMID 35344001 — 무작위 시험 76건·103,371명. 담낭·담도 질환 RR 1.37, **체중 감량 목적 시험에서 2.29**. 담도 사건이 사전 정의된 안전성 결과가 아닌 시험이 많아 보고가 불완전할 수 있고, 감시 편향 가능성도 지적됐다.
- **GLP-1 receptor agonists and gallbladder disease risk: insights into molecular mechanisms and clinical implications.** Ther Adv Endocrinol Metab. 2025;16:20420188251406456. [doi:10.1177/20420188251406456](https://doi.org/10.1177/20420188251406456) · PMID 41459016 — CCK 억제로 담낭 수축성이 떨어져 담즙이 정체된다. **콜레스테롤 과포화 경로는 논쟁 중**이라 이 저장소는 단정하지 않는다.
- **Clinical Consequences of Delayed Gastric Emptying With GLP-1 Receptor Agonists and Tirzepatide.** [PMC11651700](https://www.ncbi.nlm.nih.gov/pmc/articles/PMC11651700/) — 말초(위·소장 통과 지연)와 중추(구역 중추·고립핵) 두 갈래. 증상 중증도가 측정한 위 배출 지연과 잘 맞지 않는다.
- **Glucagon-like peptide-1 receptor agonists in the perioperative period: Implications for the anaesthesiologist.** [PMC10842663](https://www.ncbi.nlm.nih.gov/pmc/articles/PMC10842663/) — 금식을 지켜도 위 잔류물이 남아 마취 시 폐로 넘어갈 수 있다.
- Alsuwailem OA, Alanazi R, Almutairi HM, et al. **Hair Loss Associated With Glucagon-Like Peptide-1 (GLP-1) Receptor Agonist Use: A Systematic Review.** Cureus. 2025. [doi:10.7759/cureus.92454](https://doi.org/10.7759/cureus.92454) · [PMC12530271](https://www.ncbi.nlm.nih.gov/pmc/articles/PMC12530271/) — 연구 5편·2,905명. **휴지기 탈모**가 유력한 설명이고, 체중 감량 폭이 가장 큰 터제파타이드에서 가장 자주 보고됐다. 대개 가역적. TriNetX 분석은 세마글루타이드에서 위험 증가를 보지 못해 엇갈린다.
- **GLP-1 Receptor Agonists and Alopecia: A Systematic Review and Meta-analysis of Incidence, Risk, Subtypes, and Mechanisms.** Skin Appendage Disord. [doi:10.1159/000553070](https://doi.org/10.1159/000553070) — 메타분석이 있다는 것까지만 확인했다. **본문을 받지 못해 수치를 인용하지 않는다.**
- **Semaglutide (Ozempic) Use in Denmark 2018 Through 2023 — User Trends and Off-Label Prescribing for Weight Loss.** Clin Epidemiol. 2024;16. [doi:10.2147/CLEP.S456170](https://doi.org/10.2147/CLEP.S456170) · PMID 38685990 — 2022년 신규 사용자의 **약 3분의 1에게 2형 당뇨병이 없었다**. 적응증 기준이고 BMI 기준이 아니다.
- Wilding JPH, Batterham RL, Davies M, et al. **Weight regain and cardiometabolic effects after withdrawal of semaglutide: The STEP 1 trial extension.** Diabetes Obes Metab. 2022;24(8):1553-1564. [doi:10.1111/dom.14725](https://doi.org/10.1111/dom.14725) · PMC9542252 — 약을 끊고 1년 뒤 감량분의 약 3분의 2가 되돌아왔다. 연장 분석은 전부 탐색적이라고 저자들이 밝힌다.
- **Trajectory of weight regain after cessation of GLP-1 receptor agonists: a systematic review and nonlinear meta-regression.** eClinicalMedicine. 2026. [PIIS2589-5370(26)00043-X](https://www.thelancet.com/journals/eclinm/article/PIIS2589-5370(26)00043-X/fulltext) — 되돌아옴이 한 시험만의 일이 아니라는 쪽. 이 저장소는 초록 수준까지만 확인했고 수치를 인용하지 않는다.
- van Puijenbroek EP, et al. **A comparison of measures of disproportionality for signal detection in spontaneous reporting systems for adverse drug reactions.** Pharmacoepidemiol Drug Saf. 2002;11(1):3-10.
- Evans SJ, Waller PC, Davis S. **Use of proportional reporting ratios (PRRs) for signal generation from spontaneous adverse drug reaction reports.** Pharmacoepidemiol Drug Saf. 2001;10(6):483-6.
- Bate A, et al. **A Bayesian neural network method for adverse drug reaction signal generation.** Eur J Clin Pharmacol. 1998;54(4):315-21.
- Mantel N, Haenszel W. **Statistical aspects of the analysis of data from retrospective studies of disease.** J Natl Cancer Inst. 1959;22(4):719-48.
- Robins J, Breslow N, Greenland S. **Estimators of the Mantel-Haenszel variance consistent in both sparse data and large-strata limiting models.** Biometrics. 1986;42(2):311-23.
- Breslow NE, Day NE. **Statistical Methods in Cancer Research, Volume I.** IARC Scientific Publications No. 32, 1980. 4.4절 (동질성 검정)
- Norén GN, Hopstadius J, Bate A. **Shrinkage observed-to-expected ratios for robust and transparent large-scale pattern discovery.** Stat Methods Med Res. 2013;22(1):57-69.
- Wilding JPH, Batterham RL, Calanna S, et al. **Once-Weekly Semaglutide in Adults with Overweight or Obesity.** N Engl J Med. 2021;384(11):989-1002. doi:10.1056/NEJMoa2032183 — 8절의 발생률 출처 (표 3)
- openFDA. **Drug Adverse Event API reference.** https://open.fda.gov/apis/drug/event/
불균형분석 자체의 편향이다. 6절 한계의 근거다.

- Melamed OC, et al. **Semaglutide and Panic Attacks: Active-Comparator Disproportionality Analysis, Temporal Assessment of Notoriety Bias and Evidence Triangulation in Post-Marketing Pharmacovigilance.** Pharmacoepidemiol Drug Saf. 2026. doi:10.1002/pds.70517 (PMID 42946127) — 명성 편향의 시기 평가, 적응증 보정 전후 비교
- **Duplicate-Report Clustering and Within-Class Safety Signals for GLP-1 Receptor Agonists: A FAERS Disproportionality Analysis, 2021-2024.** 2025. (PMID 43138018) — 중복 군집 처리가 신호의 신뢰도를 바꾼다
- Comin C, et al. **A Method for the Minimization of Competition Bias in Signal Detection from Spontaneous Reporting Databases.** Drug Saf. 2016. (PMID 26715499) — 차폐 보정 방법
- **Disproportionality analysis 의 편향 종설** (차폐·혼란변수·명성 편향·충돌 편향). Drug Saf. 2025. doi:10.1007/s40264-025-01644-4 — 불균형분석은 신호 탐지에서 보조적 역할
- **Semaglutide Exposure During Pregnancy: Results from the FAERS Database.** Pharmaceuticals. 2025. doi:10.3390/ph19081249 — 언론 보도가 신고를 자극한 사례
- **Semaglutide and Nonarteritic Anterior Ischemic Optic Neuropathy: Notoriety Bias or True Ocular Toxicity?** medRxiv 2026 (사전공개본) — 계열 수준 명성 파급

- FDA. **Questions and Answers on FDA's Adverse Event Reporting System (FAERS).** https://www.fda.gov/drugs/surveillance/questions-and-answers-fdas-adverse-event-reporting-system-faers
- FDA / DailyMed. **WEGOVY (semaglutide) injection and tablets — Structured Product Labeling.** 19판, 개정 06/2026 (발효 2026-06-18), setid `ee06186f-2aa3-4990-a760-757579d8f77b`. https://dailymed.nlm.nih.gov/dailymed/services/v2/spls/ee06186f-2aa3-4990-a760-757579d8f77b.xml — 게임 문항 판정의 미국 허가사항 출처 (2026년 12월 현재판)
- FDA. **WEGOVY (semaglutide) injection and tablets, US Prescribing Information.** Revised 1/2026. Reference ID 5736871 — 2026-12-05 까지 쓴 판 (기록용, `prior_version`)
- 식품의약품안전처 의약품안전나라. **위고비프리필드펜2.4(세마글루티드) 허가사항 — 효능효과·용법용량.** 노보노디스크제약(주), 품목기준코드 202301384, 허가일 2023-04-27. https://nedrug.mfds.go.kr/pbp/CCBBB01/getItemDetail?itemSeq=202301384 — 한국 허가사항 1차 출처 (조항 XML, sha256 기록)

게임이 "피해야 할 것" 으로 둔 네 가지(기름진 음식·술·담배·카페인)의 근거다. 발표 자료가 든
블로그 글을 아래 자료로 바꿔 달았다. 방향이 게임의 전제와 맞지 않는 것도 그대로 둔다
(`data/sources/avoidance_refs.json`, [D34](DECISIONS.md)).

- Gorgojo-Martínez JJ, Mezquita-Raya P, Carretero-Gómez J, et al. **Clinical Recommendations to Manage Gastrointestinal Adverse Events in Patients Treated with GLP-1 Receptor Agonists: A Multidisciplinary Expert Consensus.** J Clin Med. 2023;12(1):145. doi:10.3390/jcm12010145 — 기름진 음식: **받친다** (전문가 합의)
- **Nutritional priorities to support GLP-1 therapy for obesity: a joint Advisory from the American College of Lifestyle Medicine, the American Society for Nutrition, the Obesity Medicine Association, and The Obesity Society.** Am J Clin Nutr. 2025. PII S0002-9165(25)00240-0 — 기름진 음식: **받친다** (4개 학회 권고)
- Paulo R, et al. **Dietary Strategies and Nutritional Management in Patients Receiving GLP-1 and Dual GIP/GLP-1 Receptor Agonists as Adjuncts to Lifestyle Interventions: A Systematic Review of Randomised Clinical Trials.** Diabetes Obes Metab. 2026. doi:10.1111/dom.70779 — 위 권고의 **한계**: 식사 조절 무작위 시험은 없다
- Hendershot CS, Bremmer MP, Paladino MB, et al. **Once-Weekly Semaglutide in Adults With Alcohol Use Disorder: A Randomized Clinical Trial.** JAMA Psychiatry. 2025. doi:10.1001/jamapsychiatry.2024.4789 (PMID 39937469) — 술: **방향이 반대**
- **Once-weekly semaglutide versus placebo in patients with alcohol use disorder and comorbid obesity (SEMALCO): a randomised, double-blind, placebo-controlled trial.** Lancet. 2026. PII S0140-6736(26)00305-3 — 술: **방향이 반대**
- **Oral Semaglutide for Alcohol Use Disorder: A Randomized Clinical Trial.** Am J Psychiatry. 2026. doi:10.1176/appi.ajp.20260003 — 술: **방향이 반대**
- **Once-Weekly Semaglutide in Adults With Daily Cigarette Use: A Randomized Clinical Trial.** JAMA Netw Open. 2026. doi:10.1001/jamanetworkopen.2026.14898 — 담배: **받치지 못한다** (흡연량에 유의한 효과 없음)

카페인은 문헌이 아니라 허가사항으로 답했다. 전문에 `caffeine` 이 0회이고, 경구제 복용법에
복용 후 30분간 음료를 금하는 조항이 따로 있다. 주사제를 다루는 게임의 방해물을 받치지 않는다.

## 라이선스

MIT ([LICENSE](LICENSE)). FAERS 는 미국 FDA 의 공개 데이터이고, openFDA 의 면책 고지가 적용된다.
