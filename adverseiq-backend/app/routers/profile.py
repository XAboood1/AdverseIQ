from fastapi import APIRouter, HTTPException

router = APIRouter()


@router.post("/profile/analyze")
@router.post("/profile/analyze/stream")
async def retired_profile():
    raise HTTPException(
        410,
        "The profile workflow is retired. Use /api/analyze or /api/analyze/stream with schema version 2.",
    )
