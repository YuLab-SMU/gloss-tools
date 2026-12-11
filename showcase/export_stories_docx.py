#!/usr/bin/env python3
"""Export first-person three-track Gloss Markdown stories (with HiDPI screenshots) to polished A4 Word DOCX."""

from __future__ import annotations

from pathlib import Path
import re
from typing import Any

from docx import Document
from docx.enum.table import WD_TABLE_ALIGNMENT
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.oxml import OxmlElement, parse_xml
from docx.oxml.ns import nsdecls, qn
from docx.shared import Cm, Inches, Pt, RGBColor

ROOT = Path(__file__).resolve().parents[1]


def _set_cell_shading(cell: Any, hex_color: str) -> None:
    shading = parse_xml(f'<w:shd {nsdecls("w")} w:fill="{hex_color}"/>')
    cell._tc.get_or_add_tcPr().append(shading)


def _set_cell_margins(cell: Any, top: int = 120, bottom: int = 120, left: int = 160, right: int = 160) -> None:
    tcPr = cell._tc.get_or_add_tcPr()
    tcMar = OxmlElement("w:tcMar")
    for m, val in [("top", top), ("bottom", bottom), ("left", left), ("right", right)]:
        node = OxmlElement(f"w:{m}")
        node.set(qn("w:w"), str(val))
        node.set(qn("w:type"), "dxa")
        tcMar.append(node)
    tcPr.append(tcMar)


def _set_box_borders(table: Any, border_hex: str, left_stripe_hex: str | None = None) -> None:
    tblPr = table._tbl.tblPr
    left_sz = "24" if left_stripe_hex else "6"
    left_col = left_stripe_hex or border_hex
    borders = parse_xml(
        f'<w:tblBorders {nsdecls("w")}>'
        f'<w:top w:val="single" w:sz="6" w:space="0" w:color="{border_hex}"/>'
        f'<w:left w:val="single" w:sz="{left_sz}" w:space="0" w:color="{left_col}"/>'
        f'<w:bottom w:val="single" w:sz="6" w:space="0" w:color="{border_hex}"/>'
        f'<w:right w:val="single" w:sz="6" w:space="0" w:color="{border_hex}"/>'
        f"</w:tblBorders>"
    )
    tblPr.append(borders)


def _add_inline_runs(para: Any, text: str, base_size: float = 10.5, base_color: RGBColor = RGBColor(0x1E, 0x29, 0x3B)) -> None:
    # Strip markdown links [label](url) -> label
    text = re.sub(r"\[([^\]]+)\]\([^)]+\)", r"\1", text)
    tokens = re.split(r"(\*\*[^*]+\*\*|`[^`]+`|\*[^*]+\*)", text)
    for tok in tokens:
        if not tok:
            continue
        if tok.startswith("**") and tok.endswith("**"):
            inner = tok[2:-2]
            for sub in re.split(r"(`[^`]+`)", inner):
                if not sub:
                    continue
                if sub.startswith("`") and sub.endswith("`"):
                    r = para.add_run(sub[1:-1])
                    r.bold = True
                    r.font.name = "Menlo"
                    r.font.size = Pt(base_size - 0.6)
                    r.font.color.rgb = RGBColor(0x1D, 0x4E, 0x89)
                else:
                    r = para.add_run(sub)
                    r.bold = True
                    r.font.size = Pt(base_size)
                    r.font.color.rgb = RGBColor(0x0F, 0x17, 0x2A)
        elif tok.startswith("`") and tok.endswith("`"):
            r = para.add_run(tok[1:-1])
            r.font.name = "Menlo"
            r.font.size = Pt(base_size - 0.8)
            r.font.color.rgb = RGBColor(0x1D, 0x4E, 0x89)
        elif tok.startswith("*") and tok.endswith("*") and len(tok) > 2:
            inner = tok[1:-1]
            for sub in re.split(r"(`[^`]+`)", inner):
                if not sub:
                    continue
                if sub.startswith("`") and sub.endswith("`"):
                    r = para.add_run(sub[1:-1])
                    r.italic = True
                    r.font.name = "Menlo"
                    r.font.size = Pt(base_size - 0.8)
                    r.font.color.rgb = RGBColor(0x1D, 0x4E, 0x89)
                else:
                    r = para.add_run(sub)
                    r.italic = True
                    r.font.size = Pt(base_size)
                    r.font.color.rgb = base_color
        else:
            r = para.add_run(tok)
            r.font.size = Pt(base_size)
            r.font.color.rgb = base_color


def _add_page_number(run: Any) -> None:
    fldChar1 = parse_xml(r'<w:fldChar %s w:fldCharType="begin"/>' % nsdecls("w"))
    instrText = parse_xml(r'<w:instrText %s xml:space="preserve"> PAGE </w:instrText>' % nsdecls("w"))
    fldChar2 = parse_xml(r'<w:fldChar %s w:fldCharType="separate"/>' % nsdecls("w"))
    fldChar3 = parse_xml(r'<w:fldChar %s w:fldCharType="end"/>' % nsdecls("w"))
    run._r.append(fldChar1)
    run._r.append(instrText)
    run._r.append(fldChar2)
    run._r.append(fldChar3)


def export_markdown_to_docx(md_path: Path, out_docx: Path, running_header: str) -> None:
    doc = Document()
    sec = doc.sections[0]
    sec.page_width = Cm(21.0)
    sec.page_height = Cm(29.7)
    sec.top_margin = Cm(2.0)
    sec.bottom_margin = Cm(2.0)
    sec.left_margin = Cm(2.0)
    sec.right_margin = Cm(2.0)
    sec.different_first_page_header_footer = True

    hdr_p = sec.header.paragraphs[0]
    hdr_p.alignment = WD_ALIGN_PARAGRAPH.RIGHT
    hr = hdr_p.add_run(running_header)
    hr.font.size = Pt(8.5)
    hr.font.color.rgb = RGBColor(0x64, 0x74, 0x8B)

    ftr_p = sec.footer.paragraphs[0]
    ftr_p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    fr1 = ftr_p.add_run("— ")
    fr1.font.size = Pt(8.5)
    fr1.font.color.rgb = RGBColor(0x64, 0x74, 0x8B)
    fr_num = ftr_p.add_run()
    fr_num.font.size = Pt(8.5)
    fr_num.font.color.rgb = RGBColor(0x64, 0x74, 0x8B)
    _add_page_number(fr_num)
    fr2 = ftr_p.add_run(" —")
    fr2.font.size = Pt(8.5)
    fr2.font.color.rgb = RGBColor(0x64, 0x74, 0x8B)

    normal = doc.styles["Normal"]
    normal.font.name = "PingFang SC"
    normal._element.rPr.rFonts.set(qn("w:eastAsia"), "PingFang SC")
    normal.font.size = Pt(10.5)

    lines = md_path.read_text(encoding="utf-8").splitlines()
    i = 0
    fig_idx = 0

    while i < len(lines):
        ln = lines[i]
        s = ln.strip()

        if not s or s == "---":
            i += 1
            continue

        # Details card -> ⚙ 幕后记录（技术读者参考）
        if s.startswith("<details"):
            summary_title = "⚙ 幕后记录（技术读者参考）"
            body_lines: list[str] = []
            i += 1
            while i < len(lines) and not lines[i].strip().startswith("</details>"):
                cur = lines[i].strip()
                m_sum = re.match(r"<summary>(.*)</summary>", cur)
                if m_sum:
                    raw_t = re.sub(r"<[^>]+>", "", m_sum.group(1)).strip()
                    summary_title = raw_t if raw_t.startswith("⚙") else f"⚙ {raw_t}"
                else:
                    body_lines.append(lines[i])
                i += 1
            i += 1

            tbl = doc.add_table(rows=1, cols=1)
            tbl.alignment = WD_TABLE_ALIGNMENT.CENTER
            cell = tbl.cell(0, 0)
            _set_cell_shading(cell, "F1F5F9")
            _set_cell_margins(cell, 140, 140, 180, 180)
            _set_box_borders(tbl, "CBD5E1", "475569")

            p_t = cell.paragraphs[0]
            p_t.paragraph_format.space_after = Pt(4)
            rt = p_t.add_run(summary_title)
            rt.bold = True
            rt.font.size = Pt(9.8)
            rt.font.color.rgb = RGBColor(0x1E, 0x29, 0x3B)

            in_code = False
            for bl in body_lines:
                bs = bl.strip()
                if bs.startswith("```"):
                    in_code = not in_code
                    continue
                if not bs:
                    continue
                bp = cell.add_paragraph()
                bp.paragraph_format.space_before = Pt(1)
                bp.paragraph_format.space_after = Pt(2)
                if in_code:
                    rc = bp.add_run(bl)
                    rc.font.name = "Menlo"
                    rc.font.size = Pt(8.4)
                    rc.font.color.rgb = RGBColor(0x0F, 0x17, 0x2A)
                else:
                    clean_b = re.sub(r"^[-*]\s+", "• ", bs)
                    _add_inline_runs(bp, clean_b, base_size=9.3, base_color=RGBColor(0x33, 0x41, 0x55))
            sp = doc.add_paragraph()
            sp.paragraph_format.space_after = Pt(4)
            continue

        # Fenced code block outside details
        if s.startswith("```"):
            code_buf: list[str] = []
            i += 1
            while i < len(lines) and not lines[i].strip().startswith("```"):
                code_buf.append(lines[i])
                i += 1
            i += 1
            if code_buf:
                tbl = doc.add_table(rows=1, cols=1)
                tbl.alignment = WD_TABLE_ALIGNMENT.CENTER
                cell = tbl.cell(0, 0)
                _set_cell_shading(cell, "F8FAFC")
                _set_cell_margins(cell, 110, 110, 150, 150)
                _set_box_borders(tbl, "CBD5E1")
                p0 = cell.paragraphs[0]
                rc = p0.add_run("\n".join(code_buf))
                rc.font.name = "Menlo"
                rc.font.size = Pt(8.6)
                rc.font.color.rgb = RGBColor(0x0F, 0x17, 0x2A)
                doc.add_paragraph().paragraph_format.space_after = Pt(3)
            continue

        # Image ![caption](path)
        m_img = re.match(r"^!\[([^\]]*)\]\(([^)]+)\)", s)
        if m_img:
            cap_txt, rel_p = m_img.group(1).strip(), m_img.group(2).strip()
            img_path = (md_path.parent / rel_p).resolve() if not Path(rel_p).is_absolute() else Path(rel_p)
            if img_path.exists():
                fig_idx += 1
                p_img = doc.add_paragraph()
                p_img.alignment = WD_ALIGN_PARAGRAPH.CENTER
                p_img.paragraph_format.space_before = Pt(6)
                p_img.paragraph_format.space_after = Pt(3)
                p_img.paragraph_format.keep_with_next = True
                p_img.add_run().add_picture(str(img_path), width=Inches(6.65))

                if cap_txt:
                    p_cap = doc.add_paragraph()
                    p_cap.alignment = WD_ALIGN_PARAGRAPH.CENTER
                    p_cap.paragraph_format.space_after = Pt(8)
                    lbl = cap_txt if cap_txt.startswith("图") else f"图 {fig_idx} · {cap_txt}"
                    rc = p_cap.add_run(lbl)
                    rc.font.size = Pt(9.0)
                    rc.italic = True
                    rc.font.color.rgb = RGBColor(0x47, 0x55, 0x69)
            i += 1
            continue

        # Blockquote / GitHub Alert (> [!IMPORTANT] / > [!TIP] / > [!NOTE] or plain >)
        if s.startswith(">"):
            q_lines: list[str] = []
            while i < len(lines) and lines[i].strip().startswith(">"):
                q_lines.append(re.sub(r"^>\s?", "", lines[i].strip()))
                i += 1
            alert_kind = "QUOTE"
            if q_lines and re.match(r"^\[!(IMPORTANT|TIP|NOTE|WARNING)\]", q_lines[0]):
                m_al = re.match(r"^\[!(IMPORTANT|TIP|NOTE|WARNING)\]\s*(.*)", q_lines[0])
                assert m_al is not None
                alert_kind = m_al.group(1)
                rest = m_al.group(2).strip()
                q_lines = ([rest] if rest else []) + q_lines[1:]

            is_dialogue = bool(q_lines and "人 ⇄ Agent" in q_lines[0])
            palette = {
                "IMPORTANT": ("EFF6FF", "BFDBFE", "1D4ED8"),
                "TIP":       ("ECFDF5", "A7F3D0", "059669"),
                "NOTE":      ("F4F7FE", "C7D2FE", "2563EB") if is_dialogue else ("F8FAFC", "CBD5E1", "475569"),
                "WARNING":   ("FFFBEB", "FDE68A", "D97706"),
                "QUOTE":     ("F8FAFC", "E2E8F0", "2563EB"),
            }
            bg_hex, bd_hex, stripe_hex = palette.get(alert_kind, palette["QUOTE"])
            tbl = doc.add_table(rows=1, cols=1)
            tbl.alignment = WD_TABLE_ALIGNMENT.CENTER
            cell = tbl.cell(0, 0)
            _set_cell_shading(cell, bg_hex)
            _set_cell_margins(cell, 130, 130, 180, 180)
            _set_box_borders(tbl, bd_hex, stripe_hex)
            first = True
            for ql in q_lines:
                if not ql:
                    continue
                qp = cell.paragraphs[0] if first else cell.add_paragraph()
                first = False
                qp.paragraph_format.space_after = Pt(4 if is_dialogue else 2.5)
                qp.paragraph_format.line_spacing = 1.32
                if is_dialogue and re.match(r"^[-*]\s+\*\*(AI Agent|沈禾|陈屿|许教授)", ql):
                    clean_q = re.sub(r"^[-*]\s+", "", ql)
                    is_ai = clean_q.startswith("**AI Agent")
                    badge_run = qp.add_run("🤖 " if is_ai else "💬 ")
                    badge_run.font.size = Pt(9.8)
                    _add_inline_runs(
                        qp,
                        clean_q,
                        base_size=9.7,
                        base_color=RGBColor(0x06, 0x5F, 0x46) if is_ai else RGBColor(0x1E, 0x29, 0x3B),
                    )
                else:
                    clean_q = re.sub(r"^[-*]\s+", "• ", ql)
                    _add_inline_runs(qp, clean_q, base_size=9.8)
            doc.add_paragraph().paragraph_format.space_after = Pt(3)
            continue

        # Markdown Table
        if s.startswith("|") and i + 1 < len(lines) and re.match(r"^\|\s*[:\-]+", lines[i + 1].strip()):
            t_rows: list[list[str]] = []
            while i < len(lines) and lines[i].strip().startswith("|"):
                raw_r = lines[i].strip().strip("|")
                cells = [c.strip() for c in raw_r.split("|")]
                if not all(re.match(r"^[:\-]+$", c) for c in cells if c):
                    t_rows.append(cells)
                i += 1
            if t_rows:
                ncols = max(len(r) for r in t_rows)
                tbl = doc.add_table(rows=len(t_rows), cols=ncols)
                tbl.alignment = WD_TABLE_ALIGNMENT.CENTER
                _set_box_borders(tbl, "CBD5E1")
                for r_idx, row_vals in enumerate(t_rows):
                    for c_idx in range(ncols):
                        val = row_vals[c_idx] if c_idx < len(row_vals) else ""
                        cell = tbl.cell(r_idx, c_idx)
                        _set_cell_margins(cell, 90, 90, 120, 120)
                        p_c = cell.paragraphs[0]
                        p_c.paragraph_format.space_after = Pt(1)
                        if r_idx == 0:
                            _set_cell_shading(cell, "1E3A8A")
                            rr = p_c.add_run(re.sub(r"[`*_]", "", val))
                            rr.bold = True
                            rr.font.size = Pt(9.3)
                            rr.font.color.rgb = RGBColor(0xFF, 0xFF, 0xFF)
                        else:
                            if r_idx % 2 == 0:
                                _set_cell_shading(cell, "F8FAFC")
                            parts = re.split(r"<br\s*/?>", val)
                            for p_idx, part in enumerate(parts):
                                target_p = p_c if p_idx == 0 else cell.add_paragraph()
                                target_p.paragraph_format.space_after = Pt(1.5)
                                _add_inline_runs(target_p, part.strip(), base_size=9.2)
                doc.add_paragraph().paragraph_format.space_after = Pt(4)
            continue

        # Headings
        m_h = re.match(r"^(#{1,4})\s+(.*)", s)
        if m_h:
            lvl = len(m_h.group(1))
            htxt = re.sub(r"[`]", "", m_h.group(2).strip())
            p_h = doc.add_paragraph()
            p_h.paragraph_format.keep_with_next = True
            if lvl == 1:
                p_h.paragraph_format.space_before = Pt(4)
                p_h.paragraph_format.space_after = Pt(6)
                rh = p_h.add_run(htxt)
                rh.bold = True
                rh.font.size = Pt(19)
                rh.font.color.rgb = RGBColor(0x0F, 0x17, 0x2A)
            elif lvl == 2:
                p_h.paragraph_format.space_before = Pt(14)
                p_h.paragraph_format.space_after = Pt(6)
                rh = p_h.add_run(htxt)
                rh.bold = True
                rh.font.size = Pt(14)
                rh.font.color.rgb = RGBColor(0x1E, 0x3A, 0x8A)
            else:
                p_h.paragraph_format.space_before = Pt(9)
                p_h.paragraph_format.space_after = Pt(4)
                rh = p_h.add_run(htxt)
                rh.bold = True
                rh.font.size = Pt(11.5)
                rh.font.color.rgb = RGBColor(0x0F, 0x17, 0x2A)
            i += 1
            continue

        # Bullet / Numbered list
        m_li = re.match(r"^(\d+\.|[-*])\s+(.*)", s)
        if m_li:
            marker, body_txt = m_li.group(1), m_li.group(2)
            p_li = doc.add_paragraph()
            p_li.paragraph_format.left_indent = Cm(0.55)
            p_li.paragraph_format.space_before = Pt(1.5)
            p_li.paragraph_format.space_after = Pt(3)
            prefix = "• " if marker in ("-", "*") else f"{marker} "
            rm = p_li.add_run(prefix)
            rm.bold = True
            rm.font.size = Pt(10.2)
            rm.font.color.rgb = RGBColor(0x1D, 0x4E, 0x89)
            _add_inline_runs(p_li, body_txt, base_size=10.3)
            i += 1
            continue

        # Regular paragraph
        p_reg = doc.add_paragraph()
        p_reg.paragraph_format.space_before = Pt(2)
        p_reg.paragraph_format.space_after = Pt(6)
        p_reg.paragraph_format.line_spacing = 1.38
        _add_inline_runs(p_reg, s, base_size=10.5)
        i += 1

    out_docx.parent.mkdir(parents=True, exist_ok=True)
    doc.save(str(out_docx))


def main() -> None:
    s1_md = ROOT / "docs" / "stories" / "01-lin-che-h5n1-phylogeny.md"
    s2_md = ROOT / "docs" / "stories" / "02-dr-lin-hcc-multiomics-revision.md"
    if s1_md.exists():
        export_markdown_to_docx(
            s1_md,
            ROOT / "docs" / "stories" / "01-lin-che-h5n1-phylogeny.docx",
            "Gloss 双视窗科研实录（一）· 林澈：H5N1 进化树破案、顶刊改版与跨年重放",
        )
    if s2_md.exists():
        export_markdown_to_docx(
            s2_md,
            ROOT / "docs" / "stories" / "02-dr-lin-hcc-multiomics-revision.docx",
            "Gloss 双视窗科研实录（二）· 林博士：Cancer Cell 十四天肝癌多组学修回夜战",
        )
    s3_md = ROOT / "docs" / "stories" / "03-prof-zhou-gloss-redteam-critique.md"
    if s3_md.exists():
        export_markdown_to_docx(
            s3_md,
            ROOT / "docs" / "stories" / "03-prof-zhou-gloss-redteam-critique.docx",
            "Gloss 红队体检实录（三）· 周明远教授：一位博导对 gloss UI/UX 与用词的 30 分钟毒舌批评",
        )
    pan_md = ROOT / "docs" / "stories" / "gloss-panoramic-story-latest.md"
    if pan_md.exists():
        export_markdown_to_docx(
            pan_md,
            ROOT / "showcase" / "output_natmed" / "gloss_panoramic_story_latest.docx",
            "最新版 Gloss × Gloss-Tools 全景综合实录 · 七大推演场景合卷（2026）",
        )
    ibd_md = ROOT / "docs" / "stories" / "ibd-anti-tnf-gloss-story.md"
    if ibd_md.exists():
        export_markdown_to_docx(
            ibd_md,
            ROOT / "showcase" / "output_ibd_story" / "ibd_anti_tnf_gloss_story.docx",
            "人指挥 Agent，Gloss 守底线 · 七大核心能力实录（2026 最新版）",
        )
    print("DOCX export finished cleanly!")


if __name__ == "__main__":
    main()
