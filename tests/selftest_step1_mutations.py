"""STEP 1 표 대조의 역방향 시험 — `verify_step1.py` 가 실제로 잡는지 봅니다.

    python tests/selftest_step1_mutations.py

**이 자리에 역방향이 없었던 이유.** `verify_step1.py` 는 논문 PDF 를 읽는데 그 PDF 는
저장소에 없습니다. 내 저작물이 아니고, 저장소는 **해시와 인용문만** 넣습니다. 원본이 없으면
검사는 종료코드 2 로 끝나므로, 그냥 돌리는 역방향 시험은 '원본 없음' 만 되풀이합니다.

**그래서 논문을 합성합니다.** 저장된 JSON 의 표 행·인용문·BMI 구간·목표 달성 줄로
**그 JSON 을 만족하는 가짜 PDF** 를 만들고(`tests/pdfbuild.py`), JSON 의 해시를 그
가짜 PDF 의 해시로 바꿉니다. 그러면 검사가 끝까지 돌아갑니다.

**아스키로 바꾸는 이유.** 합성 PDF 는 Helvetica 를 쓰고, 그 글꼴은 `>=` 나 줄표 같은
latin-1 바깥 글자를 담지 못합니다. 그래서 합성 원문과 합성 JSON **양쪽을 같이** 아스키로
바꿉니다. 둘이 서로 맞으므로 검사의 비교 능력은 그대로 시험됩니다.

**합성 원문이 증명하지 못하는 것** 저장된 수와 인용문이 **진짜** 논문과 같은지는 여기서
확인되지 않습니다. 그것은 PDF 를 손에 들고 돌려야 하고, CI 가 하지 못한다는 사실은
`check_ci_coverage.py` 가 따로 지킵니다. 여기서 보는 것은 **검사가 어긋남을 잡는 능력**입니다.
"""
from __future__ import annotations

import hashlib
import json
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

for _s in (sys.stdout, sys.stderr):
    try:
        _s.reconfigure(encoding="utf-8")
    except Exception:
        pass

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tests"))
sys.path.insert(0, str(ROOT / "src"))

from build_step1_source import ROWS                            # noqa: E402
from pdfbuild import make_pdf                                  # noqa: E402

SRC_JSON = ROOT / "data" / "sources" / "step1_table3.json"
REL_JSON = "data/sources/step1_table3.json"
TERM = "Adverse events are shown for the safety analysis population"

MAP = {"\u2265": ">=", "\u2264": "<=", "\u2014": "-", "\u2013": "-",
       "\u2010": "-", "\u2011": "-", "\u2212": "-", "\u00b1": "+/-",
       "\u2019": "'", "\u2018": "'", "\u201c": '"', "\u201d": '"',
       "\u00a0": " ", "\u2026": "...", "\u00d7": "x", "\u2022": "-"}


def plain(x):
    """latin-1 바깥 글자를 아스키로 바꾼다. 합성 원문과 JSON 양쪽에 똑같이 쓴다."""
    if isinstance(x, str):
        for k, v in MAP.items():
            x = x.replace(k, v)
        return "".join(c if ord(c) < 256 else "?" for c in x)
    if isinstance(x, dict):
        return {k: plain(v) for k, v in x.items()}
    if isinstance(x, list):
        return [plain(v) for v in x]
    return x


def arm(a: dict) -> str:
    if a["n"] == 0 and a.get("events", 0) == 0:
        return "0 - -"
    return f"{a['n']:,} ({a['pct']}) {a['events']:,} {a['per_100_person_yr']}"


def lines_of(d: dict) -> list[str]:
    lines = ["Table 3. Adverse Events"]
    for key, label_en, _ko in ROWS:
        row = d["rows"][key]
        lines.append(f"{label_en} {arm(row['drug'])} {arm(row['placebo'])}")
    lines.append(TERM)
    # 인용문은 표 영역 **밖**에 둡니다. 안에 두면 숫자가 든 인용문이 표 행으로 잡힙니다
    for key, _l, _ko in ROWS:
        lines.append(d["rows"][key]["quote"])
    bmi = d.get("bmi", {})
    for r in bmi.get("distribution", []):
        lines.append(f"{r['band']} {r['drug']} {r['placebo']}")
    for q in (bmi.get("mean_quote"), bmi.get("enrollment_quote")):
        if q:
            lines.append(q)
    th = d.get("thresholds", {})
    for r in th.get("rows", []):
        lv = r["level"]
        head = (f"{lv} ({r['drug_n']} participants [{r['drug_pct_as_published']}%]"
                if lv.startswith("5%")
                else f"{lv} ({r['drug_n']} [{r['drug_pct_as_published']}%]")
        lines.append(f"{head} vs. {r['placebo_n']} "
                     f"[{r['placebo_pct_as_published']}%])")
    if th.get("denominator_quote"):
        lines.append(th["denominator_quote"])
    bc = d.get("body_composition", {})
    lines += list(bc.get("lean_quotes", []))
    if bc.get("dxa_quote"):
        lines.append(bc["dxa_quote"])
    if d.get("gi_discontinuation_quote"):
        lines.append(d["gi_discontinuation_quote"])
    return lines


def write_json(work: Path, d: dict) -> None:
    (work / REL_JSON).write_text(
        json.dumps(d, ensure_ascii=False, indent=1, sort_keys=True) + "\n",
        encoding="utf-8", newline="\n")


def read_json(work: Path) -> dict:
    return json.loads((work / REL_JSON).read_text(encoding="utf-8"))


def build(tmp: Path) -> tuple[Path, Path]:
    d = plain(json.loads(SRC_JSON.read_text(encoding="utf-8")))
    pdf = tmp / "step1.pdf"
    make_pdf(pdf, lines_of(d))
    work = tmp / "repo"
    shutil.copytree(ROOT / "src", work / "src",
                    ignore=shutil.ignore_patterns("__pycache__"))
    (work / "data" / "sources").mkdir(parents=True)
    d["source_pdf_sha256"] = hashlib.sha256(pdf.read_bytes()).hexdigest()
    write_json(work, d)
    return work, pdf


def rehash(work: Path, pdf: Path, d: dict) -> None:
    d["source_pdf_sha256"] = hashlib.sha256(pdf.read_bytes()).hexdigest()
    write_json(work, d)


# ------------------------------------------------------------------ 변이

def s_sha_mismatch(tmp, work, pdf):
    """해시가 다른 꼴. 다른 판본으로 대조하면 아래 비교가 뜻이 없다."""
    d = read_json(work)
    d["source_pdf_sha256"] = "0" * 64
    write_json(work, d)


def s_row_n_changed(tmp, work, pdf):
    """표 행의 사람 수를 고친 꼴."""
    d = read_json(work)
    d["rows"][ROWS[0][0]]["drug"]["n"] += 1
    write_json(work, d)


def s_row_pct_changed(tmp, work, pdf):
    """표 행의 백분율을 고친 꼴 — 89.7% 가 나온 자리다."""
    d = read_json(work)
    d["rows"][ROWS[0][0]]["drug"]["pct"] = 99.9
    write_json(work, d)


def s_row_quote_changed(tmp, work, pdf):
    """표 행의 인용문을 논문에 없는 글로 바꾼 꼴."""
    d = read_json(work)
    d["rows"][ROWS[0][0]]["quote"] = "this sentence is not in the paper"
    write_json(work, d)


def s_row_dropped(tmp, work, pdf):
    """합성 논문에서 표 행 하나를 뺀 꼴. 행 수가 어긋난다."""
    d = read_json(work)
    ls = [x for x in lines_of(d) if not x.startswith(ROWS[1][1] + " ")]
    make_pdf(pdf, ls)
    rehash(work, pdf, d)


def s_in_table_false_is_wrong(tmp, work, pdf):
    """'표 3 에 없다' 고 적어 둔 항목을 표 영역 안에 넣은 꼴.

    탈모 판정을 뒤집은 바로 그 꼴입니다. 없다고 적었는데 실제로는 있었습니다.
    """
    d = read_json(work)
    # 'in_table: false' 는 rows 안에 있습니다. 처음에 따로 있는 줄 알고 틀렸습니다
    key = next((k for k, v in d["rows"].items() if not v.get("in_table")), None)
    assert key, "표에 없다고 적은 항목이 없다"
    words = d["rows"][key].get("words") or [key]
    ls = lines_of(d)
    ls.insert(ls.index(TERM), f"{words[0]} 1 (0.1) 1 0.0 0 - -")
    make_pdf(pdf, ls)
    rehash(work, pdf, d)


def s_bmi_band_changed(tmp, work, pdf):
    """BMI 구간의 수를 고친 꼴. 허가 하한 구간 비율의 근거다."""
    d = read_json(work)
    dist = d.get("bmi", {}).get("distribution", [])
    assert dist, "BMI 구간이 없다"
    dist[0]["drug"] = "999 (99.9)"
    write_json(work, d)


def s_threshold_recompute_broken(tmp, work, pdf):
    """무작위배정 기준 비율만 고친 꼴. 검사가 다시 계산하므로 걸려야 한다."""
    d = read_json(work)
    rows = d.get("thresholds", {}).get("rows", [])
    assert rows, "목표 달성 줄이 없다"
    rows[0]["drug_pct_of_randomized"] = round(
        rows[0]["drug_pct_of_randomized"] + 1.0, 1)
    write_json(work, d)


def s_threshold_published_changed(tmp, work, pdf):
    """논문에 적힌 비율을 고친 꼴. 합성 논문과 갈린다."""
    d = read_json(work)
    rows = d.get("thresholds", {}).get("rows", [])
    assert rows, "목표 달성 줄이 없다"
    rows[0]["drug_pct_as_published"] = 1.0
    write_json(work, d)


def s_denominator_quote_changed(tmp, work, pdf):
    """분모 각주를 논문에 없는 글로 바꾼 꼴 — 분모 함정의 근거다."""
    d = read_json(work)
    th = d.get("thresholds", {})
    assert th.get("denominator_quote"), "분모 각주가 없다"
    th["denominator_quote"] = "no such footnote in the paper"
    write_json(work, d)


def s_body_comp_quote_changed(tmp, work, pdf):
    """체성분 인용문을 논문에 없는 글로 바꾼 꼴."""
    d = read_json(work)
    bc = d.get("body_composition", {})
    qs = bc.get("lean_quotes") or []
    assert qs, "체성분 인용문이 없다"
    qs[0] = "no such sentence about lean mass"
    write_json(work, d)


def s_pdf_missing(tmp, work, pdf):
    """PDF 가 없는 꼴. '못 했다'(종료코드 2)로 끝나야 한다."""
    pdf.unlink()


def s_untouched(tmp, work, pdf):
    """손대지 않는다. 합성 논문만으로 통과해야 한다."""
    return


CASES = [
    ("손대지 않음 (잡으면 안 된다)", s_untouched, False),
    ("PDF 해시가 다름", s_sha_mismatch, True),
    ("표 행의 사람 수를 고침", s_row_n_changed, True),
    ("표 행의 백분율을 고침", s_row_pct_changed, True),
    ("표 행의 인용문이 논문에 없음", s_row_quote_changed, True),
    ("합성 논문에서 표 행을 뺌", s_row_dropped, True),
    ("'표 3 에 없다' 가 실제로는 있음", s_in_table_false_is_wrong, True),
    ("BMI 구간의 수를 고침", s_bmi_band_changed, True),
    ("무작위배정 기준 비율만 고침 (재계산으로 걸려야 한다)",
     s_threshold_recompute_broken, True),
    ("논문에 적힌 비율을 고침", s_threshold_published_changed, True),
    ("분모 각주가 논문에 없음", s_denominator_quote_changed, True),
    ("체성분 인용문이 논문에 없음", s_body_comp_quote_changed, True),
    ("PDF 가 없음 (종료코드 2 로 끝나야 한다)", s_pdf_missing, True),
]


def run(work: Path, pdf: Path):
    r = subprocess.run([sys.executable, "src/verify_step1.py", str(pdf)],
                       cwd=work, capture_output=True, text=True,
                       encoding="utf-8", errors="replace")
    return r.returncode, (r.stdout or "") + (r.stderr or "")


def main() -> int:
    print("## STEP 1 표 대조의 역방향 시험")
    print(f"   {len(CASES)}가지. 논문이 저장소에 없으므로 **합성 논문**으로 돌린다.")
    print()
    ok = 0
    with tempfile.TemporaryDirectory() as td:
        base = Path(td) / "base"
        base.mkdir()
        work0, pdf0 = build(base)
        code, out = run(work0, pdf0)
        if code != 0:
            print("[실패] 합성 논문만으로 통과하지 못한다. 합성이 모자라다.")
            # 걸러서 비면 아무것도 말하지 않습니다. CI 에서 pypdf 가 없어 터졌을 때
            # 바로 그렇게 됐습니다. 걸러진 줄이 없으면 출력을 통째로 보여 줍니다
            picked = [l for l in out.splitlines()
                      if "불일치" in l or "없다" in l or "Error" in l]
            print((chr(10).join(picked) if picked else out)[-2000:])
            return 1
        print(f"   합성 논문: 통과 (표 {len(ROWS)}행 · 인용문 · BMI · 목표 달성)")
        print()

        for i, (name, fn, want) in enumerate(CASES, 1):
            cdir = Path(td) / f"case{i}"
            cdir.mkdir()
            work, pdf = build(cdir)
            try:
                fn(cdir, work, pdf)
            except AssertionError as e:
                print(f"  {i:>3}. [준비실패] {name} — {e}")
                shutil.rmtree(cdir, ignore_errors=True)
                continue
            code, out = run(work, pdf)
            got = code != 0
            hit = got == want
            ok += hit
            print(f"  {i:>3}. [{'맞음' if hit else '틀림'}] {name} — "
                  f"{'잡힘' if got else '지나감'}"
                  + (f" (종료코드 {code})" if "종료코드 2" in name else ""))
            if got and not want:
                for line in out.splitlines():
                    if "불일치" in line:
                        print(f"        {line.strip()}")
                        break
            shutil.rmtree(cdir, ignore_errors=True)

    print()
    print(f"맞음 {ok} / {len(CASES)}")
    print()
    print("이 시험이 덮지 않는 범위:")
    print("  - 저장된 수와 인용문이 **진짜** 논문과 같은지 (PDF 를 손에 들고 돌려야 한다)")
    print("  - PDF 에서 글을 뽑는 규칙이 진짜 논문 조판에서도 맞는지")
    print("  - 보충자료(표 S5). 받지 않았다")
    return 0 if ok == len(CASES) else 1


if __name__ == "__main__":
    raise SystemExit(main())
