"""Explicit live-provider smoke checks; outputs are never counted as evaluation."""

import asyncio
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from app.core.config import get_settings
from app.services.analysis import analysis_service
from app.services.illustrations import teaching_cases
from app.schemas.analysis import AnalysisRequest


async def main():
    if not get_settings().groq_api_key:
        print("Live smoke blocked: GROQ_API_KEY is not configured")
        return 2
    destination = ROOT / "evaluation" / "runs" / "smoke"
    destination.mkdir(parents=True, exist_ok=True)
    passed = True
    for case_id, case in teaching_cases().items():
        print(f"Checking live {case['request']['strategy']} contract", flush=True)
        result = await analysis_service.run(
            AnalysisRequest.model_validate(case["request"])
        )
        (destination / f"{case_id}.json").write_text(
            result.model_dump_json(indent=2), encoding="utf-8"
        )
        print(
            f"{case_id}: status={result.status}; attempts={result.provenance.provider_attempts}; hypotheses={len(result.hypotheses)}; safety={result.safety.urgency}",
            flush=True,
        )
        if result.status != "complete":
            passed = False
            print(
                " ".join(
                    w
                    for w in result.warnings
                    if w.startswith("Live analysis unavailable")
                ),
                flush=True,
            )
    return 0 if passed else 1


if __name__ == "__main__":
    sys.exit(asyncio.run(main()))
