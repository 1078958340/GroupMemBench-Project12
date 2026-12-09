"""Render the course-style paper with tables from the archived evaluations."""

import re
import shutil
import subprocess

from .records import (
    ANALYSIS, AUTHORS, FAILURES, METHOD_LABELS, METHODS, POSTHOC, ROOT, TEST,
    TITLE, TYPES, VARIANTS, baseline_counts, percent, read_json, resources, score,
)

COURSE_STYLE = "neurips_2026_for_aiaa4051.sty"


def row(*cells):
    return " & ".join(map(str, cells)) + r" \\"


def accuracy_rows(*tables):
    return [row(label, *(score(item) for table in tables for item in table[key])) for key, label in TYPES]


def accuracy(value):
    return percent(value).replace("%", r"\%")


def paired_changes(archive, baseline):
    comparison = (archive / "comparison.md").read_text(encoding="utf-8")
    match = re.search(rf"^\| {baseline} \| (\d+) \| (\d+) \| (\d+) \|", comparison, flags=re.M)
    if match is None:
        raise ValueError(f"Missing paired results for {baseline} in {archive}")
    gains, losses, changed = map(int, match.groups())
    return f"{gains} gains and {losses} losses", changed


def paper_data(analysis, test, dev, failures, audit, support):
    original = baseline_counts()
    analysis_overall, test_overall = analysis["overall"], test["overall"]
    n_failed = sum(failures[code] for code, _ in FAILURES)
    archived = read_json(POSTHOC / "paired_summary.json")["counts"]["overall"]["hybrid_scope_query"]
    analysis_bm25, analysis_changes = paired_changes(ANALYSIS, "BM25")
    analysis_dense, _ = paired_changes(ANALYSIS, "Dense")
    test_bm25, test_changes = paired_changes(TEST, "BM25")
    test_dense, _ = paired_changes(TEST, "Dense")

    audit_rows = []
    for key, label in (("group", "Slots matching one recognized group"),
                       ("speaker", "Slots matching one recognized speaker")):
        cohort = audit[key]
        audit_rows.append(row(label, cohort["questions"],
                              *(score((cohort["methods"][arm]["matching_slots"], cohort["slots"]))
                                for arm in METHODS)))
    cohort = audit["prior_speaker_group_errors"]
    audit_rows.append(row("Correct on prior scope errors", cohort["questions"],
                          *(score((cohort["methods"][arm], cohort["questions"])) for arm in METHODS)))
    audit_rows.append(row("Questions with verified support", support[0][1], *(score(item) for item in support)))

    values = {
        "ProjectAuthors": AUTHORS,
        "ProjectTitle": TITLE,
        "BaselineRows": accuracy_rows(original) + [r"\midrule", row("Overall", *(score(x) for x in original["overall"]))],
        "FailureRows": [row(code, label, failures[code], accuracy((failures[code], n_failed)))
                        for code, label in FAILURES],
        "ReviewedTotal": sum(failures.values()),
        "ReviewCorrect": failures["C"],
        "ReviewFailed": n_failed,
        "DevRows": [row(label, score(dev[key])) for key, label in
                    [*zip(METHODS[:2], METHOD_LABELS[:2], strict=True), *VARIANTS]],
        "FrozenDev": score(dev[METHODS[-1]]),
        "PriorDev": score(dev["hybrid_scope_query"]),
        "ReplyDev": score(dev["repair_update_scope"]),
        "MatchedRows": accuracy_rows(analysis, test)
        + [r"\midrule", row("Overall", *(score(x) for x in (*analysis_overall, *test_overall))),
           row("Accuracy", *(accuracy(x) for x in (*analysis_overall, *test_overall)))],
        "AnalysisResult": (f"{score(analysis_overall[2])} for Scope + topic, "
                           f"{score(analysis_overall[0])} for BM25 and {score(analysis_overall[1])} for Dense E5"),
        "TestResult": (f"{score(test_overall[0])} for BM25, "
                       f"{score(test_overall[1])} for Dense E5 and {score(test_overall[2])} for Scope + topic"),
        "AnalysisBMGains": analysis_bm25,
        "AnalysisDenseGains": analysis_dense,
        "AnalysisChanges": analysis_changes,
        "TestBMGains": test_bm25,
        "TestDenseGains": test_dense,
        "TestChanges": test_changes,
        "PosthocResult": f"{score(archived)} ({accuracy(archived)})",
        "AuditRows": audit_rows,
        "ResourceRows": [
            row(split, method, f"{data['retrieval_ms']:.1f}", f"{data['answer_tokens']:.0f}",
                f"{data['judge_tokens']:.0f}", f"{data['peak_gib']:.2f}")
            for split, archive in (("Analysis", ANALYSIS), ("Test", TEST))
            for method, data in zip(METHOD_LABELS, resources(archive), strict=True)
        ],
    }
    definitions = []
    for name, content in values.items():
        body = "\n".join(content) if isinstance(content, list) else str(content)
        definitions.append(f"\\newcommand{{\\{name}}}{{%\n{body}%\n}}")
    return "\n\n".join(definitions) + "\n"


def render_report(staging, style_path, analysis, test, dev, failures, audit, support):
    shutil.copyfile(style_path, staging / COURSE_STYLE)
    shutil.copyfile(ROOT / "part4/report_source.tex", staging / "Project12_Report.tex")
    (staging / "report_data.tex").write_text(paper_data(analysis, test, dev, failures, audit, support), encoding="utf-8")
    subprocess.run(["tectonic", "Project12_Report.tex"], cwd=staging, check=True)
