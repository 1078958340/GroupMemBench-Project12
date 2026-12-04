"""Render the six-page report and A1 poster from verified run archives."""

import re
from math import ceil
from xml.sax.saxutils import escape, quoteattr

from reportlab.graphics.shapes import Drawing, Line, Rect, String
from reportlab.lib import colors
from reportlab.lib.enums import TA_LEFT
from reportlab.lib.pagesizes import A1, A4, landscape
from reportlab.lib.styles import ParagraphStyle
from reportlab.pdfgen import canvas
from reportlab.platypus import Frame, PageBreak, Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle

from .records import (
    ANALYSIS, METHOD_LABELS, POSTHOC, ROOT, TEST, TYPES,
    baseline_counts, final_counts, percent, read_json, resources, score,
)

INK = colors.HexColor("#16263B")
SECONDARY = colors.HexColor("#355164")
ACCENT = colors.HexColor("#00685F")
GRID = colors.HexColor("#CEDBDD")
WASH = colors.HexColor("#EEF5F4")
STRIPE = colors.HexColor("#F5F7FA")
WHITE = colors.white
PAGE_WIDTH = A4[0] - 98
DIRECTORY = ROOT / "part4"
OUTPUT = DIRECTORY / "output/pdf"
REPORT_NAME = "Project12_Report.pdf"
POSTER_NAME = "Project12_Poster.pdf"


def style(name, size, leading, **values):
    return ParagraphStyle(name, fontName=values.pop("fontName", "Helvetica"), fontSize=size,
                          leading=leading, textColor=values.pop("textColor", INK), **values)


BODY = style("Body", 10.5, 14.0, fontName="Times-Roman", spaceAfter=7)
TITLE = style("Title", 30, 34, fontName="Helvetica-Bold", spaceAfter=11)
HEADER = style("Header", 20, 24, fontName="Helvetica-Bold", spaceAfter=11, keepWithNext=True)
SECTION = style("Section", 11.5, 14, fontName="Helvetica-Bold", spaceBefore=4, spaceAfter=4, keepWithNext=True)
META = style("Meta", 10.0, 13, textColor=ACCENT, fontName="Helvetica-Bold", spaceAfter=20)
CAPTION = style("Caption", 8.8, 11, textColor=SECONDARY, spaceBefore=6, spaceAfter=5, keepWithNext=True)
REF = style("Reference", 8.8, 11.5, fontName="Times-Roman", spaceAfter=3, leftIndent=4)


def markup(text):
    clean = escape(text)
    clean = re.sub(r"\[([^\]]+)\]\((https://[^)]+)\)",
                   lambda m: f"<link href={quoteattr(m[2])} color='#00685F'>{m[1]}</link>", clean)
    clean = re.sub(r"\*\*(.+?)\*\*", r"<b>\1</b>", clean)
    return re.sub(r"`([^`]+)`", r"<font name='Courier'>\1</font>", clean)


def paragraph(text, paragraph_style=BODY):
    return Paragraph(markup(text), paragraph_style)


def table(headers, rows, widths, *, font=9, leading=11, pad=3, highlight=None):
    body = style("Cell", font, leading, alignment=TA_LEFT)
    top = style("Column", font, leading, fontName="Helvetica-Bold", textColor=WHITE)
    values = [[paragraph(str(label), top) for label in headers]]
    values += [[paragraph(str(cell), body) for cell in row] for row in rows]
    result = Table(values, colWidths=widths, repeatRows=1, hAlign="LEFT")
    commands = [
        ("BACKGROUND", (0, 0), (-1, 0), ACCENT), ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
        ("ROWBACKGROUNDS", (0, 1), (-1, -1), [WHITE, STRIPE]),
        ("LINEBELOW", (0, -1), (-1, -1), 0.6, GRID),
        ("TOPPADDING", (0, 0), (-1, -1), pad), ("BOTTOMPADDING", (0, 0), (-1, -1), pad),
        ("LEFTPADDING", (0, 0), (-1, -1), 7 if font < 15 else 13),
    ]
    if highlight is not None:
        commands.append(("BACKGROUND", (0, highlight), (-1, highlight), WASH))
    result.setStyle(TableStyle(commands))
    return result


def results_table(counts, labels, caption):
    header_width = 121
    widths = [header_width] + [(PAGE_WIDTH - header_width) / len(labels)] * len(labels)
    rows = [[label, *(score(item) for item in counts[key])] for key, label in TYPES]
    rows.append(["**Overall**", *(f"**{score(item)}** ({percent(item)})" for item in counts["overall"])])
    return [paragraph(caption, CAPTION), table(["Question type", *labels], rows, widths, highlight=len(rows)),
            Spacer(1, 6)]


def failure_rows():
    return [
        ("N", "Answerable question left unanswered", 127),
        ("X", "Wrong fact or decision condition", 111),
        ("T", "Wrong time, state or version", 111),
        ("M", "Required detail missing", 79),
        ("W", "Wrong entity, speaker, group or scope", 38),
        ("H", "Definite answer without evidence", 29),
        ("F", "Output incomplete or wrong format", 13),
    ]


def ablation_rows():
    return [
        ("Scope + topic (frozen)", "57/128"),
        ("Tail replacement from selected ten", "52/128"),
        ("Scope-first candidate pool", "53/128"),
        ("Direct-relation boost", "56/128"),
        ("Fact deduplication", "56/128"),
    ]


def paired_delta(archive, baseline):
    report = (archive / "comparison.md").read_text(encoding="utf-8")
    pattern = rf"^\| {baseline} \| (\d+) \| (\d+) \| (\d+) \| (\d+) \| (\d+) \|$"
    counts = re.search(pattern, report, flags=re.M)
    if counts is None:
        raise ValueError(f"Missing verified paired results for {baseline} at {archive}")
    return tuple(map(int, counts.groups()))


def scope_rows(audit):
    rows = []
    for key, label in (("group", "One identified group"), ("speaker", "One identified speaker")):
        cohort = audit[key]
        cells = [f'{entry["matching_slots"]}/{cohort["slots"]}' for entry in cohort["methods"].values()]
        rows.append([label, str(cohort["questions"]), *cells])
    return rows


def cost_rows():
    return [
        [split, name, f'{row["retrieval_ms"]:.1f}', f'{row["answer_tokens"]:.0f}',
         f'{row["judge_tokens"]:.0f}', f'{row["peak_gib"]:.2f}']
        for split, archive in (("Analysis", ANALYSIS), ("Test", TEST))
        for name, row in zip(METHOD_LABELS, resources(archive), strict=True)
    ]


def table_blocks(analysis_counts, test_counts, audit):
    return {
        "baseline_table": results_table(baseline_counts(), ["Dev BM25", "Dev Dense", "Analysis BM25", "Analysis Dense"],
                                        "Table 1. Original Part 1 results, by question category."),
        "taxonomy_table": [paragraph("Table 2. Primary error categories across the 508 failed baseline answers.", CAPTION),
                           table(["Code", "Observed error", "Count", "Share"], [
                               [code, description, count, f"{count / 508:.1%}"]
                               for code, description, count in failure_rows()
                           ], [52, 309, 68, PAGE_WIDTH - 429]), Spacer(1, 6)],
        "selection_table": [paragraph("Table 3. Independent follow-ups to the selected development method.", CAPTION),
                            table(["Retrieval change", "Correct"], ablation_rows(), [PAGE_WIDTH - 86, 86], highlight=1)],
        "scope_table": [paragraph("Table 4. Top-ten slots matching the recognized metadata in analysis.", CAPTION),
                        table(["Case cohort", "Questions", "BM25", "Dense E5", "Scope + topic"], scope_rows(audit),
                              [151, 75, 75, 77, PAGE_WIDTH - 378]), Spacer(1, 5)],
        "analysis_table": results_table(analysis_counts, METHOD_LABELS,
                                       "Table 5. Matched 256-question analysis evaluation."),
        "test_table": results_table(test_counts, METHOD_LABELS, "Table 6. Frozen 43-question formal comparison."),
        "resource_table": [paragraph("Table 7. Mean online retrieval and model-input cost.", CAPTION),
                           table(["Split", "Retriever", "Retrieval ms", "Answer tokens", "Judge tokens", "Peak GiB"],
                                 cost_rows(), [57, 96, 86, 95, 85, PAGE_WIDTH - 419]), Spacer(1, 5)],
    }


def report_footer(document, doc):
    w, h = A4
    document.setStrokeColor(GRID)
    document.setLineWidth(0.6)
    document.line(49, h - 35, w - 49, h - 35)
    document.line(49, 36, w - 49, 36)
    document.setFont("Helvetica", 8.0)
    document.setFillColor(SECONDARY)
    document.drawString(49, 24, "AIAA 4051   /   Project 12")
    document.drawRightString(w - 49, 24, str(doc.page))


def render_report(analysis_counts, test_counts, audit):
    source = (DIRECTORY / "report_source.md").read_text(encoding="utf-8")
    test = test_counts["overall"]
    bm_wins, bm_losses, changed, _, _ = paired_delta(TEST, "BM25")
    dense_wins, dense_losses, _, _, _ = paired_delta(TEST, "Dense")
    source = source.replace("{{test_sentence}}",
                            f"The formal test scores are {score(test[0])} for BM25, {score(test[1])} for Dense "
                            f"and {score(test[2])} for Scope + topic.")
    source = source.replace("{{test_paired}}",
                            f"Scope + topic changed {changed} test evidence sets relative to BM25. "
                            f"It had {bm_wins} gains and {bm_losses} losses relative to BM25, "
                            f"and {dense_wins} gains and {dense_losses} losses relative to Dense.")
    archived = read_json(POSTHOC / "paired_summary.json")["counts"]["overall"]["hybrid_scope_query"]
    source = source.replace("{{posthoc_test}}",
                            f"A post-hoc run of the pre-existing 52/128 scope-query variant scored "
                            f"{score(archived)} ({percent(archived)}). Its one gain over the frozen version "
                            "is the Finance control-mapping case.")
    replacements = table_blocks(analysis_counts, test_counts, audit)
    story = []
    for block in source.strip().split("\n\n"):
        block = block.strip()
        if block == "<!-- page -->":
            story.append(PageBreak())
        elif block.startswith("{{") and block.endswith("}}"):
            story.extend(replacements[block[2:-2]])
        elif block.startswith("# "):
            story.append(paragraph(block[2:], TITLE))
        elif block.startswith("## "):
            story.append(paragraph(block[3:], HEADER))
        elif block.startswith("### "):
            story.append(paragraph(block[4:], SECTION))
        elif block.startswith("AIAA "):
            story.append(paragraph(block, META))
        elif re.match(r"^\[\d+\]", block):
            story.append(paragraph(block, REF))
        else:
            story.append(paragraph(block))
    doc = SimpleDocTemplate(str(OUTPUT / REPORT_NAME), pagesize=A4, leftMargin=43, rightMargin=43,
                            topMargin=50, bottomMargin=49, title="Speaker- and Group-Aware Memory",
                            author="AIAA 4051 Project 12", pageCompression=1)
    doc.build(story, onFirstPage=report_footer, onLaterPages=report_footer)


POSTER_BODY = style("Poster body", 25, 34, spaceAfter=18)
POSTER_H = style("Poster header", 40, 47, fontName="Helvetica-Bold", spaceAfter=18, keepWithNext=True)
POSTER_SUB = style("Poster section", 31, 38, fontName="Helvetica-Bold", textColor=ACCENT, spaceBefore=12,
                   spaceAfter=10, keepWithNext=True)


def accuracy_bars(width, analysis_counts, test_counts):
    drawing = Drawing(width, 383)
    x, bar_width = 162, width - 317
    colors_by_method = [colors.HexColor("#6A7C91"), colors.HexColor("#426789"), ACCENT]
    grouped = [analysis_counts["overall"], test_counts["overall"]]
    maximum = max(correct / total for group in grouped for correct, total in group)
    x_max = ceil((maximum + 0.025) * 10) / 10
    for value in (0, x_max / 2, x_max):
        at = x + bar_width * value / x_max
        drawing.add(Line(at, 23, at, 337, strokeColor=GRID, strokeWidth=1.3))
        drawing.add(String(at, 0, f"{value:.0%}", fontName="Helvetica", textAnchor="middle", fontSize=19,
                           fillColor=SECONDARY))
    for count, heading, shift in zip(grouped, ("ANALYSIS / 256", "FORMAL TEST / 43"), (0, -170), strict=True):
        drawing.add(String(0, 355 + shift, heading, fontName="Helvetica-Bold", fontSize=21, fillColor=ACCENT))
        for index, ((correct, total), label, color) in enumerate(zip(count, METHOD_LABELS, colors_by_method, strict=True)):
            y = 306 + shift - 42 * index
            drawing.add(String(0, y + 4, label, fontName="Helvetica", fontSize=22, fillColor=INK))
            drawing.add(Rect(x, y - 1, bar_width * correct / total / x_max, 26, fillColor=color, strokeColor=None))
            drawing.add(String(x + bar_width + 17, y + 4, f"{correct}/{total}  {correct / total:.1%}",
                               fontName="Helvetica-Bold", fontSize=20, fillColor=INK))
    return drawing


def render_poster(analysis_counts, test_counts, audit):
    w, h = landscape(A1)
    c = canvas.Canvas(str(OUTPUT / POSTER_NAME), pagesize=(w, h), pageCompression=1)
    c.setTitle("Scope-aware retrieval for group conversations")
    c.setAuthor("AIAA 4051 Project 12")
    c.setFillColor(INK)
    c.rect(0, h - 262, w, 262, fill=1, stroke=0)
    c.setFillColor(colors.HexColor("#9CD7CE"))
    c.setFont("Helvetica-Bold", 27)
    c.drawString(87, h - 61, "AIAA 4051   /   PROJECT 12")
    c.setFillColor(WHITE)
    c.setFont("Helvetica-Bold", 77)
    c.drawString(82, h - 151, "Speaker- and Group-Aware Memory")
    c.setFont("Helvetica", 48)
    c.drawString(86, h - 215, "Retrieval for multi-party conversations")

    margin, gap = 87, 57
    col = (w - 2 * margin - 2 * gap) / 3
    top, bottom = h - 328, 123

    def heading(text):
        return paragraph(text, POSTER_H)

    def sub(text):
        return paragraph(text, POSTER_SUB)

    def body(text):
        return paragraph(text, POSTER_BODY)

    def column(index, content):
        left = margin + index * (col + gap)
        if index:
            c.setStrokeColor(GRID)
            c.setLineWidth(1)
            c.line(left - gap / 2, bottom, left - gap / 2, top)
        frame = Frame(left, bottom, col, top - bottom, topPadding=0, bottomPadding=0,
                      leftPadding=0, rightPadding=0, showBoundary=0)
        frame.addFromList(content, c)
        if content:
            raise ValueError(f"Poster content overflows column {index + 1}")

    column(0, [
        heading("The retrieval problem"),
        body("A relevant sentence can belong to the wrong teammate, channel or project phase. "
             "GroupMemBench supplies six question types across realistic synthetic conversations."),
        sub("Two baselines and three splits"),
        body("BM25 ranks by message text. Dense uses E5-base-v2 similarity. Finance and Technology share "
             "a question-level protocol with 128 development, 256 analysis and 43 formal test questions."),
        sub("768 answers reviewed"),
        table(["Main failure", "Count"], [[desc, n] for _, desc, n in failure_rows()],
              [col - 111, 111], font=22, leading=28, pad=10),
        Spacer(1, 23),
        body("Speaker, group or scope errors accounted for 38 failures. Separate retrieval and answer audits "
             "track whether the relevant original message was available to the model."),
    ])
    source_audit = audit["speaker"]["methods"]
    column(1, [
        heading("Scope + topic"),
        body("**1. Anchor.** Start from BM25's ten messages and protect the first five."),
        body("**2. Scope.** Match the channel, speaker and phase from the question. "
             "Retain candidates with the strongest metadata agreement."),
        body("**3. Topic.** Screen candidates with focal BM25 and fall back to scope coverage when topical candidates are scarce."),
        body("**4. Replace.** Rank additions by BM25/E5 fusion, focal topic and scope. Replace up to three tail entries. "
             "The same Qwen3-8B answers and judges every arm."),
        sub("Development choices"),
        table(["Variant", "Correct"], ablation_rows(), [col - 140, 140], font=22, leading=28, pad=10, highlight=1),
        Spacer(1, 23),
        body(f"On 27 analysis questions with one recognized speaker, matching slots rose from "
             f"{source_audit['bm25']['matching_slots']} to "
             f"{source_audit['hybrid_scope_budget_topic']['matching_slots']} of 270 relative to BM25."),
    ])
    rank = resources(ANALYSIS)
    archived = read_json(POSTHOC / "paired_summary.json")["counts"]["overall"]["hybrid_scope_query"]
    column(2, [
        heading("Matched evaluation"),
        accuracy_bars(col, analysis_counts, test_counts),
        Spacer(1, 20),
        body("The analysis comparison gained eight answers over BM25. The formal test finished two behind. "
             "All arms use ten original messages."),
        body(f"Post-hoc comparison with the archived scope-query variant: {score(archived)}."),
        sub("Evidence wins and losses"),
        body("**Recovery.** Analysis `multi_hop_29` inserts `Msg_5831` at rank 10. "
             "The answer separates platform scope from QA's five-state matrix."),
        body("**Failure.** Test `user_implicit_7` preserves the exact blocker at rank 2. "
             "The answer still substitutes cross-team coordination for a moving control-mapping revision."),
        sub("Per-question retrieval on analysis"),
        body(f"BM25 {rank[0]['retrieval_ms']:.0f} ms, Dense {rank[1]['retrieval_ms']:.0f} ms, "
             f"Scope + topic {rank[2]['retrieval_ms']:.0f} ms. "
             f"Peak for Scope + topic is {rank[2]['peak_gib']:.2f} GiB on RTX A6000."),
    ])
    c.setStrokeColor(GRID)
    c.line(margin, 95, w - margin, 95)
    c.setFillColor(SECONDARY)
    c.setFont("Helvetica", 20)
    c.drawString(margin, 56, "Sources: GroupMemBench (Yang et al., 2026), E5 (Wang et al., 2022), Qwen3 (Yang et al., 2025)")
    c.setFont("Courier-Bold", 20)
    c.drawRightString(w - margin, 56, "python -B -m part4.demo")
    c.save()


def main():
    OUTPUT.mkdir(parents=True, exist_ok=True)
    analysis_counts = final_counts(ANALYSIS)
    test_counts = final_counts(TEST)
    audit = read_json(ANALYSIS / "metadata_audit.json")
    render_report(analysis_counts, test_counts, audit)
    render_poster(analysis_counts, test_counts, audit)
    for name in (REPORT_NAME, POSTER_NAME):
        print(OUTPUT / name)


if __name__ == "__main__":
    main()
