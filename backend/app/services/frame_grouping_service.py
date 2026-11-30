
import json
import re
from pathlib import Path
from collections import defaultdict


class FrameGroupingService:

    def __init__(self, manifest_path: str):
        self.manifest_path = Path(manifest_path)

    def load_manifest(self):
        with open(self.manifest_path, "r") as file:
            return json.load(file)

    @staticmethod
    def normalize_name(name: str) -> str:
        name = name.lower()

        # Remove Figma frame numbering
        name = re.sub(r"#\s*\d+", "", name)

        # Remove trailing numbers
        name = re.sub(r"\s*-\s*\d+$", "", name)

        # Normalize whitespace
        name = re.sub(r"\s+", " ", name)

        return name.strip()

    def group_frames(self):

        manifest = self.load_manifest()

        groups = defaultdict(list)

        for frame in manifest["captures"]:

            if frame["status"] != "success":
                continue

            normalized_name = self.normalize_name(
                frame["frame_name"]
            )

            groups[normalized_name].append({
                "frame_id": frame["frame_id"],
                "frame_name": frame["frame_name"],
                "screenshot_path": frame["screenshot_path"],
                "viewport": frame["viewport"],
                "url": frame["url"],
                "http_status": frame["http_status"]
            })

        return {
            "total_frames": manifest["total_frames"],
            "successful": manifest["successful"],
            "groups": dict(groups)
        }

    def export_groups(self, output_path: str):

        result = self.group_frames()

        output = Path(output_path)
        output.parent.mkdir(parents=True, exist_ok=True)

        with open(output, "w") as file:
            json.dump(result, file, indent=4)

        return result


if __name__ == "__main__":

    service = FrameGroupingService(
        "storage/actual/capture_manifest.json"
    )

    result = service.export_groups(
        "storage/analysis/frame_groups.json"
    )

    print("FRAME GROUPING COMPLETE")
    print("Total frames:", result["total_frames"])
    print("Total groups:", len(result["groups"]))
