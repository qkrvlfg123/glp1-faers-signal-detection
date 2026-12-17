"""줄 목록으로 최소 PDF 를 만듭니다. 역방향 시험이 합성 원문을 쓰기 위한 것입니다.

바깥 라이브러리를 쓰지 않습니다. PDF 는 글자 기반 형식이라 손으로 쓸 수 있고, 한 줄마다
`Tj` 와 `T*` 를 내보내면 pypdf 가 **줄 단위로 그대로** 뽑습니다. 그 성질에 기대어
`build_step1_source.parse()` 가 보는 줄 구조를 재현합니다.

Helvetica 는 latin-1 바깥 글자를 담지 못합니다. 그래서 `-` 같은 아스키로 씁니다 -
`parse()` 의 0 행 규칙이 붙임표도 받습니다.
"""
from __future__ import annotations

from pathlib import Path

PER_PAGE = 46


def make_pdf(path: Path, lines: list[str]) -> None:
    pages = [lines[i:i + PER_PAGE] for i in range(0, len(lines), PER_PAGE)] or [[]]
    objs: dict[int, bytes] = {}
    kids: list[int] = []
    nxt = 4
    for pg in pages:
        body = ["BT", "/F1 9 Tf", "12 TL", "1 0 0 1 40 750 Tm"]
        for ln in pg:
            esc = (ln.replace(chr(92), chr(92) * 2)
                     .replace("(", chr(92) + "(")
                     .replace(")", chr(92) + ")"))
            body += [f"({esc}) Tj", "T*"]
        body.append("ET")
        stream = (chr(10).join(body)).encode("latin-1", "replace")
        cid, pid = nxt, nxt + 1
        objs[cid] = b"<< /Length %d >>\nstream\n%s\nendstream" % (len(stream), stream)
        objs[pid] = (f"<< /Type /Page /Parent 2 0 R /MediaBox [0 0 612 792] "
                     f"/Resources << /Font << /F1 3 0 R >> >> "
                     f"/Contents {cid} 0 R >>").encode()
        kids.append(pid)
        nxt += 2
    objs[1] = b"<< /Type /Catalog /Pages 2 0 R >>"
    objs[2] = ("<< /Type /Pages /Count %d /Kids [%s] >>"
               % (len(kids), " ".join(f"{k} 0 R" for k in kids))).encode()
    objs[3] = b"<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica >>"
    out = bytearray(b"%PDF-1.4\n")
    off: dict[int, int] = {}
    for n in sorted(objs):
        off[n] = len(out)
        out += b"%d 0 obj\n" % n + objs[n] + b"\nendobj\n"
    xref = len(out)
    top = max(objs) + 1
    out += b"xref\n0 %d\n0000000000 65535 f \n" % top
    for n in range(1, top):
        out += b"%010d 00000 n \n" % off.get(n, 0)
    out += (b"trailer\n<< /Size %d /Root 1 0 R >>\nstartxref\n%d\n%%%%EOF\n"
            % (top, xref))
    Path(path).write_bytes(bytes(out))
