"""게임 대조의 역방향 시험 — 일부러 어긋나게 바꿔 `verify_gameflow.py` 가 잡는지 본다.

    python tests/selftest_gameflow_mutations.py

규칙은 [SPEC_게임.md](../SPEC_게임.md) 3.4 다. 세 자리를 각각 흔든다.

    [출처]  data/sources/wegorush_flow.json  — 실행 파일에서 뽑은 값
    [그림]  src/make_figure_gameflow.py      — 노드·간선·글
    [문서]  docs/게임내용.md                  — 1.2·1.3·2.1 절 표

원본은 바꾸지 않는다. 모든 변경은 임시 폴더에서만 적용된다.
먼저 **바꾸지 않은 사본이 통과하는지** 본다. 그것이 통과하지 않으면 사본이 모자란 것이고,
뒤의 사례가 전부 거짓으로 "잡힘" 이 된다. 실제로 그런 적이 있다(docs/트러블슈팅.md 19번).

종료코드 0 = 모든 사례가 잡혔다, 1 = 놓친 사례가 있다.
"""
from __future__ import annotations

import json
import os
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
COPY = ["src", "data", "docs", "SPEC_게임.md"]
RUNNER = "src/verify_gameflow.py"

SRC = "data/sources/wegorush_flow.json"
FIG = "src/make_figure_gameflow.py"
DOC = "docs/게임내용.md"
LABEL = "data/sources/wegovy_label.json"
AVOID = "data/sources/avoidance_refs.json"

# 대조가 "어긋남을 보고했다" 고 인정하는 표지. 종료코드만 보면 도구가 죽어도 잡힌 것으로 센다.
FAILURE_MARKERS = ("FAIL:", "[불일치]", "[미달]")


def reported_failure(text: str) -> bool:
    return any(m in text for m in FAILURE_MARKERS)


def patch_text(tmp: Path, rel: str, old: str, new: str) -> None:
    p = tmp / rel
    s = p.read_text(encoding="utf-8")
    n = s.count(old)
    assert n == 1, f"{rel}: 바꿀 대상이 1개가 아니다 ({n}개): {old[:50]}"
    p.write_text(s.replace(old, new), encoding="utf-8", newline="\n")


def patch_json(tmp: Path, rel: str, fn) -> None:
    p = tmp / rel
    obj = json.loads(p.read_text(encoding="utf-8"))
    fn(obj)
    p.write_text(json.dumps(obj, ensure_ascii=False, indent=1, sort_keys=True) + "\n",
                 encoding="utf-8", newline="\n")


# ------------------------------------------------------------------ 출처를 흔든다

def s_const_value(tmp):
    patch_json(tmp, SRC, lambda o: o["constants"]["obstacle_speed_step"].update({"value": 0.4}))


def s_quiz_answer(tmp):
    def fn(o):
        for q in o["quiz"]:
            if q["index"] == 4:
                q["answer"] = "X"
    patch_json(tmp, SRC, fn)


def s_state_dropped(tmp):
    def fn(o):
        o["states"] = [s for s in o["states"] if s != "story2"]
        o["state_assignments"] = [a for a in o["state_assignments"] if a["state"] != "story2"]
    patch_json(tmp, SRC, fn)


def s_const_missing(tmp):
    patch_json(tmp, SRC, lambda o: o["constants"].pop("invincible_duration"))


def s_sha_zero(tmp):
    patch_json(tmp, SRC, lambda o: o["source_exe"].update({"sha256": "0" * 64}))


def s_no_src_line(tmp):
    patch_json(tmp, SRC, lambda o: o["state_assignments"][0].pop("src_line"))


def s_quiz_count(tmp):
    patch_json(tmp, SRC, lambda o: o.update({"quiz": o["quiz"][:5]}))


# ------------------------------------------------------------------ 그림을 흔든다

def f_edge_removed(tmp):
    patch_text(tmp, FIG,
               '    edge(ax, "MID", "STORY2", [bot("MID"), top("STORY2")], "Y", off=(0.32, 0))',
               '    pass  # 간선을 지웠다')


def f_branch_label(tmp):
    patch_text(tmp, FIG,
               'edge(ax, "PASS", "SPECIAL", [bot("PASS"), top("SPECIAL")], "Y", off=(0.32, 0))',
               'edge(ax, "PASS", "SPECIAL", [bot("PASS"), top("SPECIAL")], "N", off=(0.32, 0))')


def f_const_text(tmp):
    patch_text(tmp, FIG, '45프레임마다 방해물 1개', '40프레임마다 방해물 1개')


def f_state_name(tmp):
    patch_text(tmp, FIG, '"OVER": "game_over",', '"OVER": "gameover",')


def f_edge_target(tmp):
    patch_text(tmp, FIG,
               'edge(ax, "TIMER", "QUIZ", [bot("TIMER"), top("QUIZ")], "Y", off=(0.32, 0))',
               'edge(ax, "TIMER", "SPECIAL", [bot("TIMER"), top("QUIZ")], "Y", off=(0.32, 0))')


# ------------------------------------------------------------------ 문서를 흔든다

def d_const_row(tmp):
    patch_text(tmp, DOC, "| `quiz_interval` | 420 프레임", "| `quiz_interval` | 400 프레임")


def d_quiz_answer(tmp):
    patch_text(tmp, DOC, "| 4 | 투여 전 의사 상담과 처방전이 필수이다. | O |",
               "| 4 | 투여 전 의사 상담과 처방전이 필수이다. | X |")


def d_transition_removed(tmp):
    patch_text(tmp, DOC, "| `story2` | 2장을 다 넘김 | → `game` | `story2` 유지 |",
               "| `story2` | 2장을 다 넘김 | 그대로 | `story2` 유지 |")


def d_transition_added(tmp):
    patch_text(tmp, DOC, "| `ending` | 3장을 다 넘김 | → `start` | `ending` 유지 |",
               "| `ending` | 3장을 다 넘김 | → `start` | → `special` |")


def d_unknown_state(tmp):
    patch_text(tmp, DOC, "| `special` | 연출 4단계를 다 지남 | → `ending` |",
               "| `special` | 연출 4단계를 다 지남 | → `credits` |")


def a_unknown_ref(tmp):
    patch_text(tmp, DOC, "| `obst_cig_fin` | 담배 ", "| `obst_cig_fin` | 담배 |")
    patch_json(tmp, AVOID, lambda o: o["obstacles"]["담배"].update({"refs": ["ref:없는문헌"]}))


def a_doc_drops_ref(tmp):
    patch_text(tmp, DOC, "`ref:aud_jama` `ref:aud_lancet` `ref:aud_oral` |",
               "`ref:aud_jama` `ref:aud_lancet` |")


def a_ref_without_id(tmp):
    patch_json(tmp, AVOID, lambda o: [o["refs"]["aud_jama"].pop(k)
                                      for k in ("doi", "pmid")])


def a_bad_bearing(tmp):
    patch_json(tmp, AVOID, lambda o: o["refs"]["smoking_rct"].update({"bearing": "아마도"}))


def a_asset_not_in_exe(tmp):
    patch_json(tmp, AVOID, lambda o: o["obstacles"]["카페인"].update({"asset": "obst_coffee_fin"}))
    patch_text(tmp, DOC, "| `obst_brown_fin` | 카페인 ", "| `obst_coffee_fin` | 카페인 ")


def a_pretends_machine(tmp):
    patch_json(tmp, AVOID, lambda o: o.update({"read_by": "machine", "limits": ""}))


def l_unknown_id(tmp):
    patch_text(tmp, DOC, "| 4 | 투여 전 의사 상담과 처방전이 필수이다. | O | 맞다 | `us:prescription` |",
               "| 4 | 투여 전 의사 상담과 처방전이 필수이다. | O | 맞다 | `us:없는항목` |")


def l_drop_id(tmp):
    patch_text(tmp, DOC, "| 3 | 식단과 운동을 병행하지 않고 약물 치료만 해도 된다. | X | 맞다 "
                         "| `us:indication` `us:adjunct` `kr:adjunct` |",
               "| 3 | 식단과 운동을 병행하지 않고 약물 치료만 해도 된다. | X | 맞다 "
               "| `us:indication` `us:adjunct` |")


def l_quote_without_section(tmp):
    patch_json(tmp, LABEL, lambda o: o["us"]["quotes"]["maintenance"].pop("section"))


def l_sha_zero(tmp):
    patch_json(tmp, LABEL, lambda o: o["us"].update({"source_sha256": ""}))


def l_prior_gone(tmp):
    patch_json(tmp, LABEL, lambda o: o["us"]["prior_version"].update({"changed": {}}))


def l_kr_sha_zero(tmp):
    patch_json(tmp, LABEL, lambda o: o["kr"]["source_files"][0].update({"sha256": ""}))


def l_kr_section_gone(tmp):
    patch_json(tmp, LABEL, lambda o: o["kr"]["quotes"]["maintenance"].pop("section"))


def l_kr_file_missing(tmp):
    """받는 자리는 셋인데 파일 기록이 둘만 남은 꼴. 조항을 하나 빼먹으면 이렇게 된다."""
    patch_json(tmp, LABEL, lambda o: o["kr"]["source_files"].pop())


def a_ref_doc_stale_verdict(tmp):
    """게임근거.md 표만 옛 판정을 들고 있는 꼴. 실제로 이렇게 한 번 지나갔다."""
    patch_text(tmp, "docs/게임근거.md", "| 탈모 | 대표 부작용 | **C, D**, A, B | **받친다 (허가사항)**",
               "| 탈모 | 대표 부작용 | A, B | **받치지 못한다**")


def a_alopecia_back_to_none(tmp):
    """탈모 판정을 되돌리는 꼴. 2.3 표와 출처가 어긋나야 한다."""
    patch_json(tmp, AVOID,
               lambda o: o["obstacles"]["탈모"].update({"refs": ["code:alopecia"]}))


def l_kr_quote_fabricated(tmp):
    """한국 인용문 이름을 지어낸 꼴. 방해물이 그 이름을 가리키고 있다."""
    patch_json(tmp, LABEL, lambda o: o["kr"]["quotes"].pop("alopecia"))


CASES = [
    ("출처의 낙하 속도 증가분 0.004 -> 0.4", s_const_value, "출처"),
    ("출처의 4번 정답 O -> X", s_quiz_answer, "출처"),
    ("출처에서 story2 상태 삭제", s_state_dropped, "출처"),
    ("출처에서 무적 시간 상수 삭제", s_const_missing, "출처"),
    ("출처의 실행 파일 해시를 0 으로", s_sha_zero, "출처"),
    ("출처의 근거 줄 번호 삭제", s_no_src_line, "출처"),
    ("출처의 퀴즈를 5문항으로", s_quiz_count, "출처"),
    ("그림에서 quiz -> story2 간선 삭제", f_edge_removed, "그림"),
    ("그림의 분기 라벨 Y -> N (N 이 둘)", f_branch_label, "그림"),
    ("그림의 생성 간격 글 45 -> 40", f_const_text, "그림"),
    ("그림의 상태 이름 game_over -> gameover", f_state_name, "그림"),
    ("그림의 간선 목적지 quiz -> special", f_edge_target, "그림"),
    ("문서 1.3 표의 퀴즈 간격 420 -> 400", d_const_row, "문서"),
    ("문서 2.1 표의 4번 정답 O -> X", d_quiz_answer, "문서"),
    ("문서 1.2 표에서 전이 한 줄 지움", d_transition_removed, "문서"),
    ("문서 1.2 표에 없는 전이 추가", d_transition_added, "문서"),
    ("문서 1.2 표에 없는 상태 이름", d_unknown_state, "문서"),
    ("2.1 표가 없는 근거 이름을 댐", l_unknown_id, "근거"),
    ("2.1 표에서 근거 하나를 뺌", l_drop_id, "근거"),
    ("허가사항 인용문에서 조항을 지움", l_quote_without_section, "근거"),
    ("허가사항 원문 해시를 비움", l_sha_zero, "근거"),
    ("앞서 쓴 판의 변경 기록을 지움", l_prior_gone, "근거"),
    ("한국 원문 파일 해시를 비움", l_kr_sha_zero, "근거"),
    ("한국 인용문에서 조항을 지움", l_kr_section_gone, "근거"),
    ("한국 원문 파일 기록 하나를 뺌", l_kr_file_missing, "근거"),
    ("한국 인용문 alopecia 를 지움", l_kr_quote_fabricated, "근거"),
    ("탈모 판정을 되돌림", a_alopecia_back_to_none, "방해물"),
    ("게임근거.md 표만 옛 판정을 둠", a_ref_doc_stale_verdict, "방해물"),
    ("방해물이 없는 문헌 이름을 댐", a_unknown_ref, "방해물"),
    ("2.3 표에서 문헌 하나를 뺌", a_doc_drops_ref, "방해물"),
    ("문헌에서 DOI·PMID 를 지움", a_ref_without_id, "방해물"),
    ("문헌의 방향을 정해진 값 밖으로 바꿈", a_bad_bearing, "방해물"),
    ("실행 파일에 없는 자원 이름을 씀", a_asset_not_in_exe, "방해물"),
    ("사람이 읽은 문헌을 기계가 읽은 것처럼 표시", a_pretends_machine, "방해물"),
]

NOT_COVERED = [
    "허가사항 인용문이 PDF 에 실제로 있는지 (PDF 가 있어야 한다 - src/verify_label.py)",
    "방해물 문헌 7편의 내용 (사람이 읽었다. 해시가 없어 기계로 못 본다. DOI 로 따라갈 수 있다)",
    "문헌이 그 방해물을 정말 받치는지 (방향을 사람이 읽어 적었다)",
    "허가사항 원문이 그 판인지 (해시는 JSON 에 있고, 대조는 원문을 가진 사람이 손으로 돌린다)",
    "근거가 그 문항을 정말 받치는지 (이름이 연결되어 있는지만 본다)",
    "전이의 뜻이 맞는지 (조건 글은 사람이 읽은 것이고, 기계는 가는 곳만 본다)",
    "퀴즈 문장이 그림에 그려진 글과 같은지 (그림 안 글자는 기계로 읽지 않았다)",
    "그림의 좌표·겹침 (눈으로 본다)",
    "게임 내용이 의학적으로 맞는지 (그것은 docs/게임내용.md 2절의 일이다)",
]


# ----------------------------------------------------------------------- 실행

def prepare(tmp: Path) -> None:
    for name in COPY:
        src = ROOT / name
        if src.is_dir():
            shutil.copytree(src, tmp / name)
        elif src.exists():
            shutil.copy2(src, tmp / name)
    for junk in (tmp / "src" / "__pycache__",):
        shutil.rmtree(junk, ignore_errors=True)


def run(tmp: Path):
    env = dict(os.environ, PYTHONIOENCODING="utf-8", PYTHONDONTWRITEBYTECODE="1")
    r = subprocess.run([sys.executable, RUNNER], cwd=tmp, capture_output=True,
                       text=True, encoding="utf-8", errors="replace", env=env)
    return r.returncode, (r.stdout or "") + (r.stderr or "")


def sanity() -> tuple[bool, str]:
    """바꾸지 않은 사본이 통과해야 한다. 아니면 뒤의 사례를 믿을 수 없다."""
    with tempfile.TemporaryDirectory(prefix="glp1_gameflow_sanity_") as d:
        tmp = Path(d)
        prepare(tmp)
        rc, out = run(tmp)
        if rc == 0:
            return True, "바꾸지 않은 사본은 통과한다"
        tail = next((ln.strip() for ln in reversed(out.splitlines()) if ln.strip()), "")
        return False, f"사본이 통과하지 못했다 (종료코드 {rc}) - {tail[:120]}"


def run_case(mutate) -> tuple[bool, str]:
    with tempfile.TemporaryDirectory(prefix="glp1_gameflow_selftest_") as d:
        tmp = Path(d)
        prepare(tmp)
        try:
            mutate(tmp)
        except (AssertionError, KeyError, IndexError) as e:
            return False, f"변경 적용 실패: {e!r}"
        rc, out = run(tmp)
        if rc == 0:
            return False, "통과해 버렸다"
        if not reported_failure(out):
            tail = next((ln.strip() for ln in reversed(out.splitlines()) if ln.strip()), "")
            return False, f"대조가 실행되지 못했다 - {tail[:120]}"
        first = next((ln.strip() for ln in out.splitlines() if ln.startswith("  FAIL:")), "")
        return True, first[:150] or f"종료코드 {rc}"


def main() -> int:
    print("## 사본 점검")
    okc, detail = sanity()
    print(f"  [{'통과' if okc else '미달'}] {detail}")
    if not okc:
        print("\n사본이 모자라 역방향 시험을 믿을 수 없다. 멈춘다.")
        return 1

    print("\n## 역방향 사례")
    missed = []
    for i, (name, mutate, where) in enumerate(CASES, 1):
        caught, detail = run_case(mutate)
        print(f"  {i:2d}. [{'잡힘' if caught else '놓침'}] ({where}) {name}")
        print(f"          {detail}")
        if not caught:
            missed.append(name)

    print(f"\n잡힘 {len(CASES) - len(missed)} / {len(CASES)}")
    if missed:
        print("놓친 사례:")
        for n in missed:
            print("  -", n)
    print("\n이 시험이 덮지 않는 범위:")
    for n in NOT_COVERED:
        print("  -", n)
    return 1 if missed else 0


if __name__ == "__main__":
    raise SystemExit(main())
