"""7단계 점검의 역방향 시험 — 일부러 어긋나게 바꿔 `verify_timeline.py` 가 잡는지 봅니다.

    python tests/selftest_timeline_mutations.py

점검이 통과했다는 것만으로는 아무것도 모릅니다. **틀린 자료를 줬을 때 틀렸다고 하는지**를
봐야 점검이 일을 한다는 것을 압니다.

깨뜨리는 것은 `results/timeline.json` 과 `docs/변화.md` 의 사본입니다. 원본은 건드리지 않습니다.
"""
from __future__ import annotations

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
COPY = ["src", "results", "docs", "figures", "SPEC_변화.md"]
RUNNER = "src/verify_timeline.py"
TL = "results/timeline.json"
DOC = "docs/변화.md"

FAILURE_MARKERS = ("FAIL:", "[불일치]", "[미달]")


def reported_failure(text: str) -> bool:
    return any(m in text for m in FAILURE_MARKERS)


def patch_json(tmp: Path, rel: str, fn) -> None:
    p = tmp / rel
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


# ----------------------------------------------------------------- 자료 상한

def t_last_month_moved(tmp):
    """자료의 끝을 추출일까지 늘려 적은 꼴. 그러면 '10월에 신고가 0' 이
    현상으로 읽힙니다. 이 단계가 막으려던 바로 그 오류입니다."""
    patch_json(tmp, TL, lambda o: o["coverage"].update(
        {"last_month_with_reports": "202610"}))


def t_gap_hidden(tmp):
    """추출일과 자료 끝의 차이를 0 으로 적은 꼴."""
    patch_json(tmp, TL, lambda o: o["coverage"].update(
        {"months_short_of_last_updated": 0}))


def t_cliff_is_gradual(tmp):
    """절벽 직전 달까지 신고가 쪼그라든 것처럼 바꾼 꼴.
    그러면 적재 문제가 아니라 실제 감소로 보입니다."""
    def fn(o):
        allm = o["coverage"]["all_reports_by_month"]
        allm["202609"] = 900
    patch_json(tmp, TL, fn)


def t_cliff_only_one_drug(tmp):
    """끊긴 달 뒤에 전체 신고가 남아 있는 꼴.
    그러면 절벽이 전역이라는 근거가 사라집니다."""
    patch_json(tmp, TL, lambda o: o["coverage"]["all_reports_by_month"]
               .update({"202610": 50000}))


# --------------------------------------------------------------- 대량 제출

def t_bulk_rule_loosened(tmp):
    """규칙을 자료에 맞춰 느슨하게 바꾼 꼴. 보고 나서 기준을 정하면 안 된다."""
    patch_json(tmp, TL, lambda o: o["metadata"]["bulk_rule"].update({"share": 0.2}))


def t_bulk_share_wrong(tmp):
    """집중도를 실제보다 낮춰 적은 꼴."""
    def fn(o):
        o["drugs"]["semaglutide"]["bulk_submissions"][0]["top_share"] = 0.51
    patch_json(tmp, TL, fn)


def t_bulk_dropped(tmp):
    """걸린 대량 제출 하나를 목록에서 뺀 꼴. 집중도 표는 그대로 두므로
    규칙에서 다시 만들면 빠진 것이 드러나야 합니다."""
    def fn(o):
        o["drugs"]["semaglutide"]["bulk_submissions"] = \
            o["drugs"]["semaglutide"]["bulk_submissions"][1:]
    patch_json(tmp, TL, fn)


def t_bulk_invented(tmp):
    """규칙을 넘지도 않는 달을 대량 제출로 올린 꼴."""
    def fn(o):
        d = o["drugs"]["tirzepatide"]
        d["bulk_submissions"].append({
            "month": "202605", "total": d["received_by_month"]["202605"],
            "top_share": 0.9,
            "top_days": [{"date": "20260515", "count": 10}],
            "n_days_with_reports": 30})
    patch_json(tmp, TL, fn)


def t_all_bulk_erased(tmp):
    """대량 제출을 전부 지운 꼴. 덩어리가 없는 깨끗한 추이로 읽힌다."""
    def fn(o):
        for d in o["drugs"].values():
            d["bulk_submissions"] = []
    patch_json(tmp, TL, fn)


# ------------------------------------------------------- 최초 대 최종 수신일

def t_followup_erased(tmp):
    """최종 수신일을 최초와 같게 만든 꼴.
    그러면 '최근 구간은 아직 차오르는 중' 이라는 근거가 사라집니다."""
    def fn(o):
        d = o["drugs"]["semaglutide"]
        d["receipt_by_month"] = dict(d["received_by_month"])
    patch_json(tmp, TL, fn)


# ------------------------------------------------------------------- 문서

def t_usage_claim(tmp):
    """보고 수를 사용량으로 적은 꼴."""
    patch_text(tmp, DOC, "**보고 수는 사용량이 아닙니다.**", "**보고 수가 곧 사용량이다.**")


def t_cause_asserted(tmp):
    """대량 제출의 원인을 단정한 꼴. 자료에 없는 말이다."""
    patch_text(tmp, DOC, "**원인은 확정하지 않습니다.**", "**원인은 집단소송 광고다.**")


def t_bulk_row_dropped(tmp):
    """걸러내기는 했는데 **문서에 적지 않은** 꼴. 가장 흔한 실수다 -
    분석은 찾았는데 글에는 안 쓰는 것입니다."""
    row = ("| 세마글루타이드 | 2026-04 | 11,202 | **75.4%** | "
           "23일 3,665 · 26일 3,174 · 28일 1,608 |" + chr(10))
    patch_text(tmp, DOC, row, "")


def t_bulk_share_overstated(tmp):
    """문서의 집중도만 부풀린 꼴. 자료와 글이 갈린다."""
    patch_text(tmp, DOC, "**86.4%**", "**96.4%**")


def t_figure_missing(tmp):
    """그림을 지운 꼴."""
    (tmp / "figures" / "fig15_timeline.png").unlink()


CASES = [
    ("자료의 끝을 추출일까지 늘림", t_last_month_moved, "자료 상한"),
    ("추출일과의 차이를 0 으로", t_gap_hidden, "자료 상한"),
    ("절벽을 완만한 감소로 바꿈", t_cliff_is_gradual, "자료 상한"),
    ("끊긴 달 뒤에 전체 신고를 남김", t_cliff_only_one_drug, "자료 상한"),
    ("규칙을 자료에 맞춰 느슨하게", t_bulk_rule_loosened, "대량 제출"),
    ("집중도를 낮춰 적음", t_bulk_share_wrong, "대량 제출"),
    ("걸린 대량 제출 하나를 뺌", t_bulk_dropped, "대량 제출"),
    ("규칙을 안 넘는 달을 올림", t_bulk_invented, "대량 제출"),
    ("대량 제출을 전부 지움", t_all_bulk_erased, "대량 제출"),
    ("최종 수신일을 최초와 같게", t_followup_erased, "수신일"),
    ("보고 수를 사용량으로 적음", t_usage_claim, "문서"),
    ("대량 제출의 원인을 단정함", t_cause_asserted, "문서"),
    ("걸러낸 달을 문서에 안 적음", t_bulk_row_dropped, "문서"),
    ("문서의 집중도만 부풀림", t_bulk_share_overstated, "문서"),
    ("그림을 지움", t_figure_missing, "문서"),
]


def run(tmp: Path) -> tuple[int, str]:
    r = subprocess.run([sys.executable, RUNNER], cwd=tmp, capture_output=True,
                       text=True, encoding="utf-8", errors="replace")
    return r.returncode, (r.stdout or "") + (r.stderr or "")


def main() -> int:
    print("## 7단계 점검의 역방향 시험")
    print(f"   {len(CASES)}가지로 자료를 어긋나게 만들고, 점검이 잡는지 본다.")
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
                                ignore=shutil.ignore_patterns("__pycache__"))
            else:
                shutil.copy2(src, base / item)

        code, out = run(base)
        if code != 0 or reported_failure(out):
            print("[실패] 손대지 않은 사본에서 이미 어긋난다. 역방향 시험의 뜻이 없다.")
            print(out[-1500:])
            return 1
        print("   손대지 않은 사본: 통과")
        print()

        caught = 0
        for i, (name, fn, group) in enumerate(CASES, 1):
            work = Path(td) / f"case{i}"
            shutil.copytree(base, work)
            try:
                fn(work)
            except AssertionError as e:
                print(f"  {i:>3}. [준비실패] ({group}) {name} — {e}")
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
    print("  - 대량 제출의 원인 (자료 안에 없다. 사흘에 몰렸다는 사실까지만 센다)")
    print("  - 적재 주기가 분기라는 것 (FDA 문서의 말이고, 여기서는 끊긴 자리만 본다)")
    print("  - 한국 처방 자료와 급여 경과 (아직 레포에 없다)")
    return 0 if caught == len(CASES) else 1


if __name__ == "__main__":
    raise SystemExit(main())
