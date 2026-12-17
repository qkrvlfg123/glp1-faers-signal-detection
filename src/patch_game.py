"""`We_Go_Rush.exe` 의 2번 문항을 고쳐 새 실행 파일을 만듭니다.

    py -3.10 src/patch_game.py <원본 exe> <결과 exe>

무엇을 왜 고치는지는 [`docs/게임내용.md`](../docs/게임내용.md) 2.2 절에 근거와 함께 있습니다.
요약하면 두 가지입니다.

    1. assets/quiz2.png 의 **글만** 다시 그립니다. 틀·테두리·배경 무늬는 건드리지 않습니다.
    2. 그 문항의 정답을 X 에서 O 로 바꿉니다. 바이트코드 **한 바이트**만 고칩니다.

정답 'X' 는 1·2·3·5·6번이 **같은 상수를 공유합니다**(`co_consts[65]`). 그래서 상수표를
고치면 다섯 문항이 한꺼번에 뒤집힙니다. 대신 2번 자리의 `LOAD_CONST` **인자 바이트**를
65 에서 70(`'O'`)으로 바꿉니다. 그 한 문항만 움직입니다.

문항을 새로 **더하지 않습니다.** 2번을 O 로 돌리면 "올바른 방향을 알려 주는 문항이 하나도
없습니다" 는 문제가 함께 풀리므로, `TOTAL_QUIZ_COUNT` 와 `SPECIAL_REQUIRED_CORRECT` 를 건드릴
이유가 없습니다. 바이트코드의 목록 구조를 바꾸는 일도 피합니다. 정답 분포만 O 1·X 5 에서
O 2·X 4 로 바뀌고, 승리 문턱 4/6 은 그대로입니다.

원본은 **읽기만 합니다.** 결과는 반드시 다른 경로에 씁니다. 같은 경로를 주면 멈춥니다.
실행 파일을 **실행하지 않습니다.**

marshal 형식이 버전마다 달라 **파이썬 3.10** 이 필요합니다. 실행 파일이 저장소에 없으므로
CI 에서 돌지 않습니다. 만든 뒤에는 `src/verify_patched_game.py` 로 확인합니다.

종료코드 0 = 만들었습니다, 1 = 고치지 못했습니다, 2 = 인자·파일·파이썬 버전 문제.
"""
from __future__ import annotations

import hashlib
import io
import marshal
import struct
import sys
import zlib
from pathlib import Path

for _s in (sys.stdout, sys.stderr):
    try:
        _s.reconfigure(encoding="utf-8")
    except Exception:
        pass

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from build_gameflow_source import PYI_COOKIE, BUILD_PYTHON      # noqa: E402

QUIZ_PNG = "assets/quiz2.png"
MAIN = "We_Go_Rush"

# --- 고칠 자리 ----------------------------------------------------------------
# 2번 문항의 정답을 싣는 LOAD_CONST 의 바이트 위치와 값. 숫자를 그냥 믿지 않고,
# 아래에서 바이트코드를 다시 읽어 정말 그 자리가 맞는지 확인한 뒤에 고칩니다.
ANSWER_OPARG_OFFSET = 859        # co_code 안에서 LOAD_CONST 의 인자 바이트
CONST_X, CONST_O = 65, 70        # co_consts 의 'X' 와 'O' 자리
LOAD_CONST = 100                 # opcode

# --- 새 문장 ------------------------------------------------------------------
# 근거: WEGOVY US PI, Revised 1/2026, 2.2 Recommended Dosage, Table 1
#   1~4주 0.25 mg / 5~8주 0.5 / 9~12주 1 / 13~16주 1.7 / 17주~ 유지
#   "The maintenance dosage ... is either 2.4 mg (recommended) or 1.7 mg once weekly."
# 증량 일정과 권장 유지 용량만 말하므로 O 가 분명합니다.
NEW_LINES = ["0.25mg에서 시작해", "4주 간격으로 올리고,", "권장 유지 용량은", "2.4mg이다."]

# quiz2.png 에서 글을 지우고 다시 쓸 구역. 안쪽 글상자 안이고, 테두리는 건드리지 않습니다.
TEXT_BOX = (262, 528, 1000, 862)
TEXT_CENTER_X = 628
KO_FONTS = [r"C:\Windows\Fonts\NanumGothicExtraBold.ttf",
            r"C:\Windows\Fonts\NanumGothicBold.ttf",
            r"C:\Windows\Fonts\malgunbd.ttf"]


# ---------------------------------------------------------------- 보관 목록
def read_archive(data: bytes):
    """(머리 바이트, 항목 목록, pyver, pylib) 를 돌려준다. 항목은 원본 바이트 그대로다."""
    pos = data.rfind(PYI_COOKIE)
    if pos < 0:
        raise SystemExit("PyInstaller 쿠키를 찾지 못했다. onefile 실행 파일이 아니다")
    pkg_len, toc_off, toc_len, pyver = struct.unpack("!IIII", data[pos + 8:pos + 24])
    pylib = data[pos + 24:pos + 88]
    head = pos + 88 - pkg_len
    toc = data[head + toc_off: head + toc_off + toc_len]

    items = []
    p = 0
    while p < len(toc):
        (slen,) = struct.unpack("!I", toc[p:p + 4])
        epos, csize, usize, flag, typ = struct.unpack("!IIIBc", toc[p + 4:p + 18])
        name_tail = toc[p + 18:p + slen]
        name = name_tail.split(b"\0")[0].decode("utf-8", "replace")
        items.append({"name": name, "name_tail": name_tail, "slen": slen,
                      "csize": csize, "usize": usize, "flag": flag, "typ": typ,
                      "raw": data[head + epos: head + epos + csize]})
        p += slen
    return data[:head], items, pyver, pylib


def write_archive(headbytes: bytes, items, pyver: int, pylib: bytes) -> bytes:
    """항목을 차례로 깔고 목록과 쿠키를 새로 만든다."""
    body = io.BytesIO()
    toc = io.BytesIO()
    for it in items:
        epos = body.tell()
        body.write(it["raw"])
        toc.write(struct.pack("!IIIIBc", it["slen"], epos, it["csize"],
                              it["usize"], it["flag"], it["typ"]))
        toc.write(it["name_tail"])
    toc_off = body.tell()
    toc_bytes = toc.getvalue()
    pkg_len = toc_off + len(toc_bytes) + 88
    cookie = PYI_COOKIE + struct.pack("!IIII", pkg_len, toc_off, len(toc_bytes), pyver) + pylib
    return headbytes + body.getvalue() + toc_bytes + cookie


# ---------------------------------------------------------------- 그림 고치기
def redraw_quiz(png: bytes) -> bytes:
    """글만 지우고 새 문장을 쓴다. 바탕 명암은 줄마다 그 줄에서 구한다."""
    import numpy as np
    from PIL import Image, ImageDraw, ImageFont

    im = Image.open(io.BytesIO(png)).convert("RGBA")
    a = np.asarray(im).astype(int)
    x0, y0, x1, y1 = TEXT_BOX
    for y in range(y0, y1):
        row = a[y, x0:x1, :3]
        s = row.sum(axis=1)
        bg = row[(s > 60) & (s < 420)]        # 흰 글자와 검은 외곽선을 뺀 나머지
        if len(bg) >= 40:
            a[y, x0:x1, :3] = np.median(bg, axis=0).astype(int)
    im = Image.fromarray(a.astype("uint8"), "RGBA")

    path = next((f for f in KO_FONTS if Path(f).is_file()), None)
    if path is None:
        raise SystemExit(f"[미달] 한국어 굵은 글꼴을 찾지 못했다: {KO_FONTS}")

    # 가로만 맞추면 안 됩니다. 네 줄이 글상자보다 높아져 아래 테두리를 넘었습니다.
    # 처음에 그렇게 그렸고 src/verify_patched_game.py 가 잡았습니다 (docs/트러블슈팅.md 25번).
    d = ImageDraw.Draw(im)
    for size in range(78, 30, -2):
        font = ImageFont.truetype(path, size)
        pitch = int(size * 1.30)
        wide = max(d.textlength(t, font=font) for t in NEW_LINES) <= (x1 - x0) - 40
        tall = pitch * len(NEW_LINES) <= (y1 - y0)
        if wide and tall:
            break
    top = (y0 + y1) // 2 - pitch * len(NEW_LINES) // 2
    for i, text in enumerate(NEW_LINES):
        d.text((TEXT_CENTER_X, top + i * pitch + pitch // 2), text, font=font,
               fill=(255, 255, 255, 255), anchor="mm",
               stroke_width=max(4, size // 11), stroke_fill=(0, 0, 0, 255))

    buf = io.BytesIO()
    im.save(buf, format="PNG", optimize=True)
    print(f"  글꼴 {Path(path).name} {size}px, {len(NEW_LINES)}줄")
    return buf.getvalue()


# ------------------------------------------------------------ 바이트코드 고치기
def patch_answer(blob: bytes) -> bytes:
    """2번 문항의 정답을 싣는 LOAD_CONST 인자 한 바이트를 바꾼다."""
    code = marshal.loads(blob)
    co = code.co_code
    off = ANSWER_OPARG_OFFSET

    if co[off - 1] != LOAD_CONST:
        raise SystemExit(f"[미달] {off - 1} 자리가 LOAD_CONST 가 아니다 ({co[off - 1]})")
    if co[off] != CONST_X:
        raise SystemExit(f"[미달] 인자가 {CONST_X} 가 아니다 ({co[off]}). "
                         "이미 고쳤거나 다른 판의 실행 파일이다")
    if code.co_consts[CONST_X] != "X" or code.co_consts[CONST_O] != "O":
        raise SystemExit("[미달] 상수 자리가 기대와 다르다")

    # 정말 2번 문항의 자리인지, 바로 앞에서 quiz2.png 를 싣는지 확인합니다
    window = co[off - 60:off]
    want = bytes([LOAD_CONST, code.co_consts.index("assets/quiz2.png")])
    if want not in window:
        raise SystemExit("[미달] 이 자리 앞에서 quiz2.png 를 싣지 않는다. 자리를 잘못 잡았다")

    hit = blob.find(co)
    if hit < 0 or blob.find(co, hit + 1) >= 0:
        raise SystemExit("[미달] co_code 가 블롭 안에서 한 번 나오지 않는다")

    out = bytearray(blob)
    out[hit + off] = CONST_O
    check = marshal.loads(bytes(out))
    answers = [c for c in _quiz_answers(check)]
    if answers != ["X", "O", "X", "O", "X", "X"]:
        raise SystemExit(f"[미달] 고친 뒤 정답이 기대와 다르다: {answers}")
    print(f"  co_code[{off}] {CONST_X} -> {CONST_O}  (한 바이트)")
    return bytes(out)


def _quiz_answers(code) -> list[str]:
    """'assets/quizN.png' 뒤에 처음 나오는 O/X 를 차례로 모은다."""
    import dis
    out, pend = [], None
    for ins in dis.get_instructions(code):
        if ins.opname == "LOAD_CONST" and isinstance(ins.argval, str):
            v = ins.argval
            if v.startswith("assets/quiz") and v.endswith(".png"):
                pend = v
            elif pend and v in ("O", "X"):
                out.append(v)
                pend = None
    return out


# ---------------------------------------------------------------------- 실행
def main() -> int:
    if len(sys.argv) != 3:
        print(__doc__)
        return 2
    if sys.version_info[:2] != BUILD_PYTHON:
        print(f"[미달] 파이썬 {BUILD_PYTHON[0]}.{BUILD_PYTHON[1]} 이 필요하다. "
              f"지금은 {sys.version_info[0]}.{sys.version_info[1]} 이다")
        return 2
    src, dst = Path(sys.argv[1]), Path(sys.argv[2])
    if not src.is_file():
        print(f"[미달] 원본이 없다: {src}")
        return 2
    if dst.resolve() == src.resolve():
        print("[미달] 결과를 원본과 같은 경로에 쓸 수 없다. 원본은 읽기만 한다")
        return 2

    data = src.read_bytes()
    print(f"원본 {src.name}  {len(data):,} 바이트  sha256 {hashlib.sha256(data).hexdigest()[:16]}…")
    headbytes, items, pyver, pylib = read_archive(data)
    print(f"  머리(부트로더) {len(headbytes):,} 바이트, 보관 항목 {len(items)}개")

    done = set()
    for it in items:
        if it["name"].replace("\\", "/") == QUIZ_PNG:
            raw = zlib.decompress(it["raw"]) if it["flag"] else it["raw"]
            new = redraw_quiz(raw)
            it["usize"] = len(new)
            it["raw"] = zlib.compress(new, 9) if it["flag"] else new
            it["csize"] = len(it["raw"])
            done.add("png")
        elif it["name"] == MAIN:
            raw = zlib.decompress(it["raw"]) if it["flag"] else it["raw"]
            new = patch_answer(raw)
            it["usize"] = len(new)
            it["raw"] = zlib.compress(new, 9) if it["flag"] else new
            it["csize"] = len(it["raw"])
            done.add("code")

    missing = {"png", "code"} - done
    if missing:
        print(f"[미달] 고칠 항목을 찾지 못했다: {sorted(missing)}")
        return 1

    out = write_archive(headbytes, items, pyver, pylib)
    if out[:len(headbytes)] != headbytes:
        print("[미달] 부트로더가 바뀌었다")
        return 1
    dst.write_bytes(out)
    print(f"\n썼다: {dst}  {len(out):,} 바이트  "
          f"sha256 {hashlib.sha256(out).hexdigest()[:16]}…")
    print(f"원본 대비 {len(out) - len(data):+,} 바이트")
    print("\n확인: py -3.10 src/verify_patched_game.py <원본> <결과>")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
