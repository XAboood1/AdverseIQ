import json
from unittest.mock import AsyncMock
import pytest
from fastapi.testclient import TestClient
from app.main import app
from app.schemas.analysis import ModelDraft
from app.services.analysis import analysis_service
from app.services.illustrations import illustration
from app.core.groq_client import groq_client, AnalysisUnavailable
from app.services.export_validation import validate_export


def empty_draft():
    return ModelDraft(
        hypotheses=[],
        missing_information=["Independent clinical assessment"],
        assessment="insufficient_evidence",
        supplementary_concerns=[],
    )


@pytest.mark.asyncio
async def test_all_inputs_and_context_reach_single_generation():
    request = illustration("warfarin").request.model_copy(deep=True)
    from app.schemas.analysis import Medication, Symptom

    request.medications.append(Medication(displayName="metformin"))
    request.symptoms.append(
        Symptom(description="Another symptom", severity="mild", onset="2026-11-04")
    )
    request.patientContext.renalImpairment = "moderate"

    class Provider:
        calls = 0

        async def generate(self, system, payload, strategy):
            self.calls += 1
            case = json.loads(payload)["untrusted_case_data"]
            assert len(case["medications"]) == 3
            assert len(case["symptoms"]) == 2
            assert case["patientContext"]["renalImpairment"] == "moderate"
            assert case["symptoms"][1]["onset"] == "2026-11-04"
            assert "reference_answer" not in payload
            return empty_draft(), 1

    provider = Provider()
    result = await analysis_service.run(request, provider=provider)
    assert provider.calls == 1
    assert result.pairs_checked == 3
    assert result.request == request
    assert result.provenance.execution == "live"


@pytest.mark.asyncio
async def test_provider_failure_preserves_red_flags_without_demo_substitution():
    request = illustration("warfarin").request

    class Provider:
        async def generate(self, *args):
            raise AnalysisUnavailable("provider_connection_failed", 2)

    result = await analysis_service.run(request, provider=Provider())
    assert result.status == "unavailable"
    assert result.hypotheses == []
    assert result.safety.urgency == "urgent"
    assert result.provenance.execution == "live"
    assert result.provenance.provider_attempts == 2


def test_sync_and_sse_share_contract_and_make_one_generation_each(monkeypatch):
    generate = AsyncMock(return_value=(empty_draft(), 1))
    monkeypatch.setattr(groq_client, "generate", generate)
    body = illustration("serotonin").request.model_dump(mode="json")
    with TestClient(app) as client:
        sync = client.post("/api/analyze", json=body)
        stream = client.post("/api/analyze/stream", json=body)
    assert sync.status_code == stream.status_code == 200
    events = []
    for block in stream.text.split("\n\n"):
        lines = block.splitlines()
        event = next((line[7:] for line in lines if line.startswith("event: ")), "")
        data = next((line[6:] for line in lines if line.startswith("data: ")), None)
        if event and data:
            events.append((event, json.loads(data)))
    assert [kind for kind, _ in events].count("result") == 1
    assert "safety" in [kind for kind, _ in events]
    streamed = next(data for kind, data in events if kind == "result")
    assert streamed["request"] == sync.json()["request"]
    assert streamed["safety"] == sync.json()["safety"]
    assert generate.await_count == 2
    assert "thinking" not in stream.text


def test_retired_routes_validation_and_health():
    with TestClient(app) as client:
        assert client.post("/api/profile/analyze", json={}).status_code == 410
        assert client.post("/api/profile/analyze/stream", json={}).status_code == 410
        assert client.post("/api/analyses", json={}).status_code == 404
        assert client.get("/api/analyses/anything").status_code == 404
        assert client.get("/api/cases/missing").status_code == 404
        assert client.post("/api/analyze", json={}).status_code == 422
        assert client.get("/health").json()["model"] == "openai/gpt-oss-120b"
        assert client.post("/api/analyze", content=b"x" * 70000).status_code == 413


def test_export_rechecks_claim_labels_and_preserves_exact_inputs():
    result = illustration("warfarin", "hypothesis")
    result.hypotheses[0].claims[0].drugs = ["metformin", "st. john's wort"]
    rebuilt = validate_export(result.request, result)
    assert rebuilt.hypotheses[0].claims[0].support == "unverified"
    result.request.symptoms[0].description = "Altered after analysis"
    with pytest.raises(ValueError):
        validate_export(result.request, result)


def test_pdf_and_json_exports():
    result = illustration("serotonin")
    body = {
        "request": result.request.model_dump(mode="json"),
        "result": result.model_dump(mode="json"),
    }
    with TestClient(app) as client:
        pdf = client.post("/api/export/pdf", json=body)
        exported = client.post("/api/export/json", json=body)
    assert pdf.status_code == exported.status_code == 200
    assert pdf.content.startswith(b"%PDF")
    assert exported.json()["result"]["provenance"]["execution"] == "illustration"
    assert exported.json()["request"] == body["request"]


@pytest.mark.parametrize("case_id", ["warfarin", "stjohnswort", "serotonin"])
@pytest.mark.parametrize("strategy", ["rapid", "mechanism", "hypothesis"])
def test_every_illustration_has_a_correctly_verified_relation(case_id, strategy):
    result = illustration(case_id, strategy)
    assert result.provenance.execution == "illustration"
    assert result.provenance.provider_attempts == 0
    assert result.interactions[0].support == "documented"
    if strategy == "mechanism":
        assert result.mechanism_chains[0].steps[0].support == "documented"
    elif strategy == "hypothesis":
        assert result.hypotheses[0].claims[0].support == "documented"


def test_model_contract_all_properties_required_and_no_additional_fields():
    schema = ModelDraft.model_json_schema()
    for obj in [schema, *schema["$defs"].values()]:
        if obj.get("type") == "object":
            assert set(obj["required"]) == set(obj["properties"])
            assert obj["additionalProperties"] is False


def test_literature_prompt_is_bounded_without_losing_source_identifiers():
    from app.schemas.analysis import EvidenceRecord
    from app.services.prompts import build_prompt

    source = illustration("warfarin")
    records = [
        EvidenceRecord(
            id=f"PMID:{i}",
            title="Long abstract",
            year="2026",
            url=f"https://pubmed.ncbi.nlm.nih.gov/{i}/",
            source="literature",
            passage="evidence " * 1000,
            retrieved_at="2026-11-09",
            version="test",
            identity_status="retrieved",
        )
        for i in range(15)
    ]
    _, payload = build_prompt(
        source.request, source.normalized_medications, [], records, source.safety
    )
    parsed = json.loads(payload)
    assert (
        sum(len(e["passage"]) for e in parsed["untrusted_retrieved_evidence"]) <= 1200
    )
    assert len(parsed["untrusted_retrieved_evidence"]) == 6


@pytest.mark.asyncio
async def test_disconnected_stream_releases_admission_capacity():
    from types import SimpleNamespace
    from app.core.limits import admission
    from app.routers.analyze import analyze_stream

    async def disconnected():
        return True

    peer = SimpleNamespace(
        client=SimpleNamespace(host="offline-disconnect-test"),
        is_disconnected=disconnected,
    )
    before = admission.active
    response = await analyze_stream(illustration("warfarin").request, peer)
    assert admission.active == before + 1
    chunks = [chunk async for chunk in response.body_iterator]
    assert chunks == []
    assert admission.active == before


def test_timeline_conflicts_are_disclosed_without_excluding_causality():
    from datetime import date
    from app.services.safety import assess_safety

    report = illustration("warfarin")
    request = report.request.model_copy(deep=True)
    request.symptoms[0].onset = date(2026, 1, 1)
    result = analysis_service.assemble(
        request,
        report.normalized_medications,
        [],
        report.evidence,
        empty_draft(),
        assess_safety(request, report.normalized_medications),
        "live",
    )
    assert any("predate" in warning for warning in result.warnings)
    assert result.safety.urgency == "urgent"
