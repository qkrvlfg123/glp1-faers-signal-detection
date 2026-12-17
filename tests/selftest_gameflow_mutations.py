"""게임 대조의 역방향 시험 — 일부러 어긋나게 바꿔 `verify_gameflow.py` 가 잡는지 봅니다.

    python tests/selftest_gameflow_mutations.py

규칙은 [SPEC_게임.md](../SPEC_게임.md) 3.4입니다. 세 자리를 각각 흔듭니다.

    [출처]  data/sources/wegorush_flow.json  — 실행 파일에서 뽑은 값
    [그림]  src/make_figure_gameflow.py      — 노드·간선·글
    [문서]  docs/게임내용.md                  — 1.2·1.3·2.1 절 표

원본은 바꾸지 않습니다. 모든 변경은 임시 폴더에서만 적용됩니다.
먼저 **바꾸지 않은 사본이 통과하는지** 봅니다. 그것이 통과하지 않으면 사본이 모자란 것이고,
뒤의 사례가 전부 거짓으로 "잡힘" 이 됩니다. 실제로 그런 적이 있습니다(docs/트러블슈팅.md 19번).

종료코드 0 = 모든 사례가 잡혔습니다, 1 = 놓친 사례가 있습니다.
"""
from __future__ import annotations

import json
import os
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
COPY = ["src", "data", "docs", "results", "figures", "SPEC_게임.md", "README.md"]
RUNNER = "src/verify_gameflow.py"

SRC = "data/sources/wegorush_flow.json"
FIG = "src/make_figure_gameflow.py"
DOC = "docs/게임내용.md"
LABEL = "data/sources/wegovy_label.json"
AVOID = "data/sources/avoidance_refs.json"

# 대조가 "어긋남을 보고했다" 고 인정하는 표지. 종료코드만 보면 도구가 죽어도 잡힌 것으로 셉니다.
FAILURE_MARKERS = ("FAIL:", "[불일치]", "[미달]")


def reported_failure(text: str) -> bool:
    return any(m in text for m in FAILURE_MARKERS)


def patch_text(tmp: Path, rel: str, old: str, new: str) -> None:
    p = tmp / rel
    s = p.read_text(encoding="utf-8")
    n = s.count(old)
    assert n == 1, f"{rel}: 바꿀 대상이 1개가 아니다 ({n}개): {old[:50]}"
    p.write_text(s.replace(old, new), encoding="utf-8", newline="\n")


def patch_re(tmp: Path, rel: str, pat: str, new: str) -> None:
    """문장 끝 어미가 바뀌어도 자리를 찾도록, 어간까지만 정규식으로 잡습니다.
    patch_text 와 같이 대상이 1개일 때만 바꿉니다."""
    p = tmp / rel
    s = p.read_text(encoding="utf-8")
    n = len(re.findall(pat, s))
    assert n == 1, f"{rel}: 바꿀 대상이 1개가 아니다 ({n}개): {pat[:50]}"
    p.write_text(re.sub(pat, new, s), encoding="utf-8", newline="\n")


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
    patch_text(tmp, DOC, "| 4 | 투여 전 의사 상담과 처방전이 필수입니다. | O |",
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
    patch_text(tmp, DOC, "| 4 | 투여 전 의사 상담과 처방전이 필수입니다. | O | 맞습니다 | `us:prescription` |",
               "| 4 | 투여 전 의사 상담과 처방전이 필수이다. | O | 맞다 | `us:없는항목` |")


def l_drop_id(tmp):
    patch_text(tmp, DOC, "| 3 | 식단과 운동을 병행하지 않고 약물 치료만 해도 됩니다. | X | 맞습니다 | `us:indication` `us:adjunct` `kr:adjunct` |",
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


# --- 기전과 허가 범위 밖 처방 -------------------------------------------------
DERIVED = "data/sources/derived_harms.json"
PRESCRIBE = "data/sources/prescribing_reality.json"


def d_mechanism_gone(tmp):
    """사슬에서 기전을 지운 꼴. 설명 없이 결론만 남는다."""
    patch_json(tmp, DERIVED, lambda o: o["chains"]["loss_to_alopecia"].pop("mechanism"))


def d_mechanism_unsourced(tmp):
    """기전을 적고 근거를 떼어 낸 꼴. 그럴듯한 설명이 근거처럼 읽힌다."""
    patch_json(tmp, DERIVED,
               lambda o: o["chains"]["stop_to_regain"].update(
                   {"mechanism_refs": [], "refs": [], "label_quotes": []}))


def d_mechanism_bad_ref(tmp):
    """기전이 없는 문헌 이름을 가리키는 꼴."""
    patch_json(tmp, DERIVED,
               lambda o: o["chains"]["gi_to_aki"].update(
                   {"mechanism_refs": ["ref:없는문헌"]}))


def d_chain_renamed(tmp):
    """사슬 이름만 바꾼 꼴. 2.7 표와 어긋나야 한다."""
    patch_json(tmp, DERIVED,
               lambda o: o["chains"]["gallstone_to_chole"].update(
                   {"chain": ["담석증", "췌장염"]})
               if "gallstone_to_chole" in o["chains"]
               else o["chains"]["weight_loss_to_gallstone"].update(
                   {"chain": ["담석증", "췌장염"]}))


def d_ref_no_limits(tmp):
    """문헌에서 한계를 지운 꼴. 한계 없는 문헌은 과장으로 읽힌다."""
    patch_json(tmp, DERIVED, lambda o: o["refs"]["ref:gallbladder_rct"].pop("limits"))


def p_absent_without_reason(tmp):
    """'없다' 고만 적고 어디를 봤는지·왜 막혔는지를 지운 꼴.
    그러면 찾아보고 없는 것과 안 찾아본 것이 구별되지 않습니다."""
    patch_json(tmp, PRESCRIBE,
               lambda o: [o["items"]["kr_bmi_under27_share"].pop("why"),
                          o["items"]["kr_bmi_under27_share"].pop("searched")])


def p_secondary_as_primary(tmp):
    """2차 자료를 1차로 올린 꼴."""
    patch_json(tmp, PRESCRIBE,
               lambda o: o["items"]["kr_prescription_volume"].update({"kind": "primary",
                                                                      "citation": None,
                                                                      "urls": None}))


def p_table_freq_wrong(tmp):
    """표 5-7 의 빈도 하나를 바꾼 꼴. 합이 n 과 어긋나야 합니다.
    표를 옮기다 틀리는 것이 가장 흔한 사고입니다."""
    def f(o):
        o["items"]["kr_appetite_suppressant_bmi"]["table"]["구간"][0]["빈도"] = 90
    patch_json(tmp, PRESCRIBE, f)


def p_table_pct_wrong(tmp):
    """빈도는 그대로 두고 비율만 바꾼 꼴. 비율이 빈도에서 안 나와야 한다."""
    def f(o):
        o["items"]["kr_appetite_suppressant_bmi"]["table"]["구간"][2]["비율"] = 24.8
    patch_json(tmp, PRESCRIBE, f)


def p_table_subtotal_wrong(tmp):
    """구간 이름을 바꿔 27 미만 부분합이 68.9% 가 되지 않게 한 꼴."""
    def f(o):
        o["items"]["kr_appetite_suppressant_bmi"]["table"]["구간"][2]["구간"] = "26 이상, 27 미만"
    patch_json(tmp, PRESCRIBE, f)


def p_biggest_band_moved(tmp):
    """가장 큰 구간을 23 미만에서 옮긴 꼴. 사용자가 기억한 사실이 뒤집힌다."""
    def f(o):
        b = o["items"]["kr_appetite_suppressant_bmi"]["table"]["구간"]
        b[0]["빈도"], b[4]["빈도"] = 32, 80
        b[0]["비율"], b[4]["비율"] = 12.5, 31.1
    patch_json(tmp, PRESCRIBE, f)


def p_drug_difference_erased(tmp):
    """한계에서 '약이 다르다' 를 지운 꼴. 그러면 68.9% 가 위고비의 수로 읽힌다."""
    def f(o):
        o["items"]["kr_appetite_suppressant_bmi"]["limits"] = (
            "처방 기록이 아니라 설문이다. 분모가 복용 경험자다.")
    patch_json(tmp, PRESCRIBE, f)


def p_counts_dont_add_up(tmp):
    """보도된 수끼리의 산술을 깬 꼴. 2차 자료에서 할 수 있는 최소한의 대조다."""
    patch_json(tmp, PRESCRIBE,
               lambda o: o["items"]["kr_prescription_volume"]["counts"].update(
                   {"위고비": 300000}))


def p_doc_claims_a_number(tmp):
    """문서가 '모른다' 를 지우고 수치를 댄 꼴."""
    patch_text(tmp, DOC, "위고비의 같은 수는 여전히 공개 자료에 없습니다",
               "위고비를 BMI 27 미만인 사람이 쓴 비율은 68.9%입니다")


def p_689_attributed_to_wegovy(tmp):
    """68.9% 를 위고비의 수로 적은 꼴. **기획서가 실제로 한 실수 그대로입니다.**
    문서에서 약 이름을 바꾸면 수와 기준은 그대로인데 결론만 틀립니다."""
    q = tmp / DOC
    t = q.read_text(encoding="utf-8")
    assert "식욕억제제" in t
    t = t.replace("경구용 식욕억제제", "위고비").replace("식욕억제제", "위고비")
    q.write_text(t, encoding="utf-8", newline="\n")


# --- 네 약물 비교 ------------------------------------------------------------
COMPARISON = "data/sources/drug_comparison.json"
SIGNALS = "results/signals.csv"


def c_order_broken(tmp):
    """계산 결과에서 탈모 순위를 뒤집은 꼴. 검증기가 출처 파일이 아니라
    signals.csv 에서 다시 세므로, **계산 결과 쪽**을 고쳐야 걸립니다."""
    p = tmp / SIGNALS
    out = []
    for line in p.read_text(encoding="utf-8").splitlines():
        if ",alopecia," in line and line.startswith("primary,tirzepatide,"):
            f = line.split(",")
            f[14] = "0.40"          # ror 를 맨 아래로
            line = ",".join(f)
        out.append(line)
    p.write_text("\n".join(out) + "\n", encoding="utf-8", newline="\n")


def c_reverse_test_broken(tmp):
    """다른 결과에서도 터제파타이드가 더 높게 만든 꼴.
    그러면 '신약 효과' 설명을 물리칠 수 없습니다."""
    p = tmp / SIGNALS
    out = []
    for line in p.read_text(encoding="utf-8").splitlines():
        if line.startswith("primary,tirzepatide,") and ",nausea," in line:
            f = line.split(",")
            f[14] = "99.0"
            line = ",".join(f)
        out.append(line)
    p.write_text("\n".join(out) + "\n", encoding="utf-8", newline="\n")


def c_overlap_hidden(tmp):
    """겹치는 인접 쌍이 있는데 한계에서 그 말을 지운 꼴.
    단조 순위가 '전부 구별됨' 으로 읽힙니다."""
    patch_json(tmp, COMPARISON,
               lambda o: o.update({"limits": [L for L in o["limits"]
                                              if "신뢰구간이 겹친다" not in L]}))


def c_dual_agonist_erased(tmp):
    """터제파타이드를 GLP-1 단독으로 적은 꼴. 약리 분류가 틀린다."""
    patch_json(tmp, COMPARISON,
               lambda o: next(d for d in o["drugs"] if d["key"] == "tirzepatide")
               .update({"pharm_class": "GLP-1 수용체 작용제."}))


def c_headtohead_limits_gone(tmp):
    """머리맞댄 시험의 공개표지·제조사 후원을 지운 꼴."""
    patch_json(tmp, COMPARISON,
               lambda o: o["head_to_head"].update({"limits": "N=751, 72주."}))


def c_citation_gone(tmp):
    """감량 폭에서 서지를 뗀 꼴. 수치만 남고 어디서 왔는지가 사라진다."""
    patch_json(tmp, COMPARISON,
               lambda o: next(d for d in o["drugs"] if d["key"] == "liraglutide")
               .update({"doi": "", "citation": ""}))


def c_dula_indication_flipped(tmp):
    """둘라글루타이드에 비만 적응증이 있는 것처럼 적은 꼴."""
    patch_json(tmp, COMPARISON,
               lambda o: next(d for d in o["drugs"] if d["key"] == "dulaglutide")
               .update({"obesity_indication": True}))


def c_ror_as_effect_size(tmp):
    """ROR 이 약물 간 크기 비교용이 아니라는 한계를 지운 꼴.
    그러면 1.84/1.13 = 1.63배 를 효과 크기의 비로 읽게 됩니다."""
    patch_json(tmp, COMPARISON,
               lambda o: o.update({"limits": [L for L in o["limits"]
                                              if "크기 비교용 지표가 아니다" not in L]}))


def c_figure_missing(tmp):
    """그림을 지운 꼴. 문서가 가리키는 그림이 없어야 걸린다."""
    (tmp / "figures" / "fig11_alopecia_by_drug.png").unlink()


# --- 전개도와 보고 추이 ------------------------------------------------------
STORY = "docs/이야기.md"
COUNTS = "results/counts.json"


def a_usage_claim_erased(tmp):
    """'보고 수는 사용량이 아니다' 를 지운 꼴. 그러면 막대 길이가
    '이 약을 더 많이 맞는다' 로 읽힙니다."""
    patch_text(tmp, STORY,
               "**보고 수는 사용량이 아닙니다.** 출시 시기",
               "**보고 수가 곧 사용량이다.** 출시 시기")


def a_team_boundary_erased(tmp):
    """팀이 함께 만든 것과 혼자 이어서 한 것의 경계를 지운 꼴."""
    patch_text(tmp, STORY, "2단계부터는 혼자 이어서 했습니다.", "2단계부터도 이어서 했다.")


def a_report_count_wrong(tmp):
    """문서에 옮겨 적은 보고 수를 틀리게 바꾼 꼴.
    검증기는 counts.json 에서 다시 읽으므로 걸려야 합니다."""
    patch_text(tmp, STORY, "181,060건", "281,060건")


def a_biggest_drug_flipped(tmp):
    """계산 결과 쪽에서 세마글루타이드를 가장 많게 바꾼 꼴.
    그러면 '지금 보고가 가장 많은 약' 이라는 말이 틀립니다."""
    patch_json(tmp, COUNTS,
               lambda o: o["analyses"]["primary"]["counts"]
               .update({"D:semaglutide": 999999}))


def a_tirzepatide_not_new(tmp):
    """터제파타이드 보고가 옛날에도 많았던 것처럼 바꾼 꼴.
    '거의 전부 2023년 이후' 라는 말의 근거가 사라집니다."""
    patch_json(tmp, COUNTS,
               lambda o: o["analyses"]["recent"]["counts"]
               .update({"D:tirzepatide": 20000}))


def a_arc_figure_missing(tmp):
    """전개도를 지운 꼴. 문서가 가리키는 그림이 없어야 걸린다."""
    (tmp / "figures" / "fig13_project_arc.png").unlink()


def a_body_says_all_quiet(tmp):
    """표는 고쳐 놓고 **표 옆 글**이 옛 판정을 그대로 든 꼴.
    탈모 판정을 뒤집었을 때 실제로 이렇게 남아 있었고 검사 96개가 전부 통과했습니다."""
    patch_text(tmp, DOC, "계산 결과는 약과 분석에",
               "네 약 어디에서도 신호가 서지 않았다. 계산 결과는 약과 분석에")


def a_body_denies_table(tmp):
    """본문이 표와 반대로 '받치지 못한다' 라고 적은 꼴."""
    patch_re(tmp, DOC,
             r"그래도 \*\*판정의 기준은 자발신고가 아니라 허가사항[^*]*\*\*",
             "탈모를 구토와 같은 크기의 장애물로 둔 것은 현재 공개 자료로는 "
             "받치지 못합니다.")


def a_fired_drug_hidden(tmp):
    """신호가 선 약(최근 기간 터제파타이드)을 본문에서 지운 꼴."""
    patch_text(tmp, DOC, "**터제파타이드는 2.53 으로 신호가 섭니다.**",
               "비슷하다.")


def a_premise_scope_erased(tmp):
    """무엇을 판정한 것인지 밝힌 단서를 지운 꼴.
    그러면 '받치지 못한다' 가 '담배는 괜찮다' 로 읽힙니다."""
    patch_text(tmp, "docs/게임근거.md",
               "가운뎃줄의 **게임의 전제**를 판정한 것이고, 그",
               "네 항목을 자료로 확인한 것이고, 그")


def a_harmless_reading_allowed(tmp):
    """'몸에 해롭지 않다는 뜻이 아니다' 를 지운 꼴."""
    patch_text(tmp, "docs/게임근거.md",
               "> 입니다. 그러므로 **받치지 못합니다** 는 **그 물질이 몸에 해롭지 "
               "않다는 뜻이 아닙니다.**",
               "> 입니다.")


def a_smoking_weight_hidden(tmp):
    """담배가 체중에서는 반대 방향이라는 불리한 사실을 지운 꼴."""
    patch_text(tmp, "docs/게임근거.md",
               "체중만 놓고 보면 담배는 오히려 **반대 방향**입니다. 니코틴은 식욕을 누르고 흡연자의",
               "담배는 건강에 해롭다. 흡연자의")


def a_readme_concl_stale(tmp):
    """README 결론만 뒤집기 전 문장으로 되돌린 꼴. 실제로 이렇게 남아 있었다."""
    patch_text(tmp, "README.md",
               "3. **기획서가 든 탈모는 자발신고로는 갈리고, 허가사항으로는 받쳐집니다.**",
               "3. **기획서가 든 탈모는 신호가 서지 않는다(0/4).**")


def a_readme_concl_label_dropped(tmp):
    """결론에서 허가사항 수치를 지운 꼴."""
    patch_text(tmp, "README.md",
               "모발 손실을 성인 2.5% 대 위약 1.0% 로 적고 있습니다.**",
               "모발 손실을 적고 있다.**")


def a_readme_concl_signal_hidden(tmp):
    """결론에서 신호가 선 값을 지운 꼴."""
    patch_text(tmp, "README.md",
               "터제파타이드는 ROR 2.53 으로 세 지표를 모두 채웁니다**",
               "터제파타이드도 크게 다르지 않다**")


def a_front42_stale(tmp):
    """4.2 표의 문단만 뒤집기 전 틀로 되돌린 꼴. 실제로 이렇게 남아 있었다."""
    patch_text(tmp, "README.md",
               "위장관·췌장 쪽은 일관된 신호가 있고, 신부전은 그렇지 않습니다",
               "위장관·췌장 쪽은 일관된 신호가 있고, 탈모와 신부전은 그렇지 않습니다")


def a_front42_label_dropped(tmp):
    """4.2 탈모 행에서 허가사항 수치를 지운 꼴."""
    patch_text(tmp, "README.md",
               "**그러나 판정 기준인 한국 허가사항은 모발 손실을 성인 2.5% 대 위약 1.0% 로 적습니다.**",
               "")


def a_front33_note_dropped(tmp):
    """3.3 의 옛 음성 대조에서 9단계 단서를 지운 꼴."""
    patch_text(tmp, "README.md",
               "> **이 두 음성 대조는 9단계에서 기준 미달로 판정했습니다.** 고른 근거가 약했고, 기준을 세워",
               "> 음성 대조 둘을 썼다. 고른 근거가 약했고, 기준을 세워")


def a_front45_scope_hidden(tmp):
    """4.5 에서 '대조를 포함한 수' 라는 단서를 지운 꼴."""
    patch_text(tmp, "README.md",
               '**4.1 의 "조합" 은 56개를 세지만 여기 18개는 대조를 포함한 수입니다.**',
               "")


def a_quiz_row_caveat_dropped(tmp):
    """8절 문항표에서 '기재가 없는 것은 다르다' 를 지운 꼴."""
    patch_text(tmp, "README.md",
               "**표에 없는 것과 기재가 없는 것은 다릅니다. 한국 허가사항에는 모발 손실이 있습니다**",
               "표 3 기준이다")


CASES = [
    ("4.2 문단만 뒤집기 전으로 되돌림", a_front42_stale, "숨김"),
    ("4.2 에서 허가사항 수치를 지움", a_front42_label_dropped, "숨김"),
    ("3.3 에서 9단계 단서를 지움", a_front33_note_dropped, "숨김"),
    ("4.5 에서 센 범위 단서를 지움", a_front45_scope_hidden, "숨김"),
    ("8절 문항표에서 단서를 지움", a_quiz_row_caveat_dropped, "숨김"),
    ("README 결론만 뒤집기 전으로 되돌림", a_readme_concl_stale, "숨김"),
    ("README 결론에서 허가사항 수치를 지움", a_readme_concl_label_dropped, "숨김"),
    ("README 결론에서 신호가 선 값을 지움", a_readme_concl_signal_hidden, "숨김"),
    ("무엇을 판정한 것인지를 지움", a_premise_scope_erased, "숨김"),
    ("'해롭지 않다는 뜻이 아니다' 를 지움", a_harmless_reading_allowed, "숨김"),
    ("담배가 체중에서 반대 방향인 것을 지움", a_smoking_weight_hidden, "숨김"),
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
    ("사슬에서 기전을 지움", d_mechanism_gone, "기전"),
    ("기전을 적고 근거를 뗌", d_mechanism_unsourced, "기전"),
    ("기전이 없는 문헌을 가리킴", d_mechanism_bad_ref, "기전"),
    ("사슬 이름만 바꿈", d_chain_renamed, "기전"),
    ("문헌에서 한계를 지움", d_ref_no_limits, "기전"),
    ("'없다' 고만 적고 이유를 지움", p_absent_without_reason, "처방 실태"),
    ("2차 자료를 1차로 올림", p_secondary_as_primary, "처방 실태"),
    ("문서가 못 찾은 수를 댐", p_doc_claims_a_number, "처방 실태"),
    ("68.9% 를 위고비의 수로 적음", p_689_attributed_to_wegovy, "표 5-7"),
    ("탈모 순위를 뒤집음", c_order_broken, "비교군"),
    ("다른 결과도 터제파타이드를 높임", c_reverse_test_broken, "비교군"),
    ("겹치는 쌍을 한계에서 지움", c_overlap_hidden, "비교군"),
    ("터제파타이드를 GLP-1 단독으로 적음", c_dual_agonist_erased, "비교군"),
    ("머리맞댄 시험의 한계를 지움", c_headtohead_limits_gone, "비교군"),
    ("감량 폭에서 서지를 뗌", c_citation_gone, "비교군"),
    ("둘라글루타이드에 비만 적응증을 붙임", c_dula_indication_flipped, "비교군"),
    ("ROR 크기 비교 금지를 지움", c_ror_as_effect_size, "비교군"),
    ("그림을 지움", c_figure_missing, "비교군"),
    ("'보고 수는 사용량' 으로 적음", a_usage_claim_erased, "전개도"),
    ("팀·개인 경계를 지움", a_team_boundary_erased, "전개도"),
    ("문서의 보고 수를 틀리게 적음", a_report_count_wrong, "전개도"),
    ("가장 많은 약을 뒤바꿈", a_biggest_drug_flipped, "전개도"),
    ("터제파타이드가 신약이 아닌 것처럼 바꿈", a_tirzepatide_not_new, "전개도"),
    ("전개도를 지움", a_arc_figure_missing, "전개도"),
    ("처방 건수 내부 합을 깸", p_counts_dont_add_up, "처방 실태"),
    ("표 5-7 빈도 하나를 바꿈", p_table_freq_wrong, "표 5-7"),
    ("표 5-7 비율만 바꿈", p_table_pct_wrong, "표 5-7"),
    ("27 미만 부분합을 깸", p_table_subtotal_wrong, "표 5-7"),
    ("가장 큰 구간을 옮김", p_biggest_band_moved, "표 5-7"),
    ("한계에서 '약이 다르다' 를 지움", p_drug_difference_erased, "표 5-7"),
    ("방해물이 없는 문헌 이름을 댐", a_unknown_ref, "방해물"),
    ("2.3 표에서 문헌 하나를 뺌", a_doc_drops_ref, "방해물"),
    ("문헌에서 DOI·PMID 를 지움", a_ref_without_id, "방해물"),
    ("문헌의 방향을 정해진 값 밖으로 바꿈", a_bad_bearing, "방해물"),
    ("실행 파일에 없는 자원 이름을 씀", a_asset_not_in_exe, "방해물"),
    ("사람이 읽은 문헌을 기계가 읽은 것처럼 표시", a_pretends_machine, "방해물"),
    ("표 옆 글이 '어디에서도 신호 없음' 이라고 적음", a_body_says_all_quiet, "방해물"),
    ("본문이 표와 반대로 '받치지 못한다' 로 적음", a_body_denies_table, "방해물"),
    ("신호가 선 약을 본문에서 지움", a_fired_drug_hidden, "방해물"),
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
