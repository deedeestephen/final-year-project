"""Build the final report .docx from the Markdown chapters in this folder.

Run: python docs/final-report/build_report.py
Handles: headings (#, ##, ###), paragraphs, bullet lists, pipe tables,
figure lines ![Figure x.y: caption](path), **bold**, *italic*, `code`.
HTML comments are skipped. The title-page placeholders for the contents
and lists of figures and tables are replaced by generated lists.
"""
import re
import sys
from pathlib import Path

from docx import Document
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from docx.shared import Cm, Pt

HERE = Path(__file__).resolve().parent
FILES = [
    "00-front-matter.md", "01-introduction.md", "02-literature-review.md",
    "03-analysis-and-design.md", "04-implementation-and-testing.md",
    "05-conclusion.md", "06-references.md",
]
OUT = HERE / "PCa-mHealth-final-report-draft.docx"
INLINE = re.compile(r"(\*\*[^*]+\*\*|\*[^*\s][^*]*\*|`[^`]+`)")


def add_runs(par, text):
    for part in INLINE.split(text):
        if not part:
            continue
        if part.startswith("**") and part.endswith("**"):
            par.add_run(part[2:-2]).bold = True
        elif part.startswith("`") and part.endswith("`"):
            r = par.add_run(part[1:-1])
            r.font.name = "Consolas"
        elif part.startswith("*") and part.endswith("*") and len(part) > 2:
            par.add_run(part[1:-1]).italic = True
        else:
            par.add_run(part)


def add_toc(doc):
    par = doc.add_paragraph()
    run = par.add_run()
    for kind, txt in (("begin", None), (None, 'TOC \\o "1-2" \\h \\z \\u'), ("separate", None)):
        if kind:
            el = OxmlElement("w:fldChar")
            el.set(qn("w:fldCharType"), kind)
        else:
            el = OxmlElement("w:instrText")
            el.set(qn("xml:space"), "preserve")
            el.text = txt
        run._r.append(el)
    run.add_text("[Right-click and choose Update field to build the table of contents.]")
    el = OxmlElement("w:fldChar")
    el.set(qn("w:fldCharType"), "end")
    run._r.append(el)


def main():
    doc = Document()
    sec = doc.sections[0]
    sec.page_width, sec.page_height = Cm(21), Cm(29.7)
    for side in ("left_margin", "right_margin", "top_margin", "bottom_margin"):
        setattr(sec, side, Cm(2.54))
    st = doc.styles["Normal"]
    st.font.name = "Times New Roman"
    st.font.size = Pt(12)
    st.paragraph_format.line_spacing = 1.5
    st.paragraph_format.space_after = Pt(6)

    figures, tables = [], []
    for fname in FILES:
        path = HERE / fname
        if not path.exists():
            print("missing", fname, file=sys.stderr)
            continue
        text = re.sub(r"<!--.*?-->", "", path.read_text(encoding="utf-8"), flags=re.S)
        lines = text.splitlines()
        i = 0
        first_h1 = True
        while i < len(lines):
            line = lines[i].rstrip()
            if not line.strip():
                i += 1
                continue
            m = re.match(r"^(#{1,3})\s+(.*)", line)
            if m:
                level = len(m.group(1))
                if level == 1 and not first_h1 or (level == 1 and fname != FILES[0]):
                    doc.add_page_break()
                first_h1 = False
                doc.add_heading(m.group(2), level=level)
                i += 1
                continue
            if "[TABLE OF CONTENTS]" in line:
                add_toc(doc)
                i += 1
                continue
            if "[LIST OF FIGURES]" in line or "[LIST OF TABLES]" in line:
                doc.add_paragraph("[Generated list: see the end of the build output; update in Word.]")
                i += 1
                continue
            m = re.match(r"^!\[(.*?)\]\((.*?)\)", line)
            if m:
                cap, rel = m.groups()
                img = (HERE / rel).resolve()
                figures.append(cap)
                if img.exists():
                    doc.add_picture(str(img), width=Cm(15.5))
                    doc.paragraphs[-1].alignment = WD_ALIGN_PARAGRAPH.CENTER
                else:
                    doc.add_paragraph(f"[MISSING IMAGE: {rel}]")
                p = doc.add_paragraph()
                p.alignment = WD_ALIGN_PARAGRAPH.CENTER
                r = p.add_run(cap)
                r.italic = True
                r.font.size = Pt(10)
                i += 1
                continue
            if line.startswith("|"):
                rows = []
                while i < len(lines) and lines[i].startswith("|"):
                    cells = [c.strip() for c in lines[i].strip().strip("|").split("|")]
                    if not all(re.fullmatch(r":?-{2,}:?", c) for c in cells):
                        rows.append(cells)
                    i += 1
                ncol = max(len(r) for r in rows)
                t = doc.add_table(rows=len(rows), cols=ncol)
                t.style = "Table Grid"
                for ri, row in enumerate(rows):
                    for ci in range(ncol):
                        cell = t.cell(ri, ci)
                        cell.text = ""
                        par = cell.paragraphs[0]
                        par.paragraph_format.line_spacing = 1.0
                        add_runs(par, row[ci] if ci < len(row) else "")
                        for r in par.runs:
                            r.font.size = Pt(9)
                            if ri == 0:
                                r.bold = True
                doc.add_paragraph()
                continue
            m = re.match(r"^Table (\d+\.\d+):", line)
            if m:
                tables.append(line)
            if re.match(r"^\s*[-*]\s+", line):
                par = doc.add_paragraph(style="List Bullet")
                add_runs(par, re.sub(r"^\s*[-*]\s+", "", line))
                i += 1
                continue
            if re.match(r"^\s*\d+\.\s+", line):
                par = doc.add_paragraph(style="List Number")
                add_runs(par, re.sub(r"^\s*\d+\.\s+", "", line))
                i += 1
                continue
            # paragraph: join following non-blank plain lines
            buf = [line.strip()]
            i += 1
            while i < len(lines) and lines[i].strip() and not re.match(r"^(#|\||!\[|\s*[-*]\s|\s*\d+\.\s)", lines[i]):
                buf.append(lines[i].strip())
                i += 1
            par = doc.add_paragraph()
            if re.match(r"^Table \d+\.\d+:", buf[0]):
                par.paragraph_format.keep_with_next = True
            add_runs(par, " ".join(buf))
    doc.save(OUT)
    print(f"Wrote {OUT}")
    print(f"{len(figures)} figures, {len(tables)} table captions")


if __name__ == "__main__":
    main()
