"""Draw the portrait poster with vector figures from the run archives."""

import re
from pathlib import Path
from xml.sax.saxutils import escape

import reportlab
from reportlab.graphics.shapes import Circle, Drawing, Line, Polygon, Rect, String
from reportlab.lib import colors
from reportlab.lib.styles import ParagraphStyle
from reportlab.lib.units import mm
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.pdfgen import canvas
from reportlab.platypus import Frame, Paragraph, Table, TableStyle

from .records import (
    ANALYSIS, AUTHORS, METHOD_LABELS, METHODS, REPOSITORY, TEST, TITLE, VARIANTS, resources, score,
)

POSTER_SIZE = (560 * mm, 860 * mm)
SANS, BOLD = "PosterSans", "PosterSans-Bold"
INK = colors.HexColor("#152B3D")
SECONDARY = colors.HexColor("#42566C")
PLUM = colors.HexColor("#853267")
TEAL = colors.HexColor("#006B64")
BLUE = colors.HexColor("#28577D")
SLATE = colors.HexColor("#718293")
GRID = colors.HexColor("#CFD6DD")
WASH = colors.HexColor("#E7F3EF")
LIGHT = colors.HexColor("#F1F5F8")
ROSE = colors.HexColor("#F7EDF3")
WHITE = colors.white
METHOD_COLORS = (SLATE, BLUE, TEAL)


def register_type():
    fonts = Path(reportlab.__file__).parent / "fonts"
    pdfmetrics.registerFont(TTFont(SANS, str(fonts / "Vera.ttf")))
    pdfmetrics.registerFont(TTFont(BOLD, str(fonts / "VeraBd.ttf")))
    pdfmetrics.registerFontFamily(SANS, normal=SANS, bold=BOLD)


BODY = ParagraphStyle("Body", fontName=SANS, fontSize=24, leading=32, textColor=INK, spaceAfter=13)
NOTE = ParagraphStyle("Note", fontName=SANS, fontSize=21, leading=28, textColor=SECONDARY, spaceAfter=12)
CELL = ParagraphStyle("Cell", fontName=SANS, fontSize=20, leading=26, textColor=INK)


def paragraph(value, style=BODY):
    marked = re.sub(r"\*\*(.+?)\*\*", r"<b>\1</b>", escape(value))
    return Paragraph(marked, style)


def label(panel, value, x, y, *, size=20, color=INK, bold=False, anchor="start"):
    panel.add(String(x, y, str(value), fontName=BOLD if bold else SANS, fontSize=size,
                     fillColor=color, textAnchor=anchor))


def section(width, title, color):
    panel = Drawing(width, 56)
    panel.add(Polygon([0, 13, width - 23, 13, width, 56, 0, 56], fillColor=color, strokeColor=None))
    label(panel, title, 13, 25, size=25, color=WHITE, bold=True)
    return panel


def subsection(width, title, color):
    panel = Drawing(width, 35)
    panel.add(Rect(0, 7, width, 28, fillColor=LIGHT, strokeColor=None))
    panel.add(Rect(0, 7, 4, 28, fillColor=color, strokeColor=None))
    label(panel, title, 12, 14, size=19, color=color, bold=True)
    return panel


def table(widths, headings, rows):
    cells = [[paragraph(f"**{value}**", CELL) for value in headings]]
    cells += [[paragraph(str(value), CELL) for value in row] for row in rows]
    result = Table(cells, colWidths=widths, hAlign="LEFT", spaceAfter=12)
    result.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, 0), LIGHT),
        ("ROWBACKGROUNDS", (0, 1), (-1, -1), [WHITE, LIGHT]),
        ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
        ("TOPPADDING", (0, 0), (-1, -1), 4),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 4),
        ("LEFTPADDING", (0, 0), (-1, -1), 9),
        ("RIGHTPADDING", (0, 0), (-1, -1), 7),
        ("LINEBELOW", (0, 0), (-1, 0), 1.4, GRID),
        ("LINEBELOW", (0, -1), (-1, -1), 1.4, GRID),
    ]))
    return result


def split_cards(width, dev, analysis, test):
    panel = Drawing(width, 79)
    gap = 11
    card_width = (width - 2 * gap) / 3
    for index, (split, total) in enumerate((("Development", dev), ("Analysis", analysis), ("Formal test", test))):
        x = index * (card_width + gap)
        panel.add(Rect(x, 11, card_width, 68, fillColor=LIGHT, strokeColor=None))
        label(panel, total, x + 11, 44, size=28, color=BLUE, bold=True)
        label(panel, split, x + 11, 22, size=17, color=SECONDARY)
    return panel


def failure_bars(width, failures):
    panel = Drawing(width, 234)
    rows = (
        ("N", "Answerable task left unanswered"),
        ("X", "Wrong fact or condition"),
        ("T", "Wrong time, state or version"),
        ("M", "Required detail missing"),
        ("W", "Wrong speaker, entity or scope"),
        ("H", "Unsupported certainty"),
        ("F", "Incomplete or wrong format"),
    )
    origin = width * 0.49
    scale = (width - origin - 51) / 140
    for tick in (0, 40, 80, 120):
        x = origin + tick * scale
        panel.add(Line(x, 26, x, 225, strokeColor=GRID, strokeWidth=0.9))
        label(panel, tick, x, 9, size=16, color=SECONDARY, anchor="middle")
    for index, (code, name) in enumerate(rows):
        y = 201 - 27 * index
        count = failures[code]
        color = PLUM if code == "W" else SLATE
        label(panel, name, 0, y + 1, size=18, color=PLUM if code == "W" else INK, bold=code == "W")
        panel.add(Rect(origin, y - 3, count * scale, 19, fillColor=color, strokeColor=None))
        label(panel, count, origin + count * scale + 8, y, size=17, color=PLUM if code == "W" else SECONDARY, bold=True)
    label(panel, "Failed answers", 0, 9, size=16, color=SECONDARY)
    return panel


def rank_diagram(width):
    panel = Drawing(width, 87)
    slot = width / 10
    label(panel, "Protect BM25 ranks 1-5", 0, 66, size=20, color=TEAL, bold=True)
    label(panel, "Replace up to 3 tail items", width / 2 + 7, 66, size=20, color=SECONDARY, bold=True)
    for rank in range(1, 11):
        x = (rank - 1) * slot
        fill, number = (TEAL, WHITE) if rank <= 5 else (LIGHT, INK)
        panel.add(Rect(x, 12, slot - 5, 41, fillColor=fill, strokeColor=None))
        label(panel, rank, x + (slot - 5) / 2, 25, size=21, color=number, bold=True, anchor="middle")
    return panel


def arrow(panel, x, y, color):
    panel.add(Line(x - 11, y, x + 9, y, strokeColor=color, strokeWidth=1.8))
    panel.add(Polygon([x + 10, y, x + 2, y + 4, x + 2, y - 4], fillColor=color, strokeColor=None))


def method_flow(width):
    panel = Drawing(width, 105)
    gap = 29
    card_width = (width - 2 * gap) / 3
    cards = (
        ("Match the scope", "Group, phase, speaker", "Keep highest score"),
        ("Check the topic", "Focal BM25 top 64", "Fallback to scope"),
        ("Fill the tail", "Aim for 3 covered", "Rank and append"),
    )
    for index, (heading, first, second) in enumerate(cards):
        x = index * (card_width + gap)
        panel.add(Rect(x, 12, card_width, 93, fillColor=WASH, strokeColor=None))
        label(panel, heading, x + 9, 77, size=19, color=TEAL, bold=True)
        label(panel, first, x + 9, 52, size=17)
        label(panel, second, x + 9, 29, size=17)
        if index < len(cards) - 1:
            arrow(panel, x + card_width + gap / 2, 61, TEAL)
    return panel


def development_dots(width, dev):
    panel = Drawing(width, 286)
    names = ("Earlier scope query", "Scope + topic", "Tail from selected ten",
             "Scope-first pool", "Direct-relation boost", "Fact deduplication")
    rows = [("bm25", "BM25"), ("dense", "Dense E5")]
    rows += [(method, name) for (method, _), name in zip(VARIANTS, names, strict=True)]
    origin = width * 0.43
    scale = (width - origin - 46) / 20
    top, row_gap = 259, 30
    frozen_row = next(index for index, (method, _) in enumerate(rows) if method == METHODS[-1])
    panel.add(Rect(0, top - row_gap * frozen_row - 14, width, 28, fillColor=WASH, strokeColor=None))
    for tick in (40, 45, 50, 55, 60):
        x = origin + (tick - 40) * scale
        panel.add(Line(x, 31, x, 272, strokeColor=GRID, strokeWidth=0.9))
        label(panel, tick, x, 8, size=16, color=SECONDARY, anchor="middle")
    for index, (method, name) in enumerate(rows):
        y = top - row_gap * index
        correct = dev[method][0]
        frozen = method == METHODS[-1]
        color = TEAL if frozen else SLATE
        x = origin + (correct - 40) * scale
        label(panel, name, 8, y - 6, size=19, color=TEAL if frozen else INK, bold=frozen)
        panel.add(Circle(x, y, 8 if frozen else 6, fillColor=color, strokeColor=None))
        label(panel, correct, x + 12, y - 6, size=18, color=TEAL if frozen else SECONDARY, bold=True)
    return panel


def matched_bars(width, analysis, test):
    panel = Drawing(width, 307)
    left, bottom, plot_height = 54, 37, 206
    plot_width = width - left - 13
    group_width = plot_width / 2
    bar_width = group_width * 0.235
    for index, (name, color) in enumerate(zip(METHOD_LABELS, METHOD_COLORS, strict=True)):
        x = left + index * plot_width / 3
        panel.add(Rect(x, 276, 17, 17, fillColor=color, strokeColor=None))
        label(panel, name, x + 25, 275, size=20, bold=True)
    for tick in (0, 10, 20, 30, 40):
        y = bottom + tick * plot_height / 40
        panel.add(Line(left, y, left + plot_width, y, strokeColor=GRID, strokeWidth=0.9))
        label(panel, f"{tick}%", left - 9, y - 6, size=17, color=SECONDARY, anchor="end")
    for index, (split, counts) in enumerate((("Analysis", analysis), ("Formal test", test))):
        center = left + (index + 0.5) * group_width
        label(panel, f"{split} (n={counts[0][1]})", center, 9, size=20, bold=True, anchor="middle")
        for offset, (item, color) in enumerate(zip(counts, METHOD_COLORS, strict=True), start=-1):
            correct, total = item
            rate = correct / total
            height = rate / 0.4 * plot_height
            bar = center + offset * (bar_width + 8)
            panel.add(Rect(bar - bar_width / 2, bottom, bar_width, height, fillColor=color, strokeColor=None))
            label(panel, f"{rate:.1%}", bar, bottom + height + 7, size=19, bold=True, anchor="middle")
            label(panel, score(item), bar, bottom + 14, size=16, color=WHITE, bold=True, anchor="middle")
    return panel


def evidence_table(width, audit, support):
    speaker, group = audit["speaker"], audit["group"]
    return table(
        (width * 0.49, width * 0.17, width * 0.17, width * 0.17),
        ("Analysis diagnostic", "BM25", "Dense", "Scope"),
        [
            ("Support hits (10 questions)", *(score(item) for item in support)),
            ("Speaker-match slots (27 q.)",
             *(score((speaker["methods"][method]["matching_slots"], speaker["slots"])) for method in METHODS)),
            ("Group-match slots (7 q.)",
             *(score((group["methods"][method]["matching_slots"], group["slots"])) for method in METHODS)),
            ("Any group match (7 q.)",
             *(score((group["methods"][method]["questions_with_a_match"], group["questions"]))
               for method in METHODS)),
        ],
    )


def case_ranks(width, left, right, accent, background):
    panel = Drawing(width, 114)
    gap = 38
    card_width = (width - gap) / 2
    for index, (position, message, context) in enumerate((left, right)):
        x = index * (card_width + gap)
        color = accent if index else SECONDARY
        panel.add(Rect(x, 11, card_width, 103, fillColor=background if index else LIGHT, strokeColor=None))
        label(panel, position, x + 11, 88, size=19, color=color, bold=True)
        label(panel, message, x + 11, 56, size=25, color=INK, bold=True)
        label(panel, context, x + 11, 28, size=17, color=SECONDARY)
    arrow(panel, width / 2, 63, accent)
    return panel


def cost_table(width):
    analysis, test = resources(ANALYSIS), resources(TEST)
    rows = [
        ("Analysis retrieval (ms)", *(f"{data['retrieval_ms']:.1f}" for data in analysis)),
        ("Test retrieval (ms)", *(f"{data['retrieval_ms']:.1f}" for data in test)),
        ("Analysis answer input (tokens)", *(f"{data['answer_tokens']:.0f}" for data in analysis)),
        ("Analysis peak allocated (GiB)", *(f"{data['peak_gib']:.2f}" for data in analysis)),
    ]
    return table((width * 0.55, width * 0.15, width * 0.15, width * 0.15),
                 ("Per method on RTX A6000", "BM25", "Dense", "Scope"), rows)


def draw_column(document, x, bottom, top, width, items, name):
    frame = Frame(x, bottom, width, top - bottom, leftPadding=0, rightPadding=0,
                  bottomPadding=0, topPadding=0)
    frame.addFromList(items, document)
    if items:
        item = items[0]
        description = item.getPlainText() if isinstance(item, Paragraph) else type(item).__name__
        raise ValueError(f"Poster content overflows {name}: {description}")


def draw_band(document, x, bottom, top, width, col, title, color, left, right):
    document.setFillColor(WHITE)
    document.setStrokeColor(GRID)
    document.setLineWidth(1)
    document.rect(x, bottom, width, top - bottom, fill=1, stroke=1)
    heading = section(width, title, color)
    heading.drawOn(document, x, top - heading.height)
    content_top = top - heading.height
    document.line(x + width / 2, bottom + 12, x + width / 2, content_top)
    draw_column(document, x + 13, bottom + 12, content_top, col, left, f"{title} left")
    draw_column(document, x + width - col - 13, bottom + 12, content_top, col, right, f"{title} right")


def render_poster(path, analysis, test, dev, failures, audit, support):
    register_type()
    w, h = POSTER_SIZE
    margin, column_gap = 50, 35
    available = w - 2 * margin
    col = (available - 26 - column_gap) / 2
    document = canvas.Canvas(str(path), pagesize=POSTER_SIZE, initialFontName=SANS, pageCompression=1)
    document.setTitle(f"{TITLE} for Multi-Party Conversations")
    document.setAuthor(AUTHORS)

    document.setFillColor(INK)
    document.rect(margin, h - 285, available, 235, fill=1, stroke=0)
    document.setFillColor(colors.HexColor("#B2DDD3"))
    document.setFont(BOLD, 22)
    document.drawString(margin + 27, h - 91, "AIAA 4051   /   NATURAL LANGUAGE PROCESSING   /   PROJECT 12")
    document.setFillColor(WHITE)
    document.setFont(BOLD, 61)
    document.drawString(margin + 23, h - 152, "Speaker- and Group-Aware")
    document.drawString(margin + 23, h - 215, "Memory Retrieval")
    document.setFont(SANS, 26)
    document.drawString(margin + 27, h - 257, "Evidence selection for multi-party conversations")
    document.setFont(BOLD, 24)
    document.drawRightString(w - margin - 27, h - 257, AUTHORS)
    document.setFillColor(WASH)
    document.rect(margin, h - 358, available, 53, fill=1, stroke=0)
    document.setFillColor(TEAL)
    document.setFont(BOLD, 26)
    document.drawString(margin + 16, h - 340,
                        "Scope cues improved analysis accuracy. BM25 led the formal test.")

    analysis_total, test_total = analysis["overall"][0][1], test["overall"][0][1]
    term_gain = analysis["term_ambiguity"][-1][0] - analysis["term_ambiguity"][0][0]
    speaker_gain = analysis["user_implicit"][-1][0] - analysis["user_implicit"][0][0]
    net_gain = analysis["overall"][-1][0] - analysis["overall"][0][0]
    reviewed = sum(failures.values())
    failed = reviewed - failures["C"]
    abstract = [
        subsection(col, "Abstract & Contributions", PLUM),
        paragraph("Groups reuse phase names. We use scope and topic to select evidence within a ten-message budget."),
        paragraph(f"**Contributions.** We replicate BM25 and Dense E5, audit {reviewed} answers, and measure "
                  "evidence, accuracy and cost.", NOTE),
    ]
    setup = [
        subsection(col, "Benchmark and evaluation setup", PLUM),
        paragraph("**GroupMemBench** · 60,000 messages in Finance and Technology", NOTE),
        split_cards(col, dev[METHODS[-1]][1], analysis_total, test_total),
        paragraph("Six question types. Shared Qwen3-8B QA and judge. The reference is used for scoring.", NOTE),
    ]
    selection = [
        subsection(col, "Scope + topic selection", TEAL),
        rank_diagram(col),
        method_flow(col),
        paragraph("**Scope score** = 0.24 × group + 0.23 × phase + 0.17 × speaker. With a focal query, "
                  "blend BM25/E5 rank fusion (65%) and focal rank (35%), then add scope.", NOTE),
        paragraph("**Why this helps.** Keep the strongest lexical hits. Use the focal topic to distinguish tasks "
                  "within a shared phase.", NOTE),
    ]
    development = [
        subsection(col, "Development and ablations", TEAL),
        paragraph("Correct out of 128. Last four rows change one component each.", NOTE),
        development_dots(col, dev),
        paragraph("Topic screening and extra tail slots raised **52 to 57**.", NOTE),
    ]
    errors = [
        subsection(col, "Baseline error audit", BLUE),
        paragraph(f"**{failures['W']} of {failed}** baseline errors involved the wrong speaker, group or scope.", NOTE),
        failure_bars(col, failures),
        paragraph("Dense put User_7's reply first and missed User_9's list. BM25 ranked the list (**Msg_224**) first.", NOTE),
    ]
    accuracy = [
        subsection(col, "Matched accuracy", BLUE),
        matched_bars(col, analysis["overall"], test["overall"]),
        paragraph(f"Term ambiguity (+{term_gain}) and user-implicit (+{speaker_gain}) give "
                  f"{term_gain + speaker_gain} of {net_gain} net analysis gains over BM25.", NOTE),
    ]
    evidence_and_cost = [
        subsection(col, "Evidence in the top ten", BLUE),
        evidence_table(col, audit, support),
        paragraph("A support hit means at least one verified supporting message in the top ten.", NOTE),
        subsection(col, "Computational cost", BLUE),
        cost_table(col),
        paragraph("Compared with BM25, Scope + topic gained **8** answers at **+107 ms** of retrieval per analysis "
                  "question. On test it lost **2** at **+101 ms** per question. Dense E5 and Scope + topic reuse "
                  "E5 passage vectors.", NOTE),
    ]
    cases = [
        subsection(col, "A replacement recovers the answer", TEAL),
        paragraph("**Technology analysis · wrong to correct**", NOTE),
        case_ranks(col, ("BM25 rank 10", "Msg_24579", "NotificationAgent progress"),
                   ("Scope + topic rank 10", "Msg_5831", "CodeReviewAgent instruction"), TEAL, WASH),
        paragraph('“Keep platform scope separate, and have QA report the 5-state execution matrix on its own.”'),
        paragraph("The replacement gives the model both requested actions. **Live replay.** Which message belongs "
                  "at rank 10?", NOTE),
        subsection(col, "The answer misses rank-2 evidence", PLUM),
        paragraph("**Finance formal test · correct to wrong**", NOTE),
        case_ranks(col, ("Rank 2 stays", "Msg_18259", "Actual blocker in both lists"),
                   ("Scope + topic adds rank 10", "Msg_5077", "Same speaker, separate concern"), PLUM, ROSE),
        paragraph('“the control-mapping revision is still moving”'),
        paragraph("Both baselines name the revision. Scope + topic answers cross-team alignment, even with the "
                  "correct evidence at rank 2.", NOTE),
    ]
    top, band_gap = h - 375, 15
    bands = (
        (278, "Project overview", PLUM, abstract, setup),
        (468, "Retrieval method", TEAL, selection, development),
        (468, "Experimental results", BLUE, errors, accuracy),
    )
    for height, title, color, left, right in bands:
        bottom = top - height
        draw_band(document, margin, bottom, top, available, col, title, color, left, right)
        top = bottom - band_gap
    draw_band(document, margin, 92, top, available, col, "Evidence and cost", INK, evidence_and_cost, cases)

    document.setStrokeColor(GRID)
    document.setLineWidth(1.2)
    document.line(margin, 76, w - margin, 76)
    document.setFillColor(SECONDARY)
    document.setFont(SANS, 16)
    document.drawString(margin, 48,
                        "GroupMemBench (Yang et al., 2026)  ·  E5 (Wang et al., 2022)  ·  Qwen3 (Yang et al., 2025)")
    href = REPOSITORY.removeprefix("https://")
    document.setFont(BOLD, 16)
    document.drawRightString(w - margin, 48, href)
    link_start = w - margin - pdfmetrics.stringWidth(href, BOLD, 16)
    document.linkURL(REPOSITORY, (link_start, 45, w - margin, 68), relative=0)
    document.save()
