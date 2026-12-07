# -*- coding: utf-8 -*-
"""README.md 의 결과 절들을 모아 보고서 PDF 를 만든다.

README -> docs/보고서.html -> docs/보고서.pdf. PDF 는 Chrome 의 print-to-pdf 로 만든다.
실행:  python docs/make_report_pdf.py
의존성 없음(표준 라이브러리 + Chrome).

**수치를 옮겨 적지 않는다.** 절을 README 에서 그대로 떼어 오므로 PDF 와 README 의 값이
어긋날 수 없다. 담는 절은 SECTIONS 에 적었고, 빠진 절(7 재현 방법, 9 시기 보정을 시도하고
실패한 기록, 부록 A·C)은 저장소에 그대로 있다. 절 번호는 README 와 같게 두어 서로 짚을 수
있게 했다.
"""
import html as _html
import re
import subprocess
import sys
from pathlib import Path

DOCS = Path(__file__).resolve().parent
ROOT = DOCS.parent
MD = ROOT / "README.md"
HTML = DOCS / "보고서.html"
PDF = DOCS / "보고서.pdf"

TITLE = "GLP-1 수용체작용제 네 약물 비교 - 기전의 예측을 공개 자료로 시험한다"

# PDF 에 담는 절. README 의 "## " 제목 앞부분으로 고른다.
SECTIONS = [
    "0. 요약",
    "1. 배경",
    "2. 데이터",
    "3. 방법",
    "4. 결과",
    "5. 방법 자체의 점검",
    "6. 한계",
    "8. O/X 문항에 근거를 붙인 표",
    "부록 B.",
    "참고문헌",
]

CHROME_CANDIDATES = [
    r"C:\Program Files\Google\Chrome\Application\chrome.exe",
    r"C:\Program Files (x86)\Google\Chrome\Application\chrome.exe",
    "/usr/bin/google-chrome",
    "/usr/bin/chromium",
]

CSS = """
@page { size: A4; margin: 17mm 15mm 16mm; }
* { box-sizing: border-box; }
body { font-family: 'Malgun Gothic','맑은 고딕',sans-serif; font-size: 10pt; line-height: 1.68;
       color: #1d242b; margin: 0; -webkit-print-color-adjust: exact; print-color-adjust: exact; }
h1 { font-size: 16.5pt; font-weight: 800; letter-spacing: -.3px; margin: 0 0 14px;
     padding-bottom: 6px; border-bottom: 2px solid #1d242b; page-break-before: always; page-break-after: avoid; }
h1.title { page-break-before: avoid; font-size: 20pt; border-bottom: none; margin-bottom: 6px; }
h2 { font-size: 12.5pt; font-weight: 800; margin: 18px 0 7px; padding-left: 8px;
     border-left: 4px solid #2f6690; page-break-after: avoid; }
h3 { font-size: 11pt; font-weight: 800; margin: 14px 0 6px; color: #2f4858; page-break-after: avoid; }
p { margin: 0 0 8px; text-align: justify; }
.lead { color: #55626e; font-size: 10.5pt; margin-bottom: 2px; }
blockquote { margin: 10px 0; padding: 8px 12px; border-left: 3px solid #b9c6d2;
             background: #f6f8fa; color: #3d4954; }
blockquote p:last-child { margin-bottom: 0; }
table { width: 100%; border-collapse: collapse; margin: 8px 0 12px; font-size: 8.8pt;
        page-break-inside: avoid; }
th, td { border: 1px solid #c3cedb; padding: 4px 6px; vertical-align: top; text-align: left; }
th { background: #eef3f8; font-weight: 700; }
tr:nth-child(even) td { background: #fafbfd; }
figure { margin: 10px 0 14px; page-break-inside: avoid; }
figure .cap { font-size: 9.2pt; font-weight: 700; color: #2f4858; margin-bottom: 5px; }
/* 세로로 긴 그림은 높이를 묶는다. 안 묶으면 그림 한 장이 쪽 높이를 거의 다 먹어
   통째로 다음 쪽으로 밀리고, 앞 쪽이 비어 버린다(그림 11·22·26·35·36·40). */
img { display: block; max-width: 100%; max-height: 145mm; width: auto; height: auto;
      margin: 0 auto; border: 1px solid #dde4ec; }
code { font-family: Consolas,'Courier New',monospace; font-size: 9pt;
       background: #f1f4f7; padding: 1px 4px; border-radius: 3px; }
pre.ascii { font-family: Consolas,'D2Coding','Malgun Gothic',monospace; font-size: 9pt; line-height: 1.5;
            background: #f6f8fa; border: 1px solid #e1e7ee; border-radius: 4px; padding: 9px 12px;
            margin: 8px 0 12px; white-space: pre; overflow-x: hidden; page-break-inside: avoid; }
hr { border: 0; border-top: 1px solid #dde4ec; margin: 14px 0; }
"""

INLINE_CODE = re.compile(r"`([^`]+)`")
BOLD = re.compile(r"\*\*(.+?)\*\*")
ITALIC = re.compile("\\*([^*\\n]+?)\\*")
LINK = re.compile(r"\[([^\]]+)\]\(([^)]+)\)")
IMAGE_LINE = re.compile(r"^!\[([^\]]*)\]\(([^)]+)\)$")
BOX = re.compile(r"[┌┐└┘├┤┬┴┼]")


def inline(text):
    """인라인 마크다운 -> HTML. 코드 조각을 먼저 빼 두어 그 안은 건드리지 않는다."""
    slots = []

    def stash(m):
        slots.append("<code>%s</code>" % _html.escape(m.group(1)))
        return "\x00%d\x00" % (len(slots) - 1)

    text = INLINE_CODE.sub(stash, text)
    text = _html.escape(text)
    text = BOLD.sub(r"<strong>\1</strong>", text)
    text = ITALIC.sub(r"<em>\1</em>", text)
    text = LINK.sub(r'<a href="\2">\1</a>', text)
    text = text.replace("\\~", "~").replace("\\*", "*").replace("\\_", "_")
    for i, frag in enumerate(slots):
        text = text.replace("\x00%d\x00" % i, frag)
    return text


def split_row(line):
    return [c.strip() for c in line.strip().strip("|").split("|")]


def is_sep(line):
    return bool(re.match(r"^\|?[\s:|-]+\|[\s:|-]*$", line.strip())) and "-" in line


def select(md):
    """README 에서 SECTIONS 에 적은 절만 떼어 온다. 못 찾은 절이 있으면 멈춘다."""
    lines = md.split(chr(10))
    kept, taking, found = [], False, []
    for ln in lines:
        if ln.startswith("## "):
            head = ln[3:].strip()
            taking = any(head.startswith(t) for t in SECTIONS)
            if taking:
                found.append(head)
        elif ln.startswith("# "):
            taking = False          # PART 구분선과 부록 머리는 담지 않는다
        if taking:
            kept.append(ln)
    missing = [t for t in SECTIONS if not any(h.startswith(t) for h in found)]
    if missing:
        sys.exit("README 에서 못 찾은 절: %s" % missing)
    body = chr(10).join(kept)
    # 그림 경로: README 는 저장소 뿌리 기준, HTML 은 docs/ 에 놓인다
    body = body.replace("](figures/", "](../figures/")
    return body, found


def unwrap(md):
    """줄바꿈으로 감싸 쓴 문단을 한 줄로 잇는다.

    README 는 한 문단을 여러 줄에 나눠 쓴다. 줄마다 문단으로 바꾸면 **굵게** 가 줄을
    넘을 때 별표가 그대로 보이고, 문단 사이가 줄마다 벌어진다.
    """
    starts = ("#", ">", "|", "!", "-", "*", "+", "`")

    def special(ln):
        t = ln.strip()
        if not t or t.startswith(starts):
            return True
        if BOX.search(ln):
            return True
        head = t.split(". ")[0]
        return head.isdigit() and ". " in t     # 1. 2. 3. 번호 목록

    out, buf = [], ""
    for ln in md.split(chr(10)):
        if not ln.strip():
            if buf:
                out.append(buf)
                buf = ""
            out.append("")
        elif special(ln):
            if buf:
                out.append(buf)
            buf = ln.rstrip()
        else:
            buf = (buf + " " + ln.strip()) if buf else ln.rstrip()
    if buf:
        out.append(buf)
    return chr(10).join(out)


def convert(md):
    md = unwrap(md)
    lines = md.split("\n")
    out, i, first_h1 = [], 0, True
    while i < len(lines):
        raw = lines[i]
        line = raw.strip()

        if not line:
            i += 1
            continue

        if line.startswith("#"):
            level = len(line) - len(line.lstrip("#"))
            text = inline(line[level:].strip())
            if level == 1 and first_h1:
                out.append('<h1 class="title">%s</h1>' % text)
                first_h1 = False
            else:
                out.append("<h%d>%s</h%d>" % (min(level, 4), text, min(level, 4)))
            i += 1
            continue

        # 선으로 그린 도식: 들여쓰기와 줄바꿈을 그대로 둬야 모양이 유지된다
        if BOX.search(raw):
            buf = []
            while i < len(lines) and lines[i].strip():
                buf.append(lines[i])
                i += 1
            if len(buf) > 1:
                joined = chr(10).join(buf)
                out.append('<pre class="ascii">%s</pre>' % _html.escape(joined))
                continue
            line, raw, i = buf[0].strip(), buf[0], i - 1

        if line == "---":
            out.append("<hr>")
            i += 1
            continue

        # 표
        if line.startswith("|") and i + 1 < len(lines) and is_sep(lines[i + 1]):
            head = split_row(line)
            i += 2
            body = []
            while i < len(lines) and lines[i].strip().startswith("|"):
                body.append(split_row(lines[i]))
                i += 1
            out.append("<table><thead><tr>%s</tr></thead><tbody>%s</tbody></table>" % (
                "".join("<th>%s</th>" % inline(c) for c in head),
                "".join("<tr>%s</tr>" % "".join("<td>%s</td>" % inline(c) for c in r) for r in body),
            ))
            continue

        # 그림: 캡션 문단(**[그림 n]** …) 과 이미지를 한 덩어리로 묶어 쪽이 갈리지 않게 한다
        cap = None
        if line.startswith("**[") and i + 1 < len(lines):
            nxt = i + 1
            while nxt < len(lines) and not lines[nxt].strip():
                nxt += 1
            if nxt < len(lines) and IMAGE_LINE.match(lines[nxt].strip()):
                cap, i = line, nxt
                line = lines[i].strip()

        m = IMAGE_LINE.match(line)
        if m:
            alt, src = m.group(1), m.group(2)
            parts = ['<figure>']
            if cap:
                parts.append('<div class="cap">%s</div>' % inline(cap))
            parts.append('<img src="%s" alt="%s">' % (src, _html.escape(alt)))
            parts.append("</figure>")
            out.append("".join(parts))
            i += 1
            continue

        if line.startswith("> "):
            buf = []
            while i < len(lines) and lines[i].strip().startswith("> "):
                buf.append(lines[i].strip()[2:])
                i += 1
            out.append("<blockquote><p>%s</p></blockquote>" % inline(" ".join(buf)))
            continue

        head = line.split(". ")[0]
        if head.isdigit() and ". " in line:
            buf = []
            while i < len(lines):
                t = lines[i].strip()
                h = t.split(". ")[0]
                if not (h.isdigit() and ". " in t):
                    break
                buf.append((h, t[len(h) + 2:]))
                i += 1
            out.append("<ol>%s</ol>" % "".join(
                '<li value="%s">%s</li>' % (n, inline(b)) for n, b in buf))
            continue

        if line.startswith("- "):
            buf = []
            while i < len(lines) and lines[i].strip().startswith("- "):
                buf.append(lines[i].strip()[2:])
                i += 1
            out.append("<ul>%s</ul>" % "".join("<li>%s</li>" % inline(b) for b in buf))
            continue

        out.append("<p>%s</p>" % inline(line))
        i += 1
    return chr(10).join(out)


def find_chrome():
    for c in CHROME_CANDIDATES:
        if Path(c).exists():
            return c
    sys.exit("Chrome 을 찾지 못했다. CHROME_CANDIDATES 에 경로를 추가할 것.")


def main():
    md = MD.read_text(encoding="utf-8")
    body, found = select(md)
    lead = ("README 의 결과 절을 그대로 모은 것이다. 절 번호는 README 와 같다. "
            "재현 명령(7절), 시기 보정을 시도하고 실패한 기록(9절), 폴더 구조와 게임 출발점"
            "(부록 A·C)은 저장소에 있다.")
    nl = chr(10)
    head = "# " + TITLE + nl + nl + "*" + lead + "*" + nl + nl
    HTML.write_text(
        "<!DOCTYPE html>" + chr(10) + '<html lang="ko"><head><meta charset="utf-8">' + chr(10) +
        "<title>%s</title>" % _html.escape(TITLE) + chr(10) +
        "<style>%s</style></head><body>" % CSS + chr(10) +
        convert(head + body) + chr(10) + "</body></html>" + chr(10),
        encoding="utf-8",
    )
    subprocess.run([
        find_chrome(), "--headless=new", "--disable-gpu", "--no-pdf-header-footer",
        "--print-to-pdf=%s" % PDF, HTML.as_uri(),
    ], check=True)
    pages = PDF.read_bytes().count(b"/Type /Page")
    print("담은 절 %d개: %s" % (len(found), ", ".join(h.split(" ")[0] for h in found)))
    print("PDF:", PDF, PDF.stat().st_size, "bytes", pages, "쪽쯤")


if __name__ == "__main__":
    main()
