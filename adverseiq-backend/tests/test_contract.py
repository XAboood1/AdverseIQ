import pytest
from pydantic import ValidationError
from app.schemas.analysis import AnalysisRequest, PatientContext
from app.services.corpus import corpus


def test_explicit_legacy_adapter_does_not_invent_severity():
    context = PatientContext(
        renalImpairment=True, hepaticImpairment=False, sex="female"
    )
    assert context.renalImpairment == "present_unspecified"
    assert context.hepaticImpairment == "none"
    assert context.sex == "F"


def test_synthetic_acknowledgment_required():
    with pytest.raises(ValidationError):
        AnalysisRequest(
            medications=[{"displayName": "warfarin"}, {"displayName": "fluconazole"}],
            symptoms=[{"description": "bruising"}],
            strategy="rapid",
        )


def test_local_corpus_and_aliases():
    assert corpus.normalize_local("Cyclosporine") == ("ciclosporin", True)
    assert not corpus.lookup(["metformin", "st. john's wort"])
    assert (
        corpus.lookup(["warfarin", "fluconazole"])[0]["id"]
        == "REL-WARFARIN-FLUCONAZOLE"
    )


def test_unknown_strategy_and_oversized_case_rejected():
    body = dict(
        medications=[{"displayName": "a"}] * 11,
        symptoms=[{"description": "b"}],
        strategy="invalid",
        syntheticAcknowledged=True,
    )
    with pytest.raises(ValidationError):
        AnalysisRequest(**body)
