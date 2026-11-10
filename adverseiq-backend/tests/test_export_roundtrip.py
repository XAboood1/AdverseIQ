import pytest
from fastapi.testclient import TestClient

from app.main import app
from app.schemas.analysis import ModelDraft
from app.services.analysis import analysis_service
from app.services.corpus import canonical_hash
from app.services.illustrations import illustration


def assembled_report(mode):
    source = illustration("serotonin", "hypothesis")
    request = source.request.model_copy(update={"strategy": mode})
    draft = ModelDraft.model_validate(
        {
            "hypotheses": [
                {
                    "id": h.id,
                    "description": h.description,
                    "claims": [
                        {
                            key: getattr(claim, key)
                            for key in ("text", "relation_id", "drugs", "evidence_ids")
                        }
                        for claim in h.claims
                    ],
                    "supporting_evidence": h.supporting_evidence,
                    "conflicting_evidence": h.conflicting_evidence,
                }
                for h in source.hypotheses
                if mode == "hypothesis" or h.claims
            ],
            "missing_information": [
                f"Recorded missing fact {index:02d}" for index in range(1, 16)
            ],
            "assessment": "possible",
            "supplementary_concerns": [],
        }
    )
    return analysis_service.assemble(
        request,
        source.normalized_medications,
        [],
        source.evidence,
        draft,
        source.safety,
        "live",
    )


@pytest.mark.parametrize("mode", ["rapid", "mechanism", "hypothesis"])
def test_postprocessed_missing_information_roundtrips_through_pdf_and_json(mode):
    import fitz

    result = assembled_report(mode)
    assert len(result.missing_information) > 15
    body = {
        "request": result.request.model_dump(mode="json"),
        "result": result.model_dump(mode="json"),
    }
    with TestClient(app) as client:
        pdf = client.post("/api/export/pdf", json=body)
        exported = client.post("/api/export/json", json=body)
    assert pdf.status_code == 200, pdf.text
    assert exported.status_code == 200, exported.text
    assert pdf.headers["content-type"] == "application/pdf"
    assert "attachment" in pdf.headers["content-disposition"]
    assert pdf.content.startswith(b"%PDF")
    payload = exported.json()
    assert payload["request"] == body["request"]
    assert payload["result"]["missing_information"] == result.missing_information
    assert payload["result"]["safety"] == body["result"]["safety"]
    assert (
        payload["result"]["provenance"]["input_sha256"]
        == result.provenance.input_sha256
    )
    assert payload["result"]["provenance"]["evidence_sha256"] == canonical_hash(
        payload["result"]["evidence"]
    )
    with fitz.open(stream=pdf.content, filetype="pdf") as document:
        text = "".join(page.get_text() for page in document)
    assert "Recorded missing fact 01" in text and "Recorded missing fact 15" in text
    assert "Professional assessment" in text or "professional assessment" in text


def test_long_report_export_still_rejects_changed_inputs_and_reverifies_labels():
    result = assembled_report("hypothesis")
    result.hypotheses[0].claims[0].drugs = ["metformin", "st. john's wort"]
    body = {
        "request": result.request.model_dump(mode="json"),
        "result": result.model_dump(mode="json"),
    }
    body["result"]["evidence"] = []
    with TestClient(app) as client:
        exported = client.post("/api/export/json", json=body)
        assert exported.status_code == 200
        assert (
            exported.json()["result"]["hypotheses"][0]["claims"][0]["support"]
            == "unverified"
        )
        assert exported.json()["result"]["provenance"][
            "evidence_sha256"
        ] == canonical_hash(exported.json()["result"]["evidence"])
        body["request"]["symptoms"][0]["description"] = (
            "Changed after the analyzed snapshot"
        )
        assert client.post("/api/export/pdf", json=body).status_code == 422


def test_provider_schema_keeps_its_original_missing_information_budget():
    assert (
        ModelDraft.model_json_schema()["properties"]["missing_information"]["maxItems"]
        == 15
    )
