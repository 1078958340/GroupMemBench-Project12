"""Rebuild the final Part 4 PDFs from the checked-in run records."""

import argparse
from pathlib import Path
import shutil
from tempfile import TemporaryDirectory

from .poster import render_poster
from .records import ANALYSIS, ROOT, TEST, analysis_support, development_counts, failure_counts, final_counts, read_json
from .report import COURSE_STYLE, render_report

OUTPUT = ROOT / "part4/output/pdf"
REPORT_NAME = "Project12_Report.pdf"
POSTER_NAME = "Project12_Poster.pdf"


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--course-style", type=Path, default=ROOT / "part4/report_style" / COURSE_STYLE,
                        help=f"override the bundled course style ({COURSE_STYLE})")
    args = parser.parse_args()
    if not args.course_style.is_file():
        parser.error(f"Course style not found at {args.course_style}. Pass its path with --course-style.")
    if shutil.which("tectonic") is None:
        parser.error("Install Tectonic and add it to PATH.")

    analysis, test = final_counts(ANALYSIS), final_counts(TEST)
    dev, failures = development_counts(), failure_counts()
    audit, support = read_json(ANALYSIS / "metadata_audit.json"), analysis_support()
    OUTPUT.mkdir(parents=True, exist_ok=True)
    with TemporaryDirectory(prefix=".build-", dir=OUTPUT) as temporary:
        staging = Path(temporary)
        render_poster(staging / POSTER_NAME, analysis, test, dev, failures, audit, support)
        render_report(staging, args.course_style, analysis, test, dev, failures, audit, support)
        for name in (REPORT_NAME, POSTER_NAME):
            (staging / name).replace(OUTPUT / name)
            print(OUTPUT / name)


if __name__ == "__main__":
    main()
