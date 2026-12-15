#!/usr/bin/env python3
"""Convert `项目4-综合实验报告.md` to a styled HDU CS `.docx` report matching v2.5 lab docs."""
from __future__ import annotations

from pathlib import Path
import re

from docx import Document
from docx.enum.table import WD_ALIGN_VERTICAL, WD_TABLE_ALIGNMENT
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.oxml import OxmlElement, parse_xml
from docx.oxml.ns import nsdecls, qn
from docx.shared import Cm, Pt, RGBColor


DOCS_DIR = Path(__file__).resolve().parent
MD_PATH = DOCS_DIR / "项目4-综合实验报告.md"
DOCX_PATH = DOCS_DIR / "项目4-综合实验报告.docx"

# Palette matching official HDU v2.5 PDFs (任务书 / 实验指南)
NAVY_HEX = "1F4E79"
NAVY_RGB = RGBColor(0x1F, 0x4E, 0x79)
DARK_RGB = RGBColor(0x1E, 0x29, 0x3B)
TEXT_RGB = RGBColor(0x1F, 0x23, 0x28)
MUTED_RGB = RGBColor(0x57, 0x60, 0x6A)

ROW_ALT_HEX = "F4F7FB"
COVER_KEY_HEX = "EEF3F8"
BORDER_HEX = "CBD5E1"
CODE_BG_HEX = "F6F8FA"
CODE_BORDER_HEX = "D8E0EA"
QUOTE_BG_HEX = "F0F6FC"

FONT_BODY_CN = "宋体"
FONT_BODY_EN = "Calibri"
FONT_HEAD_CN = "微软雅黑"
FONT_HEAD_EN = "Calibri"
FONT_CODE = "Consolas"

CONTENT_WIDTH_CM = 15.8  # A4 21.0cm - 2 * 2.6cm margins


# ============================================================
# Low-level XML styling helpers
# ============================================================

def set_run_font(
    run,
    *,
    en: str = FONT_BODY_EN,
    cn: str = FONT_BODY_CN,
    size_pt: float = 10.5,
    bold: bool = False,
    italic: bool = False,
    color: RGBColor | None = TEXT_RGB,
    shading_hex: str | None = None,
) -> None:
    run.font.name = en
    run.font.size = Pt(size_pt)
    run.bold = bold
    run.italic = italic
    if color is not None:
        run.font.color.rgb = color
    rPr = run._r.get_or_add_rPr()
    rFonts = rPr.find(qn("w:rFonts"))
    if rFonts is None:
        rFonts = OxmlElement("w:rFonts")
        rPr.insert(0, rFonts)
    rFonts.set(qn("w:ascii"), en)
    rFonts.set(qn("w:hAnsi"), en)
    rFonts.set(qn("w:eastAsia"), cn)
    rFonts.set(qn("w:cs"), en)
    if shading_hex:
        shd = parse_xml(f'<w:shd {nsdecls("w")} w:val="clear" w:color="auto" w:fill="{shading_hex}"/>')
        rPr.append(shd)


def set_cell_shading(cell, fill_hex: str) -> None:
    tcPr = cell._tc.get_or_add_tcPr()
    shd = parse_xml(f'<w:shd {nsdecls("w")} w:val="clear" w:color="auto" w:fill="{fill_hex}"/>')
    tcPr.append(shd)


def set_cell_margins(cell, top=80, bottom=80, left=110, right=110) -> None:
    tcPr = cell._tc.get_or_add_tcPr()
    tcMar = OxmlElement("w:tcMar")
    for side, val in (("top", top), ("bottom", bottom), ("left", left), ("right", right)):
        node = OxmlElement(f"w:{side}")
        node.set(qn("w:w"), str(val))
        node.set(qn("w:type"), "dxa")
        tcMar.append(node)
    tcPr.append(tcMar)


def set_table_borders(table, color: str = BORDER_HEX, sz: int = 4) -> None:
    tblPr = table._tbl.tblPr
    borders = parse_xml(
        f'<w:tblBorders {nsdecls("w")}>'
        f'  <w:top w:val="single" w:sz="{sz}" w:space="0" w:color="{color}"/>'
        f'  <w:bottom w:val="single" w:sz="{sz}" w:space="0" w:color="{color}"/>'
        f'  <w:left w:val="single" w:sz="{sz}" w:space="0" w:color="{color}"/>'
        f'  <w:right w:val="single" w:sz="{sz}" w:space="0" w:color="{color}"/>'
        f'  <w:insideH w:val="single" w:sz="{sz}" w:space="0" w:color="{color}"/>'
        f'  <w:insideV w:val="single" w:sz="{sz}" w:space="0" w:color="{color}"/>'
        f"</w:tblBorders>"
    )
    tblPr.append(borders)


def set_row_cant_split(row) -> None:
    trPr = row._tr.get_or_add_trPr()
    trPr.append(OxmlElement("w:cantSplit"))


def set_row_header(row) -> None:
    trPr = row._tr.get_or_add_trPr()
    trPr.append(OxmlElement("w:tblHeader"))


def add_p_bottom_border(p, color: str = NAVY_HEX, sz: int = 8) -> None:
    pPr = p._p.get_or_add_pPr()
    pBdr = parse_xml(
        f'<w:pBdr {nsdecls("w")}>'
        f'  <w:bottom w:val="single" w:sz="{sz}" w:space="4" w:color="{color}"/>'
        f"</w:pBdr>"
    )
    pPr.append(pBdr)


def add_page_number_field(p) -> None:
    run = p.add_run()
    set_run_font(run, en=FONT_HEAD_EN, cn=FONT_HEAD_CN, size_pt=9.5, color=MUTED_RGB)
    fld1 = parse_xml(f'<w:fldChar {nsdecls("w")} w:fldCharType="begin"/>')
    instr = parse_xml(f'<w:instrText {nsdecls("w")} xml:space="preserve"> PAGE </w:instrText>')
    fld2 = parse_xml(f'<w:fldChar {nsdecls("w")} w:fldCharType="separate"/>')
    fld3 = parse_xml(f'<w:fldChar {nsdecls("w")} w:fldCharType="end"/>')
    run._r.append(fld1)
    run._r.append(instr)
    run._r.append(fld2)
    run._r.append(fld3)


# ============================================================
# Inline Markdown renderer (**bold**, `code`, [link](url), *italic*)
# ============================================================

def _find_closing(text: str, start: int, delim: str) -> int:
    """Find closing `delim` starting at `start`, skipping over backtick code spans."""
    i = start
    n = len(text)
    dlen = len(delim)
    while i < n:
        if text[i] == "`":
            end_code = text.find("`", i + 1)
            if end_code != -1:
                i = end_code + 1
                continue
        if text.startswith(delim, i):
            return i
        i += 1
    return -1


def add_inline_runs(
    p,
    text: str,
    *,
    base_size: float = 10.5,
    base_bold: bool = False,
    base_italic: bool = False,
    base_color: RGBColor = TEXT_RGB,
    base_cn: str = FONT_BODY_CN,
    base_en: str = FONT_BODY_EN,
) -> None:
    text = text.replace("\\|", "|")
    i = 0
    n = len(text)
    buf: list[str] = []

    def flush() -> None:
        if buf:
            r = p.add_run("".join(buf))
            set_run_font(
                r,
                en=base_en,
                cn=base_cn,
                size_pt=base_size,
                bold=base_bold,
                italic=base_italic,
                color=base_color,
            )
            buf.clear()

    while i < n:
        # 1. Inline code `...`
        if text[i] == "`":
            end = text.find("`", i + 1)
            if end != -1:
                flush()
                r = p.add_run(text[i + 1 : end])
                is_white = base_color == RGBColor(0xFF, 0xFF, 0xFF)
                set_run_font(
                    r,
                    en=FONT_CODE,
                    cn=FONT_HEAD_CN,
                    size_pt=max(base_size - 1.0, 8.5),
                    bold=base_bold,
                    italic=base_italic,
                    color=base_color if is_white else NAVY_RGB,
                    shading_hex=None if is_white else "EFF3F8",
                )
                i = end + 1
                continue

        # 2. Bold **...** (safely skipping `*` inside backticks)
        if text.startswith("**", i):
            end = _find_closing(text, i + 2, "**")
            if end != -1:
                flush()
                add_inline_runs(
                    p,
                    text[i + 2 : end],
                    base_size=base_size,
                    base_bold=True,
                    base_italic=base_italic,
                    base_color=base_color,
                    base_cn=base_cn,
                    base_en=base_en,
                )
                i = end + 2
                continue

        # 3. Markdown link [label](url)
        if text[i] == "[":
            rb = text.find("]", i + 1)
            if rb != -1 and rb + 1 < n and text[rb + 1] == "(":
                rp = text.find(")", rb + 2)
                if rp != -1:
                    flush()
                    label = text[i + 1 : rb]
                    url = text[rb + 2 : rp]
                    display = f"{label} ({url})" if url.startswith("http") else label
                    is_white = base_color == RGBColor(0xFF, 0xFF, 0xFF)
                    r = p.add_run(display)
                    set_run_font(
                        r,
                        en=base_en,
                        cn=base_cn,
                        size_pt=base_size,
                        bold=base_bold,
                        italic=base_italic,
                        color=base_color if is_white else NAVY_RGB,
                    )
                    i = rp + 1
                    continue

        # 4. Italic *...* (only when not whitespace immediately after opening '*')
        if text[i] == "*" and i + 1 < n and text[i + 1] not in (" ", "*"):
            end = _find_closing(text, i + 1, "*")
            if end != -1:
                flush()
                add_inline_runs(
                    p,
                    text[i + 1 : end],
                    base_size=base_size,
                    base_bold=base_bold,
                    base_italic=True,
                    base_color=MUTED_RGB if base_color == TEXT_RGB else base_color,
                    base_cn=base_cn,
                    base_en=base_en,
                )
                i = end + 1
                continue

        buf.append(text[i])
        i += 1

    flush()


# ============================================================
# Cover page (matching HDU v2.5 official cover layout)
# ============================================================

def build_cover_page(doc: Document, meta_rows: list[tuple[str, str]]) -> None:
    def add_centered(text: str, size_pt: float, bold: bool = True, color=DARK_RGB, before=0, after=6, cn=FONT_HEAD_CN):
        p = doc.add_paragraph()
        p.alignment = WD_ALIGN_PARAGRAPH.CENTER
        p.paragraph_format.space_before = Pt(before)
        p.paragraph_format.space_after = Pt(after)
        r = p.add_run(text)
        set_run_font(r, en=FONT_HEAD_EN, cn=cn, size_pt=size_pt, bold=bold, color=color)
        return p

    add_centered("杭州电子科技大学", 22, bold=True, color=DARK_RGB, before=24, after=4)
    add_centered("计算机学院", 16, bold=True, color=DARK_RGB, before=0, after=20)
    add_centered("编译原理课程实践", 22, bold=True, color=DARK_RGB, before=6, after=26)
    add_centered("项目 4  编译器综合开发", 18, bold=True, color=NAVY_RGB, before=4, after=10)
    add_centered("编译器综合开发实验  综合实验报告", 16, bold=True, color=DARK_RGB, before=0, after=8)
    add_centered("（课程代码：S0512080）", 12, bold=False, color=MUTED_RGB, before=0, after=26, cn=FONT_BODY_CN)

    # Cover metadata table (2-column, matching HDU v2.5 cover style)
    tbl = doc.add_table(rows=len(meta_rows), cols=2)
    tbl.alignment = WD_TABLE_ALIGNMENT.CENTER
    tbl.autofit = False
    set_table_borders(tbl, color=BORDER_HEX, sz=4)

    widths = [Cm(4.0), Cm(CONTENT_WIDTH_CM - 4.0)]
    for row_idx, (k, v) in enumerate(meta_rows):
        row = tbl.rows[row_idx]
        set_row_cant_split(row)
        c0, c1 = row.cells[0], row.cells[1]
        c0.width, c1.width = widths[0], widths[1]
        c0.vertical_alignment = WD_ALIGN_VERTICAL.CENTER
        c1.vertical_alignment = WD_ALIGN_VERTICAL.CENTER
        set_cell_shading(c0, COVER_KEY_HEX)
        set_cell_margins(c0, top=95, bottom=95, left=130, right=110)
        set_cell_margins(c1, top=95, bottom=95, left=130, right=110)

        p0 = c0.paragraphs[0]
        p0.paragraph_format.space_before = Pt(0)
        p0.paragraph_format.space_after = Pt(0)
        add_inline_runs(p0, k, base_size=10.0, base_bold=True, base_color=DARK_RGB, base_cn=FONT_HEAD_CN)

        p1 = c1.paragraphs[0]
        p1.paragraph_format.space_before = Pt(0)
        p1.paragraph_format.space_after = Pt(0)
        add_inline_runs(p1, v, base_size=10.0, base_bold=False, base_color=TEXT_RGB, base_cn=FONT_BODY_CN)

    add_centered("杭州电子科技大学计算机学院", 12, bold=True, color=DARK_RGB, before=64, after=6, cn=FONT_BODY_CN)
    add_centered("2026 年 12 月", 11.5, bold=False, color=MUTED_RGB, before=0, after=0, cn=FONT_BODY_CN)
    doc.add_page_break()


# ============================================================
# Block-level builders (Headings, Tables, Code, Quotes, Lists)
# ============================================================

def add_heading_h1(doc: Document, text: str) -> None:
    p = doc.add_paragraph()
    p.paragraph_format.space_before = Pt(16)
    p.paragraph_format.space_after = Pt(7)
    p.paragraph_format.keep_with_next = True
    add_p_bottom_border(p, color=NAVY_HEX, sz=8)
    r = p.add_run(text)
    set_run_font(r, en=FONT_HEAD_EN, cn=FONT_HEAD_CN, size_pt=14.5, bold=True, color=NAVY_RGB)


def add_heading_h2(doc: Document, text: str) -> None:
    p = doc.add_paragraph()
    p.paragraph_format.space_before = Pt(11)
    p.paragraph_format.space_after = Pt(4)
    p.paragraph_format.keep_with_next = True
    add_inline_runs(p, text, base_size=12.0, base_bold=True, base_color=DARK_RGB, base_cn=FONT_HEAD_CN)


def add_heading_h3(doc: Document, text: str) -> None:
    p = doc.add_paragraph()
    p.paragraph_format.space_before = Pt(8)
    p.paragraph_format.space_after = Pt(3)
    p.paragraph_format.keep_with_next = True
    add_inline_runs(p, text, base_size=10.5, base_bold=True, base_color=NAVY_RGB, base_cn=FONT_HEAD_CN)


def add_code_block(doc: Document, code_lines: list[str]) -> None:
    tbl = doc.add_table(rows=1, cols=1)
    tbl.alignment = WD_TABLE_ALIGNMENT.CENTER
    tbl.autofit = False
    set_table_borders(tbl, color=CODE_BORDER_HEX, sz=4)
    row = tbl.rows[0]
    if len(code_lines) <= 28:
        set_row_cant_split(row)
    cell = row.cells[0]
    cell.width = Cm(CONTENT_WIDTH_CM)
    set_cell_shading(cell, CODE_BG_HEX)
    set_cell_margins(cell, top=90, bottom=90, left=140, right=120)

    p = cell.paragraphs[0]
    p.paragraph_format.space_before = Pt(0)
    p.paragraph_format.space_after = Pt(0)
    p.paragraph_format.line_spacing = 1.15
    code_text = "\n".join(code_lines)
    r = p.add_run(code_text)
    set_run_font(r, en=FONT_CODE, cn=FONT_HEAD_CN, size_pt=8.5, color=DARK_RGB)

    spacer = doc.add_paragraph()
    spacer.paragraph_format.space_before = Pt(0)
    spacer.paragraph_format.space_after = Pt(4)


def add_blockquote(doc: Document, lines: list[str]) -> None:
    tbl = doc.add_table(rows=1, cols=1)
    tbl.alignment = WD_TABLE_ALIGNMENT.CENTER
    tbl.autofit = False
    tblPr = tbl._tbl.tblPr
    borders = parse_xml(
        f'<w:tblBorders {nsdecls("w")}>'
        f'  <w:top w:val="none"/>'
        f'  <w:bottom w:val="none"/>'
        f'  <w:right w:val="none"/>'
        f'  <w:left w:val="single" w:sz="24" w:space="0" w:color="{NAVY_HEX}"/>'
        f"</w:tblBorders>"
    )
    tblPr.append(borders)
    row = tbl.rows[0]
    set_row_cant_split(row)
    cell = row.cells[0]
    cell.width = Cm(CONTENT_WIDTH_CM)
    set_cell_shading(cell, QUOTE_BG_HEX)
    set_cell_margins(cell, top=90, bottom=90, left=160, right=130)

    p = cell.paragraphs[0]
    p.paragraph_format.space_before = Pt(0)
    p.paragraph_format.space_after = Pt(0)
    p.paragraph_format.line_spacing = 1.25
    add_inline_runs(p, " ".join(lines), base_size=9.8, base_color=DARK_RGB)

    spacer = doc.add_paragraph()
    spacer.paragraph_format.space_before = Pt(0)
    spacer.paragraph_format.space_after = Pt(4)


def _split_md_row(line: str) -> list[str]:
    # Split by unescaped '|'
    s = line.strip()
    if s.startswith("|"):
        s = s[1:]
    if s.endswith("|"):
        s = s[:-1]
    parts = re.split(r"(?<!\\)\|", s)
    return [p.strip() for p in parts]


def _visual_len(text: str) -> float:
    clean = re.sub(r"\*\*|`|\[([^\]]+)\]\([^)]+\)", r"\1", text)
    score = 0.0
    for ch in clean:
        score += 1.8 if ord(ch) > 127 else 1.0
    return max(score, 3.0)


def add_markdown_table(doc: Document, table_lines: list[str]) -> None:
    headers = _split_md_row(table_lines[0])
    align_cells = _split_md_row(table_lines[1])
    data_rows = [_split_md_row(line) for line in table_lines[2:]]
    ncols = len(headers)

    alignments = []
    for ac in align_cells:
        if ac.startswith(":") and ac.endswith(":"):
            alignments.append(WD_ALIGN_PARAGRAPH.CENTER)
        elif ac.endswith(":"):
            alignments.append(WD_ALIGN_PARAGRAPH.RIGHT)
        else:
            alignments.append(WD_ALIGN_PARAGRAPH.LEFT)
    while len(alignments) < ncols:
        alignments.append(WD_ALIGN_PARAGRAPH.LEFT)

    # Smart proportional column widths
    col_weights = []
    for c in range(ncols):
        samples = [_visual_len(headers[c])]
        for r in data_rows:
            if c < len(r):
                samples.append(_visual_len(r[c]))
        # Use 85th-percentile-like blend of avg and max so one huge cell doesn't crush neighbors
        w = 0.55 * (sum(samples) / len(samples)) + 0.45 * min(max(samples), 48.0)
        col_weights.append(max(w, 6.0))
    total_w = sum(col_weights)
    col_widths = [Cm(CONTENT_WIDTH_CM * (w / total_w)) for w in col_weights]

    tbl = doc.add_table(rows=1 + len(data_rows), cols=ncols)
    tbl.alignment = WD_TABLE_ALIGNMENT.CENTER
    tbl.autofit = False
    set_table_borders(tbl, color=BORDER_HEX, sz=4)

    # Header row (HDU Navy fill + white bold text)
    hdr_row = tbl.rows[0]
    set_row_header(hdr_row)
    set_row_cant_split(hdr_row)
    for c, text in enumerate(headers):
        cell = hdr_row.cells[c]
        cell.width = col_widths[c]
        cell.vertical_alignment = WD_ALIGN_VERTICAL.CENTER
        set_cell_shading(cell, NAVY_HEX)
        set_cell_margins(cell, top=85, bottom=85, left=90, right=90)
        p = cell.paragraphs[0]
        p.alignment = alignments[c]
        p.paragraph_format.space_before = Pt(0)
        p.paragraph_format.space_after = Pt(0)
        add_inline_runs(
            p,
            text,
            base_size=9.2,
            base_bold=True,
            base_color=RGBColor(0xFF, 0xFF, 0xFF),
            base_cn=FONT_HEAD_CN,
        )

    # Body rows with subtle alternating striping
    for r_idx, r_data in enumerate(data_rows):
        row = tbl.rows[r_idx + 1]
        set_row_cant_split(row)
        bg = ROW_ALT_HEX if r_idx % 2 == 1 else None
        for c in range(ncols):
            cell = row.cells[c]
            cell.width = col_widths[c]
            cell.vertical_alignment = WD_ALIGN_VERTICAL.CENTER
            if bg:
                set_cell_shading(cell, bg)
            set_cell_margins(cell, top=70, bottom=70, left=90, right=90)
            p = cell.paragraphs[0]
            p.alignment = alignments[c]
            p.paragraph_format.space_before = Pt(0)
            p.paragraph_format.space_after = Pt(0)
            p.paragraph_format.line_spacing = 1.15
            txt = r_data[c] if c < len(r_data) else ""
            add_inline_runs(p, txt, base_size=9.0, base_color=TEXT_RGB)

    spacer = doc.add_paragraph()
    spacer.paragraph_format.space_before = Pt(0)
    spacer.paragraph_format.space_after = Pt(4)


def add_body_paragraph(doc: Document, text: str) -> None:
    p = doc.add_paragraph()
    p.paragraph_format.space_before = Pt(0)
    p.paragraph_format.space_after = Pt(4.5)
    p.paragraph_format.line_spacing = 1.25
    add_inline_runs(p, text, base_size=10.5)


def add_list_item(doc: Document, marker: str, text: str, level: int = 0) -> None:
    p = doc.add_paragraph()
    left_cm = 0.65 + level * 0.65
    p.paragraph_format.left_indent = Cm(left_cm)
    p.paragraph_format.first_line_indent = Cm(-0.45)
    p.paragraph_format.space_before = Pt(0)
    p.paragraph_format.space_after = Pt(3)
    p.paragraph_format.line_spacing = 1.25

    mr = p.add_run(marker + " ")
    set_run_font(mr, en=FONT_HEAD_EN, cn=FONT_HEAD_CN, size_pt=10.0, bold=True, color=NAVY_RGB)
    add_inline_runs(p, text, base_size=10.2)


# ============================================================
# Main Markdown -> DOCX compiler
# ============================================================

def build_docx() -> None:
    raw = MD_PATH.read_text(encoding="utf-8")
    lines = raw.splitlines()

    # Extract top cover metadata table before first '---'
    meta_rows: list[tuple[str, str]] = []
    body_start = 0
    for idx, line in enumerate(lines):
        if line.strip() == "---":
            body_start = idx + 1
            break
        if line.strip().startswith("|") and "---" not in line:
            cols = _split_md_row(line)
            if len(cols) >= 2 and cols[0] != "项目":
                meta_rows.append((cols[0].replace("**", ""), cols[1]))

    doc = Document()

    # Configure A4 page & margins + running header/footer (suppressed on cover page)
    sec = doc.sections[0]
    sec.page_width = Cm(21.0)
    sec.page_height = Cm(29.7)
    sec.top_margin = Cm(2.54)
    sec.bottom_margin = Cm(2.54)
    sec.left_margin = Cm(2.6)
    sec.right_margin = Cm(2.6)
    sec.different_first_page_header_footer = True

    hdr_p = sec.header.paragraphs[0]
    hdr_p.alignment = WD_ALIGN_PARAGRAPH.RIGHT
    add_p_bottom_border(hdr_p, color=BORDER_HEX, sz=4)
    hr = hdr_p.add_run("杭州电子科技大学计算机学院 · 编译原理课程实践 — 项目 4 综合实验报告")
    set_run_font(hr, en=FONT_HEAD_EN, cn=FONT_HEAD_CN, size_pt=8.5, color=MUTED_RGB)

    ftr_p = sec.footer.paragraphs[0]
    ftr_p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    add_page_number_field(ftr_p)

    # 1. Build Cover Page
    build_cover_page(doc, meta_rows)

    # 2. Parse Markdown Body
    i = body_start
    n = len(lines)
    while i < n:
        line = lines[i]
        stripped = line.strip()

        if not stripped or stripped == "---":
            i += 1
            continue

        # Fenced code block
        if stripped.startswith("```"):
            i += 1
            code_lines: list[str] = []
            while i < n and not lines[i].strip().startswith("```"):
                code_lines.append(lines[i])
                i += 1
            i += 1  # consume closing ```
            add_code_block(doc, code_lines)
            continue

        # Headings
        if stripped.startswith("## "):
            add_heading_h1(doc, stripped[3:].strip())
            i += 1
            continue
        if stripped.startswith("### "):
            add_heading_h2(doc, stripped[4:].strip())
            i += 1
            continue
        if stripped.startswith("#### "):
            add_heading_h3(doc, stripped[5:].strip())
            i += 1
            continue

        # Blockquote
        if stripped.startswith("> "):
            q_lines: list[str] = []
            while i < n and lines[i].strip().startswith("> "):
                q_lines.append(lines[i].strip()[2:].strip())
                i += 1
            add_blockquote(doc, q_lines)
            continue

        # Markdown pipe table
        if stripped.startswith("|") and i + 1 < n and re.match(r"^\|[\s:\-|]+\|$", lines[i + 1].strip()):
            t_lines: list[str] = []
            while i < n and lines[i].strip().startswith("|"):
                t_lines.append(lines[i])
                i += 1
            add_markdown_table(doc, t_lines)
            continue

        # Bullet or numbered list items
        bm = re.match(r"^(\s*)[*-]\s+(.*)$", line)
        if bm:
            level = len(bm.group(1)) // 2
            add_list_item(doc, "•" if level == 0 else "◦", bm.group(2).strip(), level=level)
            i += 1
            continue

        nm = re.match(r"^(\s*)(\d+\.)\s+(.*)$", line)
        if nm:
            level = len(nm.group(1)) // 2
            add_list_item(doc, nm.group(2), nm.group(3).strip(), level=level)
            i += 1
            continue

        # Regular paragraph (merge consecutive plain lines)
        para_parts = [stripped]
        i += 1
        while i < n:
            nxt = lines[i]
            ns = nxt.strip()
            if (
                not ns
                or ns == "---"
                or ns.startswith(("#", "```", "> ", "|"))
                or re.match(r"^\s*[*-]\s+", nxt)
                or re.match(r"^\s*\d+\.\s+", nxt)
            ):
                break
            para_parts.append(ns)
            i += 1
        add_body_paragraph(doc, " ".join(para_parts))

    doc.save(str(DOCX_PATH))
    print(f"Generated: {DOCX_PATH} ({DOCX_PATH.stat().st_size} bytes)")


if __name__ == "__main__":
    build_docx()
