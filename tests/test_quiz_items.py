"""퀴즈 문항표의 회귀 테스트.

    python tests/test_quiz_items.py
    python -m pytest tests

확인하는 것

1. 정답이 저장된 값이 아니라 규칙에서 다시 계산되는지
2. 해설에 적힌 모든 숫자가 출처 파일의 값인지 (손으로 끼워 넣은 수가 없는지)
3. SPEC_문항.md 5절 금지 표현이 없는지
4. STEP 1 표의 인원·백분율이 서로 맞고, 인용문 안에 그 숫자가 실제로 있는지
5. 표에 없는 항목이 0 이 아니라 null 로 구분되어 있는지
6. SPEC 문서에 적은 임계값과 코드의 임계값이 같은지
7. json · csv · md 세 산출물이 서로 같은 내용인지
"""
from __future__ import annotations

import csv
import functools
import json
import re
import sys
import traceback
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
import make_quiz_items as M         # noqa: E402


@functools.cache
def quiz() -> dict:
    return json.loads((ROOT / "results" / "quiz_items.json").read_text(encoding="utf-8"))


@functools.cache
def step1() -> dict:
    return json.loads((ROOT / "data" / "sources" / "step1_table3.json").read_text(encoding="utf-8"))


@functools.cache
def faers() -> dict:
    return M.load_faers()


@functools.cache
def md() -> str:
    return (ROOT / "docs" / "퀴즈문항.md").read_text(encoding="utf-8")


def items() -> list[dict]:
    return quiz()["items"]


# --------------------------------------------------------------------------- 1. 정답 재계산

def test_item_count():
    assert len(items()) == len(Q.ITEMS) == 6, len(items())
    assert len({i["id"] for i in items()}) == 6


def test_answers_recomputed_from_rules():
    """저장된 정답을 믿지 않고, 규칙을 출처 데이터에 다시 적용해 맞춘다."""
    for it in items():
        if it["rule"] == "faers_signal_all":
            ok, _, _ = M.rule_faers_signal_all(it["faers_outcome"], faers())
        else:
            row = step1()["rows"][it["row"]]
            fn = {"diff_pp": M.rule_diff_pp, "ratio": M.rule_ratio,
                  "higher": M.rule_higher, "in_table": M.rule_in_table}[it["rule"]]
            ok, _, _ = fn(row)
        want = "O" if ok else "X"
        assert it["answer"] == want, f"{it['id']}: 저장 {it['answer']} != 재계산 {want}"


def test_answer_distribution_matches_header():
    n_o = sum(1 for i in items() if i["answer"] == "O")
    assert quiz()["n_answer_o"] == n_o
    assert quiz()["n_answer_x"] == len(items()) - n_o
    assert quiz()["n_items"] == len(items())


# --------------------------------------------------------------------------- 2. 숫자 출처

def test_every_number_in_why_comes_from_sources():
    """해설의 숫자 하나하나가 출처 값이거나 규칙 임계값이어야 한다."""
    for it in items():
        allowed = {f"{Q.DIFF_PP_CUT:.1f}", f"{Q.RATIO_CUT:.1f}", str(len(C.DRUGS))}
        ev = it["evidence"]
        for key in ("drug_pct", "placebo_pct", "diff_pp"):
            if ev.get(key) is not None:
                allowed.add(f"{ev[key]:.1f}")
        for key in ("drug_n", "placebo_n"):
            if ev.get(key) is not None:
                allowed.add(str(ev[key]))
        if ev.get("ratio") is not None:
            allowed.add(f"{ev['ratio']:.2f}")
        for key in ("n_drugs", "n_signal"):
            if ev.get(key) is not None:
                allowed.add(str(ev[key]))
        if ev.get("faers"):
            allowed.add(str(ev["faers"]["n_drugs"]))
            allowed.add(str(ev["faers"]["n_signal"]))
        allowed.add("1")      # "STEP 1", "10% 이상" 같은 고정 문구
        allowed.add("3")
        allowed.add("10")
        for tok in re.findall(r"\d+\.\d+|\d+", it["why"]):
            assert tok in allowed, f"{it['id']}: 출처 없는 숫자 {tok!r} — 허용 {sorted(allowed)}"


def test_evidence_matches_step1_rows():
    for it in items():
        if not it["row"]:
            continue
        row = step1()["rows"][it["row"]]
        ev = it["evidence"]
        if row["in_table"]:
            assert ev.get("drug_pct") == row["drug"]["pct"], it["id"]
            assert ev.get("placebo_pct") == row["placebo"]["pct"], it["id"]
        else:
            assert ev.get("in_table") is False, it["id"]


def test_evidence_matches_signals_csv():
    for it in items():
        ev = it["evidence"].get("faers") or it["evidence"]
        per = ev.get("per_drug")
        if not per:
            continue
        outcome = it["faers_outcome"]
        for key, got in per.items():
            r = faers()[(key, outcome)]
            assert got["status"] == r["status"], f"{it['id']}/{key}"
            assert got["a"] == int(r["a"]), f"{it['id']}/{key}"


# --------------------------------------------------------------------------- 3. 금지 표현

def test_no_forbidden_wording_anywhere():
    blob = " ".join(it["claim"] + it["why"] + it["teaches"] for it in items())
    for word, _ in Q.FORBIDDEN_ALL:
        assert word not in blob, f"금지 표현 '{word}' 가 문항에 있다"


def test_faers_items_carry_no_rate_wording():
    """FAERS 근거 문장에 비율 표현이 없어야 한다. 분모가 없다."""
    for it in items():
        if it["basis"] != "faers":
            continue
        for word, _ in Q.FORBIDDEN_FAERS:
            assert word not in it["why"], f"{it['id']}: '{word}'"


def test_step1_items_always_show_placebo():
    for it in items():
        if it["basis"] in ("step1", "both") and it["rule"] != "in_table":
            assert "위약군" in it["why"], it["id"]


def test_wording_check_is_wired_in():
    """검사 함수가 실제로 막는지. 통과만 보면 검사가 꺼져 있어도 모른다."""
    try:
        M.check_wording({"id": "T", "basis": "step1", "rule": "ratio"},
                        {"claim": "", "why": "위약군 1.0% 대비 위험을 높인다", "teaches": ""})
    except M.QuizError:
        pass
    else:
        raise AssertionError("금지 표현을 넣었는데 통과했다")
    try:
        M.check_wording({"id": "T", "basis": "faers", "rule": "faers_signal_all"},
                        {"claim": "", "why": "신고 건수의 12%", "teaches": ""})
    except M.QuizError:
        pass
    else:
        raise AssertionError("FAERS 문장에 % 를 넣었는데 통과했다")


# --------------------------------------------------------------------------- 4~5. 출처 표

def test_step1_counts_and_percent_agree():
    """인원 / 군 전체 가 인쇄된 백분율과 반올림 한 자리에서 맞는지."""
    n_d, n_p = step1()["n_drug"], step1()["n_placebo"]
    assert (n_d, n_p) == (1306, 655), (n_d, n_p)
    for key, row in step1()["rows"].items():
        if not row["in_table"]:
            continue
        for arm, tot in (("drug", n_d), ("placebo", n_p)):
            pct = row[arm]["pct"]
            if pct is None:
                assert row[arm]["n"] == 0, key
                continue
            got = round(row[arm]["n"] / tot * 100, 1)
            assert abs(got - pct) <= 0.1, f"{key}.{arm}: {row[arm]['n']}/{tot} -> {got} != {pct}"


def test_step1_quotes_contain_their_numbers():
    for key, row in step1()["rows"].items():
        if not row["in_table"]:
            continue
        q = row["quote"]
        for arm in ("drug", "placebo"):
            assert str(row[arm]["n"]) in q, f"{key}.{arm}.n 이 인용문에 없다"
            if row[arm]["pct"] is not None:
                assert f"({row[arm]['pct']})" in q, f"{key}.{arm}.pct 가 인용문에 없다"


def test_absent_rows_are_null_not_zero():
    """표에 없는 항목을 0 으로 적으면 "시험에서 안 나왔다"로 읽힌다."""
    absent = [k for k, v in step1()["rows"].items() if not v["in_table"]]
    assert len(absent) >= 5, absent
    for key in absent:
        row = step1()["rows"][key]
        assert row["drug"] is None and row["placebo"] is None, key
        assert "표 3" in row["quote"], key


def test_source_has_citation_and_hash():
    c = step1()["citation"]
    for field in ("authors", "title", "journal", "year", "doi", "table"):
        assert c.get(field), field
    assert c["doi"] == "10.1056/NEJMoa2032183"
    assert re.fullmatch(r"[0-9a-f]{64}", step1()["source_pdf_sha256"])
    assert quiz()["generated_from"]["step1_pdf_sha256"] == step1()["source_pdf_sha256"]


# --------------------------------------------------------------------------- 6. SPEC 대조

def test_thresholds_match_spec_document():
    """SPEC_문항.md 에 적은 임계값과 코드의 값이 같은지."""
    spec = (ROOT / "SPEC_문항.md").read_text(encoding="utf-8")
    assert f"| {Q.DIFF_PP_CUT:.1f} %p |" in spec, "diff_pp 임계값이 SPEC 과 다르다"
    assert f"| {Q.RATIO_CUT:.1f} 배 |" in spec, "ratio 임계값이 SPEC 과 다르다"
    assert quiz()["thresholds"]["diff_pp_cut"] == Q.DIFF_PP_CUT
    assert quiz()["thresholds"]["ratio_cut"] == Q.RATIO_CUT


# --------------------------------------------------------------------------- 7. 산출물 일치

def test_md_contains_every_item():
    for it in items():
        assert it["claim"] in md(), it["id"]
        assert it["why"] in md(), it["id"]
        assert f"**정답 {it['answer']}**" in md(), it["id"]

    assert f"정답 O {quiz()['n_answer_o']}개" in md()


def test_csv_matches_json():
    with open(ROOT / "results" / "quiz_items.csv", encoding="utf-8", newline="") as fh:
        rows = list(csv.DictReader(fh))
    assert len(rows) == len(items())
    for r, it in zip(rows, items()):
        for col in ("id", "claim", "answer", "basis", "rule", "why", "teaches", "source"):
            assert r[col] == str(it[col]), f"{it['id']}/{col}"


# --------------------------------------------------------------------------- 실행

def main() -> int:
    names = sorted((n for n in globals() if n.startswith("test_")),
                   key=lambda n: globals()[n].__code__.co_firstlineno)
    failed = []
    for name in names:
        try:
            globals()[name]()
        except Exception as e:
            failed.append(name)
            print(f"FAIL: {name}")
            print("      " + str(e).replace("\n", " ")[:220])
            if not isinstance(e, AssertionError):
                traceback.print_exc()
        else:
            print(f"  ok  {name}")
    print(f"\n{len(names) - len(failed)} / {len(names)} 통과"
          + (f" · 실패 {', '.join(failed)}" if failed else ""))
    return 1 if failed else 0


if __name__ == "__main__":
    raise SystemExit(main())
