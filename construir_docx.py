"""Convierte articulo.tex (el subconjunto de LaTeX que usa) a articulo.docx en formato de dos columnas tipo IEEE."""
import re
import sys

from docx import Document
from docx.enum.section import WD_SECTION
from docx.enum.table import WD_TABLE_ALIGNMENT
from docx.enum.text import WD_ALIGN_PARAGRAPH, WD_TAB_ALIGNMENT
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from docx.shared import Inches, Pt

TEX = open("articulo.tex", encoding="utf-8").read()
BODY = TEX[TEX.index("\\begin{document}") + len("\\begin{document}"):TEX.index("\\end{document}")]
FONT = "Times New Roman"

# ------------------------------------------------------------ referencias cruzadas
bib_keys = re.findall(r"\\bibitem\{(\w+)\}", TEX)
CITE = {k: i + 1 for i, k in enumerate(bib_keys)}


def roman(n):
    return ["", "I", "II", "III", "IV", "V", "VI", "VII", "VIII", "IX", "X", "XI", "XII"][n]


LABELS = {}
for env, pref, conv in (("table\\*?", "tab", roman), ("figure", "fig", str)):
    for n, m in enumerate(re.finditer(r"\\begin\{%s\}.*?\\label\{(%s:\w+)\}" % (env, pref), BODY, re.S), 1):
        LABELS[m.group(1)] = conv(n)
for n, m in enumerate(re.finditer(r"\\label\{(eq:\w+)\}", BODY), 1):
    LABELS[m.group(1)] = str(n)

# ------------------------------------------------------------ utilidades de runs
GREEK = {"alpha": "α"}
SYM = {"le": "≤", "ge": "≥", "times": "×", "dots": "…", "in": "∈", "sum": "Σ", "cdots": "…", "leftarrow": "←", "approx": "≈", "forall": "∀"}
ACC = {"'a": "á", "'e": "é", "'i": "í", "'o": "ó", "'u": "ú"}


def matching(s, i):
    """s[i] == '{' -> indice del '}' que cierra."""
    d = 0
    for j in range(i, len(s)):
        if s[j] == "{":
            d += 1
        elif s[j] == "}":
            d -= 1
            if d == 0:
                return j
    raise ValueError("llave sin cerrar: " + s[i:i + 40])


def math_runs(s, style=None):
    """$...$ -> lista de (texto, set de estilos)."""
    style = style or set()
    out, i = [], 0
    while i < len(s):
        c = s[i]
        if c == "\\":
            m = re.match(r"\\([A-Za-z]+)", s[i:])
            if m:
                name = m.group(1)
                i += len(m.group(0))
                if name == "text":
                    j = matching(s, i)
                    out.append((s[i + 1:j], set(style)))
                    i = j + 1
                elif name in ("max", "min"):
                    out.append((name, set(style)))
                elif name in SYM:
                    out.append((SYM[name], set(style)))
                elif name in GREEK:
                    out.append((GREEK[name], set(style)))
                continue
            nxt = s[i + 1]
            if nxt == ",":
                out.append(("\u2009", set(style)))
            elif nxt == ";":
                out.append((" ", set(style)))
            elif nxt in "{}":
                out.append((nxt, set(style)))
            i += 2
        elif c in "_^":
            kind = "sub" if c == "_" else "sup"
            i += 1
            if s[i] == "{":
                j = matching(s, i)
                arg = s[i + 1:j]
                i = j + 1
            elif s[i] == "\\":
                m = re.match(r"\\[A-Za-z]+", s[i:])
                arg = m.group(0)
                i += len(arg)
                if arg == "\\text" and s[i] == "{":
                    j = matching(s, i)
                    arg += s[i:j + 1]
                    i = j + 1
            else:
                arg = s[i]
                i += 1
            out.extend(math_runs(arg, style | {kind}))
        elif c == "{":
            j = matching(s, i)
            inner = s[i + 1:j]
            if inner == ",":
                out.append((",", set(style)))
            else:
                out.extend(math_runs(inner, style))
            i = j + 1
        elif c.isalpha():
            out.append((c, style | {"italic"}))
            i += 1
        elif c == "-":
            out.append(("−", set(style)))
            i += 1
        elif c == "~":
            out.append(("\u00a0", set(style)))
            i += 1
        else:
            out.append((c, set(style)))
            i += 1
    return out


def text_runs(s, style=None):
    """Texto LaTeX (con $..$, \\emph, \\cite, \\ref...) -> lista de (texto, estilos)."""
    style = style or set()
    out, buf, i = [], "", 0

    def flush():
        nonlocal buf
        if buf:
            out.append((buf, set(style)))
            buf = ""

    while i < len(s):
        if s[i] == "$":
            j = s.index("$", i + 1)
            flush()
            out.extend(math_runs(s[i + 1:j], style))
            i = j + 1
            continue
        if s[i] == "\\":
            m = re.match(r"\\(emph|texttt|cite|ref|eqref|textsuperscript|url)\{", s[i:])
            if m:
                flush()
                name = m.group(1)
                a = i + len(m.group(0)) - 1
                j = matching(s, a)
                arg = s[a + 1:j]
                if name == "emph":
                    out.extend(text_runs(arg, style | {"italic"}))
                elif name == "texttt":
                    out.extend(text_runs(arg.replace("\\_", "_"), style | {"mono"}))
                elif name == "url":
                    out.append((arg, style | {"mono"}))
                elif name == "cite":
                    out.append((", ".join("[%d]" % CITE[k.strip()] for k in arg.split(",")), set(style)))
                elif name == "ref":
                    out.append((LABELS[arg], set(style)))
                elif name == "eqref":
                    out.append(("(%s)" % LABELS[arg], set(style)))
                else:
                    out.append((arg, style | {"sup"}))
                i = j + 1
                continue
            two = s[i + 1:i + 3]
            if two in ACC:
                buf += ACC[two]
                i += 3
                continue
            nxt = s[i + 1]
            if nxt in "%&_#":
                buf += nxt
            elif nxt == ",":
                buf += "\u202f"
            elif nxt == "\\":
                buf += " "
            i += 2
            continue
        if s.startswith("``", i):
            buf += "“"
            i += 2
            continue
        if s.startswith("''", i):
            buf += "”"
            i += 2
            continue
        if s.startswith("---", i):
            buf += "—"
            i += 3
            continue
        if s.startswith("--", i):
            buf += "–"
            i += 2
            continue
        if s[i] == "~":
            buf += "\u00a0"
        elif s[i] in "{}":
            pass
        else:
            buf += s[i]
        i += 1
    flush()
    return out


def add_runs(par, runs, size=None, bold=False):
    for text, st in runs:
        r = par.add_run(text)
        r.font.name = FONT
        r._element.rPr.rFonts.set(qn("w:eastAsia"), FONT)
        if size:
            r.font.size = Pt(size)
        r.bold = bold or ("bold" in st)
        r.italic = "italic" in st
        if "sub" in st:
            r.font.subscript = True
        if "sup" in st:
            r.font.superscript = True
        if "mono" in st:
            r.font.name = "Courier New"
            r.font.size = Pt((size or 10) - 1)


# ------------------------------------------------------------ documento
doc = Document()
sec = doc.sections[0]
sec.page_width, sec.page_height = Inches(8.5), Inches(11)
for side in ("left_margin", "right_margin"):
    setattr(sec, side, Inches(0.75))
sec.top_margin, sec.bottom_margin = Inches(0.75), Inches(0.9)
st = doc.styles["Normal"]
st.font.name = FONT
st.font.size = Pt(10)
st.paragraph_format.space_after = Pt(0)
st.paragraph_format.space_before = Pt(0)


def set_cols(section, n, space=0.25):
    sp = section._sectPr
    for old in sp.findall(qn("w:cols")):
        sp.remove(old)
    cols = OxmlElement("w:cols")
    cols.set(qn("w:num"), str(n))
    cols.set(qn("w:space"), str(int(space * 1440)))
    sp.append(cols)


def para(runs, size=10, align=WD_ALIGN_PARAGRAPH.JUSTIFY, before=0, after=4, indent_first=0.0, left=0.0, hanging=0.0,
         bold=False, keep=False):
    p = doc.add_paragraph()
    pf = p.paragraph_format
    pf.alignment = align
    pf.space_before, pf.space_after = Pt(before), Pt(after)
    if indent_first:
        pf.first_line_indent = Inches(indent_first)
    if left:
        pf.left_indent = Inches(left)
    if hanging:
        pf.left_indent = Inches(hanging)
        pf.first_line_indent = Inches(-hanging)
    if keep:
        pf.keep_with_next = True
    add_runs(p, runs, size=size, bold=bold)
    return p


def shade_borders(table):
    tbl = table._tbl
    pr = tbl.tblPr
    b = OxmlElement("w:tblBorders")
    for edge, sz in (("top", 8), ("bottom", 8), ("insideH", 2)):
        e = OxmlElement(f"w:{edge}")
        e.set(qn("w:val"), "single")
        e.set(qn("w:sz"), str(sz))
        e.set(qn("w:color"), "444444")
        b.append(e)
    pr.append(b)


def add_table(caption, rows, ncols, width_in, font=8):
    cap = para([("TABLA " + "", set())], size=8, align=WD_ALIGN_PARAGRAPH.CENTER, before=6, after=2, keep=True)
    cap.clear()
    add_runs(cap, caption, size=8)
    t = doc.add_table(rows=len(rows), cols=ncols)
    t.alignment = WD_TABLE_ALIGNMENT.CENTER
    shade_borders(t)
    t.autofit = False
    for ri, row in enumerate(rows):
        for ci in range(ncols):
            cell = t.cell(ri, ci)
            cell.width = Inches(width_in[ci])
            p = cell.paragraphs[0]
            p.paragraph_format.alignment = WD_ALIGN_PARAGRAPH.LEFT
            txt = row[ci] if ci < len(row) else ""
            add_runs(p, text_runs(txt.strip()), size=font, bold=(ri == 0))
    # que la tabla no se parta entre paginas
    for ri, row in enumerate(t.rows):
        trPr = row._tr.get_or_add_trPr()
        cs = OxmlElement("w:cantSplit")
        trPr.append(cs)
        if ri < len(t.rows) - 1:
            for cell in row.cells:
                for pp in cell.paragraphs:
                    pp.paragraph_format.keep_with_next = True
    para([("", set())], size=4, after=2)


def tabular_rows(src):
    m = re.search(r"\\begin\{tabular\}\{[^\n]*\}\n(.*?)\\end\{tabular\}", src, re.S)
    body = m.group(1)
    body = re.sub(r"\\(toprule|midrule|bottomrule)", "", body)
    rows = []
    for line in body.split("\\\\"):
        line = line.strip()
        if not line:
            continue
        rows.append([c.strip() for c in line.split("&")])
    return rows


def caption_of(src):
    m = re.search(r"\\caption\{", src)
    j = matching(src, m.end() - 1)
    return src[m.end():j]


# ---------- titulo y autores (una columna)
title = re.search(r"\\title\{(.*)\}\n", TEX).group(1)
tt = para(text_runs(title), size=16, align=WD_ALIGN_PARAGRAPH.CENTER, after=8, bold=True)
auth = re.search(r"\\IEEEauthorblockN\{(.*?)\}\n", TEX).group(1)
para(text_runs(auth), size=11, align=WD_ALIGN_PARAGRAPH.CENTER, after=2)
aff = re.search(r"\\IEEEauthorblockA\{(.*?)\}\}", TEX, re.S).group(1)
for line in aff.split("\\\\"):
    para(text_runs(line.strip()), size=9, align=WD_ALIGN_PARAGRAPH.CENTER, after=0)
para([("", set())], size=6, after=4)

two = doc.add_section(WD_SECTION.CONTINUOUS)
set_cols(two, 2)

# ---------- resumen y palabras clave
ab = re.search(r"\\begin\{abstract\}\s*(.*?)\\end\{abstract\}", BODY, re.S).group(1).strip()
p = para([("Resumen—", {"bold", "italic"})] + [(t, s | {"bold"}) for t, s in text_runs(ab)], size=9, after=4)
kw = re.search(r"\\begin\{IEEEkeywords\}\s*(.*?)\\end\{IEEEkeywords\}", BODY, re.S).group(1).strip()
para([("Palabras clave—", {"bold", "italic"})] + [(t, s | {"bold"}) for t, s in text_runs(kw)], size=9, after=6)

# ---------- cuerpo
main = BODY[BODY.index("\\section{Introducción}"):BODY.index("\\begin{thebibliography}")]
tokens = re.split(r"(\\begin\{(?:table\*?|figure|align|enumerate)\}.*?\\end\{(?:table\*?|figure|align|enumerate)\}|\\section\{.*?\}|\\subsection\{.*?\}|\\appendices)", main, flags=re.S)
sec_n = 0
sub_n = 0
in_app = False
app_n = 0
for tok in tokens:
    if not tok.strip():
        continue
    if tok.startswith("\\appendices"):
        in_app = True
        continue
    m = re.match(r"\\section\{(.*)\}", tok)
    if m:
        name = m.group(1)
        if in_app:
            app_n += 1
            label = f"ANEXO {chr(64 + app_n)}. "
            if app_n == 1:  # tabla ancha: una sola columna
                set_cols(doc.add_section(WD_SECTION.CONTINUOUS), 1)
            else:
                set_cols(doc.add_section(WD_SECTION.CONTINUOUS), 2)
        else:
            sec_n += 1
            sub_n = 0
            label = roman(sec_n) + ". "
        para([(label + name.upper(), set())], size=10, align=WD_ALIGN_PARAGRAPH.CENTER, before=8, after=4, keep=True)
        continue
    m = re.match(r"\\subsection\{(.*)\}", tok)
    if m:
        sub_n += 1
        para([(f"{chr(64 + sub_n)}. ", {"italic"})] + [(t, s | {"italic"}) for t, s in text_runs(m.group(1))],
             size=10, align=WD_ALIGN_PARAGRAPH.LEFT, before=4, after=2, keep=True)
        continue
    if tok.startswith("\\begin{align}"):
        body = re.search(r"\\begin\{align\}(.*?)\\end\{align\}", tok, re.S).group(1)
        for line in body.split("\\\\"):
            line = line.strip()
            if not line:
                continue
            lab = re.search(r"\\label\{(eq:\w+)\}", line)
            line = re.sub(r"\\label\{.*?\}|\\notag", "", line).replace("&&", "  ").replace("&", "")
            line = re.sub(r"\\text\{(.*?)\}", r"\\text{ \1 }", line)
            p = doc.add_paragraph()
            p.paragraph_format.space_after = Pt(2)
            p.paragraph_format.tab_stops.add_tab_stop(Inches(3.35), WD_TAB_ALIGNMENT.RIGHT)
            p.paragraph_format.left_indent = Inches(0.1)
            add_runs(p, math_runs(line.replace("\\ ", " ")), size=9.5)
            if lab:
                add_runs(p, [("\t(%s)" % LABELS[lab.group(1)], set())], size=9.5)
        continue
    if tok.startswith("\\begin{enumerate}"):
        items = re.split(r"\\item", re.search(r"\\begin\{enumerate\}(.*?)\\end\{enumerate\}", tok, re.S).group(1))
        for n, it in enumerate([i.strip() for i in items if i.strip()], 1):
            para([(f"{n}) ", set())] + text_runs(it), size=10, after=2, hanging=0.2)
        continue
    if tok.startswith("\\begin{figure}"):
        path = re.search(r"\\includegraphics\[.*?\]\{(.*?)\}", tok).group(1)
        lab = re.search(r"\\label\{(fig:\w+)\}", tok).group(1)
        pp = doc.add_paragraph()
        pp.paragraph_format.alignment = WD_ALIGN_PARAGRAPH.CENTER
        pp.paragraph_format.keep_with_next = True
        pp.add_run().add_picture(path, width=Inches(3.3))
        para([("Fig. %s. " % LABELS[lab], set())] + text_runs(caption_of(tok)), size=8, align=WD_ALIGN_PARAGRAPH.CENTER, after=6)
        continue
    if tok.startswith("\\begin{table"):
        lab = re.search(r"\\label\{(tab:\w+)\}", tok).group(1)
        rows = tabular_rows(tok)
        ncols = len(rows[0])
        wide = tok.startswith("\\begin{table*}")
        total = 7.0 if wide else 3.45
        if wide:
            w = [0.45, 1.25, 1.1, 1.5, 1.1, 1.6]
        else:
            first = {2: [1.3, 2.1], 3: [0.5, 1.9, 1.05], 4: [1.5, 0.6, 1.5, 0.6], 5: [0.4, 0.8, 0.8, 0.8, 0.8], 6: [0.4, 0.6, 0.55, 0.6, 0.6, 0.6]}
            w = first.get(ncols, [total / ncols] * ncols)
            if lab == "tab:escala":
                w = [0.35, 0.4, 0.3, 0.55, 0.5, 0.55, 0.55, 0.4]
            elif lab == "tab:sens":
                w = [0.4] + [0.5] * 6
            elif lab == "tab:comp":
                w = [0.95, 1.3, 1.2]
            elif lab == "tab:conj":
                w = [0.3, 3.15]
            elif lab == "tab:frec":
                w = [1.1, 0.6, 1.1, 0.6]
            elif lab == "tab:dem":
                w = [0.5, 1.9, 1.0]
            elif lab == "tab:diag":
                w = [0.35, 0.75, 0.9, 0.7, 0.75]
        cap = [("TABLA %s. " % LABELS[lab], set())] + text_runs(caption_of(tok))
        add_table(cap, rows, ncols, w, font=7.5 if wide else 8)
        continue
    # parrafos
    for chunk in re.split(r"\n\s*\n", tok.strip()):
        chunk = " ".join(chunk.split())
        if not chunk or chunk.startswith("\\begin{thebibliography"):
            continue
        para(text_runs(chunk), size=10, after=4, indent_first=0.15)

# ---------- referencias
set_cols(doc.add_section(WD_SECTION.CONTINUOUS), 2)
para([("REFERENCIAS", set())], size=10, align=WD_ALIGN_PARAGRAPH.CENTER, before=8, after=4, keep=True)
bib = re.search(r"\\begin\{thebibliography\}\{99\}(.*?)\\end\{thebibliography\}", BODY, re.S).group(1)
for n, item in enumerate(re.split(r"\\bibitem\{\w+\}", bib)[1:], 1):
    item = " ".join(item.split())
    para([("[%d] " % n, set())] + text_runs(item), size=8, align=WD_ALIGN_PARAGRAPH.JUSTIFY, after=2, hanging=0.3)

doc.core_properties.title = "Localización de puntos de vacunación en Bogotá"
doc.save("articulo.docx")
print("docx listo")
