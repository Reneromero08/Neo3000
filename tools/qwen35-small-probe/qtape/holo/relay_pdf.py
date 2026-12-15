"""Render the versioned manuscript to a fresh file. Needs ReportLab and DejaVu."""
import argparse
import io
from pathlib import Path
import re
import subprocess
import sys
from xml.sax.saxutils import escape

from reportlab.lib import colors
from reportlab.lib.styles import ParagraphStyle
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.pdfgen.canvas import Canvas
from reportlab.platypus import Paragraph, Table, TableStyle

import relay_tables

INK = "#152936"
TEAL = "#00695F"
RUST = "#AA3D21"
MUTED = "#465E6A"
LIGHT = "#EFF5F5"
LINE = "#CFDDDE"
PAGE = (612, 858)
LEFT = 46
WIDTH = PAGE[0]-2*LEFT
PLOT = {"overview": 105, "blocks": 119, "offset": 82, "sensitivity": 145}


def fonts(path):
    for name, file in (("Body", "Sans"), ("Bold", "Sans-Bold"),
                       ("Title", "Serif-Bold"), ("Mono", "SansMono")):
        pdfmetrics.registerFont(TTFont(name, str(path / ("DejaVu"+file+".ttf"))))
    pdfmetrics.registerFontFamily("Body", normal="Body", bold="Bold")


def paragraph(text, size, face="Body", color=INK, spacing=1.35, right=False):
    text = re.sub(r"\[([^]]+)\]\((https://[^)]+)\)",
                  rf'<link href="\2" color="{TEAL}"><u>\1</u></link>', escape(text))
    text = re.sub(r"\*\*(.*?)\*\*", r"<b>\1</b>", text)
    text = re.sub(r"`([^`]+)`", rf'<font name="Mono" size="{size*.93}">\1</font>', text)
    return Paragraph(text, ParagraphStyle("p", fontName=face, fontSize=size, leading=size*spacing,
                                          textColor=colors.HexColor(color), alignment=2 if right else 0))


def table(lines, scale):
    cells = [[s.strip() for s in x.strip("|").split("|")] for x in lines.splitlines()]
    del cells[1]
    n = len(cells[0])
    numeric = n >= 5
    fractions = {2: [.48, .52], 3: [.306, .34, .354], 4: [.25, .23, .29, .23],
                 5: [.16, .10, .10, .39, .25], 6: [.32, .08, .15, .15, .15, .15],
                 7: [.10, .145, .135, .15, .15, .16, .16]}[n]
    if any(len(row) != n for row in cells):
        raise ValueError("inconsistent table")
    rows = []
    for i, row in enumerate(cells):
        active = row[0] == "B / neural, averaged"
        face = "Bold" if not i or active else "Body"
        color = "#FFFFFF" if not i else TEAL if active else INK
        rows.append([paragraph(s, (8.6 if numeric else 8.85)*scale, face, color, 1.27,
                               numeric and j > 0) for j, s in enumerate(row)])
    block = Table(rows, colWidths=[WIDTH*f for f in fractions])
    style = [("BACKGROUND", (0, 0), (-1, 0), colors.HexColor(INK)),
             ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.HexColor(LIGHT), colors.white]),
             ("LINEBELOW", (0, -1), (-1, -1), .6, colors.HexColor(LINE)),
             ("VALIGN", (0, 0), (-1, -1), "MIDDLE")]
    for edge in ("TOP", "BOTTOM", "LEFT", "RIGHT"):
        style.append((edge+"PADDING", (0, 0), (-1, -1), (4.15 if numeric else 4.9)*scale))
    block.setStyle(TableStyle(style))
    return block


def label(c, x, y, s, size=8.5, color=MUTED, face="Body", right=False):
    c.setFillColor(color)
    c.setFont(face, size)
    (c.drawRightString if right else c.drawString)(x, y, s)


def rectangle(c, x, y, width, height, color):
    c.setFillColor(color)
    c.rect(x, y, width, height, stroke=0, fill=1)


def plot(c, name, y, results):
    c.saveState()
    c.translate(LEFT, y)
    if name == "overview":
        label(c, 0, 94, "PANEL B     /     ACTIONS WITHIN 22.5°", 8.5, TEAL, "Bold")
        for i, (title, key) in enumerate((("Single view", "single"), ("Rotation average", "aligned"),
                                          ("Direct geometry", "analytic"), ("Writes off", "suppressed"),
                                          ("Identity alignment", "unaligned"))):
            hits = results["compass"]["metrics"][key]["within_22_5"]
            yy = 75-i*16.5
            label(c, 0, yy, title, 9.1, INK)
            rectangle(c, 120, yy, 339, 7, LIGHT)
            rectangle(c, 120, yy, 339*hits/64, 7, TEAL if key == "aligned" else "#718A9F")
            label(c, WIDTH, yy, f"{hits} / 64", 9, INK, "Bold", True)
        rectangle(c, 120+339*.75, 6, .8, 78, RUST)
        label(c, 120+339*.75, 93, "48 required", 8, RUST)
    elif name == "sensitivity":
        label(c, 0, 133, "PANEL B     /     BEARINGS WITHIN ANGULAR TOLERANCE", 8.5, TEAL, "Bold")
        for cutoff in (0, 10, 20, 30, 40, 50):
            label(c, 23+cutoff*7.3, 1, str(cutoff)+"°", 7.5)
        for hits in range(0, 9, 2):
            yy = 18+12.8*hits
            rectangle(c, 28, yy, 365, .55, LINE)
            label(c, 9, yy-3, str(hits), 8)
        rectangle(c, 28+22.5*7.3, 15, 1, 106, RUST)
        for j, (label_text, key, color) in enumerate((
                ("Geometry", "analytic", "#514F9E"), ("QKV masked", "without_qkv", "#997344"),
                ("Neural", "aligned", TEAL))):
            rectangle(c, 412, 101-j*22, 10, 2, color)
            label(c, 427, 99-j*22, label_text, 8, color, "Bold")
            path = c.beginPath()
            path.moveTo(28, 18)
            for i, e in enumerate(sorted(results["compass"]["per_goal"][key])):
                path.lineTo(28+e*7.3, 18+12.8*i)
                path.lineTo(28+e*7.3, 18+12.8*(i+1))
            path.lineTo(393, 18+12.8*8)
            c.setStrokeColor(color)
            c.setLineWidth(1.45)
            c.drawPath(path)
        label(c, 411, 35, "Gate at 22.5°", 8, RUST)
    else:
        margin = 116
        thresh = 22.5
        factor = (WIDTH-margin-12)/60
        if name == "blocks":
            label(c, 0, 106, "MEAN ERROR BY BEARING", 8, TEAL, "Bold")
            for xx, color, caption in ((347, MUTED, "Single view"), (431, TEAL, "Rotation average")):
                rectangle(c, xx, 106, 5, 5, color)
                label(c, xx+10, 106, caption, 8, color)
            rows = results["compass"]["per_goal"]
            for i, (a, b) in enumerate(zip(rows["single"], rows["aligned"], strict=True)):
                yy = 80-i*9.3
                label(c, 0, yy-2.5, "Goal "+str(i), 7.5, MUTED)
                rectangle(c, margin+b*factor, yy-.45, (a-b)*factor, .9, LINE)
                for value, color in ((a, MUTED), (b, TEAL)):
                    c.setFillColor(color)
                    c.circle(margin+value*factor, yy, 2.55, fill=1, stroke=0)
            for x in (0, 15, 30, 45, 60):
                label(c, margin+x*factor-5, 0, str(x)+"°", 7.2)
            rectangle(c, margin+thresh*factor, 10, .8, 76, RUST)
            label(c, margin+thresh*factor-10, 89, "22.5°", 7.4, RUST)
        elif name == "offset":
            label(c, 0, 71, "ERROR FROM POSITION ALONE", 8, TEAL, "Bold")
            label(c, WIDTH, 71, "Shaded region passes the gate", 8, TEAL, right=True)
            mid = WIDTH/2
            unit = (WIDTH-35)/60
            rectangle(c, mid-unit*thresh, 21, 2*unit*thresh, 38, "#E0F0ED")
            for x in (-30, -22.5, 0, 22.5, 30):
                xx = mid+unit*x
                rectangle(c, xx, 18, .6, 42, MUTED)
                label(c, xx-10, 6, f"{x}°", 7.6)
            for name, src in (("A", "bearing"), ("B", "compass")):
                a, b, _ = relay_tables.a.PANELS[src]
                x = round(45*(a-b), 3)
                xx = mid+unit*x
                rectangle(c, xx, 28, 1.8, 23, RUST)
                label(c, xx+5, 37, f"{name}   {x}°", 8.4, RUST, "Bold")
    c.restoreState()


def layout(page, scale, results, canvas=None):
    y = PAGE[1]-59
    for i, block in enumerate(page.strip().split("\n\n")):
        if not block:
            continue
        gap = 9.5*scale
        if not i:
            cover = block.startswith("# ")
            item = paragraph(block.removeprefix("# "), (30 if cover else 19.4)*scale,
                             "Title", INK, 1.19)
            gap = 13*scale
        elif block.startswith("### "):
            y -= 3.8*scale
            item = paragraph(block[4:], 12*scale, "Bold", TEAL, 1.18)
            gap = 5*scale
        elif block.startswith("|"):
            item = table(block, scale)
        elif block.startswith("```"):
            code = block.splitlines()[1:-1]
            size = min(9.45*scale, (WIDTH-22)/(.61*max(map(len, code))))
            height = 15 + size*1.41*len(code)
            if canvas:
                rectangle(canvas, LEFT, y-height, WIDTH, height, LIGHT)
                rectangle(canvas, LEFT, y-height, 2.2, height, TEAL)
                for j, line in enumerate(code):
                    label(canvas, LEFT+11, y-6-(j+1)*size*1.41, line, size, INK, "Mono")
            y -= height+gap
            continue
        elif block.startswith("<!-- figure "):
            name = block.split()[2]
            y -= PLOT[name]
            if canvas:
                plot(canvas, name, y, results)
            y -= gap
            continue
        elif block.startswith("CatCAS /"):
            item = paragraph(block, 8.4*scale, "Mono", MUTED)
        elif block.startswith("**Directional transfer"):
            item = paragraph(block, 14.5*scale, "Body", TEAL, 1.25)
        elif block.startswith("**Table "):
            item = paragraph(block, 9.25*scale, "Body", MUTED)
        else:
            item = paragraph(block, 10.35*scale)
        _, height = item.wrap(WIDTH, 1000)
        y -= height
        if canvas:
            item.drawOn(canvas, LEFT, y)
        y -= gap
    return y


def render(document, results):
    pages = document.split("\n## ")
    buffer = io.BytesIO()
    c = Canvas(buffer, pagesize=PAGE, invariant=1)
    c.setTitle("NEO Relay | Directional transfer between frozen Qwen instances")
    c.setAuthor("Neo3000 / CatCAS")
    for number, page in enumerate(pages, 1):
        title = page.splitlines()[0].removeprefix("# ")
        c.bookmarkPage(str(number))
        c.addOutlineEntry(title, str(number))
        label(c, LEFT, 824, "NEO  /  RELAY     +     CATCAS", 8.6, TEAL, "Bold")
        label(c, PAGE[0]-LEFT, 824, "TECHNICAL REPORT   /   15 DEC 2026", 8.4, MUTED, "Mono", True)
        rectangle(c, LEFT, 813, WIDTH, 1.1, TEAL)
        rectangle(c, LEFT, 43, WIDTH, .7, LINE)
        label(c, LEFT, 26, "NEO3000    /    Qwen3.5-0.8B BF16    /    Evidence  7faac02", 8.1, MUTED)
        label(c, PAGE[0]-LEFT, 26, f"{number:02d}   /   {len(pages):02d}", 8.7, TEAL, "Bold", True)
        for percent in range(104, 85, -1):
            scale = percent/100
            if layout(page, scale, results) >= 50:
                break
        else:
            raise ValueError("page overflow "+title)
        y = layout(page, scale, results, c)
        print(number, scale, round(y), title)
        c.showPage()
    c.save()
    return buffer.getvalue()


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("output", type=Path)
    cli.add_argument("--fonts", type=Path, default=Path("/usr/share/fonts/truetype/dejavu"))
    args = cli.parse_args()
    here = Path(__file__).resolve().parent
    for command in (["-m", "unittest", "test_holo", "test_geometry", "test_transfer", "test_relay"],
                    ["audit.py"]):
        subprocess.run([sys.executable, "-B", *command], cwd=here, check=True)
    fonts(args.fonts)
    source = relay_tables.REPORT.read_text(encoding="utf-8")
    result = relay_tables.a.analyze()
    relay_tables.check(source, result)
    payload = render(source, result)
    with args.output.open("xb") as f:
        f.write(payload)
