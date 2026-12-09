"""Draw the large-board poster with vector figures from the run archives."""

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

POSTER_SIZE = (1160 * mm, 860 * mm)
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


BODY = ParagraphStyle("Body", fontName=SANS, fontSize=31, leading=44, textColor=INK, spaceAfter=23)
NOTE = ParagraphStyle("Note", fontName=SANS, fontSize=27, leading=39, textColor=SECONDARY, spaceAfter=20)
CELL = ParagraphStyle("Cell", fontName=SANS, fontSize=26, leading=35, textColor=INK)


def paragraph(value, style=BODY):
    marked = re.sub(r"\*\*(.+?)\*\*", r"<b>\1</b>", escape(value))
    return Paragraph(marked, style)


def label(panel, value, x, y, *, size=28, color=INK, bold=False, anchor="start"):
    panel.add(String(x, y, str(value), fontName=BOLD if bold else SANS, fontSize=size,
                     fillColor=color, textAnchor=anchor))


def section(width, title, color):
    panel = Drawing(width, 81)
    panel.add(Polygon([0, 22, width - 30, 22, width, 81, 0, 81], fillColor=color, strokeColor=None))
    label(panel, title, 20, 40, size=34, color=WHITE, bold=True)
    return panel


def table(widths, headings, rows):
    cells = [[paragraph(f"**{value}**", CELL) for value in headings]]
    cells += [[paragraph(str(value), CELL) for value in row] for row in rows]
    result = Table(cells, colWidths=widths, hAlign="LEFT", spaceAfter=19)
    result.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, 0), LIGHT),
        ("ROWBACKGROUNDS", (0, 1), (-1, -1), [WHITE, LIGHT]),
        ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
        ("TOPPADDING", (0, 0), (-1, -1), 9),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 9),
        ("LEFTPADDING", (0, 0), (-1, -1), 15),
        ("RIGHTPADDING", (0, 0), (-1, -1), 10),
        ("LINEBELOW", (0, 0), (-1, 0), 1.4, GRID),
        ("LINEBELOW", (0, -1), (-1, -1), 1.4, GRID),
    ]))
    return result


def split_cards(width, dev, analysis, test):
    panel = Drawing(width, 120)
    card_width = (width - 30) / 3
    for index, (split, total) in enumerate((("Development", dev), ("Analysis", analysis), ("Formal test", test))):
        x = index * (card_width + 15)
        panel.add(Rect(x, 18, card_width, 102, fillColor=LIGHT, strokeColor=None))
        label(panel, total, x + 18, 65, size=39, color=BLUE, bold=True)
        label(panel, f"{split} questions", x + 18, 34, size=23, color=SECONDARY)
    return panel


def failure_bars(width, failures):
    panel = Drawing(width, 384)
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
    scale = (width - origin - 93) / 140
    for tick in (0, 40, 80, 120):
        x = origin + tick * scale
        panel.add(Line(x, 43, x, 367, strokeColor=GRID, strokeWidth=1.2))
        label(panel, tick, x, 17, size=22, color=SECONDARY, anchor="middle")
    for index, (code, name) in enumerate(rows):
        y = 339 - 45 * index
        count = failures[code]
        color = PLUM if code == "W" else SLATE
        label(panel, name, 0, y + 3, size=25, color=color if code == "W" else INK, bold=code == "W")
        panel.add(Rect(origin, y - 3, count * scale, 28, fillColor=color, strokeColor=None))
        label(panel, count, origin + count * scale + 11, y, size=23, color=color, bold=True)
    label(panel, "Failed answers", 0, 17, size=22, color=SECONDARY)
    return panel


def rank_diagram(width):
    panel = Drawing(width, 125)
    slot = width / 10
    label(panel, "Protect BM25 ranks 1-5", 0, 96, size=30, color=TEAL, bold=True)
    label(panel, "Replace up to 3 tail items", width / 2 + 12, 96,
          size=28, color=SECONDARY, bold=True)
    for rank in range(1, 11):
        x = (rank - 1) * slot
        fill, number = (TEAL, WHITE) if rank <= 5 else (LIGHT, INK)
        panel.add(Rect(x, 20, slot - 8, 53, fillColor=fill, strokeColor=None))
        label(panel, rank, x + (slot - 8) / 2, 36, size=31, color=number, bold=True, anchor="middle")
    return panel


def arrow(panel, x, y, color):
    panel.add(Line(x - 16, y, x + 13, y, strokeColor=color, strokeWidth=2.6))
    panel.add(Polygon([x + 15, y, x + 4, y + 6, x + 4, y - 6], fillColor=color, strokeColor=None))


def method_flow(width):
    panel = Drawing(width, 146)
    gap = 42
    card_width = (width - 2 * gap) / 3
    cards = (
        ("Match the scope", "Group, phase, speaker", "Highest matching score"),
        ("Check the topic", "Focal BM25 top 64", "Fallback to scope"),
        ("Fill the tail", "Aim for 3 covered", "Rank and append"),
    )
    for index, (heading, first, second) in enumerate(cards):
        x = index * (card_width + gap)
        panel.add(Rect(x, 21, card_width, 125, fillColor=WASH, strokeColor=None))
        label(panel, heading, x + 14, 107, size=28, color=TEAL, bold=True)
        label(panel, first, x + 14, 72, size=24)
        label(panel, second, x + 14, 42, size=24)
        if index < len(cards) - 1:
            arrow(panel, x + card_width + gap / 2, 83, TEAL)
    return panel


def development_dots(width, dev):
    panel = Drawing(width, 372)
    names = ("Earlier scope query", "Scope + topic", "Tail from selected ten",
             "Scope-first pool", "Direct-relation boost", "Fact deduplication")
    rows = [("bm25", "BM25"), ("dense", "Dense E5")]
    rows += [(method, name) for (method, _), name in zip(VARIANTS, names, strict=True)]
    origin = width * 0.42
    scale = (width - origin - 105) / 20
    top, row_gap = 339, 39
    frozen_row = next(index for index, (method, _) in enumerate(rows) if method == METHODS[-1])
    panel.add(Rect(0, top - row_gap * frozen_row - 19, width, 38, fillColor=WASH, strokeColor=None))
    for tick in (40, 45, 50, 55, 60):
        x = origin + (tick - 40) * scale
        panel.add(Line(x, 47, x, 357, strokeColor=GRID, strokeWidth=1.2))
        label(panel, tick, x, 22, size=23, color=SECONDARY, anchor="middle")
    for index, (method, name) in enumerate(rows):
        y = top - row_gap * index
        correct = dev[method][0]
        frozen = method == METHODS[-1]
        color = TEAL if frozen else SLATE
        x = origin + (correct - 40) * scale
        label(panel, name, 12, y - 8, size=26, color=TEAL if frozen else INK, bold=frozen)
        panel.add(Circle(x, y, 11 if frozen else 8, fillColor=color, strokeColor=None))
        label(panel, correct, x + 18, y - 8, size=25, color=color, bold=True)
    return panel


def matched_bars(width, analysis, test):
    panel = Drawing(width, 455)
    left, bottom, plot_height = 82, 63, 299
    plot_width = width - left - 24
    group_width = plot_width / 2
    for index, (name, color) in enumerate(zip(METHOD_LABELS, METHOD_COLORS, strict=True)):
        x = 83 + index * (width - 150) / 3
        panel.add(Rect(x, 414, 23, 23, fillColor=color, strokeColor=None))
        label(panel, name, x + 35, 413, size=27, bold=True)
    for tick in (0, 10, 20, 30, 40):
        y = bottom + tick * plot_height / 40
        panel.add(Line(left, y, left + plot_width, y, strokeColor=GRID, strokeWidth=1.3))
        label(panel, f"{tick}%", left - 12, y - 7, size=23, color=SECONDARY, anchor="end")
    for index, (split, counts) in enumerate((("Analysis", analysis), ("Formal test", test))):
        center = left + (index + 0.5) * group_width
        label(panel, f"{split}  (n={counts[0][1]})", center, 21, size=27, bold=True, anchor="middle")
        for offset, (item, color) in enumerate(zip(counts, METHOD_COLORS, strict=True), start=-1):
            correct, total = item
            rate = correct / total
            height = rate / 0.4 * plot_height
            bar = center + offset * 114
            panel.add(Rect(bar - 49, bottom, 98, height, fillColor=color, strokeColor=None))
            label(panel, f"{rate:.1%}", bar, bottom + height + 11, size=25, bold=True, anchor="middle")
            label(panel, score(item), bar, bottom + 21, size=22, color=WHITE, bold=True, anchor="middle")
    return panel


def evidence_table(width, audit, support):
    speaker, group = audit["speaker"], audit["group"]
    return table(
        (width * 0.49, width * 0.17, width * 0.17, width * 0.17),
        ("Analysis subset and measure", "BM25", "Dense", "Scope"),
        [
            ("Support hits (10 questions)", *(score(item) for item in support)),
            ("Speaker-match slots (27 q.)",
             *(score((speaker["methods"][method]["matching_slots"], speaker["slots"])) for method in METHODS)),
            ("Group-match slots (7 q.)",
             *(score((group["methods"][method]["matching_slots"], group["slots"])) for method in METHODS)),
            ("At least one group match (7 q.)",
             *(score((group["methods"][method]["questions_with_a_match"], group["questions"]))
               for method in METHODS)),
        ],
    )


def case_ranks(width, left, right, accent, background):
    panel = Drawing(width, 150)
    gap = 56
    card_width = (width - gap) / 2
    for index, (position, message, context) in enumerate((left, right)):
        x = index * (card_width + gap)
        color = accent if index else SECONDARY
        panel.add(Rect(x, 18, card_width, 132, fillColor=background if index else LIGHT, strokeColor=None))
        label(panel, position, x + 17, 115, size=26, color=color, bold=True)
        label(panel, message, x + 17, 76, size=33, color=INK, bold=True)
        label(panel, context, x + 17, 39, size=24, color=SECONDARY)
    arrow(panel, width / 2, 84, accent)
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


def render_poster(path, analysis, test, dev, failures, audit, support):
    register_type()
    w, h = POSTER_SIZE
    margin, gap = 63, 50
    available = w - 2 * margin
    col = (available - 2 * gap) / 3
    document = canvas.Canvas(str(path), pagesize=POSTER_SIZE, initialFontName=SANS, pageCompression=1)
    document.setTitle(f"{TITLE} for Multi-Party Conversations")
    document.setAuthor(AUTHORS)

    document.setFillColor(INK)
    document.rect(margin, h - 269, available, 210, fill=1, stroke=0)
    document.setFillColor(colors.HexColor("#B2DDD3"))
    document.setFont(BOLD, 27)
    document.drawString(margin + 38, h - 108, "AIAA 4051   /   NATURAL LANGUAGE PROCESSING   /   PROJECT 12")
    document.setFillColor(WHITE)
    document.setFont(BOLD, 84)
    document.drawString(margin + 33, h - 195, TITLE)
    document.setFont(SANS, 34)
    document.drawString(margin + 39, h - 242, "Evidence selection for multi-party conversations")
    document.setFont(BOLD, 32)
    document.drawRightString(w - margin - 38, h - 242, AUTHORS)
    document.setFillColor(WASH)
    document.rect(margin, h - 355, available, 62, fill=1, stroke=0)
    document.setFillColor(TEAL)
    document.setFont(BOLD, 32)
    document.drawString(margin + 22, h - 335,
                        "Scope cues improved accuracy on 256 analysis questions. BM25 led on the 43-question formal test.")

    analysis_total, test_total = analysis["overall"][0][1], test["overall"][0][1]
    term_gain = analysis["term_ambiguity"][-1][0] - analysis["term_ambiguity"][0][0]
    speaker_gain = analysis["user_implicit"][-1][0] - analysis["user_implicit"][0][0]
    net_gain = analysis["overall"][-1][0] - analysis["overall"][0][0]
    reviewed = sum(failures.values())
    failed = reviewed - failures["C"]
    main = (
        [
            section(col, "Abstract & Contributions", PLUM),
            paragraph("Teams reuse phase names across projects. We use scope and topic to find supporting evidence "
                      "within a ten-message budget."),
            paragraph(f"**Contributions.** We reproduce BM25 and Dense E5, review {reviewed} answers, and compare "
                      "retrieved evidence, answer accuracy and cost.", NOTE),
            section(col, "Benchmark and baselines", PLUM),
            paragraph("**GroupMemBench** · 60,000 messages in Finance and Technology", NOTE),
            split_cards(col, dev[METHODS[-1]][1], analysis_total, test_total),
            paragraph("Six question types. **BM25** ranks by words. **Dense E5** ranks by meaning. Both attach speaker, "
                      "channel and phase after ranking.", NOTE),
            section(col, "What the baselines missed", PLUM),
            paragraph(f"Of {reviewed} reviewed baseline answers, {failed} failed. **{failures['W']} involved "
                      "the wrong speaker, group or scope.**"),
            failure_bars(col, failures),
            paragraph("Dense put User_7's reply first and missed User_9's list (Msg_224). BM25 ranked the list first. "
                      "We keep exact matches and use scope to fill gaps.", NOTE),
        ],
        [
            section(col, "Scope + topic retrieval", TEAL),
            paragraph("Begin with ten BM25 messages. Use metadata during selection and send ten original messages "
                      "to the shared answer model."),
            rank_diagram(col),
            method_flow(col),
            paragraph("**Scope score** = 0.24 × group + 0.23 × phase + 0.17 × speaker. "
                      "A phase and speaker match scores 0.40. A phase match alone scores 0.23.", NOTE),
            paragraph("**With a focal query,** score additions with 65% BM25/E5 rank fusion, 35% focal rank "
                      "and the scope score.", NOTE),
            section(col, "Development and ablations", TEAL),
            paragraph("Correct answers out of 128 development questions. The last four dots each change one component.", NOTE),
            development_dots(col, dev),
            paragraph("The earlier scope query moves from 52 to 57 correct with topic screening and a larger tail budget.", NOTE),
        ],
        [
            section(col, "Matched evaluation", BLUE),
            paragraph("All arms use the same Qwen3-8B answer and judge settings and ten original messages per question."),
            matched_bars(col, analysis["overall"], test["overall"]),
            paragraph(f"Term ambiguity (+{term_gain}) and user-implicit (+{speaker_gain}) account for "
                      f"{term_gain + speaker_gain} of the {net_gain} additional analysis answers over BM25.", NOTE),
            section(col, "Which evidence was retrieved?", BLUE),
            evidence_table(col, audit, support),
            paragraph("A support hit means an annotated message appears in the top ten. The ten annotated questions "
                      "track answer-bearing evidence alongside the broader metadata matches.", NOTE),
        ],
    )
    lower = (
        [
            section(col, "A replacement recovers the answer", TEAL),
            paragraph("**Technology analysis · wrong to correct**", NOTE),
            case_ranks(col, ("BM25 rank 10", "Msg_24579", "NotificationAgent progress"),
                       ("Scope + topic rank 10", "Msg_5831", "CodeReviewAgent instruction"), TEAL, WASH),
            paragraph('“Keep platform scope separate, and have QA report the 5-state execution matrix on its own.”'),
            paragraph("One replacement in a same-named phase gives the answer model both requested actions.", NOTE),
            paragraph("**Live replay.** Which message would you put at rank 10?", NOTE),
        ],
        [
            section(col, "The answer misses rank-2 evidence", PLUM),
            paragraph("**Finance formal test · correct to wrong**", NOTE),
            case_ranks(col, ("Rank 2 stays", "Msg_18259", "Actual blocker, in both lists"),
                       ("Scope + topic adds rank 10", "Msg_5077", "Same speaker, separate concern"), PLUM, ROSE),
            paragraph('“the control-mapping revision is still moving”'),
            paragraph("Both baselines use the stated blocker. The scope-aware answer instead gives cross-team "
                      "alignment. Even within one speaker and phase, several facts can compete.", NOTE),
        ],
        [
            section(col, "Quality and computational cost", BLUE),
            cost_table(col),
            paragraph("Against BM25, Scope + topic gains **8** correct analysis answers at **+107 ms** per question. "
                      "On the formal test it costs **+101 ms** and answers **2** fewer.", NOTE),
            paragraph("Dense and Scope + topic reuse E5 passage vectors. Retrieval includes query encoding where applicable.", NOTE),
        ],
    )
    main_bottom, lower_top = 738, 705
    for index, (top_items, lower_items) in enumerate(zip(main, lower, strict=True)):
        x = margin + index * (col + gap)
        draw_column(document, x, main_bottom, h - 388, col, top_items, f"main column {index + 1}")
        draw_column(document, x, 113, lower_top, col, lower_items, f"lower column {index + 1}")

    document.setStrokeColor(GRID)
    document.setLineWidth(1.2)
    document.line(margin, 85, w - margin, 85)
    document.setFillColor(SECONDARY)
    document.setFont(SANS, 23)
    document.drawString(margin, 52,
                        "GroupMemBench (Yang et al., 2026)  ·  E5 (Wang et al., 2022)  ·  Qwen3 (Yang et al., 2025)")
    href = REPOSITORY.removeprefix("https://")
    document.setFont(BOLD, 23)
    document.drawRightString(w - margin, 52, href)
    link_start = w - margin - pdfmetrics.stringWidth(href, BOLD, 23)
    document.linkURL(REPOSITORY, (link_start, 47, w - margin, 77), relative=0)
    document.save()
