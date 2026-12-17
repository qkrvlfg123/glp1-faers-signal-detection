"""`data/sources/wegovy_label.json` 이 허가사항 PDF 와 같은지 다시 대조합니다.

    python src/verify_label.py <WEGOVY SPL 경로.xml> <의약품안전나라 xml 폴더>

`build_label_source.py` 가 넣은 값을 그대로 믿지 않기 위한 역방향 확인입니다.
`verify_step1.py` 가 논문 PDF 에 대해 하는 일과 같습니다. 세 가지를 봅니다.

    1. sha256 이 JSON 에 적힌 것과 같은지 (다른 판으로 대조하면 뜻이 없습니다)
    2. 저장한 인용문이 원문 안에 **그대로** 있는지 (미국 14개, 한국 8개)
    3. 한국 이상반응 항에 등재된 용어와, 용량에 따라 오르는 탈모 표
    3. 증량 표의 주차와 용량이 그 짝으로 원문에 있는지 (미국 4줄, 한국 5줄)
    4. 허가사항에 **없습니다**고 적어 둔 낱말이 정말 0회인지

한국 허가사항도 같은 방식으로 봅니다. 식약처 의약품안전나라가 조항별로 주는 XML 을 받아
인용문 8개와 증량 표 5줄이 그 안에 그대로 있는지 확인합니다. 받는 자리는 JSON 의 `kr.urls` 에,
파일 해시는 `kr.source_files` 에 있습니다.

원문 파일은 저장소에 없습니다. 미국 PDF 는 저작물이고, 한국 XML 은 다시 받으면 되는 것이라
굳이 두지 않습니다. 그래서 CI 에서 돌지 않고, 원문을 가진 사람이 손으로 돌립니다. 문서가 이 근거를 실제로 인용하는지는 `src/verify_gameflow.py` 가 CI 에서 봅니다.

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

from build_label_source import spl_text, xml_text            # noqa: E402

SRC = ROOT / "data" / "sources" / "wegovy_label.json"


def main() -> int:
    if len(sys.argv) != 3:
        print(__doc__)
        return 2
    pdf, kr_dir = Path(sys.argv[1]), Path(sys.argv[2])
    if not pdf.is_file():
        print(f"[미달] SPL XML 이 없다: {pdf}")
        return 2
    if not SRC.is_file():
        print(f"[미달] 출처 파일이 없다: {SRC.relative_to(ROOT)}")
        return 2

    doc = json.loads(SRC.read_text(encoding="utf-8"))
    us = doc["us"]
    raw = pdf.read_bytes()
    sha = hashlib.sha256(raw).hexdigest()

    bad: list[str] = []
    print(f"## 미국 원문 동일성 (SPL {us['spl_version']}판, 개정 {us['revised']})")
    same = sha == us["source_sha256"]
    print(f"  [{'일치' if same else '불일치'}] sha256 {sha[:16]} / {us['source_sha256'][:16]}")
    if not same:
        print("\n다른 판이다. 더 보지 않는다. 현재판 확인:")
        print(f"  {us['history_url']}")
        return 1

    text = spl_text(pdf)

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
    rows = us.get("table_ar_hair_loss", [])
    print(f"\n## 이상반응 표 — 탈모 {len(rows)}줄 (용량에 따라 오르는지)")
    for row in rows:
        want = f"{row['term']} {row['placebo_pct']} {row['dose_2_4mg_pct']} " \
               f"{row['dose_7_2mg_pct']}"
        hit = want in text
        print(f"  [{'그대로' if hit else '없다'}] {want}  "
              f"(위약 {row['placebo_pct']}% · 2.4mg {row['dose_2_4mg_pct']}% · "
              f"7.2mg {row['dose_7_2mg_pct']}%)")
        if not hit:
            bad.append(f"이상반응 표의 '{want}' 가 원문에 없다")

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

    kr = doc["kr"]
    print(f"\n## 한국 원문 파일 {len(kr['source_files'])}개")
    kr_text, kr_ok = {}, True
    for f in kr["source_files"]:
        p = kr_dir / f["name"]
        if not p.is_file():
            print(f"  [없다] {f['name']} — 받는 자리: {f['url']}")
            bad.append(f"한국 원문 {f['name']} 이 없다")
            kr_ok = False
            continue
        got = hashlib.sha256(p.read_bytes()).hexdigest()
        same_kr = got == f["sha256"]
        print(f"  [{'일치' if same_kr else '불일치'}] {f['name']} sha256 {got[:16]} / {f['sha256'][:16]}")
        if not same_kr:
            bad.append(f"{f['name']} 의 sha256 이 다르다")
            kr_ok = False
        else:
            kr_text[f["name"].split(".")[0]] = xml_text(p)

    if kr_ok:
        print(f"\n## 한국 인용문 {len(kr['quotes'])}개")
        for key, item in sorted(kr["quotes"].items()):
            hit = re.sub(r"\s+", " ", item["quote"]) in kr_text[item["file"]]
            print(f"  [{'그대로' if hit else '없다'}] {key:20s} ({item['section']})")
            if not hit:
                bad.append(f"한국 인용문 {key} 가 원문에 없다")
        print(f"\n## 한국 증량 표 {len(kr['table2_escalation'])}줄")
        for row in kr["table2_escalation"]:
            hit = f"{row['weeks']} {row['dose']}" in kr_text["UD"]
            print(f"  [{'그대로' if hit else '없다'}] {row['weeks']:10s} {row['dose']}")
            if not hit:
                bad.append(f"한국 증량 표 {row['weeks']} {row['dose']} 가 원문에 없다")

        terms = kr.get("ae_terms", [])
        print(f"\n## 한국 이상반응 항에 등재된 용어 {len(terms)}개")
        for term in terms:
            hit = term in kr_text["NB"]
            print(f"  [{'등재' if hit else '없다'}] {term}")
            if not hit:
                bad.append(f"한국 이상반응 항에 '{term}' 가 없다")

        head = kr.get("table_teen_header")
        teen = kr.get("table_teen", [])
        if head:
            hit = head in kr_text["NB"]
            print(f"\n## 한국 청소년 시험 표 {len(teen)}줄  [{'머리글 그대로' if hit else '머리글 없다'}] {head}")
            if not hit:
                bad.append(f"청소년 시험 표 머리글 '{head}' 가 원문에 없다")
        for row in teen:
            want = f"{row['term']} {row['drug_pct']} {row['placebo_pct']}"
            hit = want in kr_text["NB"]
            print(f"  [{'그대로' if hit else '없다'}] {want}  "
                  f"(이 약 {row['drug_pct']}% · 위약 {row['placebo_pct']}%)")
            if not hit:
                bad.append(f"청소년 시험 표의 '{want}' 가 원문에 없다")

    print("\n## 앞서 쓴 판 (기록)")
    pv = us["prior_version"]
    print(f"  {pv['document']} — {pv['used_until']} 까지 썼다")
    for k, why in sorted(pv["changed"].items()):
        print(f"    {k:14s} {why}")

    print("\n## 기준 문서")
    print(f"  {doc.get('basis', '적혀 있지 않다')}")

    print("\n## 대조하지 못한 것")
    print(f"  {kr['limits']}")

    print(f"\n{'=' * 62}")
    if bad:
        for b in bad:
            print(f"  FAIL: {b}")
        return 1
    print(f"허가사항 인용문 {len(us['quotes']) + len(kr['quotes'])}개가 "
          f"전부 원문 안에 그대로 있다 (미국 {len(us['quotes'])} · 한국 {len(kr['quotes'])})")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
