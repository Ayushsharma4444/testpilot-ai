from contextlib import asynccontextmanager

from fastapi import FastAPI, HTTPException

from sqlalchemy import text

from app.db.session import engine
from app.api.routes.qa import router as qa_router
from fastapi.middleware.cors import CORSMiddleware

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