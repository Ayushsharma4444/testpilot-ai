import json
import re

from pathlib import Path
from datetime import datetime, timezone
from difflib import SequenceMatcher


# --------------------------------------------------
# PATHS
# --------------------------------------------------

BACKEND_DIR = Path(__file__).resolve().parents[2]
PROJECT_DIR = BACKEND_DIR.parent

AI_REPORT = (
    PROJECT_DIR
    / "storage/diff/ai_analysis/structured_vision_analysis.json"
)

OUTPUT_DIR = (
    PROJECT_DIR / "storage/diff/ai_analysis"
)

OUTPUT_FILE = (
    OUTPUT_DIR / "processed_findings.json"
)


# --------------------------------------------------
# CONFIGURATION
# --------------------------------------------------

MIN_CONFIDENCE = 0.80

SEVERITY_RANK = {
    "critical": 5,
    "high": 4,
    "medium": 3,
    "low": 2,
    "info": 1,
}

VALID_BUG_TYPES = {
    "visual_defect",
    "content_mismatch",
}


# --------------------------------------------------
# LOAD DATA
# --------------------------------------------------

def load_report():

    if not AI_REPORT.exists():
        raise FileNotFoundError(
            f"AI report not found: {AI_REPORT}"
        )

    with open(AI_REPORT, encoding="utf-8") as file:
        return json.load(file)


# --------------------------------------------------
# NORMALIZATION
# --------------------------------------------------

def normalize_text(value):

    value = str(value or "").lower().strip()

    value = re.sub(
        r"[^a-z0-9\s]",
        "",
        value
    )

    value = re.sub(r"\s+", " ", value)

    return value


def normalize_finding(finding, report):

    finding_type = finding.get(
        "finding_type",
        "observation"
    )

    return {
        "frame_id": report.get("frame_id"),
        "frame_name": report.get("frame_name"),

        "category": str(
            finding.get("category", "other")
        ).lower(),

        "finding_type": finding_type,

        "severity": str(
            finding.get("severity", "info")
        ).lower(),

        "is_bug": finding.get("is_bug", False),

        "title": finding.get("title", ""),
        "description": finding.get("description", ""),

        "expected": finding.get("expected", ""),
        "actual": finding.get("actual", ""),

        "recommendation": finding.get(
            "recommendation", ""
        ),

        "confidence": float(
            finding.get("confidence", 0)
        ),

        "bounding_box": finding.get("bounding_box"),

        "requires_human_review": finding.get(
            "requires_human_review", False
        ),

        "figma_screenshot": report.get(
            "screenshots", {}
        ).get("figma"),

        "actual_screenshot": report.get(
            "screenshots", {}
        ).get("actual"),
    }


# --------------------------------------------------
# CLASSIFICATION
# --------------------------------------------------

def classify_finding(finding, page_verdict):

    confidence = finding["confidence"]

    finding_type = finding["finding_type"]

    is_bug = finding["is_bug"]

    severity = finding["severity"]

    requires_review = finding["requires_human_review"]

    # Never treat page mismatch findings as confirmed
    # component-level bugs.
    if page_verdict != "match":

        finding["is_bug"] = False
        finding["classification_status"] = "needs_review"

        return finding

    # Dynamic content is informational by default.
    if finding_type == "dynamic_content":

        finding["is_bug"] = False
        finding["severity"] = "info"
        finding["classification_status"] = "observation"

        return finding

    # General observation.
    if finding_type == "observation":

        finding["is_bug"] = False
        finding["classification_status"] = "observation"

        return finding

    # Unknown finding types must be reviewed.
    if finding_type not in VALID_BUG_TYPES:

        finding["classification_status"] = "needs_review"

        return finding

    # Invalid confidence.
    if not 0 <= confidence <= 1:

        finding["classification_status"] = "needs_review"

        return finding

    # Insufficient confidence or explicit review requirement.
    if confidence < MIN_CONFIDENCE or requires_review:

        finding["classification_status"] = "needs_review"

        return finding

    # Explicitly not marked as a bug.
    if not is_bug:

        finding["classification_status"] = "observation"

        return finding

    if severity not in SEVERITY_RANK:

        finding["classification_status"] = "needs_review"

        return finding

    # Confirmed candidate bug.
    finding["classification_status"] = "confirmed_bug"

    return finding


# --------------------------------------------------
# DUPLICATE DETECTION
# --------------------------------------------------

def calculate_iou(box_a, box_b):

    if not box_a or not box_b:
        return 0.0

    ax1 = box_a.get("x", 0)
    ay1 = box_a.get("y", 0)
    ax2 = ax1 + box_a.get("width", 0)
    ay2 = ay1 + box_a.get("height", 0)

    bx1 = box_b.get("x", 0)
    by1 = box_b.get("y", 0)
    bx2 = bx1 + box_b.get("width", 0)
    by2 = by1 + box_b.get("height", 0)

    intersection_width = max(
        0,
        min(ax2, bx2) - max(ax1, bx1)
    )

    intersection_height = max(
        0,
        min(ay2, by2) - max(ay1, by1)
    )

    intersection = (
        intersection_width * intersection_height
    )

    area_a = max(0, ax2 - ax1) * max(0, ay2 - ay1)
    area_b = max(0, bx2 - bx1) * max(0, by2 - by1)

    union = area_a + area_b - intersection

    return intersection / union if union else 0.0


def is_duplicate(first, second):

    # Different categories should not be merged.
    if first["category"] != second["category"]:
        return False

    # Different finding types should remain separate.
    if first["finding_type"] != second["finding_type"]:
        return False

    title_a = normalize_text(first["title"])
    title_b = normalize_text(second["title"])

    similarity = SequenceMatcher(
        None,
        title_a,
        title_b
    ).ratio()

    # Same normalized title and category.
    if title_a == title_b:
        return True

    # Similar titles must also refer to overlapping
    # screen areas on the same frame.
    if first["frame_id"] == second["frame_id"]:

        overlap = calculate_iou(
            first["bounding_box"],
            second["bounding_box"]
        )

        if similarity >= 0.85 and overlap >= 0.65:
            return True

    return False


def deduplicate_findings(findings):

    unique = []

    duplicate_count = 0

    for finding in findings:

        duplicate_index = None

        for index, existing in enumerate(unique):

            if is_duplicate(existing, finding):
                duplicate_index = index
                break

        if duplicate_index is None:

            finding["occurrences"] = [
                {
                    "frame_id": finding["frame_id"],
                    "frame_name": finding["frame_name"],
                }
            ]

            unique.append(finding)

        else:

            existing = unique[duplicate_index]

            existing["occurrences"].append({
                "frame_id": finding["frame_id"],
                "frame_name": finding["frame_name"],
            })

            # Preserve strongest severity and confidence.
            if (
                SEVERITY_RANK.get(finding["severity"], 0)
                >
                SEVERITY_RANK.get(existing["severity"], 0)
            ):
                existing["severity"] = finding["severity"]

            existing["confidence"] = max(
                existing["confidence"],
                finding["confidence"]
            )

            duplicate_count += 1

    return unique, duplicate_count


# --------------------------------------------------
# MAIN PROCESSOR
# --------------------------------------------------

def process_findings():

    print("\n========== TESTPILOT FINDING PROCESSOR ==========\n")

    report = load_report()

    analysis = report.get("analysis", {})

    page_verdict = (
        analysis.get("result")
        or analysis.get("page_verdict")
        or "uncertain"
    )

    raw_findings = analysis.get("findings", [])

    confirmed = []
    observations = []
    needs_review = []

    for raw_finding in raw_findings:

        finding = normalize_finding(
            raw_finding,
            report
        )

        finding = classify_finding(
            finding,
            page_verdict
        )

        status = finding["classification_status"]

        if status == "confirmed_bug":
            confirmed.append(finding)

        elif status == "needs_review":
            needs_review.append(finding)

        else:
            observations.append(finding)

    # Deduplicate each category independently.
    confirmed, confirmed_duplicates = deduplicate_findings(
        confirmed
    )

    observations, observation_duplicates = deduplicate_findings(
        observations
    )

    needs_review, review_duplicates = deduplicate_findings(
        needs_review
    )

    total_duplicates = (
        confirmed_duplicates
        + observation_duplicates
        + review_duplicates
    )

    result = {
        "project": report.get("project", "TestPilot AI"),

        "generated_at": datetime.now(
            timezone.utc
        ).isoformat(),

        "frame_id": report.get("frame_id"),

        "page_verdict": page_verdict,

        "summary": analysis.get("summary", ""),

        "metrics": report.get("metrics", {}),

        "statistics": {
            "raw_findings": len(raw_findings),
            "confirmed_bugs": len(confirmed),
            "observations": len(observations),
            "needs_review": len(needs_review),
            "duplicates_removed": total_duplicates,
        },

        "confirmed_bugs": confirmed,

        "observations": observations,

        "needs_review": needs_review,
    }

    OUTPUT_DIR.mkdir(
        parents=True,
        exist_ok=True
    )

    OUTPUT_FILE.write_text(
        json.dumps(result, indent=4),
        encoding="utf-8"
    )

    print("PAGE VERDICT:", page_verdict)
    print("Raw Findings:", len(raw_findings))
    print("Confirmed Bugs:", len(confirmed))
    print("Observations:", len(observations))
    print("Needs Review:", len(needs_review))
    print("Duplicates Removed:", total_duplicates)

    print("\nProcessed report:")
    print(OUTPUT_FILE)

    print("\nFinding processing completed!")


if __name__ == "__main__":
    process_findings()