from collections import defaultdict

from app.services.dr_pdf_service import (
    normalize_dr_reference,
)


def build_test_case_coverage(
    cases: list[dict],
    requirements: list,
) -> dict:

    requirements_by_dr = defaultdict(list)

    unreferenced_requirements = []

    for requirement in requirements:

        if not requirement.dr_no:

            unreferenced_requirements.append(
                requirement
            )

            continue

        normalized_dr = normalize_dr_reference(
            requirement.dr_no
        )

        requirements_by_dr[normalized_dr].append(
            requirement
        )

    test_cases_by_dr = defaultdict(list)

    enriched_cases = []

    unmapped_test_cases = []

    unknown_dr_references = set()

    ambiguous_dr_references = set()

    for case in cases:

        dr_no = normalize_dr_reference(
            case["dr_no"]
        )

        matching_requirements = (
            requirements_by_dr.get(dr_no, [])
        )

        enriched_case = {
            **case
        }

        if len(matching_requirements) == 1:

            requirement = matching_requirements[0]

            enriched_case["requirement_id"] = str(
                requirement.id
            )

            enriched_case["mapping_status"] = "mapped"

            test_cases_by_dr[dr_no].append(
                case["traceability_id"]
            )

        elif len(matching_requirements) > 1:

            enriched_case["requirement_id"] = None

            enriched_case["mapping_status"] = "ambiguous"

            ambiguous_dr_references.add(dr_no)

            unmapped_test_cases.append(
                enriched_case["traceability_id"]
            )

        else:

            enriched_case["requirement_id"] = None

            enriched_case["mapping_status"] = "unmapped"

            unknown_dr_references.add(dr_no)

            unmapped_test_cases.append(
                enriched_case["traceability_id"]
            )

        enriched_cases.append(
            enriched_case
        )

    requirement_coverage = []

    covered_count = 0

    not_covered_count = 0

    for requirement in requirements:

        if not requirement.dr_no:

            continue

        dr_no = normalize_dr_reference(
            requirement.dr_no
        )

        matching = test_cases_by_dr.get(
            dr_no,
            [],
        )

        if len(requirements_by_dr[dr_no]) > 1:

            status = "ambiguous"

        elif matching:

            status = "covered"

            covered_count += 1

        else:

            status = "not_covered"

            not_covered_count += 1

        requirement_coverage.append({

            "requirement_id": str(requirement.id),

            "dr_no": requirement.dr_no,

            "title": requirement.title,

            "requirement_type": requirement.requirement_type,

            "status": status,

            "linked_test_cases": matching,

            "source_pages": requirement.source_pages or [],

        })

    traceable_requirement_count = len(
        requirement_coverage
    )

    if traceable_requirement_count:

        coverage_percentage = round(
            covered_count
            / traceable_requirement_count
            * 100,
            2,
        )

    else:

        coverage_percentage = 0.0

    total_test_cases = len(cases)

    mapped_test_cases = sum(
        1
        for item in enriched_cases
        if item["mapping_status"] == "mapped"
    )

    return {

        "coverage_status": (
            "ready"
            if requirements
            else "dr_not_understood"
        ),

        "total_requirements": len(requirements),

        "traceable_requirements": (
            traceable_requirement_count
        ),

        "unreferenced_requirements": len(
            unreferenced_requirements
        ),

        "covered_requirements": covered_count,

        "not_covered_requirements": not_covered_count,

        "coverage_percentage": coverage_percentage,

        "total_test_cases": total_test_cases,

        "mapped_test_cases": mapped_test_cases,

        "unmapped_test_cases": len(
            unmapped_test_cases
        ),

        "unmapped_test_case_ids": unmapped_test_cases,

        "unknown_dr_references": sorted(
            unknown_dr_references
        ),

        "ambiguous_dr_references": sorted(
            ambiguous_dr_references
        ),

        "requirements": requirement_coverage,

        "cases": enriched_cases,

    }