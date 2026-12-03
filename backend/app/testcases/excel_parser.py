import re

from collections import OrderedDict
from io import BytesIO

from openpyxl import load_workbook

from app.services.dr_pdf_service import normalize_dr_reference


MAX_DATA_ROWS = 5000

MAX_WORKBOOK_SIZE = 10 * 1024 * 1024

ALLOWED_PRIORITY = {
    "critical": "Critical",
    "high": "High",
    "medium": "Medium",
    "low": "Low",
    "p1": "Critical",
    "p2": "High",
    "p3": "Medium",
    "p4": "Low",
}

ALLOWED_SEVERITY = {
    "critical": "Critical",
    "high": "High",
    "medium": "Medium",
    "low": "Low",
}

REQUIRED_COLUMNS = [
    "test_tracebility_id",
    "test_scenerio",
    "dr_no",
    "step_no",
    "test_step",
    "expected_result",
    "priority",
    "severity",
    "team",
]

HEADER_ALIASES = {
    "test_traceability_id": "test_tracebility_id",
    "test_scenario": "test_scenerio",
}


def normalize_header(value: str) -> str:

    value = str(value).strip().casefold()

    value = re.sub(
        r"[\s\-]+",
        "_",
        value,
    )

    return HEADER_ALIASES.get(
        value,
        value,
    )


def get_cell_text(value) -> str:

    if value is None:
        return ""

    if isinstance(value, float) and value.is_integer():
        return str(int(value))

    return str(value).strip()


def normalize_priority(value: str) -> str | None:

    return ALLOWED_PRIORITY.get(
        value.strip().casefold()
    )


def normalize_severity(value: str) -> str | None:

    return ALLOWED_SEVERITY.get(
        value.strip().casefold()
    )


def parse_step_number(value) -> int | None:

    if value is None:
        return None

    try:

        number = float(value)

        if not number.is_integer():
            return None

        number = int(number)

        if number <= 0:
            return None

        return number

    except (ValueError, TypeError):

        return None


def parse_test_case_workbook(
    content: bytes,
) -> dict:

    errors = []
    warnings = []

    if len(content) > MAX_WORKBOOK_SIZE:

        return {
            "valid": False,
            "errors": ["Workbook exceeds 10 MB."],
            "warnings": [],
            "cases": [],
        }

    try:

        workbook = load_workbook(
            BytesIO(content),
            read_only=True,
            data_only=False,
            keep_links=False,
        )

    except Exception:

        return {
            "valid": False,
            "errors": [
                "Unable to read Excel workbook. "
                "Please upload a valid .xlsx file."
            ],
            "warnings": [],
            "cases": [],
        }

    try:

        # Exactly one worksheet is supported.
        if len(workbook.worksheets) != 1:

            return {
                "valid": False,
                "errors": [
                    "Workbook must contain exactly one worksheet."
                ],
                "warnings": [],
                "cases": [],
            }

        sheet = workbook.worksheets[0]

        if sheet.sheet_state != "visible":

            return {
                "valid": False,
                "errors": [
                    "The TestCases worksheet must be visible."
                ],
                "warnings": [],
                "cases": [],
            }

        if sheet.max_column > 50:

            return {
                "valid": False,
                "errors": [
                    "Workbook contains too many columns."
                ],
                "warnings": [],
                "cases": [],
            }

        if sheet.max_row < 2:

            return {
                "valid": False,
                "errors": [
                    "Workbook must contain a header and data rows."
                ],
                "warnings": [],
                "cases": [],
            }

        header_cells = next(
            sheet.iter_rows(
                min_row=1,
                max_row=1,
            )
        )

        header_values = []

        for cell in header_cells:

            if cell.data_type == "f":

                errors.append(
                    "Formula cells are not allowed in headers."
                )

                continue

            header_values.append(
                normalize_header(cell.value)
                if cell.value is not None
                else ""
            )

        if errors:

            return {
                "valid": False,
                "errors": errors,
                "warnings": warnings,
                "cases": [],
            }

        positions = {}

        for index, header in enumerate(header_values):

            if not header:
                continue

            if header in positions:

                errors.append(
                    f"Duplicate column: {header}"
                )

                continue

            positions[header] = index

        missing_columns = [
            column
            for column in REQUIRED_COLUMNS
            if column not in positions
        ]

        if missing_columns:

            errors.append(
                "Missing required columns: "
                + ", ".join(missing_columns)
            )

        if errors:

            return {
                "valid": False,
                "errors": errors,
                "warnings": warnings,
                "cases": [],
                "sheet_name": sheet.title,
            }

        grouped_cases = OrderedDict()

        data_row_count = 0

        for row_number, row in enumerate(
            sheet.iter_rows(min_row=2),
            start=2,
        ):

            values = [
                cell.value
                for cell in row
            ]

            if all(
                value is None
                or str(value).strip() == ""
                for value in values
            ):
                continue

            data_row_count += 1

            if data_row_count > MAX_DATA_ROWS:

                errors.append(
                    f"Maximum {MAX_DATA_ROWS} non-empty rows allowed."
                )

                break

            for cell in row:

                if cell.data_type == "f":

                    errors.append(
                        f"Row {row_number}: Formula cells are not allowed."
                    )

                    break

            if errors and len(errors) > 200:
                break

            if any(
                cell.data_type == "f"
                for cell in row
            ):
                continue

            record = {

                column: (
                    get_cell_text(
                        values[positions[column]]
                    )
                    if positions[column] < len(values)
                    else ""
                )

                for column in REQUIRED_COLUMNS

            }

            required_text_fields = [
                "test_tracebility_id",
                "test_scenerio",
                "dr_no",
                "test_step",
                "expected_result",
                "priority",
                "severity",
                "team",
            ]

            missing_values = [
                field
                for field in required_text_fields
                if not record[field]
            ]

            if missing_values:

                errors.append(
                    f"Row {row_number}: Missing values: "
                    + ", ".join(missing_values)
                )

                continue

            traceability_id = (
                record["test_tracebility_id"].upper()
            )

            scenario = record["test_scenerio"]

            dr_no = normalize_dr_reference(
                record["dr_no"]
            )

            priority = normalize_priority(
                record["priority"]
            )

            severity = normalize_severity(
                record["severity"]
            )

            step_no = parse_step_number(
                record["step_no"]
            )

            if not priority:

                errors.append(
                    f"Row {row_number}: Invalid priority. "
                    "Allowed: P1, P2, P3, P4 or Critical, High, Medium, Low."
                )

                continue

            if not severity:

                errors.append(
                    f"Row {row_number}: Invalid severity. "
                    "Allowed: Critical, High, Medium, Low."
                )

                continue

            if step_no is None:

                errors.append(
                    f"Row {row_number}: step_no must be a positive integer."
                )

                continue

            if traceability_id not in grouped_cases:

                grouped_cases[traceability_id] = {

                    "traceability_id": traceability_id,

                    "scenario": scenario,

                    "dr_no": dr_no,

                    "priority": priority,

                    "severity": severity,

                    "team": record["team"],

                    "steps": [],

                }

            test_case = grouped_cases[
                traceability_id
            ]

            consistency_fields = {

                "scenario": scenario,

                "dr_no": dr_no,

                "priority": priority,

                "severity": severity,

                "team": record["team"],

            }

            for field, current_value in consistency_fields.items():

                if test_case[field] != current_value:

                    errors.append(
                        f"Row {row_number}: Inconsistent {field} "
                        f"for test case {traceability_id}."
                    )

            if any(
                step["step_no"] == step_no
                for step in test_case["steps"]
            ):

                errors.append(
                    f"Row {row_number}: Duplicate step_no "
                    f"{step_no} for {traceability_id}."
                )

                continue

            test_case["steps"].append({

                "step_no": step_no,

                "test_step": record["test_step"],

                "expected_result": record["expected_result"],

            })

        for case in grouped_cases.values():

            case["steps"].sort(
                key=lambda item: item["step_no"]
            )

            expected_sequence = list(
                range(
                    1,
                    len(case["steps"]) + 1,
                )
            )

            actual_sequence = [
                step["step_no"]
                for step in case["steps"]
            ]

            if actual_sequence != expected_sequence:

                errors.append(
                    f"{case['traceability_id']}: Step sequence "
                    "must start at 1 and remain contiguous."
                )

        if data_row_count == 0:

            errors.append(
                "No test case data rows found."
            )

        if not grouped_cases:

            errors.append(
                "No valid test cases found."
            )

        if len(errors) > 200:

            errors = errors[:200]

            warnings.append(
                "Additional validation errors were omitted."
            )

        valid = len(errors) == 0

        cases = (
            list(grouped_cases.values())
            if valid
            else []
        )

        return {

            "valid": valid,

            "sheet_name": sheet.title,

            "errors": errors,

            "warnings": warnings,

            "cases": cases,

            "total_test_cases": len(cases),

            "total_steps": sum(
                len(case["steps"])
                for case in cases
            ),

            "total_data_rows": data_row_count,

        }

    finally:

        workbook.close()