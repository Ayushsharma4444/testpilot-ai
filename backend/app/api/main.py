from contextlib import asynccontextmanager

from fastapi import FastAPI, HTTPException

from sqlalchemy import text

from app.db.session import engine
from app.api.routes.qa import router as qa_router
from fastapi.middleware.cors import CORSMiddleware
from app.api.routes.executions import (
    router as execution_router,
)
from app.api.routes.reports import (
    router as reports_router,
)
from app.api.routes.test_case_suites import (
    router as test_case_suite_router,
)
from app.api.routes.screens import router as screens_router
from app.api.routes.screen_documents import (
    router as screen_documents_router,
)
from app.api.routes.screen_requirements import (
    router as screen_requirements_router,
)
from app.api.routes.screen_test_cases import (
    router as screen_test_cases_router,
)
from app.api.routes.screen_test_design import (
    router as screen_test_design_router,
)
from app.api.routes.screen_functional_execution import (
    router as screen_functional_execution_router,
)
from app.api.routes.screen_qa_runs import (
    router as screen_qa_runs_router,
)
from app.api.routes.screen_findings import (
    router as screen_findings_router,
)
from app.api.routes.project_qa_runs import (
    router as project_qa_runs_router,
)
from app.api.routes.screen_reports import (
    router as screen_reports_router,
)
from app.api.routes.project_reports import (
    router as project_reports_router,
)




@asynccontextmanager
async def lifespan(app: FastAPI):

    print("TestPilot API starting...")

    yield

    await engine.dispose()

    print("TestPilot API stopped.")


app = FastAPI(
    title="TestPilot AI API",
    description="AI-powered Visual and Functional QA Platform",
    version="1.0.0",
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=[
        "http://localhost:3000",
        "http://127.0.0.1:3000",
    ],
    allow_credentials=False,
    allow_methods=["GET", "POST", "PATCH", "DELETE", "OPTIONS"],
    allow_headers=["*"],
)

app.include_router(qa_router)
app.include_router(execution_router)
app.include_router(reports_router)
# app.include_router(test_case_suite_router)
app.include_router(screens_router)
app.include_router(screen_documents_router)
app.include_router(screen_requirements_router)
app.include_router(
    screen_test_cases_router
)
app.include_router(
    screen_test_design_router
)
app.include_router(
    screen_functional_execution_router
)
app.include_router(
    screen_qa_runs_router
)
app.include_router(
    screen_findings_router
)
app.include_router(project_qa_runs_router)
app.include_router(
    screen_reports_router
)
app.include_router(
    project_reports_router
)


@app.get("/")
async def root():

    return {
        "project": "TestPilot AI",
        "message": "TestPilot API is running",
        "status": "healthy",
    }


@app.get("/health")
async def health():

    return {
        "status": "healthy",
        "service": "TestPilot API",
    }


@app.get("/health/db")
async def database_health():

    try:

        async with engine.connect() as connection:

            await connection.execute(
                text("SELECT 1")
            )

        return {
            "status": "connected",
            "database": "PostgreSQL",
        }

    except Exception as error:

        raise HTTPException(
            status_code=503,
            detail="PostgreSQL connection failed",
        ) from error