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
    ANALYSIS, AUTHORS, METHOD_LABELS, METHODS, REPOSITORY, TEST, TITLE, TYPES, VARIANTS, resources, score,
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
    panel = Drawing(width, 203)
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
        panel.add(Line(x, 26, x, 195, strokeColor=GRID, strokeWidth=0.9))
        label(panel, tick, x, 9, size=16, color=SECONDARY, anchor="middle")
    for index, (code, name) in enumerate(rows):
        y = 176 - 23 * index
        count = failures[code]
        color = PLUM if code == "W" else SLATE
        label(panel, name, 0, y + 1, size=18, color=PLUM if code == "W" else INK, bold=code == "W")
        panel.add(Rect(origin, y - 3, count * scale, 17, fillColor=color, strokeColor=None))
        label(panel, count, origin + count * scale + 8, y, size=17, color=PLUM if code == "W" else SECONDARY, bold=True)
    label(panel, "Failed answers", 0, 9, size=16, color=SECONDARY)
    return panel


def rank_diagram(width):
    panel = Drawing(width, 75)
    slot = width / 10
    label(panel, "Protect BM25 ranks 1-5", 0, 55, size=20, color=TEAL, bold=True)
    label(panel, "Replace up to 3 tail items", width / 2 + 7, 55, size=20, color=SECONDARY, bold=True)
    for rank in range(1, 11):
        x = (rank - 1) * slot
        fill, number = (TEAL, WHITE) if rank <= 5 else (LIGHT, INK)
        panel.add(Rect(x, 10, slot - 5, 34, fillColor=fill, strokeColor=None))
        label(panel, rank, x + (slot - 5) / 2, 20, size=21, color=number, bold=True, anchor="middle")
    return panel


def arrow(panel, x, y, color):
    panel.add(Line(x - 11, y, x + 9, y, strokeColor=color, strokeWidth=1.8))
    panel.add(Polygon([x + 10, y, x + 2, y + 4, x + 2, y - 4], fillColor=color, strokeColor=None))


def method_flow(width):
    panel = Drawing(width, 93)
    gap = 29
    card_width = (width - 2 * gap) / 3
    cards = (
        ("Match the scope", "Group, phase, speaker", "Keep highest score"),
        ("Check the topic", "Focal BM25 top 64", "Fallback to scope"),
        ("Fill the tail", "Target 3 matches", "Replace uncovered tail"),
    )
    for index, (heading, first, second) in enumerate(cards):
        x = index * (card_width + gap)
        panel.add(Rect(x, 9, card_width, 84, fillColor=WASH, strokeColor=None))
        label(panel, heading, x + 9, 69, size=19, color=TEAL, bold=True)
        label(panel, first, x + 9, 46, size=17)
        label(panel, second, x + 9, 23, size=17)
        if index < len(cards) - 1:
            arrow(panel, x + card_width + gap / 2, 51, TEAL)
    return panel


def development_dots(width, dev):
    panel = Drawing(width, 241)
    names = ("Earlier scope query", "Scope + topic", "Tail from selected ten",
             "Scope-first pool", "Direct-relation boost", "Fact deduplication")
    rows = [("bm25", "BM25"), ("dense", "Dense E5")]
    rows += [(method, name) for (method, _), name in zip(VARIANTS, names, strict=True)]
    origin = width * 0.43
    scale = (width - origin - 46) / 20
    top, row_gap = 220, 25
    frozen_row = next(index for index, (method, _) in enumerate(rows) if method == METHODS[-1])
    panel.add(Rect(0, top - row_gap * frozen_row - 12, width, 24, fillColor=WASH, strokeColor=None))
    for tick in (40, 45, 50, 55, 60):
        x = origin + (tick - 40) * scale
        panel.add(Line(x, 30, x, 233, strokeColor=GRID, strokeWidth=0.9))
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
    panel = Drawing(width, 242)
    left, bottom, plot_height = 54, 34, 163
    plot_width = width - left - 13
    group_width = plot_width / 2
    bar_width = group_width * 0.235
    for index, (name, color) in enumerate(zip(METHOD_LABELS, METHOD_COLORS, strict=True)):
        x = left + index * plot_width / 3
        panel.add(Rect(x, 216, 17, 17, fillColor=color, strokeColor=None))
        label(panel, name, x + 25, 215, size=20, bold=True)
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


def accuracy_by_type(width, analysis, test):
    cells = [
        ("Question type", "Analysis", "", "", "Formal test", "", ""),
        ("", *METHOD_LABELS, *METHOD_LABELS),
    ]
    cells += [(title, *(score(item) for item in (*analysis[key], *test[key]))) for key, title in TYPES]
    method_width = width * 0.78 / 6
    result = Table(cells, colWidths=[width * 0.22] + [method_width] * 6,
                   rowHeights=[25, 25] + [23] * len(TYPES), hAlign="LEFT")
    result.setStyle(TableStyle([
        ("FONT", (0, 0), (-1, -1), SANS, 19, 23),
        ("FONTNAME", (0, 0), (-1, 1), BOLD),
        ("TEXTCOLOR", (0, 0), (-1, -1), INK),
        ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
        ("ALIGN", (1, 0), (-1, -1), "CENTER"),
        ("LEFTPADDING", (0, 0), (0, -1), 12),
        ("TOPPADDING", (0, 0), (-1, -1), 1),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 1),
        ("SPAN", (0, 0), (0, 1)),
        ("SPAN", (1, 0), (3, 0)),
        ("SPAN", (4, 0), (6, 0)),
        ("BACKGROUND", (0, 0), (-1, 1), LIGHT),
        ("ROWBACKGROUNDS", (0, 2), (-1, -1), [WHITE, LIGHT]),
        ("BACKGROUND", (3, 1), (3, -1), WASH),
        ("BACKGROUND", (6, 1), (6, -1), WASH),
        ("LINEBEFORE", (4, 0), (4, -1), 1.2, GRID),
        ("LINEBELOW", (0, 1), (-1, 1), 1.2, GRID),
        ("LINEBELOW", (0, -1), (-1, -1), 1.2, GRID),
    ]))
    return result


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
    panel = Drawing(width, 96)
    gap = 38
    card_width = (width - gap) / 2
    for index, (position, message, context) in enumerate((left, right)):
        x = index * (card_width + gap)
        color = accent if index else SECONDARY
        panel.add(Rect(x, 8, card_width, 88, fillColor=background if index else LIGHT, strokeColor=None))
        label(panel, position, x + 11, 72, size=19, color=color, bold=True)
        label(panel, message, x + 11, 44, size=25, color=INK, bold=True)
        label(panel, context, x + 11, 20, size=17, color=SECONDARY)
    arrow(panel, width / 2, 51, accent)
    return panel


def cost_table(width):
    analysis, test = resources(ANALYSIS), resources(TEST)
    rows = [
        ("Analysis rank + encode (ms)", *(f"{data['retrieval_ms']:.1f}" for data in analysis)),
        ("Test rank + encode (ms)", *(f"{data['retrieval_ms']:.1f}" for data in test)),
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


def draw_band(document, x, bottom, top, width, col, title, color, left, right, *, wide=()):
    document.setFillColor(WHITE)
    document.setStrokeColor(GRID)
    document.setLineWidth(1)
    document.rect(x, bottom, width, top - bottom, fill=1, stroke=1)
    heading = section(width, title, color)
    heading.drawOn(document, x, top - heading.height)
    content_top = top - heading.height
    column_bottom = bottom + 12
    if wide:
        inner_width = width - 26
        wide_height = sum(item.wrap(inner_width, content_top - column_bottom)[1] for item in wide)
        wide_top = column_bottom + wide_height + 1
        draw_column(document, x + 13, column_bottom, wide_top, inner_width, list(wide), f"{title} bottom")
        column_bottom = wide_top + 10
    document.line(x + width / 2, column_bottom, x + width / 2, content_top)
    draw_column(document, x + 13, column_bottom, content_top, col, left, f"{title} left")
    draw_column(document, x + width - col - 13, column_bottom, content_top, col, right, f"{title} right")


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
    document.rect(margin, h - 184, available, 134, fill=1, stroke=0)
    document.setFillColor(colors.HexColor("#B2DDD3"))
    document.setFont(BOLD, 20)
    document.drawString(margin + 27, h - 78, "AIAA 4051   /   NATURAL LANGUAGE PROCESSING   /   PROJECT 12")
    document.setFillColor(WHITE)
    document.setFont(BOLD, 54)
    document.drawString(margin + 25, h - 130, TITLE)
    document.setFont(SANS, 24)
    document.drawString(margin + 27, h - 165, "Evidence selection for multi-party conversations")
    document.setFont(BOLD, 24)
    document.drawRightString(w - margin - 27, h - 165, AUTHORS)
    document.setFillColor(WASH)
    document.rect(margin, h - 235, available, 41, fill=1, stroke=0)
    document.setFillColor(TEAL)
    document.setFont(BOLD, 24)
    analysis_correct, analysis_total = analysis["overall"][-1]
    test_correct, test_total = test["overall"][0]
    document.drawString(margin + 16, h - 221,
                        f"Scope + topic led analysis at {analysis_correct / analysis_total:.1%}. "
                        f"BM25 led the formal test at {test_correct / test_total:.1%}.")

    term_gain = analysis["term_ambiguity"][-1][0] - analysis["term_ambiguity"][0][0]
    speaker_gain = analysis["user_implicit"][-1][0] - analysis["user_implicit"][0][0]
    net_gain = analysis_correct - analysis["overall"][0][0]
    reviewed = sum(failures.values())
    failed = reviewed - failures["C"]
    abstract = [
        subsection(col, "Abstract & Contributions", PLUM),
        paragraph("Two groups can call their phase “Integration Testing.” Can scope cues help us find the right "
                  "conversation and task?"),
        paragraph(f"**Contributions.** We compare keyword BM25 and semantic E5, audit {reviewed} baseline answers, "
                  "and test a ten-message selector for accuracy, support and cost.", NOTE),
    ]
    setup = [
        subsection(col, "Benchmark and evaluation setup", PLUM),
        paragraph("**GroupMemBench** · 60,000 messages in Finance and Technology", NOTE),
        split_cards(col, dev[METHODS[-1]][1], analysis_total, test_total),
        paragraph("Each method supplies ten original messages. Both QA and judging use Qwen3-8B. The judge sees "
                  "the reference answer.", NOTE),
    ]
    selection = [
        subsection(col, "Scope + topic selection (v57)", TEAL),
        rank_diagram(col),
        method_flow(col),
        paragraph("**Scope score** = 0.24 × group + 0.23 × phase + 0.17 × speaker. Phase plus speaker scores 0.40. "
                  "Without a scope match, keep the BM25 ten.", NOTE),
        paragraph("**Focal ranking.** Remove group and phase names to distinguish tasks in a shared phase. Blend "
                  "BM25/E5 fusion (65%) with focal rank (35%), then add scope.", NOTE),
    ]
    development = [
        subsection(col, "Development and ablations", TEAL),
        paragraph("Correct out of 128. Last four rows vary one component each.", NOTE),
        development_dots(col, dev),
        paragraph("**Event-focused BM25.** Extra candidates and relevance swaps raised top-ten support "
                  "(18/25 to 21/25) and temporal QA (6/25 to 12/25). Overall fell to 53/128, so we kept v57.", NOTE),
    ]
    errors = [
        subsection(col, "Baseline error audit", BLUE),
        paragraph(f"**Wrong scope** accounts for **{failures['W']} of {failed}** baseline errors.", NOTE),
        failure_bars(col, failures),
        paragraph('For “Who does User_9 coordinate with?”, Dense missed the list. BM25 ranked it (**Msg_224**) first.',
                  NOTE),
    ]
    accuracy = [
        subsection(col, "Matched accuracy", BLUE),
        matched_bars(col, analysis["overall"], test["overall"]),
        paragraph(f"Term ambiguity (+{term_gain}) and user-implicit (+{speaker_gain}) account for "
                  f"**{term_gain + speaker_gain} of {net_gain}** net analysis gains over BM25.", NOTE),
    ]
    inner_width = available - 26
    type_breakdown = (
        subsection(inner_width, "Correct answers by question type", BLUE),
        accuracy_by_type(inner_width, analysis, test),
    )
    evidence_and_cost = [
        subsection(col, "Evidence in the top ten", BLUE),
        evidence_table(col, audit, support),
        paragraph("A hit requires a verified supporting message in the top ten. Speaker and group matches count "
                  "metadata matches across those slots.", NOTE),
        subsection(col, "Computational cost", BLUE),
        cost_table(col),
        paragraph("Against BM25, Scope + topic gained **8** answers at **+107 ms** per analysis question. "
                  "On test it lost **2** at **+101 ms**. Both E5 methods reuse passage vectors.", NOTE),
    ]
    cases = [
        subsection(col, "Analysis recovery · A new message answers the question", TEAL),
        paragraph("**Technology.** How should validation preserve the failure signal in Integration Testing?", NOTE),
        case_ranks(col, ("BM25 rank 10", "Msg_24579", "NotificationAgent progress"),
                   ("Scope + topic rank 10", "Msg_5831", "CodeReviewAgent instruction"), TEAL, WASH),
        paragraph('“Keep platform scope separate, and have QA report the 5-state execution matrix on its own.”', NOTE),
        paragraph("**Live replay.** Which message would you put at rank 10?", NOTE),
        subsection(col, "Test failure · The answer misses rank-2 evidence", PLUM),
        paragraph("**Finance.** What blocks finalizing the regulatory formatting?", NOTE),
        case_ranks(col, ("Rank 2 stays", "Msg_18259", "Actual blocker in both lists"),
                   ("Scope + topic adds rank 10", "Msg_5077", "Same speaker, separate concern"), PLUM, ROSE),
        paragraph('“the control-mapping revision is still moving”', NOTE),
        paragraph("Both baselines named the revision. Scope + topic answered cross-team alignment.", NOTE),
    ]
    top, band_gap = h - 247, 13
    for height, title, color, left, right in (
        (278, "Project overview", PLUM, abstract, setup),
        (470, "Retrieval method", TEAL, selection, development),
    ):
        bottom = top - height
        draw_band(document, margin, bottom, top, available, col, title, color, left, right)
        top = bottom - band_gap
    bottom = top - 638
    draw_band(document, margin, bottom, top, available, col, "Experimental results", BLUE, errors, accuracy,
              wide=type_breakdown)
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
