"""Focused live smoke check; not part of the evaluation sample."""

import asyncio
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from app.services.illustrations import illustration
from app.services.analysis import analysis_service
from app.schemas.analysis import AnalysisRequest


async def main():
    if "--pilot-case" in sys.argv:
        from evaluation.build_cases import build

        request = AnalysisRequest.model_validate(build()["pilot"][0]["request"])
    else:
        request = illustration("serotonin").request
    result = await analysis_service.run(request)
    print(
        f"Hypothesis live status: {result.status}; attempts: {result.provenance.provider_attempts}"
    )
    if result.status != "complete":
        print(
            " ".join(
                w for w in result.warnings if w.startswith("Live analysis unavailable")
            )
        )
    return 0 if result.status == "complete" else 1


if __name__ == "__main__":
    sys.exit(asyncio.run(main()))
