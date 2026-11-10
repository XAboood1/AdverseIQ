"""One model and one strict, non-streaming completion; no hidden reasoning retained."""

import asyncio
import re
from groq import AsyncGroq, APIConnectionError, APIStatusError
from pydantic import ValidationError
from app.core.config import get_settings
from app.schemas.analysis import ModelDraft, RapidDraft, MechanismDraft, MysteryDraft


class AnalysisUnavailable(Exception):
    def __init__(self, code: str, attempts=0):
        self.code, self.attempts = code, attempts
        super().__init__(code)


def output_model(strategy):
    return {
        "rapid": RapidDraft,
        "mechanism": MechanismDraft,
        "hypothesis": MysteryDraft,
    }[strategy]


def normalize_draft(parsed):
    """Adapt distinct provider contracts to the shared claim-verification service."""
    data = parsed.model_dump()
    if isinstance(parsed, RapidDraft):
        context = data.pop("interaction_context")
        data["hypotheses"] = [
            {
                "id": "R1",
                "description": context,
                "claims": [],
                "supporting_evidence": [],
                "conflicting_evidence": [],
            }
        ]
    elif isinstance(parsed, MechanismDraft):
        data["hypotheses"] = [
            {
                "id": c["id"],
                "description": c["description"],
                "claims": c["steps"],
                "supporting_evidence": c["supporting_context"],
                "conflicting_evidence": c["limiting_context"],
            }
            for c in data.pop("mechanism_chains")
        ]
    return ModelDraft.model_validate(data)


def strict_schema(strategy="hypothesis"):
    # Pydantic's display titles add tokens but no validation behavior.
    def compact(value):
        if isinstance(value, dict):
            return {k: compact(v) for k, v in value.items() if k != "title"}
        if isinstance(value, list):
            return [compact(v) for v in value]
        return value

    return compact(output_model(strategy).model_json_schema())


class GroqClient:
    async def generate(
        self, system: str, payload: str, strategy: str
    ) -> tuple[ModelDraft, int]:
        settings = get_settings()
        if not settings.live_analysis_enabled:
            raise AnalysisUnavailable("live_analysis_disabled")
        if not settings.groq_api_key:
            raise AnalysisUnavailable("provider_not_configured")
        async with AsyncGroq(
            api_key=settings.groq_api_key,
            max_retries=0,
            timeout=settings.groq_timeout_seconds,
        ) as client:
            for attempt in range(1, 3):
                try:
                    response = await client.chat.completions.create(
                        model=settings.groq_model_id,
                        messages=[
                            {"role": "system", "content": system},
                            {"role": "user", "content": payload},
                        ],
                        response_format={
                            "type": "json_schema",
                            "json_schema": {
                                "name": "adverseiq_analysis",
                                "strict": True,
                                "schema": strict_schema(strategy),
                            },
                        },
                        stream=False,
                        reasoning_effort="medium" if strategy == "rapid" else "high",
                        include_reasoning=False,
                        temperature=0.0,
                        max_completion_tokens=6000,
                    )
                    if (
                        not response.choices
                        or response.choices[0].finish_reason != "stop"
                    ):
                        raise AnalysisUnavailable("incomplete_provider_output", attempt)
                    parsed = output_model(strategy).model_validate_json(
                        response.choices[0].message.content or ""
                    )
                    return normalize_draft(parsed), attempt
                except ValidationError:
                    raise AnalysisUnavailable(
                        "invalid_provider_output", attempt
                    ) from None
                except APIStatusError as exc:
                    # Status and provider error code are safe operational metadata;
                    # never log the error message/body (it may contain generated text).
                    error_code = "unknown"
                    try:
                        raw_code = (
                            exc.response.json().get("error", {}).get("code", "unknown")
                        )
                        if (
                            isinstance(raw_code, str)
                            and raw_code.replace("_", "").isalnum()
                        ):
                            error_code = raw_code[:80]
                    except (ValueError, AttributeError):
                        pass
                    quota = ""
                    if error_code == "json_validate_failed":
                        try:
                            failed = (
                                exc.response.json()
                                .get("error", {})
                                .get("failed_generation", "")
                            )
                            if isinstance(failed, str):
                                # Record structure/length only, never reasoning or prose.
                                quota = f"_chars{len(failed)}_closed{int(failed.rstrip().endswith('}'))}"
                        except (ValueError, AttributeError):
                            pass
                    if exc.status_code == 413 and error_code == "rate_limit_exceeded":
                        try:
                            message = (
                                exc.response.json().get("error", {}).get("message", "")
                            )
                            # Capture only numeric quotas, not provider messages or content.
                            limit = re.search(r"Limit\s+(\d+)", message, re.I)
                            requested = re.search(r"Requested\s+(\d+)", message, re.I)
                            if limit and requested:
                                quota = f"_limit{limit.group(1)}_requested{requested.group(1)}"
                        except (ValueError, AttributeError, TypeError):
                            pass
                    transient = (
                        exc.status_code in {408, 409, 429} or exc.status_code >= 500
                    )
                    if transient and attempt < 2:
                        delay = 1.0
                        try:
                            delay = min(
                                60.0,
                                max(
                                    1.0,
                                    float(exc.response.headers.get("retry-after", "1")),
                                ),
                            )
                            if delay == 1:
                                message = (
                                    exc.response.json()
                                    .get("error", {})
                                    .get("message", "")
                                )
                                retry = re.search(
                                    r"try again in ([0-9.]+)s", message, re.I
                                )
                                if retry:
                                    delay = min(
                                        60.0, max(1.0, float(retry.group(1)) + 0.5)
                                    )
                        except (ValueError, TypeError):
                            pass
                        await asyncio.sleep(delay)
                        continue
                    raise AnalysisUnavailable(
                        "provider_rate_limited"
                        if exc.status_code == 429
                        else f"provider_request_failed_{exc.status_code}_{error_code}{quota}",
                        attempt,
                    ) from None
                except APIConnectionError:
                    if attempt < 2:
                        await asyncio.sleep(1)
                        continue
                    raise AnalysisUnavailable(
                        "provider_connection_failed", attempt
                    ) from None
        raise AnalysisUnavailable("provider_unavailable", 2)


groq_client = GroqClient()
