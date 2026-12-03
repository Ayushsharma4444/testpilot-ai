from pathlib import Path

from fastapi import APIRouter, HTTPException

from fastapi.responses import FileResponse


router = APIRouter(
    prefix="/api/reports",
    tags=["Reports"],
)

BACKEND_DIR = Path(__file__).resolve().parents[3]

PROJECT_DIR = BACKEND_DIR.parent

REPORT_FILE = (
    PROJECT_DIR
    / "storage/reports/TestPilot_QA_Report.xlsx"
)


@router.get("/latest")
async def download_latest_report():

    if not REPORT_FILE.exists():

        raise HTTPException(
            status_code=404,
            detail="No Excel report available."
        )

    return FileResponse(
        path=str(REPORT_FILE),
        media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        filename="TestPilot_QA_Report.xlsx",
    )