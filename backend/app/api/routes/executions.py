import asyncio
import json
import os
import uuid

from datetime import datetime, timezone
from pathlib import Path

from fastapi import (
    APIRouter,
    BackgroundTasks,
    HTTPException,
)

from sqlalchemy import select

from app.db.session import AsyncSessionLocal
from app.models import Project, TestRun


router = APIRouter(
    prefix="/api",
    tags=["QA Execution"],
)

# In-memory job registry.
# Production mein isse PostgreSQL/Redis mein move karenge.
QA_JOBS: dict[str, dict] = {}

# Only one pipeline at a time because the current
# pipeline uses shared storage paths.
QA_EXECUTION_LOCK = asyncio.Lock()


def now():
    return datetime.now(timezone.utc).isoformat()


async def run_qa_job(job_id: str, project_id: str):

    job = QA_JOBS[job_id]

    try:

        async with QA_EXECUTION_LOCK:

            job.update({
                "status": "running",
                "started_at": now(),
            })

            # Import after application initialization.
            from app.agents.unified_qa_graph import (
                build_unified_qa_graph,
                archive_previous_artifacts,
                SUMMARY_FILE,
            )

            run_id = uuid.uuid4().hex[:12]

            # Set the currently selected project dynamically.
            previous_project_id = os.environ.get(
                "TESTPILOT_PROJECT_ID"
            )

            os.environ["TESTPILOT_PROJECT_ID"] = project_id

            try:

                # Preserve artifacts from previous runs.
                archive_previous_artifacts(run_id)

                graph = build_unified_qa_graph()

                result = await graph.ainvoke({
                    "run_id": run_id,
                })

            finally:

                if previous_project_id is None:
                    os.environ.pop(
                        "TESTPILOT_PROJECT_ID",
                        None,
                    )
                else:
                    os.environ["TESTPILOT_PROJECT_ID"] = (
                        previous_project_id
                    )

            # Read final unified report.
            summary = {}

            if SUMMARY_FILE.exists():

                summary = json.loads(
                    SUMMARY_FILE.read_text(
                        encoding="utf-8"
                    )
                )

            persistence = summary.get(
                "database_persistence",
                {},
            )

            job.update({
                "status": result.get(
                    "pipeline_status",
                    "partial",
                ),
                "run_id": run_id,
                "test_run_id": persistence.get(
                    "test_run_id"
                ),
                "summary_path": str(SUMMARY_FILE),
                "completed_at": now(),
            })

    except Exception as error:

        job.update({
            "status": "failed",
            "error": str(error),
            "completed_at": now(),
        })


# ==================================================
# START QA EXECUTION
# ==================================================

@router.post("/projects/{project_id}/execute")
async def start_qa_execution(
    project_id: uuid.UUID,
    background_tasks: BackgroundTasks,
):

    # Validate project.
    async with AsyncSessionLocal() as session:

        project = await session.get(
            Project,
            project_id,
        )

        if project is None:

            raise HTTPException(
                status_code=404,
                detail="Project not found",
            )

        if not project.is_active:

            raise HTTPException(
                status_code=400,
                detail="Project is inactive",
            )

    # Prevent concurrent execution.
    active_job = next(
        (
            job
            for job in QA_JOBS.values()
            if job["status"] in ("queued", "running")
        ),
        None,
    )

    if active_job:

        raise HTTPException(
            status_code=409,
            detail="Another QA execution is already running.",
        )

    job_id = uuid.uuid4().hex[:12]

    QA_JOBS[job_id] = {
        "job_id": job_id,
        "project_id": str(project_id),
        "status": "queued",
        "created_at": now(),
        "started_at": None,
        "completed_at": None,
        "test_run_id": None,
        "error": None,
    }

    background_tasks.add_task(
        run_qa_job,
        job_id,
        str(project_id),
    )

    return {
        "message": "QA execution started.",
        "job_id": job_id,
        "project_id": str(project_id),
        "status": "queued",
    }


# ==================================================
# GET JOB STATUS
# ==================================================

@router.get("/qa/jobs/{job_id}")
async def get_qa_job_status(job_id: str):

    job = QA_JOBS.get(job_id)

    if job is None:

        raise HTTPException(
            status_code=404,
            detail="QA job not found",
        )

    return job


# ==================================================
# GET LATEST EXECUTION
# ==================================================

@router.get("/projects/{project_id}/latest-run")
async def get_latest_run(project_id: uuid.UUID):

    async with AsyncSessionLocal() as session:

        result = await session.scalar(
            select(TestRun)
            .where(TestRun.project_id == project_id)
            .order_by(TestRun.created_at.desc())
            .limit(1)
        )

        if result is None:

            raise HTTPException(
                status_code=404,
                detail="No test runs found.",
            )

        return {
            "id": str(result.id),
            "project_id": str(result.project_id),
            "status": result.status,
            "visual_verdict": result.visual_verdict,
            "functional_status": result.functional_status,
            "created_at": result.created_at,
        }