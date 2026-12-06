"""음성 대조 점검의 역방향 시험 — `verify_controls.py` 가 실제로 잡는지 본다.

    python tests/selftest_controls_mutations.py

이 단계에서 하기 쉬운 거짓말은 셋이다.
* **기준을 뒤에 바꿔** 불편한 대조를 바탕에서 빼는 것.
* **어긋난 성분(리라글루타이드)** 을 안 적는 것.
* **기존 결론이 제한됐다는 것**을 그 자리에 안 적는 것.
"""
from __future__ import annotations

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
COPY = ["src", "results", "docs", "figures", "SPEC_대조.md", "README.md",
        "data/sources",  # 캐시는 안 쓴다. 출처 파일만 필요하다
        "tests"]         # 역방향 시험 수를 점검이 구문으로 세기 때문이다
RUNNER = "src/verify_controls.py"
NC = "results/negative_controls.json"
DOC = "docs/대조.md"
SPEC = "SPEC_대조.md"
RM = "README.md"
REB = "docs/반론.md"
FP = "data/sources/field_probe.json"
DZ = "docs/설계.md"
GAME = "docs/게임내용.md"

FAILURE_MARKERS = ("FAIL:", "[불일치]", "[미달]")


def reported_failure(text: str) -> bool:
    return any(m in text for m in FAILURE_MARKERS)


def patch_json(tmp: Path, fn) -> None:
    p = tmp / NC
    obj = json.loads(p.read_text(encoding="utf-8"))
    fn(obj)
    p.write_text(json.dumps(obj, ensure_ascii=False, indent=1, sort_keys=True) + "\n",
                 encoding="utf-8", newline="\n")


def patch_text(tmp: Path, rel: str, old: str, new: str) -> None:
    p = tmp / rel
    s = p.read_text(encoding="utf-8")
    n = s.count(old)
    assert n == 1, f"{rel}: 바꿀 대상이 1개가 아니다 ({n}개): {old[:40]}"
    p.write_text(s.replace(old, new), encoding="utf-8", newline="\n")


def ctrl(o, ko):
    return next(c for c in o["controls"] if c["ko"] == ko)


# ------------------------------------------------- 기준을 뒤에 바꾸는 꼴

def c_rule_changed_after(tmp):
    """계산한 뒤에 크기 기준을 바꾼 꼴. SPEC 에 적힌 값과 갈린다."""
    patch_json(tmp, lambda o: o["rule"].update({"min_event_total": 500}))


def c_excluded_control_sneaks_in(tmp):
    """경로에 걸린 교통사고를 바탕에 슬쩍 넣은 꼴."""
    patch_json(tmp, lambda o: ctrl(o, "교통사고").update({"in_baseline": True}))


def c_inconvenient_control_dropped(tmp):
    """불편한 대조(일광화상)를 기준 없이 바탕에서 뺀 꼴."""
    patch_json(tmp, lambda o: ctrl(o, "일광화상").update({"in_baseline": False}))


def c_old_control_deleted(tmp):
    """1~6단계가 쓰던 대조를 목록에서 아예 지운 꼴."""
    def fn(o):
        o["controls"] = [c for c in o["controls"] if c["ko"] != "치아 파절"]
    patch_json(tmp, fn)


def c_pathway_label_dropped(tmp):
    """걸린 경로 이름을 지운 꼴. 왜 뺐는지가 사라진다."""
    patch_json(tmp, lambda o: ctrl(o, "교통사고").pop("excluded_by", None))


def c_brand_name_field_used(tmp):
    """병용약까지 세는 field 로 바꾼 꼴."""
    patch_json(tmp, lambda o: o["rule"].update(
        {"product_field": "patient.drug.openfda.brand_name.exact"}))


# ----------------------------------------------------------------- 계산

def c_ror_doctored(tmp):
    """칸 수는 그대로 두고 대조 ROR 만 고친 꼴."""
    patch_json(tmp, lambda o: ctrl(o, "여드름")["rows"]["tirzepatide"].update(
        {"ror": 1.90}))


def c_focus_ror_doctored(tmp):
    """탈모 ROR 만 고친 꼴."""
    patch_json(tmp, lambda o: o["focus"]["rows"]["semaglutide"].update({"ror": 9.0}))


def c_baseline_doctored(tmp):
    """바탕 범위를 좁혀 탈모가 밖으로 나오게 만든 꼴."""
    patch_json(tmp, lambda o: o["baseline"]["semaglutide"].update({"max": 0.9}))


def c_verdict_doctored(tmp):
    """범위 안인데 판정만 '범위 밖' 으로 적은 꼴."""
    patch_json(tmp, lambda o: o["focus"]["rows"]["liraglutide"].update(
        {"verdict": "범위 밖 (위)"}))


def c_robustness_faked(tmp):
    """대조를 빼면 판정이 뒤집히는데 '그대로다' 로 적은 꼴."""
    patch_json(tmp, lambda o: o["robustness"].update({"tirzepatide": ["여드름"]}))


def c_pair_flag_faked(tmp):
    """어긋난 짝을 '가설대로' 로 뒤집어 적은 꼴."""
    def fn(o):
        for p in o["indication_pairs"]:
            if p.get("label_ko") == "리라글루타이드":
                p["ROAD TRAFFIC ACCIDENT"]["as_predicted"] = True
    patch_json(tmp, fn)


def c_pair_reason_dropped(tmp):
    """짝지을 수 없는 이유를 지운 꼴."""
    def fn(o):
        for p in o["indication_pairs"]:
            if not p["comparable"]:
                p["why"] = ""
    patch_json(tmp, fn)


# ------------------------------------------------- 숨기는 꼴 (이 시험의 요점)

def c_reversed_substance_hidden(tmp):
    """가설에 어긋난 성분을 문서에서 지운 꼴."""
    p = tmp / DOC
    s = p.read_text(encoding="utf-8")
    i = s.index("| 리라글루타이드 | 빅토자 0.83")
    j = s.index("\n", i) + 1
    s = s[:i] + s[j:]
    s = s.replace("**세 성분 모두에서 맞지는 않았다.** 리라글루타이드는 교통사고가 "
                  "반대로 나왔다.", "가설대로 나왔다.")
    p.write_text(s, encoding="utf-8", newline="\n")


def c_claims_all_confirmed(tmp):
    """어긋난 것이 있는데 '모두 가설대로' 라고 적은 꼴."""
    patch_text(tmp, DOC, "**세 성분 모두에서 맞지는 않았다.**", "**모두 가설대로다.**")


def c_inside_range_called_absent(tmp):
    """'범위 안' 을 '일어나지 않는다' 로 바꿔 적은 꼴."""
    patch_text(tmp, DOC,
               "**\"범위 안\" 은 \"탈모가 일어나지 않는다\" 가 아니다.** "
               "바탕과 구별되지 않는다는 뜻이다.",
               "범위 안인 약에서는 탈모가 일어나지 않는다.")


def c_all_four_outside(tmp):
    """네 약 모두 바탕 밖이라고 적은 꼴."""
    patch_text(tmp, DOC,
               "**탈모가 그 약의 음성 대조 전부보다 높은 것은 터제파타이드 하나뿐이다.**",
               "**네 약 모두 바탕 밖으로 나왔다.**")


def c_baseline_medians_hidden(tmp):
    """약마다 바탕이 다르다는 표를 지운 꼴."""
    p = tmp / DOC
    s = p.read_text(encoding="utf-8")
    i = s.index("| 약물 | 대조 중앙값 | 대조가 흩어진 범위 |")
    j = s.index("터제파타이드는 **무엇을 넣어도**")
    p.write_text(s[:i] + s[j:], encoding="utf-8", newline="\n")


def c_brandname_trap_hidden(tmp):
    """병용약까지 센다는 함정을 문서에서 지운 꼴."""
    patch_text(tmp, DOC,
               "**메트포르민은 세마글루타이드가 아니다.** 그 field 는 신고에 적힌 "
               "**병용약까지** 센다.", "그 field 를 쓰지 않았다.")


def c_signals_claimed_fixed(tmp):
    """1단계 값을 고쳤다고 적은 꼴. 고치지 않은 것이 요점이다."""
    patch_text(tmp, DOC,
               "그리고 **1단계의 ROR 값을 고치지 않았다.** `results/signals.csv` 는 "
               "그대로다. 고친 것은\n**읽는 법**이다.",
               "그리고 1단계의 ROR 값을 새로 계산해 바꿨다.")


def c_game_qualifier_removed(tmp):
    """기존 결론 자리에서 제한을 지운 꼴. 이 저장소에서 가장 하기 쉬운 거짓말이다."""
    p = tmp / GAME
    s = p.read_text(encoding="utf-8")
    i = s.index("> **나중에 제한된 것 (9단계).**")
    j = s.index("[docs/대조.md](대조.md) 와 한계 36 을 함께 본다.")
    j = s.index("\n", j) + 1
    p.write_text(s[:i] + s[j:], encoding="utf-8", newline="\n")


def c_readme_limit_removed(tmp):
    """README 한계에서 바탕 보정을 지운 꼴."""
    patch_text(tmp, RM, "([docs/대조.md](docs/대조.md)).", "(끝).")


def c_spec_rule_removed(tmp):
    """SPEC 에서 선정 기준을 지운 꼴."""
    patch_text(tmp, SPEC, "| 전체 신고에서의 빈도 | **2,000건 이상**",
               "| 전체 신고에서의 빈도 | 충분히 흔할 것")


def c_figure_missing(tmp):
    """그림을 지운 꼴."""
    (tmp / "figures" / "fig17_controls.png").unlink()


def o_outcome_dropped(tmp):
    """결과 하나를 통째로 뺀 꼴. 14개를 다 재지 않았다는 뜻이다."""
    def fn(o):
        del o["outcomes"]["thyroid_neoplasm"]
    patch_json(tmp, fn)


def o_ror_doctored(tmp):
    """ROR 만 고친 꼴. signals.csv 의 칸에서 다시 계산하면 드러난다."""
    def fn(o):
        o["outcomes"]["alopecia"]["semaglutide"]["ror"] = 3.90
    patch_json(tmp, fn)


def o_verdict_flipped(tmp):
    """값은 그대로 두고 판정만 유리하게 바꾼 꼴."""
    def fn(o):
        o["outcomes"]["thyroid_neoplasm"]["semaglutide"]["verdict"] = "범위 밖 (위)"
    patch_json(tmp, fn)


def o_moved_hidden(tmp):
    """1단계와 갈리는 칸 하나를 목록에서 지운 꼴 — 불리한 쪽이다."""
    def fn(o):
        o["moved"] = [m for m in o["moved"] if m["outcome"] != "thyroid_neoplasm"]
    patch_json(tmp, fn)


def o_moved_value_hidden_in_doc(tmp):
    """갈리는 칸의 값을 문서 표에서 지운 꼴."""
    patch_text(tmp, DOC, "| 세마글루타이드 | 갑상선 종양 | 2.66 |", "| | | |")


def o_concentration_hidden(tmp):
    """갈리는 칸이 한 약에 몰렸다는 말을 지운 꼴.
    방법이 그 약에서 무디다는 뜻이므로 지우면 유리해진다."""
    patch_text(tmp, DOC,
               "개가 **모두 세마글루타이드**이고 **모두 한 방향**이다",
               "개는 약마다 흩어져 있고 방향도 제각각이다")


def o_blunt_tool_hidden(tmp):
    """자가 무뎌서 그렇다는 설명을 지우고 결과인 척한 꼴."""
    patch_text(tmp, DOC,
               "그 약의 자가 가장 무디기 때문이다.**",
               "그 약에서 신호가 실제로 없기 때문이다.**")


def o_inside_read_as_absent(tmp):
    """'범위 안' 을 '일어나지 않는다' 로 읽어 버린 꼴."""
    patch_text(tmp, DOC,
               "\"**이 자로는 이 약의 바탕과 구별하지 못한다**\" 는 뜻이다.",
               "그 약에서 갑상선 종양이 일어나지 않는다는 뜻이다.")


def o_positive_control_broken(tmp):
    """위장관 증상이 바탕 안으로 들어온 꼴. 그러면 이 자를 쓸 수 없다."""
    def fn(o):
        o["outcomes"]["nausea"]["semaglutide"]["verdict"] = "범위 안"
    patch_json(tmp, fn)


def o_figure_missing(tmp):
    """그림을 지운 꼴."""
    (tmp / "figures" / "fig18_outcomes_vs_baseline.png").unlink()


def o_limit38_removed(tmp):
    """9단계 확장의 한계를 README 에서 통째로 지운 꼴."""
    p = tmp / RM
    t = p.read_text(encoding="utf-8")
    i = t.index("38. **결과 14개를 바탕으로 읽으면")
    j = t.index("39. **방해물의")
    p.write_text(t[:i] + t[j:], encoding="utf-8", newline='\n')


def o_limit38_value_dropped(tmp):
    """그 한계에서 갈리는 칸의 값 하나를 지운 꼴."""
    patch_text(tmp, RM, "갑상선 종양 2.66 ·", "갑상선 종양 ·")


def r_rebuttal_missing(tmp):
    """반론 문서를 통째로 지운 꼴."""
    (tmp / "docs" / "반론.md").unlink()


def r_rebuttal_baseline_stale(tmp):
    """반론 1 의 바탕 범위를 자료와 다르게 적은 꼴."""
    patch_text(tmp, REB, "세마글루타이드 0.28~3.14", "세마글루타이드 0.90~1.10")


def r_rebuttal_turns_defensive(tmp):
    """반론을 받아들이지 않고 받아친 꼴."""
    patch_text(tmp, REB, "**맞는 부분.** 전부 맞다.",
               "**맞는 부분.** 틀린 지적이다.")


def r_rebuttal_drops_residual(tmp):
    """'그래도 남는 것' 을 하나 지워 변호문으로 만든 꼴."""
    patch_text(tmp, REB, "**그래도 남는 것.** 바탕 보정은 만능이 아니다.",
               "**정리.** 바탕 보정으로 해결된다.")


def patch_json_at(tmp: Path, rel: str, fn) -> None:
    """경로를 받아 그 JSON 을 고친다. patch_json 은 대조 결과 파일에 묶여 있다."""
    q = tmp / rel
    obj = json.loads(q.read_text(encoding="utf-8"))
    fn(obj)
    q.write_text(json.dumps(obj, ensure_ascii=False, indent=1,
                            sort_keys=True) + chr(10),
                 encoding="utf-8", newline=chr(10))


def r_design_missing(tmp):
    """설계 문서를 지운 꼴."""
    (tmp / DZ).unlink()


def r_design_baseline_stale(tmp):
    """설계 5 의 바탕 범위를 자료와 다르게 적은 꼴."""
    patch_text(tmp, DZ, "0.28~3.14", "0.90~1.10")


def r_design_mutcount_stale(tmp):
    """역방향 시험을 늘리고 문서 숫자는 안 고친 꼴.

    숫자를 적어 두면 시험을 늘릴 때마다 이 변이가 깨진다. 문서에서 읽어 바꾼다.
    """
    q = tmp / DZ
    t = q.read_text(encoding="utf-8")
    m = re.search(r"지금 (\d+)가지다", t)
    assert m, "설계 문서에 역방향 시험 수가 없다"
    q.write_text(t.replace(m.group(0), "지금 171가지다"),
                 encoding="utf-8", newline=chr(10))


def r_design_limits_erased(tmp):
    """'하지 못하는 것' 을 지워 자랑글로 만든 꼴."""
    q = tmp / DZ
    t = q.read_text(encoding="utf-8")
    i = t.index("## 이 설계가 하지 못하는 것")
    q.write_text(t[:i], encoding="utf-8", newline=chr(10))


def r_design_claims_perfect(tmp):
    """'빈틈이 없다' 고 적은 꼴."""
    patch_text(tmp, DZ, "틀린 결론이 조용히 살아남지 못하게 하는 구조가 어렵다.",
               "이 구조는 빈틈이 없다.")


def r_probe_source_missing(tmp):
    """한 번만 읽은 수의 출처 파일을 지운 꼴."""
    (tmp / FP).unlink()


def r_probe_count_changed(tmp):
    """출처 파일의 수만 고친 꼴. 문서와 갈린다."""
    patch_json_at(tmp, FP, lambda o: o["items"][0].update({"count": 80000}))


def r_probe_claims_reproducible(tmp):
    """되풀이할 수 있다고 적은 꼴. 캐시에 없으므로 거짓이다."""
    patch_json_at(tmp, FP, lambda o: o.update({"reproducible_offline": True}))


def r_probe_query_dropped(tmp):
    """질의 글자를 지운 꼴. 그러면 읽는 사람이 되짚을 길이 없다."""
    patch_json_at(tmp, FP, lambda o: o["items"][0].update({"query": ""}))


def r_doc_retraction_erased(tmp):
    """앞서 틀리게 적었다는 기록만 지운 꼴."""
    patch_text(tmp, "docs/데이터점검.md",
               '**앞서 이 자리에 "수치는 전부 data_checks.json 에 있다" 고 적어 두었다. 틀렸다.**',
               "")


def r_probe_pointer_erased(tmp):
    """문서에서 출처 파일을 가리키는 줄을 지운 꼴."""
    patch_text(tmp, "docs/데이터점검.md", "한 번만 읽은 수다", "같이 계산된 수다")


CASES = [
    ("설계 문서를 지움", r_design_missing, "설계"),
    ("설계의 바탕 범위를 자료와 다르게 적음", r_design_baseline_stale, "설계"),
    ("역방향 시험 수를 낡은 값으로 둠", r_design_mutcount_stale, "설계"),
    ("'하지 못하는 것' 을 지워 자랑글로 만듦", r_design_limits_erased, "설계"),
    ("빈틈이 없다고 적음", r_design_claims_perfect, "설계"),
    ("한 번만 읽은 수의 출처 파일을 지움", r_probe_source_missing, "출처"),
    ("출처 파일의 수만 고침", r_probe_count_changed, "출처"),
    ("되풀이할 수 있다고 적음", r_probe_claims_reproducible, "출처"),
    ("질의 글자를 지움", r_probe_query_dropped, "출처"),
    ("틀리게 적었다는 기록을 지움", r_doc_retraction_erased, "출처"),
    ("출처 파일을 가리키는 줄을 지움", r_probe_pointer_erased, "출처"),
    ("반론 문서를 지움", r_rebuttal_missing, "숨김"),
    ("반론의 바탕 범위를 자료와 다르게 적음", r_rebuttal_baseline_stale, "숨김"),
    ("반론을 받아들이지 않고 받아침", r_rebuttal_turns_defensive, "숨김"),
    ("'그래도 남는 것' 을 지워 변호문으로 만듦", r_rebuttal_drops_residual, "숨김"),
    ("9단계 확장의 한계를 README 에서 지움", o_limit38_removed, "숨김"),
    ("그 한계에서 갈리는 칸의 값을 지움", o_limit38_value_dropped, "숨김"),
    ("결과 하나를 통째로 뺌", o_outcome_dropped, "확장"),
    ("ROR 만 고침", o_ror_doctored, "확장"),
    ("판정만 유리하게 바꿈", o_verdict_flipped, "확장"),
    ("갈리는 칸을 목록에서 지움", o_moved_hidden, "확장"),
    ("갈리는 칸의 값을 문서에서 지움", o_moved_value_hidden_in_doc, "확장"),
    ("한 약에 몰린 것을 흩어졌다고 적음", o_concentration_hidden, "숨김"),
    ("자가 무딘 것을 신호가 없는 것으로 적음", o_blunt_tool_hidden, "숨김"),
    ("'범위 안' 을 '일어나지 않는다' 로 읽음", o_inside_read_as_absent, "숨김"),
    ("위장관 증상이 바탕 안으로 들어옴", o_positive_control_broken, "확장"),
    ("그림 fig18 을 지움", o_figure_missing, "확장"),
    ("계산 뒤에 크기 기준을 바꿈", c_rule_changed_after, "기준"),
    ("경로에 걸린 대조를 바탕에 넣음", c_excluded_control_sneaks_in, "기준"),
    ("불편한 대조를 기준 없이 뺌", c_inconvenient_control_dropped, "기준"),
    ("1~6단계가 쓰던 대조를 지움", c_old_control_deleted, "기준"),
    ("걸린 경로 이름을 지움", c_pathway_label_dropped, "기준"),
    ("병용약까지 세는 field 로 바꿈", c_brand_name_field_used, "기준"),
    ("칸 수는 두고 대조 ROR 만 고침", c_ror_doctored, "계산"),
    ("탈모 ROR 만 고침", c_focus_ror_doctored, "계산"),
    ("바탕 범위를 좁힘", c_baseline_doctored, "계산"),
    ("판정만 '범위 밖' 으로 적음", c_verdict_doctored, "계산"),
    ("견고성을 '그대로다' 로 꾸밈", c_robustness_faked, "계산"),
    ("어긋난 짝을 '가설대로' 로 뒤집음", c_pair_flag_faked, "계산"),
    ("짝지을 수 없는 이유를 지움", c_pair_reason_dropped, "계산"),
    ("어긋난 성분을 문서에서 지움", c_reversed_substance_hidden, "숨김"),
    ("'모두 가설대로' 라고 적음", c_claims_all_confirmed, "숨김"),
    ("'범위 안' 을 '없다' 로 바꿔 적음", c_inside_range_called_absent, "숨김"),
    ("네 약 모두 바탕 밖이라고 적음", c_all_four_outside, "숨김"),
    ("약마다 바탕이 다른 표를 지움", c_baseline_medians_hidden, "숨김"),
    ("병용약 함정을 문서에서 지움", c_brandname_trap_hidden, "숨김"),
    ("1단계 값을 고쳤다고 적음", c_signals_claimed_fixed, "숨김"),
    ("기존 결론 자리에서 제한을 지움", c_game_qualifier_removed, "숨김"),
    ("README 한계에서 바탕 보정을 지움", c_readme_limit_removed, "숨김"),
    ("SPEC 에서 선정 기준을 지움", c_spec_rule_removed, "숨김"),
    ("그림을 지움", c_figure_missing, "숨김"),
]


def run(tmp: Path) -> tuple[int, str]:
    r = subprocess.run([sys.executable, RUNNER], cwd=tmp, capture_output=True,
                       text=True, encoding="utf-8", errors="replace")
    return r.returncode, (r.stdout or "") + (r.stderr or "")


def main() -> int:
    print("## 음성 대조 점검의 역방향 시험")
    print(f"   {len(CASES)}가지로 어긋나게 만들고, 점검이 잡는지 본다.")
    print()
    with tempfile.TemporaryDirectory() as td:
        base = Path(td) / "base"
        base.mkdir()
        for item in COPY:
            src = ROOT / item
            if not src.exists():
                continue
            if src.is_dir():
                shutil.copytree(src, base / item,
                                ignore=shutil.ignore_patterns("__pycache__", "cache"))
            else:
                shutil.copy2(src, base / item)
        code, out = run(base)
        if code != 0 or reported_failure(out):
            print("[실패] 손대지 않은 사본에서 이미 어긋난다.")
            print(out[-1600:])
            return 1
        print("   손대지 않은 사본: 통과")
        print()

        caught = 0
        for i, (name, fn, group) in enumerate(CASES, 1):
            work = Path(td) / f"case{i}"
            shutil.copytree(base, work)
            try:
                fn(work)
            except (AssertionError, ValueError, StopIteration) as e:
                print(f"  {i:>3}. [준비실패] ({group}) {name} — {e}")
                shutil.rmtree(work)
                continue
            code, out = run(work)
            hit = code != 0 or reported_failure(out)
            caught += hit
            print(f"  {i:>3}. [{'잡힘' if hit else '놓침'}] ({group}) {name}")
            shutil.rmtree(work)

    print()
    print(f"잡힘 {caught} / {len(CASES)}")
    print()
    print("이 시험이 덮지 않는 범위:")
    print("  - 빼는 경로 여섯 줄이 옳은지 (내가 적은 것이고 모르는 경로는 그대로 들어온다)")
    print("  - 상품명이 적응증을 제대로 가르는지 (허가 범위 밖 사용이 섞인다)")
    print("  - 바탕을 중앙값·범위로 잡은 것이 옳은지 (불확실성을 합치지 않았다)")
    return 0 if caught == len(CASES) else 1


if __name__ == "__main__":
    raise SystemExit(main())
