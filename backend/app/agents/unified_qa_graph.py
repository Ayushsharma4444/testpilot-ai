import asyncio
import json
import sys

from datetime import datetime, timezone
from pathlib import Path
from typing import TypedDict
from uuid import uuid4
import shutil

from langgraph.graph import StateGraph, START, END
from app.services.database_persistence import (
    persist_unified_qa_summary,
)


# --------------------------------------------------
# PATHS
# --------------------------------------------------

BACKEND_DIR = Path(__file__).resolve().parents[2]
PROJECT_DIR = BACKEND_DIR.parent

STORAGE_DIR = PROJECT_DIR / "storage"

LOG_DIR = STORAGE_DIR / "reports" / "logs"

SUMMARY_FILE = (
    STORAGE_DIR / "reports" / "unified_qa_summary.json"
)

COMPARISON_FILE = (
    STORAGE_DIR / "diff" / "comparison_report.json"
)

AI_REPORT_FILE = (
    STORAGE_DIR / "diff" / "ai_analysis"
    / "structured_vision_analysis.json"
)

PROCESSED_REPORT_FILE = (
    STORAGE_DIR / "diff" / "ai_analysis"
    / "processed_findings.json"
)

FUNCTIONAL_REPORT_FILE = (
    STORAGE_DIR / "actual" / "functional"
    / "functional_test_report.json"
)


# --------------------------------------------------
# STATE
# --------------------------------------------------

class UnifiedQAState(TypedDict, total=False):

    run_id: str

    capture_status: str
    capture_log: str
    capture_output: str

    compare_status: str
    compare_log: str
    compare_output: str

    visual_analysis_status: str
    visual_analysis_log: str
    visual_analysis_output: str

    finding_processor_status: str
    finding_processor_log: str
    finding_processor_output: str

    functional_tests_status: str
    functional_tests_log: str
    functional_tests_output: str

    excel_report_status: str
    excel_report_log: str
    excel_report_output: str

    report_ready: bool

    pipeline_status: str
    summary_path: str

    database_persistence_status: str
    database_persistence_output: str
    database_test_run_id: str

def archive_previous_artifacts(run_id: str):

    archive_dir = (
        STORAGE_DIR
        / "reports"
        / "archive"
        / run_id
    )

    artifacts = [
        COMPARISON_FILE,
        AI_REPORT_FILE,
        PROCESSED_REPORT_FILE,
        FUNCTIONAL_REPORT_FILE,
        SUMMARY_FILE,
        STORAGE_DIR / "actual/capture_manifest.json",
        STORAGE_DIR / "reports/TestPilot_QA_Report.xlsx",
    ]

    for source in artifacts:

        if not source.exists():
            continue

        relative_path = source.relative_to(STORAGE_DIR)

        destination = archive_dir / relative_path

        destination.parent.mkdir(
            parents=True,
            exist_ok=True,
        )

        shutil.move(
            str(source),
            str(destination),
        )

        print(
            f"Archived previous artifact: {relative_path}"
        )

# --------------------------------------------------
# MODULE EXECUTOR
# --------------------------------------------------

async def run_module(
    module_name: str,
    stage_name: str,
    state: UnifiedQAState,
):

    run_id = state.get("run_id", "unknown")

    LOG_DIR.mkdir(
        parents=True,
        exist_ok=True,
    )

    log_file = LOG_DIR / f"{run_id}_{stage_name}.log"

    print(
        f"\n========== RUNNING {stage_name.upper()} ==========\n"
    )

    process = await asyncio.create_subprocess_exec(
        sys.executable,
        "-m",
        module_name,
        cwd=str(BACKEND_DIR),
        stdout=asyncio.subprocess.PIPE,
        stderr=asyncio.subprocess.STDOUT,
    )

    try:

        output, _ = await asyncio.wait_for(
            process.communicate(),
            timeout=900,
        )

        return_code = process.returncode

    except asyncio.TimeoutError:

        process.kill()

        await process.wait()

        output = b"Execution timed out after 15 minutes."

        return_code = -1

    output_text = output.decode(
        "utf-8",
        errors="replace",
    )

    log_file.write_text(
        output_text,
        encoding="utf-8",
    )

    status = (
        "success"
        if return_code == 0
        else "failed"
    )

    print(output_text[-3000:])

    print(
        f"\n{stage_name.upper()} STATUS: {status.upper()}"
    )

    return {
        f"{stage_name}_status": status,
        f"{stage_name}_log": str(log_file),
        f"{stage_name}_output": output_text[-4000:],
    }


# --------------------------------------------------
# NODE 1 — SCREENSHOT CAPTURE
# --------------------------------------------------

async def capture_node(state: UnifiedQAState):

    return await run_module(
        "app.browser.capture_screenshots",
        "capture",
        state,
    )


# --------------------------------------------------
# NODE 2 — OPENCV COMPARISON
# --------------------------------------------------

async def comparison_node(state: UnifiedQAState):

    return await run_module(
        "app.vision.compare_screenshots",
        "compare",
        state,
    )


# --------------------------------------------------
# NODE 3 — COPILOT VISUAL ANALYSIS
# --------------------------------------------------

async def visual_analysis_node(state: UnifiedQAState):

    if state.get("compare_status") != "success":

        return {
            "visual_analysis_status": "skipped",
            "visual_analysis_output": (
                "Skipped because visual comparison failed."
            ),
        }

    return await run_module(
        "app.agents.structured_vision_analysis",
        "visual_analysis",
        state,
    )


# --------------------------------------------------
# NODE 4 — FINDING PROCESSOR
# --------------------------------------------------

async def finding_processor_node(state: UnifiedQAState):

    if state.get("visual_analysis_status") != "success":

        return {
            "finding_processor_status": "skipped",
            "finding_processor_output": (
                "Skipped because AI visual analysis failed."
            ),
        }

    return await run_module(
        "app.services.finding_processor",
        "finding_processor",
        state,
    )


# --------------------------------------------------
# NODE 5 — FUNCTIONAL TESTING
# --------------------------------------------------

async def functional_tests_node(state: UnifiedQAState):

    return await run_module(
        "app.browser.functional_tests",
        "functional_tests",
        state,
    )


# --------------------------------------------------
# NODE 6 — REPORT GATE
# --------------------------------------------------

def report_gate_node(state: UnifiedQAState):

    required_stages = [
        "capture_status",
        "compare_status",
        "visual_analysis_status",
        "finding_processor_status",
        "functional_tests_status",
    ]

    ready = all(
        state.get(stage) == "success"
        for stage in required_stages
    )

    return {
        "report_ready": ready
    }


def route_after_gate(state: UnifiedQAState):

    if state.get("report_ready"):

        return "generate_report"

    return "finalize"


# --------------------------------------------------
# NODE 7 — EXCEL REPORT
# --------------------------------------------------

async def excel_report_node(state: UnifiedQAState):

    return await run_module(
        "app.reporting.generate_excel_report",
        "excel_report",
        state,
    )


# --------------------------------------------------
# HELPERS FOR FINAL REPORT
# --------------------------------------------------

def load_json_if_exists(path: Path):

    if not path.exists():
        return {}

    try:

        return json.loads(
            path.read_text(encoding="utf-8")
        )

    except (json.JSONDecodeError, OSError):

        return {}


# --------------------------------------------------
# NODE 8 — FINAL UNIFIED SUMMARY
# --------------------------------------------------

def finalize_node(state: UnifiedQAState):

    comparison = (
        load_json_if_exists(COMPARISON_FILE)
        if state.get("compare_status") == "success"
        else {}
    ) 

    ai_report = (
        load_json_if_exists(AI_REPORT_FILE)
        if state.get("visual_analysis_status") == "success"
        else {}
    )

    findings = (
        load_json_if_exists(PROCESSED_REPORT_FILE)
        if state.get("finding_processor_status") == "success"
        else {}
    )

    functional = (
        load_json_if_exists(FUNCTIONAL_REPORT_FILE)
        if state.get("functional_tests_status") == "success"
        else {}
    )

    analysis = ai_report.get("analysis", {})

    functional_summary = functional.get(
        "summary", {}
    )

    stages = {
        "capture": state.get("capture_status", "not_run"),
        "comparison": state.get("compare_status", "not_run"),
        "visual_analysis": state.get(
            "visual_analysis_status",
            "not_run",
        ),
        "finding_processor": state.get(
            "finding_processor_status",
            "not_run",
        ),
        "functional_tests": state.get(
            "functional_tests_status",
            "not_run",
        ),
        "excel_report": state.get(
            "excel_report_status",
            "not_run",
        ),
    }

    execution_failures = [
        stage
        for stage, status in stages.items()
        if status in ("failed", "skipped")
    ]

    if execution_failures:

        pipeline_status = "partial"

    elif functional_summary.get("overall_status") == "failed":

        pipeline_status = "completed_with_test_failures"

    elif functional_summary.get("overall_status") == "warning":

        pipeline_status = "completed_with_warnings"

    else:

        pipeline_status = "completed"

    ai_statistics = findings.get(
        "statistics", {}
    )

    unified_report = {

        "project": "TestPilot AI",

        "run_id": state.get("run_id"),

        "generated_at": datetime.now(
            timezone.utc
        ).isoformat(),

        "pipeline_status": pipeline_status,

        "stages": stages,

        "visual_qa": {

            "page_verdict": analysis.get(
                "result",
                "not_available",
            ),

            "confidence": analysis.get(
                "confidence"
            ),

            "summary": analysis.get(
                "summary", ""
            ),

            "comparison": {

                "total_frames": comparison.get(
                    "total_figma_frames"
                ),

                "compared": comparison.get(
                    "compared"
                ),

                "average_ssim": comparison.get(
                    "average_ssim"
                ),

                "average_pixel_difference": comparison.get(
                    "average_pixel_difference"
                ),
            },

            "finding_statistics": ai_statistics,
        },

        "functional_qa": {

            "summary": functional_summary,

            "diagnostics": functional.get(
                "diagnostics", {}
            ),
        },

        "artifacts": {

            "comparison_report": str(
                COMPARISON_FILE
            ),

            "ai_analysis": str(
                AI_REPORT_FILE
            ),

            "processed_findings": str(
                PROCESSED_REPORT_FILE
            ),

            "functional_report": str(
                FUNCTIONAL_REPORT_FILE
            ),

            "excel_report": str(
                STORAGE_DIR / "reports"
                / "TestPilot_QA_Report.xlsx"
            ),

            "execution_logs": {
                stage: state.get(
                    f"{stage}_log"
                )
                for stage in (
                    "capture",
                    "compare",
                    "visual_analysis",
                    "finding_processor",
                    "functional_tests",
                    "excel_report",
                )
            },
        },
    }

    STORAGE_DIR.joinpath(
        "reports"
    ).mkdir(
        parents=True,
        exist_ok=True,
    )

    SUMMARY_FILE.write_text(
        json.dumps(
            unified_report,
            indent=4,
        ),
        encoding="utf-8",
    )

    print("\n========== UNIFIED QA SUMMARY ==========\n")

    print("Pipeline Status:", pipeline_status)

    print(
        "Visual Verdict:",
        unified_report["visual_qa"]["page_verdict"],
    )

    print(
        "Functional Status:",
        functional_summary.get("overall_status"),
    )

    print(
        "AI Bug Candidates:",
        ai_statistics.get("confirmed_bugs", 0),
    )

    print(
        "Functional Passed:",
        functional_summary.get("passed", 0),
    )

    print(
        "Functional Failed:",
        functional_summary.get("failed", 0),
    )

    print("\nUnified Report:", SUMMARY_FILE)

    return {
        "pipeline_status": pipeline_status,
        "summary_path": str(SUMMARY_FILE),
    }



async def persist_results_node(state: UnifiedQAState):

    summary_path = Path(
        state.get("summary_path") or SUMMARY_FILE
    )

    try:

        result = await persist_unified_qa_summary(
            summary_path
        )

        # Add database metadata to unified report.
        summary = load_json_if_exists(
            summary_path
        )

        summary["database_persistence"] = result

        summary_path.write_text(
            json.dumps(summary, indent=4),
            encoding="utf-8",
        )

        return {

            "database_persistence_status": "success",

            "database_persistence_output": json.dumps(
                result,
                indent=4,
            ),

            "database_test_run_id": result.get(
                "test_run_id",
                "",
            ),
        }

    except Exception as error:

        error_message = str(error)

        print(
            "\nDATABASE PERSISTENCE FAILED:",
            error_message,
        )

        return {

            "database_persistence_status": "failed",

            "database_persistence_output": error_message,
        }
# --------------------------------------------------
# GRAPH BUILDER
# --------------------------------------------------

def build_unified_qa_graph():

    workflow = StateGraph(
        UnifiedQAState
    )

    workflow.add_node(
        "capture",
        capture_node,
    )

    workflow.add_node(
        "compare",
        comparison_node,
    )

    workflow.add_node(
        "visual_analysis",
        visual_analysis_node,
    )

    workflow.add_node(
        "finding_processor",
        finding_processor_node,
    )

    workflow.add_node(
        "functional_tests",
        functional_tests_node,
    )

    workflow.add_node(
        "report_gate",
        report_gate_node,
    )

    workflow.add_node(
        "excel_report",
        excel_report_node,
    )

    workflow.add_node(
        "finalize",
        finalize_node,
    )
    workflow.add_node(
        "persist_results",
        persist_results_node,
    )
    workflow.add_edge(
        START,
        "capture",
    )

    # Capture must succeed before comparison.
    workflow.add_conditional_edges(
        "capture",
        lambda state: (
            "continue"
            if state.get("capture_status") == "success"
            else "stop"
        ),
        {
            "continue": "compare",
            "stop": "finalize",
        },
    )

    # After comparison, visual and functional branches
    # execute independently.
    workflow.add_edge(
        "compare",
        "visual_analysis",
    )

    workflow.add_edge(
        "compare",
        "functional_tests",
    )

    workflow.add_edge(
        "visual_analysis",
        "finding_processor",
    )

    # Wait until both branches finish.
    workflow.add_edge(
        [
            "finding_processor",
            "functional_tests",
        ],
        "report_gate",
    )

    workflow.add_conditional_edges(
        "report_gate",
        route_after_gate,
        {
            "generate_report": "excel_report",
            "finalize": "finalize",
        },
    )

    workflow.add_edge(
        "excel_report",
        "finalize",
    )

    workflow.add_edge(
        "finalize",
        "persist_results",
    )

    workflow.add_edge(
        "persist_results",
        END,
    )

    return workflow.compile()


# --------------------------------------------------
# MAIN
# --------------------------------------------------

async def main():

    graph = build_unified_qa_graph()

    run_id = uuid4().hex[:12]

    # Archive old files before starting a new execution.
    archive_previous_artifacts(run_id)

    initial_state = {
        "run_id": run_id,
    }

    print("\n==========================================")
    print("         TESTPILOT AI UNIFIED QA")
    print("==========================================")

    result = await graph.ainvoke(
        initial_state
    )

    print("\n========== EXECUTION COMPLETED ==========")

    print(
        "Pipeline Status:",
        result.get("pipeline_status"),
    )

    print(
        "Unified Report:",
        result.get("summary_path"),
    )


if __name__ == "__main__":

    asyncio.run(main())