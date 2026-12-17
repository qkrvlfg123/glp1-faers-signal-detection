"""허가사항 대조의 역방향 시험 — `verify_label.py` 가 실제로 잡는지 봅니다.

    python tests/selftest_label_mutations.py

**이 자리에 역방향이 없었던 이유.** `verify_label.py` 는 허가사항 원문(미국 SPL XML,
의약품안전나라 조항 XML)을 읽는데 그 원문은 저장소에 없습니다. 내 저작물이 아니고,
저장소는 **해시와 인용문만** 넣습니다. 원본이 없으면 검사는 종료코드 2 로 끝나므로,
그냥 돌리는 역방향 시험은 '원본 없음' 만 되풀이하고 아무것도 시험하지 못합니다.

**그래서 원문을 합성합니다.** 저장된 JSON 의 인용문·표·낱말 횟수로 **그 JSON 을 만족하는
가짜 원문**을 임시 폴더에 만들고, JSON 의 해시를 그 가짜 원문의 해시로 바꿉니다. 그러면
검사가 끝까지 돌아갑니다. 거기서부터 한쪽을 어긋나게 만들어 잡는지 봅니다.

**합성 원문이 증명하지 못하는 것** 저장된 인용문이 **진짜** 허가사항과 같은지는 여기서
확인되지 않습니다. 그것은 원문을 손에 들고 `verify_label.py` 를 돌려야 하고, CI 가 하지
못한다는 사실은 `check_ci_coverage.py` 가 따로 지킵니다. 여기서 보는 것은 **검사가 어긋남을
잡는 능력**입니다. 둘은 다른 질문입니다.
"""
from __future__ import annotations

import hashlib
import json
import re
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
SRC_JSON = ROOT / "data" / "sources" / "wegovy_label.json"
REL_JSON = "data/sources/wegovy_label.json"


def wrap(parts: list[str]) -> str:
    body = "".join(f"<p>{t}</p>" for t in parts)
    return '<?xml version="1.0" encoding="utf-8"?><doc>' + body + "</doc>"


def us_parts(d: dict) -> list[str]:
    """미국 쪽 검사가 요구하는 글을 전부 담는다."""
    us = d["us"]
    parts = [q["quote"] for q in us["quotes"].values()]
    parts += [f"{r['weeks']} {r['dose']}" for r in us["table1_escalation"]]
    parts += [f"{r['term']} {r['placebo_pct']} {r['dose_2_4mg_pct']} "
              f"{r['dose_7_2mg_pct']}" for r in us.get("table_ar_hair_loss", [])]
    parts.append(f"Revised: {us['revised']}")
    # 낱말 횟수를 맞춥니다. 인용문 안에 이미 들어 있는 만큼을 빼고 채웁니다
    have = " ".join(parts).lower()
    for term, want in us["term_counts"].items():
        need = want - have.count(term)
        if need > 0:
            parts.append(" ".join([term] * need))
    return parts


def kr_files(d: dict) -> dict[str, list[str]]:
    """한국 쪽은 파일마다 그 파일이 요구하는 글만 담는다."""
    kr = d["kr"]
    by: dict[str, list[str]] = {}
    for q in kr["quotes"].values():
        by.setdefault(q["file"], []).append(q["quote"])
    by.setdefault("UD", []).extend(
        f"{r['weeks']} {r['dose']}" for r in kr["table2_escalation"])
    nb = by.setdefault("NB", [])
    nb.extend(kr.get("ae_terms", []))
    if kr.get("table_teen_header"):
        nb.append(kr["table_teen_header"])
    nb.extend(f"{r['term']} {r['drug_pct']} {r['placebo_pct']}"
              for r in kr.get("table_teen", []))
    return by


def build(tmp: Path) -> tuple[Path, Path, Path]:
    """합성 원문과, 그것에 맞춘 JSON 을 담은 작업 폴더를 만든다."""
    d = json.loads(SRC_JSON.read_text(encoding="utf-8"))
    us_xml = tmp / "us_spl.xml"
    us_xml.write_text(wrap(us_parts(d)), encoding="utf-8", newline="\n")
    kr_dir = tmp / "kr"
    kr_dir.mkdir()
    by = kr_files(d)
    for f in d["kr"]["source_files"]:
        stem = f["name"].split(".")[0]
        (kr_dir / f["name"]).write_text(wrap(by.get(stem, ["(없음)"])),
                                        encoding="utf-8", newline="\n")
    work = tmp / "repo"
    shutil.copytree(ROOT / "src", work / "src",
                    ignore=shutil.ignore_patterns("__pycache__"))
    (work / "data" / "sources").mkdir(parents=True)
    d["us"]["source_sha256"] = hashlib.sha256(us_xml.read_bytes()).hexdigest()
    d["us"]["source_bytes"] = us_xml.stat().st_size
    for f in d["kr"]["source_files"]:
        p = kr_dir / f["name"]
        f["sha256"] = hashlib.sha256(p.read_bytes()).hexdigest()
        if "bytes" in f:
            f["bytes"] = p.stat().st_size
    write_json(work, d)
    return work, us_xml, kr_dir


def write_json(work: Path, d: dict) -> None:
    (work / REL_JSON).write_text(
        json.dumps(d, ensure_ascii=False, indent=1, sort_keys=True) + "\n",
        encoding="utf-8", newline="\n")


def read_json(work: Path) -> dict:
    return json.loads((work / REL_JSON).read_text(encoding="utf-8"))


# ------------------------------------------------------------------ 변이

def l_quote_not_in_source(tmp, work, us_xml, kr_dir):
    """저장한 미국 인용문을 원문에 없는 글로 바꾼 꼴."""
    d = read_json(work)
    k = sorted(d["us"]["quotes"])[0]
    d["us"]["quotes"][k]["quote"] = "this sentence is not in the label at all"
    write_json(work, d)


def l_kr_quote_not_in_source(tmp, work, us_xml, kr_dir):
    """저장한 한국 인용문을 원문에 없는 글로 바꾼 꼴."""
    d = read_json(work)
    k = sorted(d["kr"]["quotes"])[0]
    d["kr"]["quotes"][k]["quote"] = "원문에 없는 문장이다"
    write_json(work, d)


def l_sha_mismatch(tmp, work, us_xml, kr_dir):
    """해시가 다른 꼴. 다른 판으로 대조하면 아래 비교가 뜻이 없다."""
    d = read_json(work)
    d["us"]["source_sha256"] = "0" * 64
    write_json(work, d)


def l_kr_sha_mismatch(tmp, work, us_xml, kr_dir):
    """한국 원문 해시가 다른 꼴."""
    d = read_json(work)
    d["kr"]["source_files"][0]["sha256"] = "0" * 64
    write_json(work, d)


def l_escalation_dose_changed(tmp, work, us_xml, kr_dir):
    """증량 표의 용량만 고친 꼴. 주차와 용량의 짝이 깨진다."""
    d = read_json(work)
    d["us"]["table1_escalation"][0]["dose"] = "0.75 mg"
    write_json(work, d)


def l_hair_loss_pct_changed(tmp, work, us_xml, kr_dir):
    """탈모 표의 백분율을 고친 꼴 — 용량-반응 주장의 근거다."""
    d = read_json(work)
    rows = d["us"].get("table_ar_hair_loss")
    assert rows, "탈모 표가 없다"
    rows[0]["dose_7_2mg_pct"] = 99
    write_json(work, d)


def l_absent_term_actually_present(tmp, work, us_xml, kr_dir):
    """'기재 없음' 이라고 적어 둔 낱말을 원문에 넣은 꼴.

    이것이 가장 중요한 변입니다. 탈모 판정을 한 번 뒤집은 바로 그 꼴입니다 —
    없다고 적어 두었는데 실제로는 있었습니다.
    """
    d = read_json(work)
    term = d["us"]["absent_terms"][0]
    s = us_xml.read_text(encoding="utf-8")
    us_xml.write_text(s.replace("</doc>", f"<p>{term}</p></doc>"),
                      encoding="utf-8", newline="\n")
    d["us"]["source_sha256"] = hashlib.sha256(us_xml.read_bytes()).hexdigest()
    write_json(work, d)


def l_term_count_changed(tmp, work, us_xml, kr_dir):
    """낱말 횟수를 고친 꼴. '전부 딴 뜻이다' 라는 말의 근거가 흔들린다."""
    d = read_json(work)
    term = sorted(d["us"]["term_counts"])[0]
    d["us"]["term_counts"][term] += 1
    write_json(work, d)


def l_revised_date_changed(tmp, work, us_xml, kr_dir):
    """개정일을 고친 꼴. 어느 판을 읽었는지가 달라진다."""
    d = read_json(work)
    d["us"]["revised"] = "1/1999"
    write_json(work, d)


def l_ae_term_not_listed(tmp, work, us_xml, kr_dir):
    """한국 이상반응 항에 등재됐다고 적어 둔 용어를 원문에서 뺀 꼴."""
    d = read_json(work)
    # 인용문 안에도 든 용어를 고르면, 지워도 인용문 쪽에 남아 통과합니다.
    # 실제로 '모발 손실' 로 썼다가 놓쳤습니다. 그 파일에서 단독으로만 쓰인 용어를 고른다
    kr = d["kr"]
    pool = " ".join(q["quote"] for q in kr["quotes"].values()
                    if q["file"] == "NB")
    pool += " " + (kr.get("table_teen_header") or "")
    pool += " " + " ".join(f"{r['term']} {r['drug_pct']} {r['placebo_pct']}"
                           for r in kr.get("table_teen", []))
    terms = [t for t in kr.get("ae_terms", []) if t not in pool]
    assert terms, "단독으로 쓰인 이상반응 용어가 없다"
    p = kr_dir / "NB.xml"
    s = p.read_text(encoding="utf-8")
    assert s.count(f"<p>{terms[0]}</p>") == 1, terms[0]
    p.write_text(s.replace(f"<p>{terms[0]}</p>", ""), encoding="utf-8", newline="\n")
    for f in d["kr"]["source_files"]:
        if f["name"] == "NB.xml":
            f["sha256"] = hashlib.sha256(p.read_bytes()).hexdigest()
    write_json(work, d)


def l_teen_row_changed(tmp, work, us_xml, kr_dir):
    """청소년 시험 표의 수를 고친 꼴."""
    d = read_json(work)
    teen = d["kr"].get("table_teen", [])
    assert teen, "청소년 표가 없다"
    teen[0]["drug_pct"] = 77
    write_json(work, d)


def l_kr_source_file_missing(tmp, work, us_xml, kr_dir):
    """한국 원문 파일 하나가 없는 꼴."""
    d = read_json(work)
    (kr_dir / d["kr"]["source_files"][0]["name"]).unlink()


def l_untouched(tmp, work, us_xml, kr_dir):
    """손대지 않는다. 합성 원문만으로 통과해야 한다."""
    return


CASES = [
    ("손대지 않음 (잡으면 안 된다)", l_untouched, False),
    ("미국 인용문이 원문에 없음", l_quote_not_in_source, True),
    ("한국 인용문이 원문에 없음", l_kr_quote_not_in_source, True),
    ("미국 원문 해시가 다름", l_sha_mismatch, True),
    ("한국 원문 해시가 다름", l_kr_sha_mismatch, True),
    ("증량 표의 용량을 고침", l_escalation_dose_changed, True),
    ("탈모 표의 백분율을 고침", l_hair_loss_pct_changed, True),
    ("'기재 없음' 낱말이 실제로는 있음", l_absent_term_actually_present, True),
    ("낱말 횟수를 고침", l_term_count_changed, True),
    ("개정일을 고침", l_revised_date_changed, True),
    ("이상반응 등재 용어가 원문에 없음", l_ae_term_not_listed, True),
    ("청소년 시험 표의 수를 고침", l_teen_row_changed, True),
    ("한국 원문 파일이 없음", l_kr_source_file_missing, True),
]


def run(work: Path, us_xml: Path, kr_dir: Path):
    r = subprocess.run([sys.executable, "src/verify_label.py",
                        str(us_xml), str(kr_dir)],
                       cwd=work, capture_output=True, text=True,
                       encoding="utf-8", errors="replace")
    out = (r.stdout or "") + (r.stderr or "")
    return r.returncode, out


def main() -> int:
    print("## 허가사항 대조의 역방향 시험")
    print(f"   {len(CASES)}가지. 원문이 저장소에 없으므로 **합성 원문**으로 돌린다.")
    print()
    ok = 0
    with tempfile.TemporaryDirectory() as td:
        base = Path(td) / "base"
        base.mkdir()
        work0, us0, kr0 = build(base)
        code, out = run(work0, us0, kr0)
        if code != 0:
            print("[실패] 합성 원문만으로 통과하지 못한다. 합성이 모자라다.")
            # 걸러서 비면 아무것도 말하지 않습니다. 걸러진 줄이 없으면 통째로 보여 줍니다
            picked = [l for l in out.splitlines()
                      if "FAIL" in l or "Error" in l]
            print((chr(10).join(picked) if picked else out)[-2000:])
            return 1
        print("   합성 원문: 통과 (인용문 30개 · 표 · 낱말 횟수 · 개정일)")
        print()

        for i, (name, fn, want) in enumerate(CASES, 1):
            cdir = Path(td) / f"case{i}"
            cdir.mkdir()
            work, us_xml, kr_dir = build(cdir)
            try:
                fn(cdir, work, us_xml, kr_dir)
            except AssertionError as e:
                print(f"  {i:>3}. [준비실패] {name} — {e}")
                shutil.rmtree(cdir, ignore_errors=True)
                continue
            code, out = run(work, us_xml, kr_dir)
            got = code != 0
            hit = got == want
            ok += hit
            print(f"  {i:>3}. [{'맞음' if hit else '틀림'}] {name} — "
                  f"{'잡힘' if got else '지나감'}")
            if got and not want:
                for line in out.splitlines():
                    if "FAIL" in line:
                        print(f"        {line.strip()}")
                        break
            shutil.rmtree(cdir, ignore_errors=True)

    print()
    print(f"맞음 {ok} / {len(CASES)}")
    print()
    print("이 시험이 덮지 않는 범위:")
    print("  - 저장된 인용문이 **진짜** 허가사항과 같은지 (원문을 손에 들고 돌려야 한다)")
    print("  - XML 에서 글을 뽑는 규칙이 맞는지 (build_label_source 의 몫이다)")
    print("  - 한국 허가사항의 개정일 (조항 XML 에 없다)")
    return 0 if ok == len(CASES) else 1


if __name__ == "__main__":
    raise SystemExit(main())
