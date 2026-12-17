"""`We_Go_Rush.exe` 에서 상태 기계와 상수를 기계로 뽑아 출처 파일로 저장합니다.

    py -3.10 src/build_gameflow_source.py <We_Go_Rush.exe 경로>

산출
    data/sources/wegorush_flow.json

`build_step1_source.py` 가 논문 PDF 에 대해 하는 일을 실행 파일에 대해 합니다.
손으로 읽은 값을 문서에 바로 적지 않고, **기계가 뽑은 값과 그 근거(원본 줄 번호)** 를
먼저 파일로 남깁니다. 문서와 그림은 그 파일과 대조합니다(`src/verify_gameflow.py`).

읽기만 합니다. 실행 파일을 **실행하지 않습니다.**

    1. 파일 끝의 PyInstaller 쿠키(MEI...)를 찾아 보관 목록을 읽습니다.
    2. 목록의 항목을 zlib 로 풀어 주 스크립트와 자원 이름을 꺼냅니다.
    3. 주 스크립트는 marshal 로 직렬화된 코드 객체입니다. 이것을 읽으려면
       **빌드에 쓰인 파이썬과 같은 3.10 이어야 합니다.** 다른 버전에서는 종료코드 2 로 멈춥니다.
    4. 바이트코드를 훑어 상수·퀴즈 정답·`state` 대입을 줄 번호와 함께 모읍니다.

뽑는 값은 기계가 확정할 수 있는 것만입니다. 전이의 **뜻**(어떤 조건에서 어디로 가는지)은
사람이 읽어 `docs/게임내용.md` 1.2 절 표에 적고, 그 표가 가리키는 상태가 여기 모인
`state_assignments` 안에 실제로 있는지를 대조 도구가 확인합니다.

실행 파일은 139 MB 라 저장소에 없습니다. 그래서 이 스크립트는 CI 에서 돌지 않습니다.
파일을 가진 사람이 손으로 돌리고, 결과 JSON 만 커밋합니다.

종료코드 0 = 생성, 1 = 뽑기 실패, 2 = 파일 없음 또는 파이썬 버전 불일치.
"""
from __future__ import annotations

import dis
import hashlib
import json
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
OUT = ROOT / "data" / "sources" / "wegorush_flow.json"

PYI_COOKIE = b"MEI\014\013\012\013\016"
BUILD_PYTHON = (3, 10)

# 모듈 수준에서 이름에 바로 대입되는 상수
MODULE_CONSTS = ("FPS", "START_SCREEN_FPS", "TOTAL_QUIZ_COUNT",
                 "SPECIAL_REQUIRED_CORRECT", "quiz_interval",
                 "obstacle_spawn_interval", "invincible_duration")
# 함수 안에서 전역에 대입되는 상수 (함수 이름, 전역 이름)
FUNC_CONSTS = (("reset_game", "lives"), ("reset_game", "obstacle_speed"))


def unpack_carchive(exe: Path) -> dict[str, bytes]:
    """PyInstaller onefile 보관 목록을 풀어 {이름: 바이트} 로 돌려준다."""
    data = exe.read_bytes()
    pos = data.rfind(PYI_COOKIE)
    if pos < 0:
        raise SystemExit("PyInstaller 쿠키를 찾지 못했다. onefile 실행 파일이 아니다")
    pkg_len, toc_off, toc_len, _pyver = struct.unpack("!IIII", data[pos + 8:pos + 24])
    head = pos + 88 - pkg_len
    toc = data[head + toc_off: head + toc_off + toc_len]

    out: dict[str, bytes] = {}
    p = 0
    while p < len(toc):
        (slen,) = struct.unpack("!I", toc[p:p + 4])
        epos, csize, _usize, flag, _typ = struct.unpack("!IIIBc", toc[p + 4:p + 18])
        name = toc[p + 18:p + slen].split(b"\0")[0].decode("utf-8", "replace")
        blob = data[head + epos: head + epos + csize]
        if flag:
            try:
                blob = zlib.decompress(blob)
            except zlib.error:
                blob = b""
        out[name] = blob
        p += slen
    return out


def walk(code):
    """코드 객체와 그 안에 든 코드 객체를 모두 훑는다."""
    yield code
    for const in code.co_consts:
        if hasattr(const, "co_code"):
            yield from walk(const)


def instructions(code):
    """(명령, 그 명령이 속한 원본 줄 번호) 를 차례로 준다."""
    line = code.co_firstlineno
    for ins in dis.get_instructions(code):
        if ins.starts_line is not None:
            line = ins.starts_line
        yield ins, line


def extract(code) -> dict:
    found: dict = {"constants": {}, "quiz": [], "state_assignments": [], "assets": []}   # assets 는 아래에서 assets_in_code 로 바뀐다

    for c in walk(code):
        prev = None
        prev_line = 0
        pend_quiz = None
        win: list = []
        for ins, line in instructions(c):
            # --- 상수: LOAD_CONST 뒤의 STORE_NAME / STORE_GLOBAL ---
            if ins.opname in ("STORE_NAME", "STORE_GLOBAL") and prev is not None \
                    and prev.opname == "LOAD_CONST":
                name, val = ins.argval, prev.argval
                if c is code and name in MODULE_CONSTS:
                    found["constants"][name] = {
                        "value": val, "src_line": prev_line, "scope": "module"}
                for fname, gname in FUNC_CONSTS:
                    if c.co_name == fname and name == gname:
                        found["constants"][gname] = {
                            "value": val, "src_line": prev_line, "scope": fname}
                # --- state 대입 ---
                if name == "state" and isinstance(val, str):
                    found["state_assignments"].append({"state": val, "src_line": prev_line})

            # --- 속도 증가분. 네 명령이 모두 맞아야 합니다.
            #     LOAD obstacle_speed / LOAD_CONST 수 / INPLACE_ADD / STORE obstacle_speed
            #     느슨하게 "LOAD_CONST 실수 뒤의 INPLACE_ADD" 로 잡으면 바로 앞에 있는
            #     idle_time += 0.2 를 집습니다. 실제로 한 번 틀렸습니다 (트러블슈팅 21번).
            win.append((ins, line))
            if len(win) > 4:
                win.pop(0)
            if len(win) == 4:
                (i0, l0), (i1, _), (i2, _), (i3, _) = win
                if (i0.opname in ("LOAD_GLOBAL", "LOAD_NAME")
                        and i0.argval == "obstacle_speed"
                        and i1.opname == "LOAD_CONST" and isinstance(i1.argval, (int, float))
                        and i2.opname in ("INPLACE_ADD", "BINARY_OP")
                        and i3.opname in ("STORE_GLOBAL", "STORE_NAME")
                        and i3.argval == "obstacle_speed"):
                    found["constants"]["obstacle_speed_step"] = {
                        "value": i1.argval, "src_line": l0, "scope": "게임 루프"}

            # --- 퀴즈: 'assets/quizN.png' 뒤에 처음 나오는 'O' 또는 'X' ---
            if ins.opname == "LOAD_CONST" and isinstance(ins.argval, str):
                v = ins.argval
                if v.startswith("assets/"):
                    found["assets"].append(v)
                    if v.startswith("assets/quiz") and v.endswith(".png"):
                        pend_quiz = (v, line)
                elif pend_quiz and v in ("O", "X"):
                    img, _ = pend_quiz
                    found["quiz"].append({
                        "index": int("".join(ch for ch in img if ch.isdigit())),
                        "image": img, "answer": v, "src_line": line})
                    pend_quiz = None

            prev, prev_line = ins, line

    found["assets_in_code"] = sorted(set(found.pop("assets")))
    found["quiz"].sort(key=lambda q: q["index"])
    return found


def check(found: dict) -> list[str]:
    """뽑기가 성공했는지 본다. 비면 바로 알아야 한다."""
    bad = []
    for name in MODULE_CONSTS + tuple(g for _, g in FUNC_CONSTS) + ("obstacle_speed_step",):
        if name not in found["constants"]:
            bad.append(f"상수 {name} 을 찾지 못했다")
    if len(found["quiz"]) != 6:
        bad.append(f"퀴즈가 6개가 아니라 {len(found['quiz'])}개다")
    if {q["answer"] for q in found["quiz"]} - {"O", "X"}:
        bad.append("퀴즈 정답에 O·X 가 아닌 값이 있다")
    states = {a["state"] for a in found["state_assignments"]}
    if len(states) < 6:
        bad.append(f"state 대입에서 찾은 상태가 {len(states)}개뿐이다")
    return bad


def main() -> int:
    if len(sys.argv) != 2:
        print(__doc__)
        return 2
    if sys.version_info[:2] != BUILD_PYTHON:
        print(f"[미달] 이 스크립트는 파이썬 {BUILD_PYTHON[0]}.{BUILD_PYTHON[1]} 이 필요하다. "
              f"지금은 {sys.version_info[0]}.{sys.version_info[1]} 이다.\n"
              "       marshal 형식이 버전마다 달라 다른 버전에서는 코드 객체를 읽지 못한다.\n"
              "       uv python install 3.10 으로 받은 뒤 그 파이썬으로 실행한다.")
        return 2
    exe = Path(sys.argv[1])
    if not exe.is_file():
        print(f"[미달] 실행 파일이 없다: {exe}")
        return 2

    raw = exe.read_bytes()
    sha = hashlib.sha256(raw).hexdigest()
    members = unpack_carchive(exe)

    main_name = exe.stem
    if main_name not in members:
        cand = [k for k, v in members.items() if v[:1] == b"\xe3" and "pyi" not in k]
        if len(cand) != 1:
            print(f"[실패] 주 스크립트를 고르지 못했다: {cand}")
            return 1
        main_name = cand[0]

    try:
        code = marshal.loads(members[main_name])
    except ValueError as e:
        print(f"[실패] 코드 객체를 읽지 못했다 ({e}). 파이썬 버전을 확인한다.")
        return 1

    found = extract(code)
    bad = check(found)
    for line in bad:
        print(f"  [실패] {line}")
    if bad:
        return 1

    doc = {
        "built_by": "src/build_gameflow_source.py",
        "note": "실행 파일에서 기계로 뽑은 값이다. 손으로 고치지 않는다. "
                "전이의 뜻은 docs/게임내용.md 1.2 절 표에 사람이 적고, "
                "src/verify_gameflow.py 가 이 파일과 대조한다.",
        "source_exe": {
            "name": exe.name,
            "bytes": len(raw),
            "sha256": sha,
            "packer": "PyInstaller onefile",
            "build_python": f"{BUILD_PYTHON[0]}.{BUILD_PYTHON[1]}",
            "main_script": main_name,
            "n_members": len(members),
        },
        "extracted_with": f"python {sys.version.split()[0]} / dis · marshal",
        "constants": found["constants"],
        "quiz": found["quiz"],
        "state_assignments": found["state_assignments"],
        "states": sorted({a["state"] for a in found["state_assignments"]}),
        "assets_in_code": found["assets_in_code"],
    }
    OUT.parent.mkdir(parents=True, exist_ok=True)
    # newline 을 LF 로 고정합니다. 윈도의 기본값은 CRLF 라, 같은 실행 파일로 다시 만들어도
    # 줄바꿈만 달라집니다. .gitattributes 가 LF 로 정규화해 git 은 조용하지만, 파일 자체의
    # sha256 은 달라져 "같은 입력이면 같은 바이트" 가 깨집니다. sort_keys 도 같은 이유입니다.
    OUT.write_text(json.dumps(doc, ensure_ascii=False, indent=1, sort_keys=True) + "\n",
                   encoding="utf-8", newline="\n")
    print(f"썼다: {OUT.relative_to(ROOT)}")
    print(f"  상수 {len(found['constants'])}개, 퀴즈 {len(found['quiz'])}개, "
          f"state 대입 {len(found['state_assignments'])}곳, "
          f"상태 {len(doc['states'])}개, "
          f"코드에 적힌 자원 이름 {len(found['assets_in_code'])}개")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
