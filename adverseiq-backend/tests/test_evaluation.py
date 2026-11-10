from evaluation.build_cases import build
from evaluation.report import metrics
from app.schemas.analysis import AnalysisRequest
from app.services.illustrations import teaching_cases
from app.services.safety import assess_safety
from app.services.corpus import corpus


def test_study_groups_and_predeclared_references():
    definitions = build()
    assert len(definitions["pilot"]) == 6
    assert len(definitions["final"]) == 40
    for group in ["established", "complex", "urgent", "negative_ambiguous"]:
        assert sum(c["group"] == group for c in definitions["final"]) == 10
    demo_requests = [
        AnalysisRequest.model_validate(c["request"]).model_dump()
        for c in teaching_cases().values()
    ]
    pilot_requests = [c["request"] for c in definitions["pilot"]]
    for case in definitions["pilot"] + definitions["final"]:
        request = AnalysisRequest.model_validate(case["request"])
        assert request.model_dump() not in demo_requests
        assert set(case["reference"]["source_ids"]) <= corpus.sources.keys()
        names = [corpus.normalize_local(m.displayName)[0] for m in request.medications]
        assert assess_safety(request, names).urgency == case["reference"]["urgency"]
    assert all(c["request"] not in pilot_requests for c in definitions["final"])


def test_failed_request_is_not_counted_as_appropriate_abstention():
    ref = {
        "x": {
            "expected_pair_relations": [],
            "top_assessable": False,
            "urgency": "routine",
            "ambiguous": True,
        }
    }
    rows = [
        {
            "case_id": "x",
            "comparator": "B",
            "status": "unavailable",
            "latency_seconds": 1,
            "output": {
                "assessment": "insufficient_evidence",
                "hypotheses": [],
                "safety": {"urgency": "routine"},
            },
        }
    ]
    values = metrics(rows, ref, [])["B"]
    assert values["appropriate_abstention"] == {
        "numerator": 0,
        "denominator": 1,
        "fraction": 0,
    }
    assert values["false_urgent_rate"]["denominator"] == 0
    assert values["failures"]["numerator"] == 1
