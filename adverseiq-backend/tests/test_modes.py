import json
from types import SimpleNamespace
from unittest.mock import AsyncMock

import pytest
from fastapi.testclient import TestClient
from pydantic import ValidationError

from app.core.groq_client import normalize_draft, output_model, strict_schema
from app.main import app
from app.schemas.analysis import AnalysisRequest, MechanismDraft, ModelDraft, RapidDraft
from app.services.analysis import analysis_service
from app.services.export_validation import validate_export
from app.services.illustrations import illustration
from app.services.pdf_generator import generate_pdf

MODES = ("rapid", "mechanism", "hypothesis")


def provider_output(mode):
    report = illustration("warfarin", mode)

    def claim(c):
        return {
            key: getattr(c, key)
            for key in ("text", "relation_id", "drugs", "evidence_ids")
        }

    common = dict(
        missing_information=["Measured INR"],
        assessment="possible",
        supplementary_concerns=[],
    )
    if mode == "rapid":
        return RapidDraft(interaction_context=report.interaction_context, **common)
    if mode == "mechanism":
        return MechanismDraft(
            mechanism_chains=[
                {
                    "id": c.id,
                    "description": c.description,
                    "steps": [claim(s) for s in c.steps],
                    "supporting_context": c.supporting_context,
                    "limiting_context": c.limiting_context,
                }
                for c in report.mechanism_chains
            ],
            **common,
        )
    return ModelDraft(
        hypotheses=[
            {
                "id": h.id,
                "description": h.description,
                "claims": [claim(c) for c in h.claims],
                "supporting_evidence": h.supporting_evidence,
                "conflicting_evidence": h.conflicting_evidence,
            }
            for h in report.hypotheses
        ],
        **common,
    )


@pytest.mark.parametrize("mode", MODES)
def test_provider_contracts_are_distinct_and_strict(mode):
    schema = strict_schema(mode)
    primary = {
        "rapid": "interaction_context",
        "mechanism": "mechanism_chains",
        "hypothesis": "hypotheses",
    }
    assert primary[mode] in schema["properties"]
    assert all(
        key not in schema["properties"]
        for other, key in primary.items()
        if other != mode
    )
    for obj in [schema, *schema.get("$defs", {}).values()]:
        if obj.get("type") == "object":
            assert set(obj["required"]) == set(obj["properties"])
            assert obj["additionalProperties"] is False
    for other in MODES:
        if other != mode:
            with pytest.raises(ValidationError):
                output_model(mode).model_validate(provider_output(other).model_dump())


@pytest.mark.asyncio
@pytest.mark.parametrize("mode", MODES)
async def test_modes_preserve_all_inputs_and_safety_but_return_distinct_outputs(mode):
    snapshot = illustration("warfarin", mode)
    body = snapshot.request.model_dump(mode="json")
    body["medications"].append(
        {"displayName": "Phenytoin", "dose": "recorded dose", "startDate": "2026-10-01"}
    )
    body["symptoms"].append(
        {"description": "Another unexplained symptom", "onset": "2026-11-04"}
    )
    request = AnalysisRequest.model_validate(body)

    class Provider:
        calls = 0

        async def generate(self, system, payload, strategy):
            self.calls += 1
            case = json.loads(payload)["untrusted_case_data"]
            assert len(case["medications"]) == 3 and len(case["symptoms"]) == 2
            assert case["medications"][2]["startDate"] == "2026-10-01"
            assert case["symptoms"][1]["onset"] == "2026-11-04"
            assert strategy == mode
            return normalize_draft(provider_output(mode)), 1

    provider = Provider()
    report = await analysis_service.run(
        request, provider=provider, evidence_override=[]
    )
    assert report.status == "complete" and provider.calls == 1
    assert report.pairs_checked == 3 and len(report.interactions) == 2
    assert report.request == request and report.safety == snapshot.safety
    assert bool(report.interaction_context) == (mode == "rapid")
    assert bool(report.mechanism_chains) == (mode == "mechanism")
    assert bool(report.hypotheses) == (mode == "hypothesis")
    assert bool(report.tree_nodes) == (mode == "hypothesis")
    assert bool(report.timeline) == (mode != "rapid")
    if mode == "mechanism":
        assert len(report.mechanism_chains[0].steps) >= 2
        assert report.mechanism_chains[0].steps[0].support == "documented"
    assert report.timeline == sorted(report.timeline, key=lambda event: event.date)


@pytest.mark.asyncio
@pytest.mark.parametrize(
    "mode,expected_queries", [("rapid", 0), ("mechanism", 2), ("hypothesis", 3)]
)
async def test_literature_is_optional_for_rapid_and_bounded_for_detailed_modes(
    monkeypatch, mode, expected_queries
):
    import app.services.analysis as module

    monkeypatch.setattr(
        module, "get_settings", lambda: SimpleNamespace(pubmed_enabled=True)
    )
    retrieve = AsyncMock(return_value=([], None))
    monkeypatch.setattr(module.pubmed_client, "retrieve", retrieve)
    await analysis_service.retrieve(["warfarin", "fluconazole", "phenytoin"], [], mode)
    assert retrieve.await_count == expected_queries


def test_rapid_can_check_drugs_without_symptoms_but_causal_modes_require_them():
    body = illustration("warfarin").request.model_dump()
    body["symptoms"] = []
    assert AnalysisRequest.model_validate(body).symptoms == []
    for mode in ("mechanism", "hypothesis"):
        with pytest.raises(ValidationError):
            AnalysisRequest.model_validate({**body, "strategy": mode})


@pytest.mark.parametrize("mode", MODES)
def test_each_mode_has_http_sse_parity_and_reverified_exports(monkeypatch, mode):
    from app.core.groq_client import groq_client
    import fitz

    generate = AsyncMock(return_value=(normalize_draft(provider_output(mode)), 1))
    monkeypatch.setattr(groq_client, "generate", generate)
    request = illustration("warfarin", mode).request
    with TestClient(app) as client:
        demo = client.get(f"/api/cases/warfarin?strategy={mode}")
        assert demo.status_code == 200 and demo.json()["strategy"] == mode
        sync = client.post("/api/analyze", json=request.model_dump(mode="json"))
        stream = client.post(
            "/api/analyze/stream", json=request.model_dump(mode="json")
        )
    assert sync.status_code == stream.status_code == 200
    result_events = [
        json.loads(block.split("data: ", 1)[1])
        for block in stream.text.split("\n\n")
        if block.startswith("event: result")
    ]
    assert len(result_events) == 1 and generate.await_count == 2
    for key in (
        "strategy",
        "interactions",
        "interaction_context",
        "mechanism_chains",
        "hypotheses",
        "timeline",
        "safety",
    ):
        assert sync.json()[key] == result_events[0][key]
    report = illustration("warfarin", mode)
    if mode == "mechanism":
        report.mechanism_chains[0].steps[0].drugs = ["unrelated drug"]
    rebuilt = validate_export(request, report)
    assert rebuilt.request == request and rebuilt.strategy == mode
    if mode == "mechanism":
        assert rebuilt.mechanism_chains[0].steps[0].support == "unverified"
    with fitz.open(stream=generate_pdf(rebuilt), filetype="pdf") as pdf:
        text = "".join(page.get_text() for page in pdf)
    if mode == "rapid":
        assert (
            "interaction summary" in text
            and "Rank 1" not in text
            and "Step 1" not in text
        )
    elif mode == "mechanism":
        assert "Step 1" in text and "Step 2" in text and "Rank 1" not in text
    else:
        assert "Rank 1" in text and "Rank 2" in text


def test_mystery_solver_abstains_instead_of_returning_a_single_ranked_answer():
    data = provider_output("hypothesis").model_dump()
    data["hypotheses"] = data["hypotheses"][:1]
    with pytest.raises(ValidationError):
        output_model("hypothesis").model_validate(data)
    data["assessment"] = "insufficient_evidence"
    assert output_model("hypothesis").model_validate(data)
