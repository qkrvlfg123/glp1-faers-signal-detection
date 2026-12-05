"""`data/sources/wegovy_label.json` 이 허가사항 PDF 와 같은지 다시 대조한다.

    python src/verify_label.py <WEGOVY US PI 경로.pdf>

`build_label_source.py` 가 넣은 값을 그대로 믿지 않기 위한 역방향 확인이다.
`verify_step1.py` 가 논문 PDF 에 대해 하는 일과 같다. 세 가지를 본다.

    1. sha256 이 JSON 에 적힌 것과 같은지 (다른 판으로 대조하면 뜻이 없다)
    2. 저장한 영문 인용문이 PDF 안에 **그대로** 있는지
    3. 증량 표의 주차와 용량이 그 짝으로 PDF 에 있는지

한국 허가사항은 여기서 대조하지 못한다. 2차 자료를 사람이 읽어 적었고 해시가 없다.
그 한계는 JSON 의 `kr.limits` 에 적혀 있고, 이 스크립트도 그렇게 출력한다.

PDF 는 저작물이라 저장소에 없다. 그래서 CI 에서 돌지 않고, PDF 를 가진 사람이 손으로
돌린다. 문서가 이 근거를 실제로 인용하는지는 `src/verify_gameflow.py` 가 CI 에서 본다.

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

from build_label_source import pdf_text                      # noqa: E402

SRC = ROOT / "data" / "sources" / "wegovy_label.json"


def main() -> int:
    if len(sys.argv) != 2:
        print(__doc__)
        return 2
    pdf = Path(sys.argv[1])
    if not pdf.is_file():
        print(f"[미달] PDF 가 없다: {pdf}")
        return 2
    if not SRC.is_file():
        print(f"[미달] 출처 파일이 없다: {SRC.relative_to(ROOT)}")
        return 2

    doc = json.loads(SRC.read_text(encoding="utf-8"))
    us = doc["us"]
    raw = pdf.read_bytes()
    sha = hashlib.sha256(raw).hexdigest()

    bad: list[str] = []
    print("## PDF 동일성")
    same = sha == us["source_pdf_sha256"]
    print(f"  [{'일치' if same else '불일치'}] sha256 {sha[:16]} / {us['source_pdf_sha256'][:16]}")
    if not same:
        print("\n다른 PDF 다. 더 보지 않는다.")
        return 1

    text = pdf_text(pdf)

    print(f"\n## 인용문 {len(us['quotes'])}개")
    for key, item in sorted(us["quotes"].items()):
        hit = re.sub(r"\s+", " ", item["quote"]) in text
        print(f"  [{'그대로' if hit else '없다'}] {key:18s} ({item['section']})")
        if not hit:
            bad.append(f"인용문 {key} 가 PDF 에 없다")

    print(f"\n## 증량 표 {len(us['table1_escalation'])}줄")
    for row in us["table1_escalation"]:
        hit = f"{row['weeks']} {row['dose']}" in text
        print(f"  [{'그대로' if hit else '없다'}] {row['weeks']:14s} {row['dose']}")
        if not hit:
            bad.append(f"증량 표 {row['weeks']} {row['dose']} 가 PDF 에 없다")

    low = text.lower()
    print(f"\n## 기재 없음 {len(us['absent_terms'])}개")
    for term in us["absent_terms"]:
        gone = term not in low
        print(f"  [{'없다' if gone else '나온다'}] {term}")
        if not gone:
            bad.append(f"'{term}' 가 허가사항에 나온다 — 기재 없음을 전제로 한 판정을 다시 봐야 한다")
    for term, want in us["term_counts"].items():
        got = low.count(term)
        print(f"  [{'일치' if got == want else '불일치'}] '{term}' {got}회 / {want}회 — 전부 딴 뜻이다")
        if got != want:
            bad.append(f"'{term}' 횟수가 {want} 가 아니라 {got} 다")

    m = re.search(r"Revised: (\d+/\d{4})", text)
    same_rev = bool(m) and m.group(1) == us["revised"]
    print(f"\n  [{'일치' if same_rev else '불일치'}] 개정일 {m.group(1) if m else '?'} / {us['revised']}")
    if not same_rev:
        bad.append("개정일이 다르다")

    print("\n## 대조하지 못한 것")
    print(f"  한국 허가사항 인용문 {len(doc['kr']['quotes'])}개 — {doc['kr']['limits']}")

    print(f"\n{'=' * 62}")
    if bad:
        for b in bad:
            print(f"  FAIL: {b}")
        return 1
    print("허가사항 인용문이 전부 PDF 안에 그대로 있다")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
