from pathlib import Path

from fastapi import APIRouter
from fastapi.responses import FileResponse


router = APIRouter(prefix="/demo", tags=["demo"])

CAMERA_DEMO_PATH = Path(__file__).resolve().parents[2] / "static" / "camera_demo.html"


@router.get("/camera", include_in_schema=False)
async def camera_demo() -> FileResponse:
    return FileResponse(CAMERA_DEMO_PATH, media_type="text/html")
