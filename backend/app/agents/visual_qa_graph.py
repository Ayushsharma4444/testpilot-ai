import asyncio
import json

from pathlib import Path
from typing import TypedDict, Any

from langgraph.graph import StateGraph, START, END

from app.agents.test_copilot_vision import (
    get_image_pair,
    analyze_images
)


# Project paths
BACKEND_DIR = Path(__file__).resolve().parents[2]

PROJECT_DIR = BACKEND_DIR.parent

OUTPUT_DIR = (
    PROJECT_DIR / "storage/diff/ai_analysis"
)

OUTPUT_FILE = (
    OUTPUT_DIR / "langgraph_report.json"
)


# -----------------------------------------
# GRAPH STATE
# -----------------------------------------

class VisualQAState(TypedDict, total=False):

    status: str

    frame_id: str

    frame_name: str

    figma_path: str

    actual_path: str

    metrics: dict[str, Any]

    analysis: str

    error: str

    output_path: str


# -----------------------------------------
# NODE 1: FRAME SELECTOR
# -----------------------------------------

def select_frame_node(state: VisualQAState):

    print("\n[NODE 1] Selecting frame...")

    try:

        pair = get_image_pair()

        print("Frame selected:", pair["frame_name"])

        return {
            "status": "selected",

            "frame_id": pair["frame_id"],

            "frame_name": pair["frame_name"],

            "figma_path": str(pair["figma_path"]),

            "actual_path": str(pair["actual_path"]),

            "metrics": pair["metrics"]
        }

    except Exception as error:

        print("Frame selection failed:", error)

        return {
            "status": "selection_failed",
            "error": str(error)
        }


# -----------------------------------------
# NODE 2: COPILOT VISUAL ANALYSIS
# -----------------------------------------

async def copilot_analysis_node(state: VisualQAState):

    print("\n[NODE 2] GitHub Copilot analysis started...")

    try:

        pair = {

            "frame_id": state["frame_id"],

            "frame_name": state["frame_name"],

            "figma_path": Path(state["figma_path"]),

            "actual_path": Path(state["actual_path"]),

            "metrics": state["metrics"]
        }

        analysis = await analyze_images(pair)

        print("Copilot analysis completed.")

        return {
            "status": "analysis_completed",
            "analysis": analysis
        }

    except Exception as error:

        print("Copilot analysis failed:", error)

        return {
            "status": "analysis_failed",
            "error": str(error)
        }


# -----------------------------------------
# NODE 3: REPORT GENERATOR
# -----------------------------------------

def generate_report_node(state: VisualQAState):

    print("\n[NODE 3] Generating report...")

    OUTPUT_DIR.mkdir(
        parents=True,
        exist_ok=True
    )

    report = {

        "project": "TestPilot AI",

        "status": state.get("status"),

        "frame": {

            "id": state.get("frame_id"),

            "name": state.get("frame_name")
        },

        "screenshots": {

            "figma": state.get("figma_path"),

            "actual": state.get("actual_path")
        },

        "metrics": state.get("metrics"),

        "ai_analysis": state.get("analysis"),

        "error": state.get("error")
    }

    OUTPUT_FILE.write_text(
        json.dumps(
            report,
            indent=4
        ),
        encoding="utf-8"
    )

    print("Report generated:", OUTPUT_FILE)

    return {
        "output_path": str(OUTPUT_FILE)
    }


# -----------------------------------------
# CONDITIONAL ROUTING
# -----------------------------------------

def route_after_selection(state: VisualQAState):

    if state.get("status") == "selected":

        return "analyze"

    return "report"


# -----------------------------------------
# BUILD GRAPH
# -----------------------------------------

def build_visual_qa_graph():

    workflow = StateGraph(VisualQAState)

    workflow.add_node(
        "select_frame",
        select_frame_node
    )

    workflow.add_node(
        "analyze",
        copilot_analysis_node
    )

    workflow.add_node(
        "report",
        generate_report_node
    )

    workflow.add_edge(
        START,
        "select_frame"
    )

    workflow.add_conditional_edges(

        "select_frame",

        route_after_selection,

        {
            "analyze": "analyze",
            "report": "report"
        }
    )

    workflow.add_edge(
        "analyze",
        "report"
    )

    workflow.add_edge(
        "report",
        END
    )

    return workflow.compile()


# -----------------------------------------
# RUN GRAPH
# -----------------------------------------

async def main():

    print("\n======================================")

    print("      TESTPILOT AI LANGGRAPH")

    print("======================================")

    graph = build_visual_qa_graph()

    result = await graph.ainvoke(
        {
            "status": "started"
        }
    )

    print("\n========== FINAL RESULT ==========")

    print("Status:", result.get("status"))

    print("Frame:", result.get("frame_name"))

    print("Report:", result.get("output_path"))

    print("\nLangGraph execution completed!")


if __name__ == "__main__":

    asyncio.run(main())