import json
from pathlib import Path
from datetime import datetime

import xlsxwriter


# --------------------------------------------------
# PATHS
# --------------------------------------------------

BACKEND_DIR = Path(__file__).resolve().parents[2]
PROJECT_DIR = BACKEND_DIR.parent

STORAGE_DIR = PROJECT_DIR / "storage"

FIGMA_MANIFEST = STORAGE_DIR / "figma/export_manifest.json"
ACTUAL_MANIFEST = STORAGE_DIR / "actual/capture_manifest.json"
COMPARISON_REPORT = STORAGE_DIR / "diff/comparison_report.json"
AI_REPORT = STORAGE_DIR / "diff/ai_analysis/structured_vision_analysis.json"

OUTPUT_DIR = STORAGE_DIR / "reports"
OUTPUT_FILE = OUTPUT_DIR / "TestPilot_QA_Report.xlsx"


# --------------------------------------------------
# HELPERS
# --------------------------------------------------

def load_json(path: Path):

    if not path.exists():
        raise FileNotFoundError(f"File not found: {path}")

    with open(path, "r", encoding="utf-8") as file:
        return json.load(file)


def get_frame_id(item):

    value = item.get("frame_id") or item.get("node_id")

    return str(value) if value is not None else None


def resolve_file_path(value):

    if not value:
        return ""

    path = Path(value)

    if path.is_absolute():
        return str(path)

    return str(PROJECT_DIR / path)


def find_comparison_items(report):

    # Support common comparison-report structures.
    possible_keys = [
        "results",
        "frames",
        "comparisons",
        "frame_results",
    ]

    for key in possible_keys:

        items = report.get(key)

        if isinstance(items, list):
            return items

    # Fallback: find a list containing frame comparison records.
    for value in report.values():

        if (
            isinstance(value, list)
            and value
            and isinstance(value[0], dict)
            and "frame_id" in value[0]
        ):
            return value

    raise ValueError(
        "Could not find frame comparison records in comparison_report.json"
    )


def get_number(item, *keys):

    for key in keys:

        value = item.get(key)

        if isinstance(value, (int, float)):
            return value

    return None


# --------------------------------------------------
# LOAD SOURCE DATA
# --------------------------------------------------

def load_source_data():

    figma_data = load_json(FIGMA_MANIFEST)
    actual_data = load_json(ACTUAL_MANIFEST)
    comparison_data = load_json(COMPARISON_REPORT)
    ai_data = load_json(AI_REPORT)

    figma_frames = figma_data.get("frames", [])
    actual_frames = actual_data.get("frames", [])

    comparisons = find_comparison_items(comparison_data)

    # Support the actual JSON structure and previous schema.
    analysis = ai_data.get("analysis", ai_data)

    ai_frame_id = str(ai_data.get("frame_id", ""))

    figma_map = {
        get_frame_id(frame): frame
        for frame in figma_frames
        if get_frame_id(frame)
    }

    actual_map = {
        get_frame_id(frame): frame
        for frame in actual_frames
        if get_frame_id(frame)
    }

    comparison_map = {
        get_frame_id(item): item
        for item in comparisons
        if get_frame_id(item)
    }

    return {
        "figma": figma_data,
        "actual": actual_data,
        "comparison": comparison_data,
        "comparisons": comparisons,
        "figma_map": figma_map,
        "actual_map": actual_map,
        "comparison_map": comparison_map,
        "analysis": analysis,
        "ai_frame_id": ai_frame_id,
        "ai_data": ai_data,
    }


# --------------------------------------------------
# FRAME COMPARISON DATA
# --------------------------------------------------

def build_frame_rows(data):

    rows = []

    analysis = data["analysis"]
    ai_frame_id = data["ai_frame_id"]

    for comparison in data["comparisons"]:

        frame_id = get_frame_id(comparison)

        figma = data["figma_map"].get(frame_id, {})
        actual = data["actual_map"].get(frame_id, {})

        is_ai_analyzed = (
            bool(ai_frame_id)
            and frame_id == ai_frame_id
        )

        ai_verdict = (
            analysis.get("result")
            or analysis.get("page_verdict")
            or "unknown"
        ) if is_ai_analyzed else "Not Analyzed"

        viewport = actual.get("viewport", {})

        rows.append([
            frame_id,
            comparison.get("frame_name")
            or actual.get("frame_name")
            or figma.get("name", ""),

            figma.get("page", ""),

            actual.get("url", ""),

            viewport.get("width", figma.get("width", "")),
            viewport.get("height", figma.get("height", "")),

            comparison.get("status", ""),

            get_number(
                comparison,
                "pixel_difference_percentage",
                "pixel_difference"
            ),

            get_number(
                comparison,
                "ssim_score",
                "ssim"
            ),

            comparison.get("difference_regions_count", 0),

            "Analyzed" if is_ai_analyzed else "Not Analyzed",

            ai_verdict,

            analysis.get("confidence", "")
            if is_ai_analyzed else "",

            analysis.get("requires_human_review", "")
            if is_ai_analyzed else "",
        ])

    return rows


# --------------------------------------------------
# FINDINGS
# --------------------------------------------------

def build_finding_rows(data):

    analysis = data["analysis"]

    findings = analysis.get("findings", [])

    rows = []

    for finding in findings:

        bbox = finding.get("bounding_box") or {}

        rows.append([
            data["ai_frame_id"],
            finding.get("category", ""),
            finding.get("severity", ""),
            finding.get("title", ""),
            finding.get("description", ""),
            finding.get("expected", ""),
            finding.get("actual", ""),
            finding.get("recommendation", ""),
            finding.get("confidence", ""),
            bbox.get("x", ""),
            bbox.get("y", ""),
            bbox.get("width", ""),
            bbox.get("height", ""),
        ])

    if not rows:

        rows.append([
            data["ai_frame_id"],
            "Page-level result",
            "",
            "No individual UI findings",
            analysis.get("summary", ""),
            "",
            "",
            "Review page pairing if this was not an intentional mismatch.",
            analysis.get("confidence", ""),
            "",
            "",
            "",
            "",
        ])

    return rows


# --------------------------------------------------
# EVIDENCE
# --------------------------------------------------

def build_evidence_rows(data):

    rows = []

    for comparison in data["comparisons"]:

        frame_id = get_frame_id(comparison)

        figma = data["figma_map"].get(frame_id, {})
        actual = data["actual_map"].get(frame_id, {})

        files = comparison.get("files", {})

        rows.append([
            frame_id,

            resolve_file_path(figma.get("file_path")),

            resolve_file_path(actual.get("screenshot_path")),

            resolve_file_path(files.get("heatmap")),

            resolve_file_path(files.get("overlay")),

            resolve_file_path(files.get("comparison")),
        ])

    return rows


# --------------------------------------------------
# WORKSHEET WRITER
# --------------------------------------------------

def write_data_sheet(
    workbook,
    name,
    headers,
    rows,
    column_widths=None,
):

    worksheet = workbook.add_worksheet(name)

    header_format = workbook.add_format({
        "bold": True,
        "font_color": "white",
        "bg_color": "#1E293B",
        "border": 1,
        "text_wrap": True,
        "valign": "vcenter",
    })

    cell_format = workbook.add_format({
        "text_wrap": True,
        "valign": "top",
        "border": 1,
    })

    worksheet.freeze_panes(1, 0)
    worksheet.set_row(0, 32)

    for col, header in enumerate(headers):
        worksheet.write(0, col, header, header_format)

    for row_index, row in enumerate(rows, start=1):

        worksheet.set_row(row_index, 42)

        for col_index, value in enumerate(row):

            if value is None:
                worksheet.write_blank(
                    row_index, col_index, None, cell_format
                )

            elif isinstance(value, bool):
                worksheet.write_boolean(
                    row_index, col_index, value, cell_format
                )

            elif isinstance(value, (int, float)):
                worksheet.write_number(
                    row_index, col_index, value, cell_format
                )

            else:
                worksheet.write(
                    row_index, col_index, str(value), cell_format
                )

    if rows:
        worksheet.autofilter(
            0, 0, len(rows), len(headers) - 1
        )

    if column_widths:
        for index, width in enumerate(column_widths):
            worksheet.set_column(index, index, width)

    return worksheet


# --------------------------------------------------
# SUMMARY SHEET
# --------------------------------------------------

def create_summary_sheet(workbook, data):

    sheet = workbook.add_worksheet("Summary")

    title_format = workbook.add_format({
        "bold": True,
        "font_size": 20,
        "font_color": "white",
        "bg_color": "#0F172A",
        "align": "center",
        "valign": "vcenter",
    })

    header_format = workbook.add_format({
        "bold": True,
        "bg_color": "#E2E8F0",
        "border": 1,
    })

    value_format = workbook.add_format({
        "border": 1,
        "text_wrap": True,
    })

    sheet.merge_range(
        "A1:D2",
        "TestPilot AI - Visual QA Report",
        title_format,
    )

    sheet.set_row(0, 30)
    sheet.set_column("A:A", 32)
    sheet.set_column("B:B", 25)
    sheet.set_column("C:D", 22)

    comparisons = data["comparisons"]
    analysis = data["analysis"]

    pixel_values = [
        get_number(item, "pixel_difference_percentage", "pixel_difference")
        for item in comparisons
    ]

    ssim_values = [
        get_number(item, "ssim_score", "ssim")
        for item in comparisons
    ]

    pixel_values = [v for v in pixel_values if v is not None]
    ssim_values = [v for v in ssim_values if v is not None]

    avg_pixel = (
        sum(pixel_values) / len(pixel_values)
        if pixel_values else 0
    )

    avg_ssim = (
        sum(ssim_values) / len(ssim_values)
        if ssim_values else 0
    )

    ai_reviewed = 1 if data["ai_frame_id"] else 0

    result = (
        analysis.get("result")
        or analysis.get("page_verdict")
        or "Not Available"
    )

    summary_rows = [
        ["Project", "TestPilot AI"],
        ["Generated At", datetime.now().strftime("%Y-%m-%d %H:%M:%S")],

        ["Total Figma Frames", data["figma"].get("total_frames", len(data["figma_map"]))],
        ["Total Actual Screenshots", data["actual"].get("total_frames", len(data["actual_map"]))],
        ["Total Compared Frames", len(comparisons)],

        ["Average Pixel Difference (%)", round(avg_pixel, 2)],
        ["Average SSIM", round(avg_ssim, 4)],

        ["AI Reviewed Frames", ai_reviewed],
        ["AI Not Analyzed Frames", max(0, len(comparisons) - ai_reviewed)],

        ["AI Verdict", result],
        ["Figma Page Type", analysis.get("figma_page_type", analysis.get("reference_page_type", ""))],
        ["Actual Page Type", analysis.get("actual_page_type", "")],

        ["AI Confidence", analysis.get("confidence", "")],
        ["Individual Findings", len(analysis.get("findings", []))],
        ["Human Review Required", analysis.get("requires_human_review", False)],
        ["AI Summary", analysis.get("summary", "")],
    ]

    sheet.write("A4", "Metric", header_format)
    sheet.write("B4", "Value", header_format)

    for index, (label, value) in enumerate(summary_rows, start=4):

        sheet.write(index, 0, label, value_format)

        if isinstance(value, bool):
            sheet.write_boolean(index, 1, value, value_format)
        elif isinstance(value, (int, float)):
            sheet.write_number(index, 1, value, value_format)
        else:
            sheet.write(index, 1, str(value), value_format)

    sheet.freeze_panes(4, 0)


# --------------------------------------------------
# MAIN
# --------------------------------------------------

def generate_report():

    print("Loading TestPilot data...")

    data = load_source_data()

    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)

    frame_headers = [
        "Frame ID",
        "Frame Name",
        "Figma Page",
        "Website URL",
        "Width",
        "Height",
        "Comparison Status",
        "Pixel Difference (%)",
        "SSIM",
        "Difference Regions",
        "AI Review Status",
        "AI Verdict",
        "AI Confidence",
        "Human Review",
    ]

    finding_headers = [
        "Frame ID",
        "Category",
        "Severity",
        "Title",
        "Description",
        "Expected",
        "Actual",
        "Recommendation",
        "Confidence",
        "X",
        "Y",
        "Width",
        "Height",
    ]

    evidence_headers = [
        "Frame ID",
        "Figma Screenshot",
        "Actual Screenshot",
        "Difference Heatmap",
        "Overlay",
        "Side-by-Side Comparison",
    ]

    frame_rows = build_frame_rows(data)
    finding_rows = build_finding_rows(data)
    evidence_rows = build_evidence_rows(data)

    print("Creating Excel workbook...")

    workbook = xlsxwriter.Workbook(str(OUTPUT_FILE))

    try:

        create_summary_sheet(workbook, data)

        write_data_sheet(
            workbook,
            "Frame Comparisons",
            frame_headers,
            frame_rows,
            [16, 28, 25, 45, 12, 12, 20, 20, 12, 18, 18, 20, 16, 18],
        )

        write_data_sheet(
            workbook,
            "AI Findings",
            finding_headers,
            finding_rows,
            [16, 20, 14, 30, 55, 35, 35, 45, 14, 10, 10, 10, 10],
        )

        write_data_sheet(
            workbook,
            "Evidence",
            evidence_headers,
            evidence_rows,
            [18, 55, 55, 55, 55, 55],
        )

    finally:
        workbook.close()

    print("\nEXCEL REPORT GENERATED")
    print(f"File: {OUTPUT_FILE}")
    print(f"Compared Frames: {len(frame_rows)}")
    print(f"AI Findings: {len(data['analysis'].get('findings', []))}")
    print(f"AI Reviewed Frames: {1 if data['ai_frame_id'] else 0}")


if __name__ == "__main__":
    generate_report()