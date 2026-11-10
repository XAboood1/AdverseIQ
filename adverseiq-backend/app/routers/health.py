from fastapi import APIRouter
from app.core.config import get_settings
from app.services.corpus import corpus

router = APIRouter()


@router.get("/health")
async def health_check():
    settings = get_settings()
    return {
        "status": "ok",
        "schema_version": "2.0",
        "corpus_version": corpus.version,
        "provider": "groq",
        "model": settings.groq_model_id,
        "live_enabled": settings.live_analysis_enabled,
        "provider_configured": bool(settings.groq_api_key),
    }
