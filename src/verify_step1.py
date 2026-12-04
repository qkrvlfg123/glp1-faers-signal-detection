"""`data/sources/step1_table3.json` 이 논문 PDF 와 같은지 다시 대조한다.

    python src/verify_step1.py <논문 PDF 경로>

`build_step1_source.py` 가 만든 값을 그대로 믿지 않기 위한 역방향 확인이다.
PDF 를 다시 읽어 세 가지를 본다.

    1. sha256 이 JSON 에 적힌 것과 같은지 (다른 판본의 PDF 로 대조하면 의미가 없다)
    2. 표 행마다 네 숫자(인원, %, 건수, 100인년당)가 전부 같은지
    3. JSON 에 저장한 `quote` 문자열이 PDF 안에 실제로 그대로 있는지

PDF 는 저작물이라 저장소에 없다. 그래서 이 스크립트는 CI 에서 돌지 않고, PDF 를 가진
사람이 손으로 돌린다. 마지막 실행 결과는 `docs/출처대조.md` 에 적는다.

종료코드 0 = 전부 일치, 1 = 불일치, 2 = PDF 없음.
"""
from __future__ import annotations

import hashlib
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
sys.path.insert(0, str(ROOT / "src"))

from build_step1_source import ROWS, pdf_text, parse       # noqa: E402

SRC = ROOT / "data" / "sources" / "step1_table3.json"
FIELDS = ("n", "pct", "events", "per_100_person_yr")


def main() -> int:
    if len(sys.argv) != 2:
        print(__doc__)
        return 2
    pdf = Path(sys.argv[1])
    if not pdf.is_file():
        print(f"PDF 가 없다: {pdf}")
        return 2

    stored = json.loads(SRC.read_text(encoding="utf-8"))
    text = pdf_text(pdf)
    _t0 = text.index("Table 3. Adverse Events")
    table_region = text[_t0:text.index(
        "Adverse events are shown for the safety analysis population", _t0)]
    ok = True

    print("## PDF 동일성")
    got = hashlib.sha256(pdf.read_bytes()).hexdigest()
    same = got == stored["source_pdf_sha256"]
    ok &= same
    print(f"  [{'일치' if same else '불일치'}] sha256 {got[:16]} / "
          f"{stored['source_pdf_sha256'][:16]}")
    if not same:
        print("  다른 PDF 다. 이 아래 비교는 의미가 없으므로 멈춘다.")
        return 1

    print("\n## 표 행 대조")
    parsed = parse(text)
    pairs = parsed["found"]
    if len(pairs) != len(ROWS):
        print(f"  [불일치] 행 수 {len(pairs)} (기대 {len(ROWS)})")
        return 1
    n_val = 0
    for (key, label_en, _ko), (got_label, data) in zip(ROWS, pairs):
        row = stored["rows"][key]
        if got_label != label_en:
            print(f"  [불일치] {key}: 라벨 '{got_label}' != '{label_en}'")
            ok = False
            continue
        for arm in ("drug", "placebo"):
            for f in FIELDS:
                a, b = row[arm][f], data[arm][f]
                n_val += 1
                if a != b:
                    print(f"  [불일치] {key}.{arm}.{f}: 저장 {a} != PDF {b}")
                    ok = False
        if re.sub(r"\s+", " ", row["quote"]) not in re.sub(r"\s+", " ", text):
            print(f"  [불일치] {key}: quote 가 PDF 안에 없다")
            ok = False
    print(f"  숫자 {n_val}개, 인용문 {len(ROWS)}개 대조")

    print("\n## 표에 없다고 적은 항목 (표 3 구역만 대조)")
    # 여기서 확인하는 주장은 "표 3 에 해당 행이 없다" 다. 그래서 표 구역만 본다.
    # 논문 전체를 보면 참고문헌 제목의 "gastric emptying" 같은 것에 걸려 거짓 불일치가 난다.
    absent = [k for k, v in stored["rows"].items() if not v["in_table"]]
    for key in sorted(absent):
        # 영어 이름이 없는 항목이라 라벨로는 못 찾는다. 대표 영어 단어로 본문 전체를 본다
        words = {"alopecia": ["alopecia", "hair loss"],
                 "thyroid_neoplasm": ["thyroid"],
                 "cholecystitis": ["cholecystitis"],
                 "depression": ["depression"],
                 "suicidal_ideation": ["suicidal"],
                 "gastroparesis": ["gastroparesis", "gastric emptying"],
                 "off_label_use": ["off-label", "off label"]}.get(key, [])
        in_table = [w for w in words if re.search(w, table_region, re.I)]
        if in_table:
            print(f"  [불일치] {key}: 표 3 안에 {in_table} 가 있다. in_table=false 가 틀렸다")
            ok = False
        else:
            elsewhere = [w for w in words if re.search(w, text, re.I)]
            note = f"  (표 밖 본문·참고문헌에는 {elsewhere} 가 나온다)" if elsewhere else ""
            print(f"  [일치] {key}: 표 3 에 없다{note}")

    print("\n" + ("출처 대조 일치" if ok else "출처 대조 불일치"))
    return 0 if ok else 1


if __name__ == "__main__":
    raise SystemExit(main())
