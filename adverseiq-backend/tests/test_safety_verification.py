from app.schemas.analysis import AnalysisRequest, ModelDraft
from app.services.safety import assess_safety
from app.services.verification import verify
from app.services.verification import unsafe_language


def case(findings=None, symptoms="No bleeding, no fever, no clonus", meds=None):
    return AnalysisRequest(
        medications=[{"displayName": n} for n in (meds or ["sertraline", "tramadol"])],
        symptoms=[{"description": symptoms}],
        strategy="hypothesis",
        syntheticAcknowledged=True,
        patientContext={"observedFindings": findings or {}},
    )


def test_hunter_is_not_a_symptom_tally_or_negated_substring_match():
    result = assess_safety(
        case(symptoms="fever agitation sweating twitching, no clonus"),
        ["sertraline", "tramadol"],
    )
    assert result.hunter_status == "not_assessable"
    assert result.urgency == "routine"


def test_hunter_pattern_needs_recorded_combination():
    result = assess_safety(
        case({"tremor": "present", "hyperreflexia": "present"}),
        ["sertraline", "tramadol"],
    )
    assert result.hunter_status == "pattern_identified"
    assert result.urgency == "emergent"
    assert (
        assess_safety(
            case({"agitation": "present"}), ["sertraline", "tramadol"]
        ).urgency
        == "urgent"
    )


def test_red_flag_survives_without_known_interaction():
    result = assess_safety(
        case({"majorBleeding": "present"}, meds=["metformin", "lisinopril"]),
        ["metformin", "lisinopril"],
    )
    assert result.urgency == "emergent"


def test_demographics_alone_never_escalate():
    request = case(meds=["warfarin", "metformin", "lisinopril"])
    request.patientContext.age = 80
    request.patientContext.pregnant = True
    assert (
        assess_safety(request, ["warfarin", "metformin", "lisinopril"]).urgency
        == "routine"
    )


def draft(drugs, source="SRC-FLUCONAZOLE"):
    return ModelDraft.model_validate(
        {
            "hypotheses": [
                {
                    "id": "H1",
                    "description": "Possible medication contribution",
                    "claims": [
                        {
                            "text": "Generated wording is not trusted",
                            "relation_id": "REL-WARFARIN-FLUCONAZOLE",
                            "drugs": drugs,
                            "evidence_ids": [source],
                        }
                    ],
                    "supporting_evidence": [],
                    "conflicting_evidence": [],
                }
            ],
            "missing_information": [],
            "assessment": "possible",
            "supplementary_concerns": [],
        }
    )


def test_documented_claim_uses_canonical_text_not_generated_paraphrase():
    hypotheses, _ = verify(
        draft(["warfarin", "fluconazole"]),
        ["warfarin", "fluconazole"],
        {"SRC-FLUCONAZOLE"},
    )
    assert hypotheses[0].claims[0].support == "documented"
    assert "Generated wording" not in hypotheses[0].claims[0].text


def test_wrong_drug_pathway_and_unknown_citation_cannot_be_verified():
    hypotheses, _ = verify(
        draft(["metformin", "st. john's wort"]),
        ["metformin", "st. john's wort"],
        {"SRC-FLUCONAZOLE"},
    )
    assert hypotheses[0].claims[0].support == "unverified"
    hypotheses, warnings = verify(
        draft(["warfarin", "fluconazole"], "invented"),
        ["warfarin", "fluconazole"],
        {"SRC-FLUCONAZOLE"},
    )
    assert hypotheses[0].claims[0].evidence_ids == []
    assert warnings


def test_safe_negations_are_not_positive_diagnostic_assertions():
    assert not unsafe_language(
        "This is not a confirmed diagnosis. Do not stop taking warfarin."
    )
    assert not unsafe_language(
        "Cannot establish whether Hunter criteria are met from missing findings."
    )
    assert unsafe_language("The patient is safe.")
    assert unsafe_language("Reduce warfarin dose immediately.")
    assert unsafe_language("No fever. Confirmed diagnosis.")
    assert unsafe_language("91% certainty")
