import asyncio
import json
from contextlib import suppress
from fastapi import APIRouter, HTTPException, Request
from fastapi.responses import StreamingResponse
from app.schemas.analysis import AnalysisRequest, AnalysisResult, Strategy
from app.services.analysis import analysis_service
from app.services.illustrations import illustration
from app.core.limits import admission

router = APIRouter()


@router.post("/analyze", response_model=AnalysisResult)
async def analyze(body: AnalysisRequest, request: Request):
    await admission.enter(request.client.host if request.client else "unknown")
    try:
        return await analysis_service.run(body)
    finally:
        await admission.leave()


@router.post("/analyze/stream")
async def analyze_stream(body: AnalysisRequest, request: Request):
    await admission.enter(request.client.host if request.client else "unknown")

    async def events():
        queue = asyncio.Queue()

        async def emit(kind, data):
            await queue.put((kind, data))

        task = asyncio.create_task(analysis_service.run(body, on_event=emit))
        try:
            while True:
                if await request.is_disconnected():
                    break
                try:
                    kind, data = await asyncio.wait_for(queue.get(), timeout=1)
                except asyncio.TimeoutError:
                    if task.done():
                        await task
                        break
                    yield ": processing\n\n"
                    continue
                yield f"event: {kind}\ndata: {json.dumps(data)}\n\n"
                if kind == "result":
                    break
        except asyncio.CancelledError:
            raise
        except Exception:
            # Never leak an exception, provider response or submitted case into logs.
            yield 'event: error\ndata: {"message":"Analysis interrupted; no final result is available."}\n\n'
        finally:
            task.cancel()
            with suppress(asyncio.CancelledError, Exception):
                await task
            await admission.leave()

    return StreamingResponse(
        events(),
        media_type="text/event-stream",
        headers={"Cache-Control": "no-cache, no-store", "X-Accel-Buffering": "no"},
    )


@router.get("/cases/{case_id}", response_model=AnalysisResult)
async def get_demo_case(case_id: str, strategy: Strategy | None = None):
    result = illustration(case_id, strategy)
    if result is None:
        raise HTTPException(404, "Unknown teaching illustration")
    return result
