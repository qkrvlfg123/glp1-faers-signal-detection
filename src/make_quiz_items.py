"""퀴즈 문항표를 만든다. 정답은 판정 규칙을 데이터에 적용해 얻는다.

    python src/make_quiz_items.py

입력
    results/signals.csv                 1단계 FAERS 신호 판정 (analysis=primary, kind=study)
    data/sources/step1_table3.json      STEP 1 표 3 발생률 (src/build_step1_source.py 산출)

산출
    results/quiz_items.json             문항·정답·근거·출처 행
    results/quiz_items.csv              같은 내용의 표
    docs/퀴즈문항.md                     사람이 읽는 문항표

정답을 손으로 적지 않는다. `quiz_config.py` 에는 주장 문장과 규칙만 있고, O/X 는 규칙을
데이터에 적용한 결과다. 데이터가 바뀌면 정답이 바뀌거나 생성이 멈춘다.

생성 중에 SPEC_문항.md 5절의 금지 표현을 검사한다. 하나라도 걸리면 아무 파일도 쓰지 않는다.
종료코드 0 = 작성됨, 1 = 금지 표현 또는 근거 부족.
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
sys.path.insert(0, str(ROOT / "src"))

import config as C                  # noqa: E402
import quiz_config as Q             # noqa: E402

SIGNALS = ROOT / "results" / "signals.csv"
STEP1 = ROOT / "data" / "sources" / "step1_table3.json"
OUT_JSON = ROOT / "results" / "quiz_items.json"
OUT_CSV = ROOT / "results" / "quiz_items.csv"
OUT_MD = ROOT / "docs" / "퀴즈문항.md"


class QuizError(Exception):
    pass


def load_faers() -> dict:
    rows = {}
    with open(SIGNALS, encoding="utf-8", newline="") as fh:
        for r in csv.DictReader(fh):
            if r["analysis"] == "primary" and r["kind"] == "study":
                rows[(r["drug"], r["outcome"])] = r
    if not rows:
        raise QuizError("signals.csv 에서 primary/study 행을 찾지 못했다")
    return rows


def topic(word: str) -> str:
    """받침에 맞는 주제 조사. "전체 이상반응 는" 처럼 나오지 않게 한다."""
    ch = word.strip()[-1]
    if not ("가" <= ch <= "힣"):
        return "는"
    return "은" if (ord(ch) - 0xAC00) % 28 else "는"


def fmt(x: float) -> str:
    """소수 한 자리. 논문에 인쇄된 자리수와 같게 맞춘다."""
    return f"{x:.1f}"


# --------------------------------------------------------------------------- 판정 규칙

def rule_diff_pp(row: dict) -> tuple[bool, str, dict]:
    d, p = row["drug"]["pct"], row["placebo"]["pct"]
    if d is None or p is None:
        raise QuizError("diff_pp 는 양쪽 백분율이 있어야 한다")
    diff = round(d - p, 1)
    ev = {"drug_pct": d, "placebo_pct": p, "diff_pp": diff, "cut": Q.DIFF_PP_CUT}
    why = (f"{row['label_ko']}{topic(row['label_ko'])} 위고비군 {fmt(d)}%, 위약군 {fmt(p)}% 로 차이가 "
           f"{fmt(diff)}%p 다. 기준으로 정한 {fmt(Q.DIFF_PP_CUT)}%p 보다 "
           + ("크다" if diff >= Q.DIFF_PP_CUT else "작다") + ".")
    return diff >= Q.DIFF_PP_CUT, why, ev


def rule_ratio(row: dict) -> tuple[bool, str, dict]:
    d, p = row["drug"]["pct"], row["placebo"]["pct"]
    if d is None or p is None or p == 0:
        raise QuizError("ratio 는 양쪽 백분율이 있고 위약군이 0 이 아니어야 한다")
    ratio = round(d / p, 2)
    ev = {"drug_pct": d, "placebo_pct": p, "ratio": ratio, "cut": Q.RATIO_CUT}
    why = (f"{row['label_ko']}{topic(row['label_ko'])} 위고비군 {fmt(d)}%, 위약군 {fmt(p)}% 로 "
           f"{ratio:.2f}배다. 기준으로 정한 {Q.RATIO_CUT:.1f}배보다 "
           + ("크다" if ratio >= Q.RATIO_CUT else "작다") + ".")
    return ratio >= Q.RATIO_CUT, why, ev


def rule_higher(row: dict) -> tuple[bool, str, dict]:
    d, p = row["drug"]["pct"], row["placebo"]["pct"]
    if d is None or p is None:
        raise QuizError("higher 는 양쪽 백분율이 있어야 한다")
    ev = {"drug_pct": d, "placebo_pct": p,
          "drug_n": row["drug"]["n"], "placebo_n": row["placebo"]["n"]}
    why = (f"{row['label_ko']}{topic(row['label_ko'])} 위고비군 {row['drug']['n']}명({fmt(d)}%), "
           f"위약군 {row['placebo']['n']}명({fmt(p)}%) 으로 위고비군이 "
           + ("더 많다" if d > p else "더 많지 않다") + ".")
    return d > p, why, ev


def rule_in_table(row: dict) -> tuple[bool, str, dict]:
    ev = {"in_table": row["in_table"]}
    why = (f"{row['label_ko']}{topic(row['label_ko'])} STEP 1 표 3 에 "
           + ("있다" if row["in_table"] else
              "없다. 10% 이상 보고 항목도, 안전중점 항목도 아니다") + ".")
    return bool(row["in_table"]), why, ev


def rule_faers_signal_all(outcome: str, faers: dict) -> tuple[bool, str, dict]:
    per = {}
    for d in C.DRUGS:
        r = faers.get((d["key"], outcome))
        if r is None:
            raise QuizError(f"signals.csv 에 {d['key']}/{outcome} 행이 없다")
        per[d["key"]] = {"status": r["status"], "a": int(r["a"]),
                         "ror": float(r["ror"]) if r["ror"] else None,
                         "ror_lower": float(r["ror_lower"]) if r["ror_lower"] else None}
    n_sig = sum(1 for v in per.values() if v["status"] == "signal")
    ev = {"n_drugs": len(C.DRUGS), "n_signal": n_sig, "per_drug": per}
    names = [d["label_ko"] for d in C.DRUGS if per[d["key"]]["status"] == "signal"]
    why = (f"자발신고에서 신호가 선 약은 {len(C.DRUGS)}종 중 {n_sig}종"
           + (f"({', '.join(names)})" if names else "") + "이다.")
    return n_sig == len(C.DRUGS), why, ev


# --------------------------------------------------------------------------- 금지 표현

def check_wording(item: dict, texts: dict[str, str]) -> None:
    """SPEC_문항.md 5절. 걸리면 세우고 아무 파일도 쓰지 않는다."""
    joined = " ".join(texts.values())
    for word, reason in Q.FORBIDDEN_ALL:
        if word in joined:
            raise QuizError(f"{item['id']}: 금지 표현 '{word}' — {reason}")
    if item["basis"] == "faers":
        for word, reason in Q.FORBIDDEN_FAERS:
            if word in texts["why"]:
                raise QuizError(f"{item['id']}: FAERS 근거 문장에 '{word}' — {reason}")
    if item["basis"] in ("step1", "both") and item["rule"] != "in_table":
        # 위약군 수치가 빠진 % 는 약 때문인 양 읽힌다
        if "위약군" not in texts["why"]:
            raise QuizError(f"{item['id']}: 임상시험 근거 문장에 위약군 수치가 없다")


# --------------------------------------------------------------------------- 생성

def faers_last_updated() -> str:
    """FAERS 갱신일. 문항이 어느 시점 자료로 만들어졌는지 남긴다."""
    s = json.loads((ROOT / "results" / "summary.json").read_text(encoding="utf-8"))
    return s["faers_last_updated"]


def build() -> dict:
    faers = load_faers()
    step1 = json.loads(STEP1.read_text(encoding="utf-8"))
    items = []
    for item in Q.ITEMS:
        rule = item["rule"]
        if rule == "faers_signal_all":
            ok, why, ev = rule_faers_signal_all(item["faers_outcome"], faers)
            src = "results/signals.csv"
        else:
            row = step1["rows"][item["row"]]
            fn = {"diff_pp": rule_diff_pp, "ratio": rule_ratio,
                  "higher": rule_higher, "in_table": rule_in_table}[rule]
            ok, why, ev = fn(row)
            src = f"data/sources/step1_table3.json#rows.{item['row']}"

        extra = ""
        if item.get("faers_outcome") and rule != "faers_signal_all":
            _, fw, fev = rule_faers_signal_all(item["faers_outcome"], faers)
            extra = " 자발신고 쪽도 함께 보면, " + fw
            ev["faers"] = fev
            src += " + results/signals.csv"

        texts = {"claim": item["claim"], "why": why + extra, "teaches": item["teaches"]}
        check_wording(item, texts)
        items.append({
            "id": item["id"], "claim": item["claim"],
            "answer": "O" if ok else "X",
            "basis": item["basis"], "rule": rule,
            "row": item.get("row"), "faers_outcome": item.get("faers_outcome"),
            "why": texts["why"], "teaches": item["teaches"],
            "plan_ref": item["plan_ref"], "evidence": ev, "source": src,
        })

    n_o = sum(1 for i in items if i["answer"] == "O")
    return {
        "generated_from": {
            "faers": "results/signals.csv (analysis=primary, kind=study)",
            "faers_last_updated": faers_last_updated(),
            "step1": step1["citation"],
            "step1_pdf_sha256": step1["source_pdf_sha256"],
        },
        "thresholds": {"diff_pp_cut": Q.DIFF_PP_CUT, "ratio_cut": Q.RATIO_CUT},
        "n_items": len(items), "n_answer_o": n_o, "n_answer_x": len(items) - n_o,
        "items": items,
    }


def write_md(data: dict) -> None:
    L = ["# 퀴즈 문항표", "",
         "`src/make_quiz_items.py` 가 만든 파일. 손으로 고치지 않는다.",
         "정답은 `SPEC_문항.md` 4절의 판정 규칙을 데이터에 적용해 얻은 값이다.", "",
         f"문항 {data['n_items']}개 — 정답 O {data['n_answer_o']}개, X {data['n_answer_x']}개.", ""]
    cite = data["generated_from"]["step1"]
    L += ["근거 두 가지.", "",
          "- 자발신고 신호: `results/signals.csv` (openFDA FAERS, 1단계)",
          f"- 임상시험 발생률: {cite['authors']} {cite['title']}. "
          f"{cite['journal']} {cite['year']};{cite['volume']}:{cite['pages']}. "
          f"{cite['table']}. {cite['arm_drug']} / {cite['arm_placebo']}", ""]
    for it in data["items"]:
        basis = {"step1": "임상시험 발생률", "faers": "자발신고 신호",
                 "both": "임상시험 + 자발신고"}[it["basis"]]
        L += [f"## {it['id']}. {it['claim']}", "",
              f"**정답 {it['answer']}** · 근거 {basis} · 판정 규칙 `{it['rule']}`", "",
              f"{it['why']}", "",
              f"- 짚는 것: {it['teaches']}",
              f"- 기획서 대응: {it['plan_ref']}",
              f"- 출처: `{it['source']}`", ""]
    L += ["## 읽을 때 주의", "",
          "- 임상시험 수치는 참여자 기준 비율이다. 실사용·장기 복용에 그대로 옮길 수 없다.",
          "- 자발신고 신호는 \"다른 약 신고보다 자주 올라온다\"까지다. 발생률도 인과도 아니다.",
          "- 두 근거는 모집단이 달라 숫자를 섞어 쓰지 않는다.", ""]
    OUT_MD.write_text("\n".join(L), encoding="utf-8", newline="\n")


def main() -> int:
    try:
        data = build()
    except QuizError as e:
        print("생성 중단:", e)
        return 1
    OUT_JSON.write_text(json.dumps(data, ensure_ascii=False, indent=1, sort_keys=True) + "\n",
                        encoding="utf-8", newline="\n")
    with open(OUT_CSV, "w", encoding="utf-8", newline="") as fh:
        w = csv.writer(fh, lineterminator="\n")
        w.writerow(["id", "claim", "answer", "basis", "rule", "why", "teaches", "source"])
        for it in data["items"]:
            w.writerow([it["id"], it["claim"], it["answer"], it["basis"], it["rule"],
                        it["why"], it["teaches"], it["source"]])
    write_md(data)
    print(f"문항 {data['n_items']}개 — O {data['n_answer_o']}, X {data['n_answer_x']}")
    for it in data["items"]:
        print(f"  {it['id']} [{it['answer']}] {it['claim']}")
    print(f"\n{OUT_JSON.relative_to(ROOT)} / {OUT_CSV.relative_to(ROOT)} / "
          f"{OUT_MD.relative_to(ROOT)} 작성")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
