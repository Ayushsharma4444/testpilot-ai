import json

from pathlib import Path
from datetime import datetime

import xlsxwriter


# --------------------------------------------------
# PATHS
# --------------------------------------------------

BACKEND_DIR = Path(__file__).resolve().parents[2]
PROJECT_DIR = BACKEND_DIR.parent

STORAGE = PROJECT_DIR / "storage"

PROCESSED_REPORT = (
    STORAGE / "diff/ai_analysis/processed_findings.json"
)

COMPARISON_REPORT = (
    STORAGE / "diff/comparison_report.json"
)

OUTPUT_DIR = STORAGE / "reports"

OUTPUT_FILE = OUTPUT_DIR / "TestPilot_QA_Report.xlsx"


# --------------------------------------------------
# HELPERS
# --------------------------------------------------

def load_json(path):

    if not path.exists():
        raise FileNotFoundError(f"File not found: {path}")

    with open(path, encoding="utf-8") as file:
        return json.load(file)


def get_comparison_items(report):

    for key in ("results", "frames", "comparisons"):

        value = report.get(key)

        if isinstance(value, list):
            return value

    for value in report.values():

        if (
            isinstance(value, list)
            and value
            and isinstance(value[0], dict)
            and "frame_id" in value[0]
        ):
            return value

    return []


def safe_value(value):

    if value is None:
        return ""

    if isinstance(value, (dict, list)):
        return json.dumps(value)

    return value


# --------------------------------------------------
# FORMATS
# --------------------------------------------------

def create_formats(workbook):

    return {
        "title": workbook.add_format({
            "bold": True,
            "font_size": 20,
            "font_color": "white",
            "bg_color": "#0F172A",
            "align": "center",
            "valign": "vcenter",
        }),

        "header": workbook.add_format({
            "bold": True,
            "font_color": "white",
            "bg_color": "#334155",
            "border": 1,
            "text_wrap": True,
            "valign": "vcenter",
        }),

        "cell": workbook.add_format({
            "border": 1,
            "text_wrap": True,
            "valign": "top",
        }),

        "metric": workbook.add_format({
            "bold": True,
            "bg_color": "#E2E8F0",
            "border": 1,
        }),

        "number": workbook.add_format({
            "border": 1,
            "num_format": "0.00",
        }),
    }


# --------------------------------------------------
# GENERIC SHEET WRITER
# --------------------------------------------------

def write_sheet(
    workbook,
    formats,
    name,
    headers,
    rows,
    widths=None,
):

    sheet = workbook.add_worksheet(name)

    sheet.freeze_panes(1, 0)
    sheet.set_row(0, 32)

    for col, header in enumerate(headers):
        sheet.write_string(
            0, col, header, formats["header"]
        )

    for row_index, row in enumerate(rows, start=1):

        sheet.set_row(row_index, 48)

        for col_index, value in enumerate(row):

            if value is None:

                sheet.write_blank(
                    row_index,
                    col_index,
                    None,
                    formats["cell"],
                )

            elif isinstance(value, bool):

                sheet.write_boolean(
                    row_index,
                    col_index,
                    value,
                    formats["cell"],
                )

            elif isinstance(value, (int, float)):

                sheet.write_number(
                    row_index,
                    col_index,
                    value,
                    formats["cell"],
                )

            else:

                # Write strings explicitly to avoid treating
                # AI-generated content as Excel formulas.
                sheet.write_string(
                    row_index,
                    col_index,
                    str(value)[:32000],
                    formats["cell"],
                )

    if rows:

        sheet.autofilter(
            0,
            0,
            len(rows),
            len(headers) - 1,
        )

    if widths:

        for index, width in enumerate(widths):
            sheet.set_column(index, index, width)

    return sheet


# --------------------------------------------------
# FINDING ROWS
# --------------------------------------------------

def build_finding_rows(findings):

    rows = []

    for item in findings:

        box = item.get("bounding_box") or {}

        occurrences = item.get("occurrences", [])

        rows.append([
            item.get("frame_id"),
            item.get("frame_name"),
            item.get("title"),
            item.get("finding_type"),
            item.get("category"),
            item.get("severity"),
            item.get("description"),
            item.get("expected"),
            item.get("actual"),
            item.get("recommendation"),
            item.get("confidence"),
            item.get("classification_status"),
            len(occurrences),
            box.get("x"),
            box.get("y"),
            box.get("width"),
            box.get("height"),
            item.get("requires_human_review"),
        ])

    return rows


# --------------------------------------------------
# FRAME COMPARISON ROWS
# --------------------------------------------------

def build_comparison_rows(comparisons, processed):

    rows = []

    analyzed_frame_id = str(
        processed.get("frame_id", "")
    )

    page_verdict = processed.get("page_verdict", "")

    for item in comparisons:

        frame_id = str(item.get("frame_id", ""))

        dimensions = item.get("dimensions") or {}

        rows.append([
            frame_id,
            item.get("frame_name"),
            item.get("status"),
            dimensions.get("width"),
            dimensions.get("height"),
            item.get("pixel_difference_percentage"),
            item.get("ssim_score"),
            item.get("difference_regions_count"),
            "Analyzed" if frame_id == analyzed_frame_id else "Not Analyzed",
            page_verdict if frame_id == analyzed_frame_id else "Not Analyzed",
        ])

    return rows


# --------------------------------------------------
# EVIDENCE ROWS
# --------------------------------------------------

def build_evidence_rows(processed, comparisons):

    comparison_map = {
        str(item.get("frame_id")): item
        for item in comparisons
    }

    rows = []

    groups = [
        ("AI Bug Candidate", processed.get("confirmed_bugs", [])),
        ("Observation", processed.get("observations", [])),
        ("Needs Review", processed.get("needs_review", [])),
    ]

    for group_name, findings in groups:

        for finding in findings:

            frame_id = str(finding.get("frame_id", ""))

            comparison = comparison_map.get(frame_id, {})

            files = comparison.get("files") or {}

            box = finding.get("bounding_box") or {}

            rows.append([
                group_name,
                frame_id,
                finding.get("title"),
                finding.get("severity"),
                box.get("x"),
                box.get("y"),
                box.get("width"),
                box.get("height"),
                finding.get("figma_screenshot"),
                finding.get("actual_screenshot"),
                files.get("heatmap"),
                files.get("overlay"),
                files.get("comparison"),
            ])

    return rows


# --------------------------------------------------
# SUMMARY
# --------------------------------------------------

def create_summary_sheet(
    workbook,
    formats,
    processed,
    comparisons,
):

    sheet = workbook.add_worksheet("Summary")

    sheet.merge_range(
        "A1:D2",
        "TestPilot AI - Visual QA Report",
        formats["title"],
    )

    sheet.set_column("A:A", 34)
    sheet.set_column("B:B", 26)

    statistics = processed.get("statistics", {})
    metrics = processed.get("metrics", {})

    summary = [
        ("Project", processed.get("project")),
        ("Generated At", datetime.now().isoformat()),
        ("Frame ID", processed.get("frame_id")),
        ("Page Verdict", processed.get("page_verdict")),
        ("Total Compared Frames", len(comparisons)),
        ("Pixel Difference (%)", metrics.get("pixel_difference")),
        ("SSIM", metrics.get("ssim")),
        ("Raw AI Findings", statistics.get("raw_findings", 0)),
        ("AI Bug Candidates", statistics.get("confirmed_bugs", 0)),
        ("Observations", statistics.get("observations", 0)),
        ("Needs Review", statistics.get("needs_review", 0)),
        ("Duplicates Removed", statistics.get("duplicates_removed", 0)),
        ("AI Summary", processed.get("summary")),
    ]

    sheet.write("A4", "Metric", formats["header"])
    sheet.write("B4", "Value", formats["header"])

    for index, (label, value) in enumerate(summary, start=4):

        sheet.write(index, 0, label, formats["metric"])

        if isinstance(value, (int, float)) and not isinstance(value, bool):

            sheet.write_number(
                index,
                1,
                value,
                formats["number"],
            )

        else:

            sheet.write(
                index,
                1,
                str(safe_value(value)),
                formats["cell"],
            )

    sheet.freeze_panes(4, 0)


# --------------------------------------------------
# MAIN
# --------------------------------------------------

def generate_report():

    print("\n========== TESTPILOT EXCEL REPORT ==========\n")

    processed = load_json(PROCESSED_REPORT)

    comparison_report = load_json(COMPARISON_REPORT)

    comparisons = get_comparison_items(comparison_report)

    OUTPUT_DIR.mkdir(
        parents=True,
        exist_ok=True,
    )

    workbook = xlsxwriter.Workbook(
        str(OUTPUT_FILE)
    )

    try:

        formats = create_formats(workbook)

        # 1. Summary
        create_summary_sheet(
            workbook,
            formats,
            processed,
            comparisons,
        )

        # 2. AI Bug Candidates
        write_sheet(
            workbook,
            formats,
            "AI Bug Candidates",
            [
                "Frame ID",
                "Frame Name",
                "Title",
                "Finding Type",
                "Category",
                "Severity",
                "Description",
                "Expected",
                "Actual",
                "Recommendation",
                "Confidence",
                "AI Classification",
                "Occurrences",
                "X",
                "Y",
                "Width",
                "Height",
                "Human Review",
            ],
            build_finding_rows(
                processed.get("confirmed_bugs", [])
            ),
            [16, 25, 32, 22, 20, 14, 50, 40, 40, 45, 14, 22, 14, 10, 10, 10, 10, 16],
        )

        # 3. Observations
        write_sheet(
            workbook,
            formats,
            "Observations",
            [
                "Frame ID",
                "Frame Name",
                "Title",
                "Finding Type",
                "Category",
                "Severity",
                "Description",
                "Expected",
                "Actual",
                "Recommendation",
                "Confidence",
                "Classification",
                "Occurrences",
                "X",
                "Y",
                "Width",
                "Height",
                "Human Review",
            ],
            build_finding_rows(
                processed.get("observations", [])
            ),
            [16, 25, 32, 22, 20, 14, 50, 40, 40, 45, 14, 22, 14, 10, 10, 10, 10, 16],
        )

        # 4. Needs Review
        write_sheet(
            workbook,
            formats,
            "Needs Review",
            [
                "Frame ID",
                "Frame Name",
                "Title",
                "Finding Type",
                "Category",
                "Severity",
                "Description",
                "Expected",
                "Actual",
                "Recommendation",
                "Confidence",
                "Classification",
                "Occurrences",
                "X",
                "Y",
                "Width",
                "Height",
                "Human Review",
            ],
            build_finding_rows(
                processed.get("needs_review", [])
            ),
            [16, 25, 32, 22, 20, 14, 50, 40, 40, 45, 14, 22, 14, 10, 10, 10, 10, 16],
        )

        # 5. Frame Comparisons
        write_sheet(
            workbook,
            formats,
            "Frame Comparisons",
            [
                "Frame ID",
                "Frame Name",
                "Status",
                "Width",
                "Height",
                "Pixel Difference (%)",
                "SSIM",
                "Difference Regions",
                "AI Review Status",
                "AI Verdict",
            ],
            build_comparison_rows(
                comparisons,
                processed,
            ),
            [16, 30, 18, 12, 12, 22, 14, 20, 20, 20],
        )

        # 6. Evidence
        write_sheet(
            workbook,
            formats,
            "Evidence",
            [
                "Finding Type",
                "Frame ID",
                "Finding",
                "Severity",
                "X",
                "Y",
                "Width",
                "Height",
                "Figma Screenshot",
                "Actual Screenshot",
                "Heatmap",
                "Overlay",
                "Comparison Image",
            ],
            build_evidence_rows(
                processed,
                comparisons,
            ),
            [22, 16, 35, 14, 10, 10, 10, 10, 65, 65, 65, 65, 65],
        )

    finally:

        workbook.close()

    print("\nEXCEL REPORT GENERATED SUCCESSFULLY")

    print("AI Bug Candidates:", len(processed.get("confirmed_bugs", [])))
    print("Observations:", len(processed.get("observations", [])))
    print("Needs Review:", len(processed.get("needs_review", [])))
    print("Compared Frames:", len(comparisons))

    print("\nReport:", OUTPUT_FILE)


if __name__ == "__main__":
    generate_report()