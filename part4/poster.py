"""Draw a print-size portrait poster from the archived evaluations."""

import re
from pathlib import Path
from xml.sax.saxutils import escape

import reportlab
from reportlab.graphics.shapes import Drawing, Line, Rect, String
from reportlab.lib import colors
from reportlab.lib.styles import ParagraphStyle
from reportlab.lib.units import mm
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.pdfgen import canvas
from reportlab.platypus import Frame, Paragraph, Spacer, Table, TableStyle

from .records import ANALYSIS, AUTHORS, METHOD_LABELS, METHODS, REPOSITORY, TITLE, VARIANTS, resources, score

POSTER_SIZE = (540 * mm, 820 * mm)
SANS, BOLD = "PosterSans", "PosterSans-Bold"
INK = colors.HexColor("#132B40")
SECONDARY = colors.HexColor("#334E62")
TEAL = colors.HexColor("#006B63")
GRID = colors.HexColor("#C7D7DD")
WASH = colors.HexColor("#E8F4F1")
LIGHT = colors.HexColor("#F1F5F8")
RUST = colors.HexColor("#864523")
WARM = colors.HexColor("#FAF0E8")
WHITE = colors.white


def register_type():
    fonts = Path(reportlab.__file__).parent / "fonts"
    pdfmetrics.registerFont(TTFont(SANS, str(fonts / "Vera.ttf")))
    pdfmetrics.registerFont(TTFont(BOLD, str(fonts / "VeraBd.ttf")))
    pdfmetrics.registerFontFamily(SANS, normal=SANS, bold=BOLD)


def style(name, size, leading, **values):
    return ParagraphStyle(name, fontName=values.pop("fontName", SANS), fontSize=size,
                          leading=leading, textColor=values.pop("textColor", INK), **values)


BODY = style("Body", 26, 35, spaceAfter=18)
HEAD = style("Heading", 38, 46, fontName=BOLD, spaceBefore=18, spaceAfter=16, keepWithNext=True)
SMALL = style("Caption", 22, 30, textColor=SECONDARY, spaceAfter=14)
CELL = style("Cell", 22, 28)
CELL_BOLD = style("Bold cell", 22, 28, fontName=BOLD)
PANEL_TITLE = style("Case title", 26, 32, fontName=BOLD)
PANEL_BODY = style("Case detail", 23, 31)


def paragraph(value, spec=BODY):
    marked = re.sub(r"\*\*(.+?)\*\*", r"<b>\1</b>", escape(value))
    return Paragraph(marked, spec)


def simple_table(headings, rows, widths, highlight=None, padding=9):
    cells = [[paragraph(str(value), CELL_BOLD) for value in headings]]
    cells += [[paragraph(str(value), CELL) for value in values] for values in rows]
    result = Table(cells, colWidths=widths, hAlign="LEFT")
    commands = [
        ("BACKGROUND", (0, 0), (-1, 0), LIGHT),
        ("ROWBACKGROUNDS", (0, 1), (-1, -1), [WHITE, LIGHT]),
        ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
        ("TOPPADDING", (0, 0), (-1, -1), padding),
        ("BOTTOMPADDING", (0, 0), (-1, -1), padding),
        ("LEFTPADDING", (0, 0), (-1, -1), 13),
        ("LINEBELOW", (0, 0), (-1, 0), 1.0, GRID),
        ("LINEBELOW", (0, -1), (-1, -1), 1.0, GRID),
    ]
    if highlight is not None:
        commands.append(("BACKGROUND", (0, highlight), (-1, highlight), WASH))
    result.setStyle(TableStyle(commands))
    return result


def protected_ranks(width):
    panel = Drawing(width, 95)
    slot_width = width / 10
    panel.add(String(0, 75, "Ranks 1–5 stay", fontName=BOLD, fontSize=23, fillColor=TEAL))
    panel.add(String(width / 2 + 8, 75, "Change up to 3 tail slots", fontName=BOLD, fontSize=22, fillColor=SECONDARY))
    for rank in range(1, 11):
        x = (rank - 1) * slot_width
        fill = TEAL if rank <= 5 else LIGHT
        label = WHITE if rank <= 5 else INK
        panel.add(Rect(x, 22, slot_width - 7, 39, fillColor=fill, strokeColor=None))
        panel.add(String(x + (slot_width - 7) / 2, 33, str(rank), textAnchor="middle",
                         fontName=BOLD, fontSize=21, fillColor=label))
    return panel


def accuracy_bars(width, analysis, test):
    panel = Drawing(width, 365)
    x, scale = 172, width - 390
    bar_colors = (colors.HexColor("#647B8E"), colors.HexColor("#386384"), TEAL)
    upper_limit = 0.4
    for tenth in range(5):
        tick = x + scale * tenth / 4
        for bottom, top in ((31, 154), (201, 323)):
            panel.add(Line(tick, bottom, tick, top, strokeColor=GRID, strokeWidth=1.2))
        panel.add(String(tick, 8, f"{10 * tenth}%", textAnchor="middle",
                         fontName=SANS, fontSize=18, fillColor=SECONDARY))
    for split, counts, top in (("Analysis", analysis, 342), ("Formal test", test, 179)):
        panel.add(String(0, top, f"{split} ({counts[0][1]} questions)",
                         fontName=BOLD, fontSize=24, fillColor=INK))
        for rank, (count, label, color) in enumerate(zip(counts, METHOD_LABELS, bar_colors, strict=True)):
            y = top - 52 - 38 * rank
            accuracy = count[0] / count[1]
            panel.add(String(0, y + 4, label, fontName=SANS, fontSize=21.5, fillColor=INK))
            panel.add(Rect(x, y, scale * accuracy / upper_limit, 26, fillColor=color, strokeColor=None))
            panel.add(String(x + scale + 17, y + 4, f"{score(count)} · {accuracy:.1%}",
                             fontName=BOLD, fontSize=21, fillColor=INK))
    return panel


def case_panel(width, status, title, excerpt, explanation, *, recovered):
    accent, background = (TEAL, WASH) if recovered else (RUST, WARM)
    status_style = style("Case status", 21, 26, fontName=BOLD, textColor=accent)
    result = Table([
        [paragraph(status, status_style)],
        [paragraph(title, PANEL_TITLE)],
        [paragraph(excerpt, PANEL_BODY)],
        [paragraph(explanation, PANEL_BODY)],
    ], colWidths=[width], hAlign="LEFT")
    result.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, -1), background),
        ("LINEBEFORE", (0, 0), (0, -1), 5, accent),
        ("LEFTPADDING", (0, 0), (-1, -1), 23),
        ("RIGHTPADDING", (0, 0), (-1, -1), 20),
        ("TOPPADDING", (0, 0), (-1, -1), 3),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 6),
        ("TOPPADDING", (0, 0), (-1, 0), 16),
        ("BOTTOMPADDING", (0, -1), (-1, -1), 17),
    ]))
    return result


def left_column(width, dev, failures):
    trained = f"BM25 {score(dev['bm25'])} · Dense E5 {score(dev['dense'])}"
    errors = sum(failures.values()) - failures["C"]
    variants = [(label, score(dev[method])) for method, label in VARIANTS]
    rows = [variants[0], ("**Scope + topic (frozen)**", variants[1][1]), *variants[2:]]
    return [
        paragraph("Why scope matters", HEAD),
        paragraph("A relevant message can belong to the wrong teammate, channel or project phase. "
                  "We ask whether explicit scope helps recover the evidence that answers a question."),
        paragraph(f"**{failures['W']} of {errors} baseline failures** were labeled as wrong speaker, "
                  f"entity, group or scope across {sum(failures.values())} reviewed answers."),
        paragraph("Retrieval with scope + topic", HEAD),
        protected_ranks(width),
        paragraph("**Start from ten BM25 messages.** Recognize the named group and phase, "
                  "and the referenced speaker or first-person asker."),
        paragraph("**Find evidence in the strongest scope.** Score group × 0.24, phase × 0.23 and "
                  "speaker × 0.17. Look for focal BM25 matches after stripping scope names. "
                  "Fall back to metadata when topical candidates are scarce."),
        paragraph("**Fill coverage gaps.** Aim for three covered messages. Rank additions by BM25/E5 "
                  "fusion, focal rank and scope. Keep every selected message in its original format."),
        paragraph("Development choices", HEAD),
        paragraph(f"Baselines on 128 development questions. {trained}", SMALL),
        simple_table(("Retrieval policy", "Correct"), rows, (width - 132, 132), highlight=2),
        Spacer(1, 17),
        paragraph("Frozen before the matched analysis and test comparisons. Each of the last four "
                  "rows changes one component.", SMALL),
    ]


def right_column(width, analysis, test, audit, support):
    speakers = audit["speaker"]
    before, _, after = (speakers["methods"][method]["matching_slots"] for method in METHODS)
    return [
        paragraph("Matched evaluation", HEAD),
        paragraph("GroupMemBench Finance and Technology. Each arm gets **ten original messages** and "
                  "the same Qwen3-8B QA, generation settings and independent judge."),
        accuracy_bars(width, analysis, test),
        paragraph(f"On {support[0][1]} annotated analysis questions, verified support entered the top ten "
                  f"for BM25 {score(support[0])}, Dense {score(support[1])} and Scope + topic {score(support[2])}. "
                  f"For {speakers['questions']} single-speaker questions, matching slots rose from "
                  f"{before} to {after} of {speakers['slots']} versus BM25.", SMALL),
        paragraph("What changed in the evidence", HEAD),
        case_panel(width, "ANALYSIS · TECHNOLOGY · WRONG TO CORRECT",
                   "Rank 10 recovers the QA procedure",
                   "Msg_5831 replaces Msg_24579. “Keep platform scope separate, and have QA report "
                   "the 5-state execution matrix on its own”",
                   "BM25’s rank 10 came from a different channel with the same phase name. Both baselines "
                   "missed the two actions. Scope + topic recovered them.", recovered=True),
        Spacer(1, 19),
        case_panel(width, "FORMAL TEST · FINANCE · CORRECT TO WRONG",
                   "The answer misses evidence at rank 2",
                   "Msg_18259 stays at rank 2. “the control-mapping revision is still moving”",
                   "Msg_5077 adds a separate concern from the same speaker. The scope-aware answer "
                   "gives cross-team alignment as the blocker. Both baselines name the revision.", recovered=False),
        Spacer(1, 17),
        paragraph("A verified support hit measures presence in the ten messages. The two examples "
                  "show how the model can use or overlook what it retrieves.", SMALL),
    ]


def draw_costs(document, margin, width):
    cost = resources(ANALYSIS)
    rows = [
        ("Mean retrieval (ms)", *(f"{item['retrieval_ms']:.0f}" for item in cost)),
        ("Mean answer input (tokens)", *(f"{item['answer_tokens']:.0f}" for item in cost)),
        ("Peak allocated memory (GiB)", *(f"{item['peak_gib']:.2f}" for item in cost)),
    ]
    table = simple_table(("Analysis on RTX A6000", *METHOD_LABELS), rows,
                         (width * 0.4, width * 0.2, width * 0.2, width * 0.2), padding=5)
    _, height = table.wrap(width, 220)
    table.drawOn(document, margin, 137)
    note = "Retrieval includes applicable E5 query encoding. Dense E5 and Scope + topic reuse passage embeddings."
    document.setFont(SANS, 20)
    document.setFillColor(SECONDARY)
    document.drawString(margin, 101, note)
    return 137 + height


def render_poster(path, analysis, test, dev, failures, audit, support):
    register_type()
    w, h = POSTER_SIZE
    margin, gap = 53, 47
    width = w - 2 * margin
    column = (width - gap) / 2
    document = canvas.Canvas(str(path), pagesize=POSTER_SIZE, initialFontName=SANS, pageCompression=1)
    document.setTitle(f"{TITLE} for Multi-Party Conversations")
    document.setAuthor(AUTHORS)

    document.setFillColor(TEAL)
    document.rect(margin, h - 68, 54, 5, fill=1, stroke=0)
    document.setFont(BOLD, 23)
    document.drawString(margin + 73, h - 74, "AIAA 4051  /  NATURAL LANGUAGE PROCESSING  /  PROJECT 12")
    document.setFillColor(INK)
    document.setFont(BOLD, 70)
    document.drawString(margin, h - 156, "Speaker- and Group-Aware")
    document.drawString(margin, h - 236, "Memory Retrieval")
    document.setFont(SANS, 34)
    document.drawString(margin, h - 290, "Evidence selection for multi-party conversations")
    document.setFont(BOLD, 27)
    document.drawString(margin, h - 337, AUTHORS)
    document.setFillColor(WASH)
    document.rect(margin, h - 431, width, 62, fill=1, stroke=0)
    document.setFillColor(TEAL)
    document.setFont(BOLD, 28)
    document.drawString(margin + 20, h - 410, "Scope cues improved analysis accuracy. BM25 led on the formal test.")

    bottom, top = draw_costs(document, margin, width) + 31, h - 477
    contents = (
        left_column(column, dev, failures),
        right_column(column, analysis["overall"], test["overall"], audit, support),
    )
    for index, flowables in enumerate(contents):
        x = margin + index * (column + gap)
        frame = Frame(x, bottom, column, top - bottom, leftPadding=0, rightPadding=0,
                      bottomPadding=0, topPadding=0)
        frame.addFromList(flowables, document)
        if flowables:
            raise ValueError(f"Poster content overflows column {index + 1}")

    document.setStrokeColor(GRID)
    document.setLineWidth(1)
    document.line(w / 2, bottom, w / 2, top)
    document.line(margin, 76, w - margin, 76)
    document.setFillColor(SECONDARY)
    document.setFont(SANS, 18)
    document.drawString(margin, 50, "GroupMemBench (Yang et al., 2026)  ·  E5 (Wang et al., 2022)  ·  Qwen3 (Yang et al., 2025)")
    href = REPOSITORY.removeprefix("https://")
    document.setFont(BOLD, 18)
    document.drawRightString(w - margin, 50, href)
    document.linkURL(REPOSITORY, (w - margin - pdfmetrics.stringWidth(href, BOLD, 18), 47, w - margin, 67), relative=0)
    document.save()
