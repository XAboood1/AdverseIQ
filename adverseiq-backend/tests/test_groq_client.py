from types import SimpleNamespace
from unittest.mock import AsyncMock
import httpx
import pytest
from groq import APIStatusError
from app.core.config import Settings
from app.core.groq_client import GroqClient, AnalysisUnavailable
from app.schemas.analysis import ModelDraft, MechanismDraft, RapidDraft


class FakeClient:
    def __init__(self, create):
        self.chat = SimpleNamespace(completions=SimpleNamespace(create=create))

    async def __aenter__(self):
        return self

    async def __aexit__(self, *args):
        return None


def response(content, finish="stop"):
    return SimpleNamespace(
        choices=[
            SimpleNamespace(
                finish_reason=finish, message=SimpleNamespace(content=content)
            )
        ]
    )


def setup(monkeypatch, create):
    import app.core.groq_client as module

    settings = Settings(_env_file=None, groq_api_key="synthetic-test-key")
    monkeypatch.setattr(module, "get_settings", lambda: settings)
    monkeypatch.setattr(module, "AsyncGroq", lambda **kwargs: FakeClient(create))
    return settings


@pytest.mark.asyncio
async def test_one_strict_nonstreaming_model_call_with_hidden_reasoning(monkeypatch):
    draft = ModelDraft(
        hypotheses=[],
        missing_information=[],
        assessment="insufficient_evidence",
        supplementary_concerns=[],
    )
    create = AsyncMock(return_value=response(draft.model_dump_json()))
    setup(monkeypatch, create)
    result, attempts = await GroqClient().generate("system", "data", "hypothesis")
    args = create.call_args.kwargs
    assert args["model"] == "openai/gpt-oss-120b"
    assert args["response_format"]["json_schema"]["strict"] is True
    assert args["stream"] is False and args["include_reasoning"] is False
    assert args["reasoning_effort"] == "high"
    assert args["max_completion_tokens"] == 6000
    assert "tools" not in args and "logprobs" not in args
    assert attempts == create.await_count == 1


@pytest.mark.asyncio
async def test_malformed_or_truncated_output_never_gets_repaired_or_replaced(
    monkeypatch,
):
    for output in [response("not JSON"), response("{}", "length")]:
        create = AsyncMock(return_value=output)
        setup(monkeypatch, create)
        with pytest.raises(AnalysisUnavailable):
            await GroqClient().generate("system", "data", "rapid")
        assert create.await_count == 1


@pytest.mark.asyncio
async def test_transient_provider_failure_has_one_bounded_retry(monkeypatch):
    import app.core.groq_client as module

    request = httpx.Request("POST", "https://api.groq.com/openai/v1/chat/completions")
    error = APIStatusError(
        "Unavailable",
        response=httpx.Response(
            503,
            request=request,
            headers={"retry-after": "2"},
            json={"error": {"code": "unavailable"}},
        ),
        body=None,
    )
    draft = MechanismDraft(
        mechanism_chains=[],
        missing_information=[],
        assessment="insufficient_evidence",
        supplementary_concerns=[],
    )
    create = AsyncMock(side_effect=[error, response(draft.model_dump_json())])
    setup(monkeypatch, create)
    sleep = AsyncMock()
    monkeypatch.setattr(module.asyncio, "sleep", sleep)
    _, attempts = await GroqClient().generate("system", "data", "mechanism")
    assert attempts == create.await_count == 2
    sleep.assert_awaited_once_with(2.0)


def test_config_rejects_other_models_and_wildcard_production_origins():
    from pydantic import ValidationError

    with pytest.raises(ValidationError):
        Settings(_env_file=None, groq_model_id="another-model")
    with pytest.raises(ValidationError):
        Settings(_env_file=None, frontend_url="*", environment="production")


@pytest.mark.asyncio
@pytest.mark.parametrize(
    "mode,field,effort",
    [
        ("rapid", "interaction_context", "medium"),
        ("mechanism", "mechanism_chains", "high"),
        ("hypothesis", "hypotheses", "high"),
    ],
)
async def test_sdk_uses_the_selected_modes_schema_and_one_generation(
    monkeypatch, mode, field, effort
):
    common = dict(
        missing_information=[],
        assessment="insufficient_evidence",
        supplementary_concerns=[],
    )
    data = {
        "rapid": RapidDraft(
            interaction_context="No clinical conclusion without further context.",
            **common,
        ),
        "mechanism": MechanismDraft(mechanism_chains=[], **common),
        "hypothesis": ModelDraft(hypotheses=[], **common),
    }[mode]
    create = AsyncMock(return_value=response(data.model_dump_json()))
    setup(monkeypatch, create)
    normalized, attempts = await GroqClient().generate("system", "data", mode)
    args = create.call_args.kwargs
    assert field in args["response_format"]["json_schema"]["schema"]["properties"]
    assert args["reasoning_effort"] == effort
    assert attempts == create.await_count == 1
    assert isinstance(normalized, ModelDraft)
