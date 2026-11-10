from datetime import datetime, timezone
from fastapi import APIRouter, HTTPException
from fastapi.responses import Response
from app.schemas.analysis import AnalysisRequest, AnalysisResult, StrictModel
from app.services.export_validation import validate_export
from app.services.pdf_generator import generate_pdf
from app.services.analysis import analysis_service

router = APIRouter(prefix="/export")


class ExportRequest(StrictModel):
    result: AnalysisResult
    request: AnalysisRequest


async def checked(body):
    try:
        return validate_export(
            body.request, body.result, await analysis_service.prepare(body.request)
        )
    except ValueError:
        raise HTTPException(
            422,
            "The report is inconsistent with its inputs or cannot pass export verification",
        ) from None


@router.post("/pdf")
async def export_pdf(body: ExportRequest):
    result = await checked(body)
    return Response(
        generate_pdf(result),
        media_type="application/pdf",
        headers={
            "Content-Disposition": 'attachment; filename="AdverseIQ_Synthetic_Report.pdf"'
        },
    )


@router.post("/json")
async def export_json(body: ExportRequest):
    result = await checked(body)
    import json

    payload = {
        "meta": {
            "export_timestamp": datetime.now(timezone.utc).isoformat(),
            "schema_version": "2.0",
            "clinical_record": False,
        },
        "request": body.request.model_dump(mode="json"),
        "result": result.model_dump(mode="json"),
    }
    return Response(
        json.dumps(payload, ensure_ascii=False, indent=2),
        media_type="application/json",
        headers={
            "Content-Disposition": 'attachment; filename="AdverseIQ_Synthetic_Analysis.json"'
        },
    )
