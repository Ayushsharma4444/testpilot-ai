import json
import re
from pathlib import Path

import cv2
import numpy as np

from skimage.metrics import structural_similarity

from dotenv import load_dotenv
import os


BACKEND_DIR = Path(__file__).resolve().parents[2]
PROJECT_DIR = BACKEND_DIR.parent

load_dotenv(BACKEND_DIR / ".env")


# Input files
FIGMA_MANIFEST = (
    PROJECT_DIR
    / "storage/figma/export_manifest.json"
)

ACTUAL_MANIFEST = (
    PROJECT_DIR
    / "storage/actual/capture_manifest.json"
)


# Output directories
OUTPUT_DIR = PROJECT_DIR / "storage/diff"

DIFFERENCE_DIR = OUTPUT_DIR / "difference"
OVERLAY_DIR = OUTPUT_DIR / "overlay"
SIDE_BY_SIDE_DIR = OUTPUT_DIR / "comparison"


# Comparison configuration
PIXEL_THRESHOLD = int(
    os.getenv("PIXEL_DIFF_THRESHOLD", "25")
)

MIN_REGION_AREA = int(
    os.getenv("MIN_DIFF_REGION_AREA", "80")
)


def safe_name(value: str) -> str:

    value = str(value).strip().lower()

    value = re.sub(
        r"[^\w.-]+",
        "-",
        value
    )

    return value.strip("-") or "unnamed"


def load_json(path: Path) -> dict:

    if not path.exists():

        raise FileNotFoundError(
            f"Required file not found: {path}"
        )

    with open(path, "r", encoding="utf-8") as file:

        return json.load(file)


def resolve_path(path: str) -> Path:

    file_path = Path(path)

    if file_path.is_absolute():
        return file_path

    return PROJECT_DIR / file_path


def load_image(path: Path):

    if not path.exists():
        raise FileNotFoundError(path)

    image = cv2.imread(
        str(path),
        cv2.IMREAD_UNCHANGED
    )

    if image is None:

        raise ValueError(
            f"Unable to read image: {path}"
        )

    if len(image.shape) == 2:

        image = cv2.cvtColor(
            image,
            cv2.COLOR_GRAY2BGR
        )

    elif image.shape[2] == 4:

        image = cv2.cvtColor(
            image,
            cv2.COLOR_BGRA2BGR
        )

    return image


def find_difference_regions(mask):

    kernel = np.ones(
        (3, 3),
        dtype=np.uint8
    )

    clean_mask = cv2.morphologyEx(
        mask.astype(np.uint8) * 255,
        cv2.MORPH_CLOSE,
        kernel
    )

    contours, _ = cv2.findContours(
        clean_mask,
        cv2.RETR_EXTERNAL,
        cv2.CHAIN_APPROX_SIMPLE
    )

    regions = []

    for contour in contours:

        area = cv2.contourArea(contour)

        if area < MIN_REGION_AREA:
            continue

        x, y, width, height = cv2.boundingRect(
            contour
        )

        regions.append({
            "x": int(x),
            "y": int(y),
            "width": int(width),
            "height": int(height),
            "area": int(area)
        })

    regions.sort(
        key=lambda item: item["area"],
        reverse=True
    )

    return regions


def compare_images(
    figma_path: Path,
    actual_path: Path,
    output_name: str
):

    figma_image = load_image(figma_path)
    actual_image = load_image(actual_path)

    figma_height, figma_width = figma_image.shape[:2]

    actual_height, actual_width = actual_image.shape[:2]

    # Never silently resize images for comparison.
    if figma_image.shape != actual_image.shape:

        return {
            "status": "dimension_mismatch",
            "figma_dimensions": {
                "width": figma_width,
                "height": figma_height
            },
            "actual_dimensions": {
                "width": actual_width,
                "height": actual_height
            }
        }

    # Calculate absolute pixel difference.
    absolute_diff = cv2.absdiff(
        figma_image,
        actual_image
    )

    # A pixel is considered different if any channel
    # exceeds the configured threshold.
    difference_mask = (
        np.max(absolute_diff, axis=2)
        > PIXEL_THRESHOLD
    )

    total_pixels = difference_mask.size

    different_pixels = int(
        np.count_nonzero(difference_mask)
    )

    pixel_difference_percentage = (
        different_pixels / total_pixels
    ) * 100

    # Structural Similarity Index.
    ssim_score, ssim_map = structural_similarity(
        figma_image,
        actual_image,
        channel_axis=2,
        data_range=255,
        full=True
    )

    # Find different regions.
    regions = find_difference_regions(
        difference_mask
    )

    # Create highlighted overlay.
    overlay = actual_image.copy()

    overlay[difference_mask] = (
        0,
        0,
        255
    )

    for region in regions:

        x = region["x"]
        y = region["y"]

        width = region["width"]
        height = region["height"]

        cv2.rectangle(
            overlay,
            (x, y),
            (x + width, y + height),
            (0, 255, 255),
            2
        )

    # Create heatmap.
    difference_gray = cv2.cvtColor(
        absolute_diff,
        cv2.COLOR_BGR2GRAY
    )

    heatmap = cv2.applyColorMap(
        difference_gray,
        cv2.COLORMAP_JET
    )

    # Side-by-side comparison.
    comparison = np.hstack([
        figma_image,
        actual_image,
        overlay
    ])

    # Save generated images.
    cv2.imwrite(
        str(DIFFERENCE_DIR / f"{output_name}.png"),
        heatmap
    )

    cv2.imwrite(
        str(OVERLAY_DIR / f"{output_name}.png"),
        overlay
    )

    cv2.imwrite(
        str(SIDE_BY_SIDE_DIR / f"{output_name}.png"),
        comparison
    )

    return {
        "status": "compared",

        "dimensions": {
            "width": figma_width,
            "height": figma_height
        },

        "pixel_difference_percentage": round(
            pixel_difference_percentage,
            2
        ),

        "different_pixels": different_pixels,

        "total_pixels": total_pixels,

        "ssim_score": round(
            float(ssim_score),
            4
        ),

        "ssim_percentage": round(
            float(ssim_score) * 100,
            2
        ),

        "difference_regions_count": len(regions),

        "difference_regions": regions[:100],

        "files": {
            "heatmap": str(
                DIFFERENCE_DIR / f"{output_name}.png"
            ),

            "overlay": str(
                OVERLAY_DIR / f"{output_name}.png"
            ),

            "comparison": str(
                SIDE_BY_SIDE_DIR / f"{output_name}.png"
            )
        }
    }


def main():

    print("\n========== TESTPILOT VISUAL ENGINE ==========\n")

    for directory in [
        DIFFERENCE_DIR,
        OVERLAY_DIR,
        SIDE_BY_SIDE_DIR
    ]:

        directory.mkdir(
            parents=True,
            exist_ok=True
        )

    figma_data = load_json(
        FIGMA_MANIFEST
    )

    actual_data = load_json(
        ACTUAL_MANIFEST
    )

    figma_frames = {
        str(frame["node_id"]): frame
        for frame in figma_data.get("frames", [])
        if frame.get("node_id")
    }

    actual_frames = {
        str(frame["frame_id"]): frame
        for frame in actual_data.get("captures", [])
        if frame.get("frame_id")
    }

    common_ids = sorted(
        set(figma_frames) & set(actual_frames)
    )

    print(f"Figma Frames: {len(figma_frames)}")
    print(f"Actual Screenshots: {len(actual_frames)}")
    print(f"Matching Frames: {len(common_ids)}")

    if not common_ids:

        raise RuntimeError(
            "No matching Figma and actual frame IDs found."
        )

    results = []

    for index, node_id in enumerate(
        common_ids,
        start=1
    ):

        figma_frame = figma_frames[node_id]

        actual_frame = actual_frames[node_id]

        frame_name = figma_frame.get(
            "name",
            "unnamed"
        )

        print(
            f"\n[{index}/{len(common_ids)}] "
            f"Comparing: {frame_name}"
        )

        if (
            figma_frame.get("status") != "success"
            or actual_frame.get("status") != "success"
        ):

            results.append({
                "frame_id": node_id,
                "frame_name": frame_name,
                "status": "skipped",
                "reason": "One or both screenshots failed"
            })

            continue

        figma_path = resolve_path(
            figma_frame["file_path"]
        )

        actual_path = resolve_path(
            actual_frame["screenshot_path"]
        )

        output_name = safe_name(
            f"{frame_name}-{node_id}"
        )

        try:

            metrics = compare_images(
                figma_path,
                actual_path,
                output_name
            )

            result = {
                "frame_id": node_id,
                "frame_name": frame_name,
                **metrics
            }

            results.append(result)

            if metrics["status"] == "compared":

                print(
                    f"Pixel Difference: "
                    f"{metrics['pixel_difference_percentage']}%"
                )

                print(
                    f"SSIM: {metrics['ssim_score']}"
                )

                print(
                    f"Regions: "
                    f"{metrics['difference_regions_count']}"
                )

            else:

                print("Dimension mismatch detected")

        except Exception as error:

            results.append({
                "frame_id": node_id,
                "frame_name": frame_name,
                "status": "failed",
                "error": str(error)
            })

            print(f"ERROR: {error}")

    compared = [
        item for item in results
        if item["status"] == "compared"
    ]

    dimension_mismatches = [
        item for item in results
        if item["status"] == "dimension_mismatch"
    ]

    failed = [
        item for item in results
        if item["status"] == "failed"
    ]

    unmatched_figma = sorted(
        set(figma_frames) - set(actual_frames)
    )

    unmatched_actual = sorted(
        set(actual_frames) - set(figma_frames)
    )

    summary = {

        "total_figma_frames": len(figma_frames),

        "total_actual_screenshots": len(actual_frames),

        "matching_frames": len(common_ids),

        "compared": len(compared),

        "dimension_mismatches": len(
            dimension_mismatches
        ),

        "failed": len(failed),

        "average_ssim": round(
            float(np.mean([
                item["ssim_score"]
                for item in compared
            ])),
            4
        ) if compared else None,

        "average_pixel_difference": round(
            float(np.mean([
                item["pixel_difference_percentage"]
                for item in compared
            ])),
            2
        ) if compared else None,

        "unmatched_figma_frame_ids": unmatched_figma,

        "unmatched_actual_frame_ids": unmatched_actual,

        "results": results
    }

    report_path = OUTPUT_DIR / "comparison_report.json"

    report_path.write_text(
        json.dumps(
            summary,
            indent=4
        ),
        encoding="utf-8"
    )

    print("\n========== COMPARISON SUMMARY ==========")

    print(f"Matching Frames: {len(common_ids)}")
    print(f"Compared: {len(compared)}")

    print(
        f"Dimension Mismatches: "
        f"{len(dimension_mismatches)}"
    )

    print(f"Failed: {len(failed)}")

    print(
        f"Average SSIM: "
        f"{summary['average_ssim']}"
    )

    print(
        f"Average Pixel Difference: "
        f"{summary['average_pixel_difference']}%"
    )

    print(f"\nReport: {report_path}")

    print("\nVisual comparison completed!")


if __name__ == "__main__":
    main()