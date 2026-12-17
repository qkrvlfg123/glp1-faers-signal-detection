"""실행 파일에서 뽑은 출처 파일과, 문서·그림이 같은 말을 하는지 대조합니다.

    python src/verify_gameflow.py        # -I 를 붙이지 않습니다

규칙은 [SPEC_게임.md](../SPEC_게임.md) 에 있습니다. 세 자리를 맞춥니다.

    data/sources/wegorush_flow.json   기계가 실행 파일에서 뽑은 값 (가장 센 쪽)
    data/sources/wegovy_label.json    허가사항에서 뽑은 판정 근거
    data/sources/avoidance_refs.json  방해물 6종이 기대는 문헌과 그 방향
    src/make_figure_gameflow.py       순서도의 노드·간선·글
    docs/게임내용.md                   1.2 전이 표 · 1.3 상수 표 · 2.1 퀴즈 표

실행 파일도 네트워크도 필요 없습니다. 출처 파일이 커밋되어 있어 CI 에서 매번 돕니다.
그림 스크립트는 글자로 읽지 않고 **불러와서 `nodes` 와 `EDGES` 를 그대로 봅니다.**
matplotlib 이 없으면 그림 쪽 대조 13개를 건너뛰고 나머지를 봅니다. 그때는 종료코드 2 로
**실패 처리한다** - 건너뛴 대조는 없는 것과 같아서입니다. `-I` 로 돌리면 사용자
site-packages 가 빠져 바로 그 일이 일어납니다(docs/트러블슈팅.md 23번).

종료코드 0 = 전부 일치, 1 = 불일치, 2 = 그림 쪽을 보지 못함.
"""
from __future__ import annotations

import csv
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

from docsec import sec                                   # noqa: E402
import config as C                                      # noqa: E402
sys.path.insert(0, str(ROOT / "src"))

SRC = ROOT / "data" / "sources" / "wegorush_flow.json"
LABEL = ROOT / "data" / "sources" / "wegovy_label.json"
AVOID = ROOT / "data" / "sources" / "avoidance_refs.json"

# check_label 이 읽은 허가사항 인용문 이름. 방해물 표도 이 이름을 쓸 수 있습니다
# (카페인이 경구제 복용법 조항을 가리킵니다).
LABEL_IDS: set = set()
DOC = ROOT / "docs" / "게임내용.md"

# 찾을 글 조각의 틀입니다. {v} 에는 **출처 파일의 값**이 들어갑니다.
#
# 숫자를 틀 안에 글자로 적어 두면 안 됩니다. 그러면 출처 값이 바뀌어도 조각은 그대로
# 맞아 통과합니다 - 대조하는 척만 하는 것입니다. 실제로 그랬고, 역방향 시험 1번이
# 잡아냈습니다 (docs/트러블슈팅.md 22번). 기대값은 늘 출처에서 파생합니다.

# 그림 글에 그 상수가 적혀 있어야 합니다.
FIG_SHOWS = {
    "obstacle_spawn_interval": "{v}프레임마다",
    "obstacle_speed_step": "+{v}",
    "invincible_duration": "{v}ms",
    "quiz_interval": "quiz_timer >= {v}",
    "TOTAL_QUIZ_COUNT": "quiz_index < {v}",
    "SPECIAL_REQUIRED_CORRECT": "맞힌 문항 >= {v}",
    "lives": "min({v}, 생명+1)",
}
# 1.3 절 표에 그 상수가 그 값으로 적혀 있어야 합니다.
DOC_CONST_ROW = {
    "lives": "`lives` | {v} ",
    "TOTAL_QUIZ_COUNT": "`TOTAL_QUIZ_COUNT` | {v} ",
    "SPECIAL_REQUIRED_CORRECT": "`SPECIAL_REQUIRED_CORRECT` | {v} ",
    "quiz_interval": "`quiz_interval` | {v} 프레임",
    "obstacle_spawn_interval": "`obstacle_spawn_interval` | {v} 프레임",
    "obstacle_speed": "`obstacle_speed` | {v}에서 시작",
    "obstacle_speed_step": "매 프레임 +{v}",
    "invincible_duration": "`invincible_duration` | {v} ms",
    "FPS": "`FPS` | {v} ",
    "START_SCREEN_FPS": "`START_SCREEN_FPS` | {v} ",
}


def frag(tmpl: str, src: dict, name: str):
    """틀에 출처 값을 넣어 찾을 조각을 만든다."""
    val = src["constants"][name]["value"]
    return tmpl.replace("{v}", str(val)), val

ok = 0
bad: list[str] = []


def check(name: str, passed: bool, detail: str = "") -> None:
    global ok
    if passed:
        ok += 1
        print(f"  [일치] {name}")
    else:
        bad.append(f"{name} — {detail}")
        print(f"  [불일치] {name}\n           {detail}")


# ---------------------------------------------------------------- 출처 파일
def load_source() -> dict:
    return json.loads(SRC.read_text(encoding="utf-8"))


def check_source(src: dict) -> None:
    print("\n## 출처 파일 자체")
    check("생성 스크립트가 적혀 있다",
          src.get("built_by") == "src/build_gameflow_source.py", str(src.get("built_by")))
    sha = src.get("source_exe", {}).get("sha256", "")
    check("실행 파일 sha256 이 있다", len(sha) == 64 and sha.strip(sha[0] * 64) != "", sha[:16])
    need = set(DOC_CONST_ROW)
    check(f"상수 {len(need)}개가 다 있다", need <= set(src["constants"]),
          f"없는 것 {sorted(need - set(src['constants']))}")
    check("퀴즈가 6문항이다", len(src["quiz"]) == 6, f"{len(src['quiz'])}문항")
    check("퀴즈 정답이 O 와 X 뿐이다",
          {q["answer"] for q in src["quiz"]} <= {"O", "X"},
          str(sorted({q["answer"] for q in src["quiz"]})))
    check("state 대입마다 근거 줄 번호가 있다",
          all(isinstance(a.get("src_line"), int) and a["src_line"] > 0
              for a in src["state_assignments"]), "줄 번호가 빠진 항목이 있다")


# ------------------------------------------------------------------- 그림
def load_figure():
    import make_figure_gameflow as fig
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    f, ax = plt.subplots()
    fig.build(ax)          # EDGES 를 채운다
    plt.close(f)
    return fig


def out_edges(fig, key):
    return [e for e in fig.EDGES if e["from"] == key]


def state_paths(fig) -> set[tuple[str, str]]:
    """상태 노드에서 출발해 분기·처리를 지나 다음 상태에 닿는 쌍을 모은다."""
    states = set(fig.STATE_OF)
    pairs: set[tuple[str, str]] = set()
    for s0 in states:
        stack = [e["to"] for e in out_edges(fig, s0)]
        seen = set()
        while stack:
            cur = stack.pop()
            if cur in seen:
                continue
            seen.add(cur)
            if cur in states:
                pairs.add((fig.STATE_OF[s0], fig.STATE_OF[cur]))
            else:
                stack += [e["to"] for e in out_edges(fig, cur)]
    return {(a, b) for a, b in pairs if a != b}      # 제자리는 양쪽에서 뺀다 (SPEC 3.3)


def check_figure(fig, src: dict) -> set[tuple[str, str]]:
    print("\n## 그림 ↔ 출처 파일")
    fig_states = {fig.STATE_OF[k] for k in fig.STATE_OF}
    check("그림의 상태 이름이 실행 파일의 상태와 같다",
          fig_states == set(src["states"]),
          f"그림만 {sorted(fig_states - set(src['states']))} / "
          f"실행 파일만 {sorted(set(src['states']) - fig_states)}")
    check("상태 노드가 모두 그림에 있다",
          set(fig.STATE_OF) <= set(fig.nodes),
          f"없는 노드 {sorted(set(fig.STATE_OF) - set(fig.nodes))}")

    text = " ".join(n["text"] for n in fig.nodes.values())
    for name, tmpl in sorted(FIG_SHOWS.items()):
        want, val = frag(tmpl, src, name)
        check(f"그림에 {name} = {val} 이 적혀 있다", want in text, f"'{want}' 를 찾지 못했다")

    print("\n## 그림 구조")
    decides = [k for k, n in fig.nodes.items() if n["kind"] == "decide"]
    wrong = []
    for k in decides:
        labels = sorted(e["label"] for e in out_edges(fig, k))
        if labels != ["N", "Y"]:
            wrong.append(f"{k}:{labels}")
    check(f"분기 {len(decides)}개가 모두 Y 와 N 을 하나씩 낸다", not wrong, " ".join(wrong))

    reach, stack = {"START"}, ["START"]
    while stack:
        for e in out_edges(fig, stack.pop()):
            if e["to"] not in reach:
                reach.add(e["to"])
                stack.append(e["to"])
    check(f"노드 {len(fig.nodes)}개가 모두 start 에서 닿는다",
          reach == set(fig.nodes), f"닿지 않는 노드 {sorted(set(fig.nodes) - reach)}")

    pairs = state_paths(fig)
    check("그림의 상태 전이가 실행 파일에 있는 상태만 쓴다",
          {s for p in pairs for s in p} <= set(src["states"]),
          str(sorted({s for p in pairs for s in p} - set(src["states"]))))
    return pairs


# ------------------------------------------------------------------- 문서
def doc_transitions(text: str) -> set[tuple[str, str]]:
    """1.2 절 표에서 (현재 상태, 가는 상태) 를 읽는다. 규칙은 SPEC_게임.md 3.2 다."""
    block = text.split("### 1.2 상태 전이 표", 1)[1].split("### 1.3", 1)[0]
    pairs = set()
    for line in block.split("\n"):
        if not line.startswith("|"):
            continue
        cells = [c.strip() for c in line.strip("|").split("|")]
        if len(cells) < 4:
            continue
        m = re.match(r"`([a-z_][a-z_0-9]*)`", cells[0])      # story2 처럼 숫자가 붙는다
        if not m:
            continue
        here = m.group(1)
        for cell in cells[2:4]:
            for t in re.findall(r"→\s*`([a-z_][a-z_0-9]*)`", cell):
                if t != here:
                    pairs.add((here, t))
    return pairs


def check_doc(src: dict, fig_pairs: set[tuple[str, str]] | None) -> None:
    text = DOC.read_text(encoding="utf-8")
    print("\n## 문서 ↔ 출처 파일")
    for name, tmpl in sorted(DOC_CONST_ROW.items()):
        want, val = frag(tmpl, src, name)
        check(f"1.3 표의 {name} 이 {val} 로 적혀 있다", want in text, f"'{want}' 를 찾지 못했다")

    quiz_block = text.split("### 2.1 퀴즈 6문항", 1)[1].split("### 2.2", 1)[0]
    shown = re.findall(r"^\|\s*(\d)\s*\|.*?\|\s*\*{0,2}([OX])\*{0,2}\s*\|",
                       quiz_block, re.M)
    want = [(str(q["index"]), q["answer"]) for q in src["quiz"]]
    check(f"2.1 표의 정답 {len(want)}개가 실행 파일과 같다", shown == want,
          f"문서 {shown} / 실행 파일 {want}")

    print("\n## 문서 ↔ 그림")
    doc_pairs = doc_transitions(text)
    check("1.2 표의 전이가 실행 파일에 있는 상태만 쓴다",
          {s for p in doc_pairs for s in p} <= set(src["states"]),
          str(sorted({s for p in doc_pairs for s in p} - set(src["states"]))))
    if fig_pairs is None:
        print("  [건너뜀] matplotlib 이 없어 그림과의 전이 대조는 하지 못했다")
        return
    check(f"1.2 표의 전이 {len(doc_pairs)}개가 그림과 같다", doc_pairs == fig_pairs,
          f"표에만 {sorted(doc_pairs - fig_pairs)} / 그림에만 {sorted(fig_pairs - doc_pairs)}")


def check_label(text: str) -> None:
    """2.1 절 표가 대는 근거가 허가사항 출처 파일에 실제로 있는지 봅니다.

    산문으로만 적어 두면 어느 조항인지 따라갈 수 없고, 실제로 한 건이 틀려 있었습니다(D33).
    그래서 표에 근거 이름을 적게 하고, 그 이름이 출처 파일에 있는지를 여기서 봅니다.
    """
    print("\n## 문항 판정 ↔ 허가사항 출처")
    if not LABEL.is_file():
        check("허가사항 출처 파일이 있다", False, str(LABEL.relative_to(ROOT)))
        return
    lab = json.loads(LABEL.read_text(encoding="utf-8"))
    known = ({f"us:{k}" for k in lab["us"]["quotes"]}
             | {f"kr:{k}" for k in lab["kr"]["quotes"]})
    LABEL_IDS.update(known)
    check(f"허가사항 인용문 {len(known)}개에 조항과 받치는 내용이 적혀 있다",
          all(v.get("section") and v.get("supports") for v in lab["us"]["quotes"].values())
          and all(v.get("supports") for v in lab["kr"]["quotes"].values()), "빠진 항목이 있다")
    check("미국 쪽 원문 sha256 과 판 번호가 있다",
          len(lab["us"].get("source_sha256", "")) == 64
          and lab["us"].get("spl_version") and lab["us"].get("revised"),
          "없거나 길이가 다르다")
    check("앞서 쓴 판과 달라진 자리가 기록되어 있다",
          bool(lab["us"].get("prior_version", {}).get("changed")), "기록이 없다")
    check("한국 쪽도 원문 파일 해시가 있다",
          lab["kr"].get("read_by") == "machine"
          and len(lab["kr"].get("source_files", [])) == len(lab["kr"].get("urls", {}))
          and len(lab["kr"].get("source_files", [])) >= 3
          and all(len(f.get("sha256", "")) == 64 and f.get("url")
                  for f in lab["kr"]["source_files"]), "해시나 받는 자리가 없다")
    check("두 나라 모두 어느 조항의 문장인지 적혀 있다",
          all(v.get("section") for v in lab["kr"]["quotes"].values()), "빠진 항목이 있다")

    cmap = lab["claim_map"]
    check(f"근거 이름 {sum(len(v) for v in cmap.values())}개가 모두 인용문에 있다",
          all(i in known for v in cmap.values() for i in v),
          str(sorted({i for v in cmap.values() for i in v} - known)))

    block = text.split("### 2.1 퀴즈 6문항", 1)[1].split("### 2.2", 1)[0]
    rows = {}
    for line in block.split("\n"):
        m = re.match(r"\|\s*(\d)\s*\|", line)
        if not m:
            continue
        cells = [c.strip() for c in line.strip("|").split("|")]
        if len(cells) < 5:
            continue
        rows[f"quiz{m.group(1)}"] = set(re.findall(r"`((?:us|kr):[a-z_0-9]+)`", cells[4]))
    check(f"2.1 표가 문항 {len(cmap)}개에 근거를 달았다", set(rows) == set(cmap),
          f"표에만 {sorted(set(rows) - set(cmap))} / 연결표에만 {sorted(set(cmap) - set(rows))}")
    wrong = {k: (sorted(v), sorted(cmap.get(k, [])))
             for k, v in rows.items() if v != set(cmap.get(k, []))}
    check("문항마다 단 근거가 연결표와 같다", not wrong, str(wrong))


def check_derived(text: str) -> None:
    """파생 사슬: 기전과 그 근거가 붙어 있는지, 문서가 같은 말을 하는지."""
    src = json.loads((ROOT / "data" / "sources" / "derived_harms.json")
                     .read_text(encoding="utf-8"))
    chains = src["chains"]
    refs = src["refs"]
    print("\n## 파생 사슬 ↔ 기전")
    check(f"사슬 {len(chains)}개에 기전이 적혀 있다",
          all(c.get("mechanism") for c in chains.values()),
          str([k for k, c in chains.items() if not c.get("mechanism")]))
    # 기전만 적어 두고 근거를 안 달면 그럴듯한 설명이 근거처럼 읽힙니다.
    # 문헌 기반 사슬에는 기전 근거가 있어야 합니다.
    no_ref = [k for k, c in chains.items()
              if not c.get("mechanism_refs") and not c.get("label_quotes")]
    check("기전에 문헌이나 조항이 달려 있다", not no_ref, str(no_ref))
    bad_ref = {k: [r for r in c.get("mechanism_refs", []) if r not in refs]
               for k, c in chains.items()}
    bad_ref = {k: v for k, v in bad_ref.items() if v}
    check("기전이 가리키는 문헌 이름이 모두 출처에 있다", not bad_ref, str(bad_ref))
    check(f"문헌 {len(refs)}편이 모두 DOI·PMID·PMCID·URL 중 하나로 찾아갈 수 있다",
          all(any(r.get(k) for k in ("doi", "pmid", "pmcid", "url"))
              for r in refs.values()),
          str([k for k, r in refs.items()
               if not any(r.get(x) for x in ("doi", "pmid", "pmcid", "url"))]))
    check(f"문헌 {len(refs)}편에 방향과 한계가 적혀 있다",
          all(r.get("bearing") and r.get("limits") for r in refs.values()),
          str([k for k, r in refs.items() if not (r.get("bearing") and r.get("limits"))]))
    # 2.7 표가 사슬을 다 담는지. 표를 안 고치면 조용히 어긋납니다.
    for key, ch in chains.items():
        arrow = " → ".join(ch["chain"])
        flat = re.sub(r"\s+", "", text)
        check(f"2.7 표에 '{arrow[:26]}' 가 있다",
              re.sub(r"\s+", "", arrow) in flat, "표에 없다")
    lab = json.loads((ROOT / "data" / "sources" / "wegovy_label.json")
                     .read_text(encoding="utf-8"))
    bare = set(lab["us"]["quotes"]) | set(lab["kr"]["quotes"])
    ids = {q for c in chains.values() for q in c.get("label_quotes", [])}
    ids |= {q for c in chains.values() for q in c.get("us_also", [])}
    check(f"사슬이 가리키는 조항 {len(ids)}개가 모두 인용문에 있다",
          ids <= bare, str(sorted(ids - bare)))


def check_comparison(text: str) -> None:
    """네 약물 비교. **출처 파일의 계산 결과를 믿지 않고 signals.csv 에서 다시 셉니다.**
    출처 파일에 적힌 수를 그대로 읽어 대조하면 같은 수를 두 번 보는 것뿐입니다."""
    doc = json.loads((ROOT / "data" / "sources" / "drug_comparison.json")
                     .read_text(encoding="utf-8"))
    drugs = {d["key"]: d for d in doc["drugs"]}
    expected = doc["prediction"]["expected_order"]

    with (ROOT / "results" / "signals.csv").open(encoding="utf-8", newline="") as fh:
        sig = list(csv.DictReader(fh))

    # 1. 탈모 순위가 감량 폭 순서와 같은지 — 세 분석 모두에서
    off = []
    for an in ("primary", "recent", "nonglp1_background"):
        per = {r["drug"]: float(r["ror"]) for r in sig
               if r["analysis"] == an and r["outcome"] == "alopecia"}
        if sorted(per, key=lambda k: -per[k]) != expected:
            off.append(an)
    print("\n## 네 약물 비교")
    check("탈모 순위가 감량 폭 순서와 같다 (세 분석 모두)", not off, str(off))

    # 2. 반대 방향 — 신약 효과라면 모든 결과에서 높아야 합니다
    ror = {}
    for r in sig:
        if r["analysis"] == "primary":
            ror.setdefault(r["outcome"], {})[r["drug"]] = float(r["ror"])
    higher = sorted(o for o, v in ror.items()
                    if v.get("tirzepatide", 0) > v.get("semaglutide", 0))
    check("터제파타이드가 더 높은 결과는 탈모 하나뿐이다", higher == ["alopecia"],
          f"{len(higher)}개: {higher}")

    # 3. 겹치는 인접 쌍을 숨기지 않는지. 단조 순위를 '전부 구별됨' 으로 읽히게 하면 안 됩니다
    ci = {r["drug"]: (float(r["ror_lower"]), float(r["ror_upper"])) for r in sig
          if r["analysis"] == "primary" and r["outcome"] == "alopecia"}
    overlap = [f"{a}~{b}" for a, b in zip(expected, expected[1:])
               if not (ci[a][0] > ci[b][1] or ci[b][0] > ci[a][1])]
    check("겹치는 인접 쌍이 한계에 적혀 있다",
          not overlap or any("신뢰구간이 겹친다" in L for L in doc["limits"]),
          f"겹침 {overlap} 인데 한계에 없다")
    check("문서가 인접 쌍 2/3 만 분리된다고 적는다",
          "2/3" in text or "두 개만 분리" in text or "둘만 분리" in text, "그런 말이 없다")

    # 4. 터제파타이드를 GLP-1 단독으로 적으면 틀립니다
    tz = drugs["tirzepatide"]
    check("터제파타이드가 GIP/GLP-1 이중작용제로 적혀 있다",
          "이중작용제" in tz["pharm_class"] and "GIP" in tz["pharm_class"], "분류가 다르다")
    check("문서도 터제파타이드를 이중작용제로 적는다",
          "이중작용제" in text, "문서에 그 말이 없다")

    # 5. 수치마다 출처가 달려 있는지
    thin = [k for k, d in drugs.items() if not (d.get("citation") and d.get("doi"))]
    check("네 약물의 감량 폭에 서지와 DOI 가 있다", not thin, str(thin))
    hh = doc["head_to_head"]
    check("머리맞댄 시험에 서지·DOI·한계가 있다",
          all(hh.get(k) for k in ("citation", "doi", "quote", "limits")), "빠진 항목이 있다")
    check("머리맞댄 시험의 공개표지·후원 한계를 적는다",
          "공개표지" in hh["limits"] and "후원" in hh["limits"], "그 말이 없다")

    # 6. 비만 적응증이 없는 약을 있는 것처럼 두지 않는지
    check("둘라글루타이드에 비만 적응증이 없다고 적혀 있다",
          drugs["dulaglutide"]["obesity_indication"] is False
          and "비만 적응증이 없다" in drugs["dulaglutide"]["limits"], "그 말이 없다")

    # 7. ROR 을 약물 간 크기 비교로 쓰지 않는다고 적는지
    check("ROR 이 약물 간 크기 비교용이 아니라고 적는다",
          any("크기 비교용 지표가 아니다" in L for L in doc["limits"]), "그 말이 없다")

    # 8. 그림이 있는지
    for fig in ("fig11_alopecia_by_drug.png", "fig12_tirzepatide_vs_sema.png"):
        check(f"그림 {fig} 가 있다", (ROOT / "figures" / fig).exists(), "없다")

    # 전개도와 보고 추이. 보고 수는 counts.json 에서 다시 읽습니다
    counts = json.loads((ROOT / "results" / "counts.json").read_text(encoding="utf-8"))
    pri = counts["analyses"]["primary"]["counts"]
    rec = counts["analyses"]["recent"]["counts"]
    # 전개도와 보고 추이는 docs/이야기.md 에 적습니다. text(게임내용.md) 가 아닙니다
    story = (ROOT / "docs" / "이야기.md").read_text(encoding="utf-8")
    four = ("semaglutide", "tirzepatide", "liraglutide", "dulaglutide")
    check("보고가 가장 많은 약은 터제파타이드입니다",
          max(four, key=lambda k: pri[f"D:{k}"]) == "tirzepatide",
          "가장 많은 약이 다르다")
    tz_share = rec["D:tirzepatide"] / pri["D:tirzepatide"]
    check("터제파타이드 보고는 90% 넘게 2023년 이후다", tz_share > 0.90, f"{tz_share:.0%}")
    # 문서가 옮겨 적은 보고 수가 계산 결과와 같아야 합니다
    for key, ko in (("tirzepatide", "181,060"), ("semaglutide", "111,027")):
        check(f"문서의 {key} 보고 수가 counts.json 과 같다",
              f"{pri[f'D:{key}']:,}" == ko and ko in story,
              f"counts.json 은 {pri[f'D:{key}']:,}")
    # 보고 수를 사용량으로 읽으면 안 됩니다. 그 말이 문서에 있어야 합니다
    check("문서가 '보고 수는 사용량이 아니다' 를 적는다",
          "보고 수는 사용량이 아닙니다" in story, "그런 말이 없다")
    # 팀이 함께 만든 것과 혼자 이어서 한 것을 가릅니다
    check("문서가 팀 과제와 그 뒤를 가른다", "혼자 이어서" in story, "그 말이 없다")
    for fig in ("fig13_project_arc.png", "fig14_reporting_shift.png"):
        check(f"그림 {fig} 가 있다", (ROOT / "figures" / fig).exists(), "없다")



def check_prescribing(text: str) -> None:
    """허가 범위 밖 처방: '없다' 는 기록이 기록으로 남아 있는지."""
    src = json.loads((ROOT / "data" / "sources" / "prescribing_reality.json")
                     .read_text(encoding="utf-8"))
    items = src["items"]
    absent = {k: v for k, v in items.items() if v["kind"] == "absent"}
    print("\n## 허가 범위 밖 처방")
    check(f"항목 {len(items)}개에 자료의 급이 적혀 있다",
          all(v["kind"] in ("primary", "secondary", "absent") for v in items.values()),
          "급이 없다")
    # 찾지 못한 것을 '없다' 로만 적으면 안 찾은 것과 구별되지 않습니다.
    check(f"찾지 못한 항목 {len(absent)}건에 찾은 곳과 막힌 이유가 있다",
          all(v.get("searched") and v.get("why") for v in absent.values()),
          str([k for k, v in absent.items() if not (v.get("searched") and v.get("why"))]))
    check("1차·2차 자료에 방향과 한계가 있다",
          all(v.get("bearing") and v.get("limits")
              for v in items.values() if v["kind"] != "absent"), "빠진 것이 있다")
    # 1차 자료라고 적었으면 찾아갈 자리가 있어야 합니다. 2차 자료를 1차로 올려 적으면
    # 보도를 논문처럼 읽게 됩니다. 작성기에만 있던 검사라 역방향 시험이 한 번 놓쳤습니다.
    thin = [k for k, v in items.items() if v["kind"] == "primary"
            and not (v.get("citation") or v.get("urls"))]
    check("1차 자료에 찾아갈 자리(인용 서지 또는 주소)가 있다", not thin, str(thin))
    # 옮겨 적은 표는 산술로 확인합니다. 작성기에만 두면 출처 파일을 다시 만들 때까지
    # 아무것도 보지 않습니다. 앞서 한 번 그래서 역방향 시험이 놓쳤습니다.
    tb = items.get("kr_appetite_suppressant_bmi", {}).get("table", {})
    bands, n5 = tb.get("구간", []), tb.get("n")
    check("표 5-7 빈도 합이 n 과 같다",
          bool(bands) and sum(b["빈도"] for b in bands) == n5,
          f"{sum(b['빈도'] for b in bands) if bands else '표 없음'} != {n5}")
    check("표 5-7 비율이 빈도에서 나온다",
          bool(bands) and all(abs(round(b["빈도"] / n5 * 100, 1) - b["비율"]) <= 0.05
                              for b in bands), "비율이 빈도와 안 맞는다")
    u = [b for b in bands if b["구간"] in ("23 미만", "23 이상, 25 미만", "25 이상, 27 미만")]
    sh = round(sum(b["빈도"] for b in u) / n5 * 100, 1) if bands else None
    check("27 미만 세 구간을 더하면 68.9% 다", sh == 68.9, str(sh))
    check("가장 큰 구간은 BMI 23 미만이다",
          bool(bands) and max(bands, key=lambda b: b["빈도"])["구간"] == "23 미만",
          "최대 구간이 다르다")
    # 수는 맞지만 약이 다릅니다. 그 구별이 지워지면 68.9% 가 위고비의 수로 읽힙니다.
    lim = items.get("kr_appetite_suppressant_bmi", {}).get("limits", "")
    check("68.9% 의 한계가 '약이 다르다' 를 짚는다",
          "약이 다르다" in lim and "식욕억제제" in lim, "그 말이 없다")

    # 2차 자료는 원자료로 대조할 수 없습니다. 그러면 보도된 수끼리의 산술이라도 맞는지 봅니다.
    cnt = items.get("kr_prescription_volume", {}).get("counts", {})
    parts = sum(v for k, v in cnt.items() if k not in ("합계", "부작용 보고"))
    check("처방 건수의 내부 합이 보도된 총계와 같다",
          bool(cnt) and parts == cnt.get("합계"),
          f"{parts:,} != {cnt.get('합계')}")
    check("2차 자료가 2차라고 표시되어 있다",
          all(v.get("source") for v in items.values() if v["kind"] == "secondary"),
          "출처 표시가 없다")
    # 문서가 '모른다' 를 '모른다' 로 적는지. 수치를 지어내면 여기서 걸립니다.
    check("문서가 위고비의 BMI 27 미만 비율을 모른다고 적는다",
          "위고비의 같은 수는 여전히 공개 자료에 없습니다" in text, "그런 말이 없다")
    # 68.9% 는 쓸 수 있습니다. 단 **경구용 식욕억제제의 수로만** 쓸 수 있습니다. 그래서 그 수가
    # 나오는 자리마다 약 이름이 가까이 있어야 합니다. 없으면 위고비의 수로 읽힙니다.
    naked689 = [m.start() for m in re.finditer(r"68\.9", text)
                if "식욕억제제" not in text[max(0, m.start() - 700):m.start() + 700]]
    check("68.9% 는 늘 '식욕억제제' 와 같은 자리에 적힌다", not naked689,
          f"{len(naked689)}곳이 약 이름 없이 적혀 있다")
    # 확인하지 못한 값을 아예 숨기면 '찾아봤다' 는 기록이 사라집니다. 적되, 그 자리에
    # **확인하지 못했습니다**는 말이 같이 있어야 합니다. 근거처럼 굴러다니지 않게.
    # '위약 1%' 안의 '약 1%' 가 걸렸습니다. 앞 글자를 봅니다.
    naked = [m.start() for m in re.finditer(r"(?<!위)약 1%", text)
             if not any(w in text[m.start():m.start() + 140]
                        for w in ("확인하지 못했", "쓰지 않는다"))]
    check("확인하지 못한 '약 1%' 는 늘 그 말과 함께 적힌다", not naked,
          f"{len(naked)}곳이 수치만 적혀 있다")


def check_avoidance(text: str, label_ids: set, src: dict) -> None:
    """2.3 절 방해물 표가 대는 근거가 출처 파일에 있는지 봅니다.

    회피 요소 4종은 발표 자료가 블로그를 근거로 들었던 자리입니다. 블로그를 문헌으로 바꿔 달면서
    네 항목의 방향이 서로 다르다는 것이 드러났습니다. 기름진 음식은 받치고, 술은 방향이 반대고,
    담배는 받치지 못하고, 카페인은 주사제와 경구제가 갈립니다. 그 방향을 표와 파일에 같이
    적게 하고, 어긋나면 여기서 멈춥니다.
    """
    print("\n## 방해물 ↔ 문헌 출처")
    if not AVOID.is_file():
        check("방해물 출처 파일이 있다", False, str(AVOID.relative_to(ROOT)))
        return
    av = json.loads(AVOID.read_text(encoding="utf-8"))
    known = ({f"ref:{k}" for k in av["refs"]} | {f"code:{k}" for k in av["code"]} | label_ids)
    ok_bearing = {"supports", "opposite", "qualifies", "none"}

    check(f"문헌 {len(av['refs'])}개에 서지사항과 방향이 적혀 있다",
          all(r.get("citation") and r.get("says") and r.get("bearing") in ok_bearing
              for r in av["refs"].values()), "빠진 항목이 있다")
    check(f"문헌 {len(av['refs'])}개가 모두 DOI·PMID·URL 중 하나로 찾아갈 수 있다",
          all(any(r.get(k) for k in ("doi", "pmid", "pmcid", "url")) for r in av["refs"].values()),
          str([k for k, r in av["refs"].items()
               if not any(r.get(x) for x in ("doi", "pmid", "pmcid", "url"))]))
    check("사람이 읽었다고 적혀 있다",
          av.get("read_by") == "hand" and bool(av.get("limits")), "표시가 없다")

    obs = av["obstacles"]
    # 출처 파일끼리도 묶습니다. 방해물 이름을 내가 지어 적었으면 조용히 틀립니다.
    # 실행 파일에서 읽은 자원 목록에 그 이름이 실제로 있어야 합니다.
    assets = set(src["assets_in_code"])
    missing = {k: o["asset"] for k, o in obs.items()
               if f"assets/{o['asset']}.png" not in assets}
    check(f"방해물 {len(obs)}종의 자원이 실행 파일에 있다", not missing, str(missing))
    check(f"방해물 {len(obs)}종의 근거 이름이 모두 출처에 있다",
          all(i in known for o in obs.values() for i in o["refs"]),
          str(sorted({i for o in obs.values() for i in o["refs"]} - known)))

    block = text.split("### 2.3 방해물 6종", 1)[1].split("### 2.4", 1)[0]
    rows = {}
    for line in block.split("\n"):
        cells = [c.strip() for c in line.strip().strip("|").split("|")]
        if len(cells) < 6 or not cells[0].startswith("`obst"):
            continue
        rows[cells[1]] = (cells[0].strip("`"),
                          set(re.findall(r"`((?:ref|code|us|kr):[a-z_0-9]+)`", cells[5])))
    check(f"2.3 표에 방해물 {len(obs)}종이 있다", set(rows) == set(obs),
          f"표에만 {sorted(set(rows) - set(obs))} / 출처에만 {sorted(set(obs) - set(rows))}")
    wrong = {k: (sorted(v[1]), sorted(obs.get(k, {}).get("refs", [])))
             for k, v in rows.items() if v[1] != set(obs.get(k, {}).get("refs", []))}
    check("방해물마다 단 근거가 출처 파일과 같다", not wrong, str(wrong))
    bad_asset = {k: v[0] for k, v in rows.items()
                 if v[0] != obs.get(k, {}).get("asset")}

    # docs/게임근거.md 의 방해물 표도 같은 출처와 맞춰야 합니다. 2.3 표만 보고 있었더니
    # 탈모 판정을 뒤집을 때 이 표가 옛 판정을 그대로 들고 있었고, 검사는 통과했습니다.
    ref_doc = (ROOT / "docs" / "게임근거.md").read_text(encoding="utf-8")
    seen = {}
    for line in ref_doc.splitlines():
        if not line.startswith("| ") or line.count("|") < 5:
            continue
        cells = [c.strip() for c in line.strip("|").split("|")]
        if cells[0] in obs:
            seen[cells[0]] = cells[-1]
    check(f"게임근거.md 표에 방해물 {len(obs)}종이 있다",
          set(seen) == set(obs), f"빠진 것 {sorted(set(obs) - set(seen))}")
    wrong = {}
    for name, item in obs.items():
        head = item["verdict"].split("(")[0].split("—")[0].strip()
        if name in seen and head not in seen[name]:
            wrong[name] = (head, seen[name][:46])
    check("게임근거.md 표의 판정이 출처 파일과 같다", not wrong, str(wrong))

    check("2.3 표의 자원 이름이 출처 파일과 같다", not bad_asset, str(bad_asset))

    # **표만 보면 표 옆의 글이 옛 판정을 그대로 들고 있어도 통과합니다.** 실제로 탈모
    # 판정을 뒤집은 뒤에도 2.3 절 본문은 "받치지 못한다" 로 남아 있었고, 검사 96개가
    # 전부 통과했습니다. 그래서 글도 봅니다. 그것도 signals.csv 에서 **다시 세어서** 봅니다
    al = [r for r in csv.DictReader((ROOT / "results" / "signals.csv")
                                     .open(encoding="utf-8"))
          if r["outcome"] == "alopecia"]
    body = sec(text, "### 2.3")
    quiet = [r for r in al if r["status"] == "no_signal"]
    check("탈모 열두 줄이 모두 있다", len(al) == 12, str(len(al)))
    check("본문이 '네 약 어디에서도 신호가 서지 않았다' 로 적지 않는다",
          len(quiet) == len(al)
          or ("어디에서도 신호가 서지 않" not in body
              and "네 약 모두 신호가 없" not in body),
          f"신호 없음은 {len(quiet)}/{len(al)} 줄뿐이다")
    # 약 **이름**만 보면 다른 문장에 이름이 남아 있어서 통과합니다. 신호가 선 줄의
    # **값**을 요구합니다
    fired = [r for r in al if r["status"] == "signal"]
    missing = [f'{r["drug"]}/{r["analysis"]} {float(r["ror"]):.2f}'
               for r in fired if f'{float(r["ror"]):.2f}' not in body]
    check("신호가 선 줄이 있으면 본문이 그 값을 적는다", not missing, str(missing))
    # 표가 "받친다" 인데 본문이 "받치지 못한다" 로 남아 있으면 안 됩니다. 줄바꿈에
    # 걸리지 않게 공백을 지우고 봅니다. 표 줄과 인용 블록은 뺍니다. 2.3 절 끝의 인용
    # 블록은 뒤집기 전 판정을 **그때는 그렇게 적었다** 고 밝히는 자리라서, 거기에는
    # 탈모와 "받치지 못한다" 가 같이 있는 것이 맞습니다.
    sup = [n for n, o in obs.items() if o["verdict"].startswith("받친다")]
    flat_body = re.sub(r"\s+", " ", re.sub(r"[*_`]+", "", " ".join(
        l for l in body.splitlines() if not l.lstrip().startswith(("|", ">")))))
    denied = {}
    for s in re.split(r"(?<=다)\.\s|(?<=다)\.$", flat_body):
        if "받치지 못" in s:
            for n in (x for x in sup if x in s):
                denied[n] = s.strip()[:60]
    check("표가 '받친다' 로 적은 방해물을 본문이 뒤집지 않는다", not denied, str(denied))

    # 표의 "받치지 못한다" 를 "몸에 해롭지 않다" 로 읽을 길을 막아 두었는지 봅니다.
    # 전제를 판정한 것이지 물질을 판정한 것이 아닙니다
    basis = (ROOT / "docs" / "게임근거.md").read_text(encoding="utf-8")
    b32 = sec(basis, "### 3.2")
    flat32 = "".join(b32.split())
    # "게임의전제" 만 보면 **표 머리글**에 그 낱말이 있어서 그냥 통과합니다
    check("게임근거 3.2 절이 무엇을 판정한 것인지 밝힌다",
          "전제**를판정한것" in flat32 and "약물기전과충돌하는" in flat32,
          "전제를 판정한 것이라는 말이 없다")
    check("'받치지 못한다' 를 '해롭지 않다' 로 읽지 못하게 적는다",
          "몸에해롭지않다는뜻이아닙니다" in flat32,
          "오해를 막는 단서가 없다")
    check("담배가 체중에서는 반대 방향이라는 것도 적는다",
          "반대방향" in flat32 and "식욕을누르고" in flat32,
          "불리한 쪽을 적지 않았다")

    # README 0절의 **결론**도 자료 대조 대상입니다. 본문 깊은 곳을 고치고 앞면을
    # 그대로 두면, 10분 읽는 사람은 뒤집기 전 결론을 읽고 갑니다. 실제로 그랬다
    rm = (ROOT / "README.md").read_text(encoding="utf-8")
    i = rm.find("**결론 다섯 가지**")
    j = rm.find("**방법 쪽에서 확인한", i)
    concl = rm[i:j] if i >= 0 < j else ""
    flatc = "".join(concl.split())
    check("README 0절에 결론 목록이 있다", bool(concl), "찾지 못했다")
    fired = [r for r in al if r["status"] == "signal"]
    check("결론이 '탈모는 신호가 서지 않는다' 로 끝내지 않는다",
          not fired or "탈모는신호가서지않는다" not in flatc,
          f"신호가 선 줄이 {len(fired)}개 있다")
    missv = [f'{r["drug"]}/{r["analysis"]} {float(r["ror"]):.2f}'
             for r in fired if f'{float(r["ror"]):.2f}' not in concl]
    check("신호가 선 줄의 값이 README 결론에 적혀 있다", not missv, str(missv))
    check("README 결론이 판정 기준인 허가사항을 함께 적는다",
          "허가사항" in concl and "2.5%" in concl, "허가사항 기재가 빠졌다")
    check("README 결론이 뒤집은 사실을 숨기지 않는다",
          "D38" in concl, "번복 기록으로 이어 주지 않는다")

    # 앞면의 **다른 자리**들도 같은 눈으로 봅니다. 결론만 고치고 4.2 표를 두면
    # "기획서 검증" 표가 혼자 뒤집기 전 틀을 들고 있게 됩니다. 실제로 그랬다
    def item_of(text, head, nxt):
        i = text.find(head)
        j = text.find(nxt, i + len(head)) if i >= 0 else -1
        return text[i:j] if i >= 0 else ""

    s42 = item_of(rm, "### 4.2 기획서가 든 부작용 다섯 개", "### 4.3")
    flat42 = "".join(s42.split())
    check("README 4.2 절이 있다", bool(s42), "찾지 못했다")
    # 문체가 바뀌어도 같은 주장을 잡게 **어간까지만** 봅니다. "않다" 로만 보면
    # "않습니다" 로 적은 같은 주장이 그냥 빠져나갑니다.
    check("4.2 가 탈모를 신부전과 묶어 '그렇지 않다' 로 끝내지 않는다",
          "탈모와신부전은그렇지" not in flat42,
          "뒤집기 전 틀이 남아 있다")
    check("4.2 가 탈모에서 허가사항 기재를 함께 적는다",
          "허가사항" in s42 and "2.5%" in s42, "허가사항 기재가 빠졌다")
    check("4.2 가 번복 기록으로 이어 준다", "D38" in s42, "D38 연결이 없다")

    s33 = item_of(rm, "### 3.3 대조와 민감도", "## 4. 결과")
    check("3.3 의 옛 음성 대조 둘에 9단계 단서가 붙어 있다",
          "기준 미달로 판정했습니다" in s33 and "대조.md" in s33,
          "옛 음성 대조가 단서 없이 남아 있다")

    # 4.1 과 4.5 가 '조합' 이라는 말을 다른 뜻으로 쓰던 자리
    s45 = item_of(rm, "### 4.5 민감도", "### 4.6")
    n_study = len(C.DRUGS) * len(C.OUTCOMES)
    check("4.5 가 대조를 포함한 수라는 것을 밝힌다",
          f"{n_study}개" in s45 and "대조를 포함한 수" in s45,
          "4.1 의 '조합' 과 센 범위가 다른데 밝히지 않았다")

    # 문항표도 같은 함정에 걸릴 자리입니다
    i8 = rm.find("| 탈모는 STEP 1 이상반응 표에 오른 항목")
    row8 = rm[i8:rm.find('\n', i8)] if i8 >= 0 else ""
    check("8절 문항표가 '표에 없음' 을 '기재 없음' 으로 읽지 못하게 적는다",
          "기재가 없는 것은 다" in row8, "단서가 없다")

    tbl_verdict = obs.get("obst_gray_fin", {}).get("verdict", "")
    flat = "".join(body.split())
    denies = "탈모를구토와같은크기의장애물로둔것은현재공개자료로는받치지못한다" in flat
    check("본문의 탈모 판정이 표와 어긋나지 않는다",
          ("받치지 못한다" in tbl_verdict) or not denies,
          "표는 받친다고 적는데 본문은 받치지 못한다고 적는다")


def main() -> int:
    if not SRC.is_file():
        print(f"[미달] 출처 파일이 없다: {SRC.relative_to(ROOT)}")
        return 2
    src = load_source()
    print(f"출처: {SRC.relative_to(ROOT)}  "
          f"(exe sha256 {src['source_exe']['sha256'][:16]}…, "
          f"{src['source_exe']['bytes']:,} 바이트)")
    check_source(src)

    missing_mpl = False
    fig_pairs = None
    try:
        fig = load_figure()
    except ImportError as e:
        missing_mpl = True
        print(f"\n## 그림\n  [건너뜀] 그림 스크립트를 불러오지 못했다 ({e})")
    else:
        fig_pairs = check_figure(fig, src)

    check_doc(src, fig_pairs)
    doc_text = DOC.read_text(encoding="utf-8")
    check_label(doc_text)
    check_avoidance(doc_text, LABEL_IDS, src)
    check_derived(doc_text)
    check_prescribing(doc_text)
    check_comparison(doc_text)

    print(f"\n{'=' * 60}")
    if bad:
        print(f"일치 {ok}개, 불일치 {len(bad)}개")
        for b in bad:
            print(f"  FAIL: {b}")
        return 1
    if missing_mpl:
        print(f"일치 {ok}개. 그림 쪽은 보지 못했다")
        return 2
    print(f"일치 {ok}개 — 실행 파일·문서·그림이 같은 말을 한다")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
