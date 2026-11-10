import json
from app.schemas.analysis import AnalysisRequest, ModelDraft
from app.services.analysis import analysis_service
from app.services.corpus import DATA_DIR, corpus
from app.services.safety import assess_safety


def teaching_cases():
    return json.loads((DATA_DIR / "teaching_cases.json").read_text(encoding="utf-8"))


def illustration(case_id, strategy=None):
    case = teaching_cases().get(case_id)
    if not case:
        return None
    request = AnalysisRequest.model_validate(case["request"])
    if strategy is not None:
        request = AnalysisRequest.model_validate(
            {**request.model_dump(), "strategy": strategy}
        )
    names = [corpus.normalize_local(m.displayName)[0] for m in request.medications]
    relation = corpus.relations[case["relation_id"]]
    safety = assess_safety(request, names)
    evidence = corpus.evidence_for(
        [relation], {s for w in safety.warnings for s in w.evidence_ids}
    )
    draft = ModelDraft.model_validate(
        {
            "hypotheses": [
                {
                    "id": "H1",
                    "description": case["description"],
                    "claims": [
                        {
                            "text": relation["text"],
                            "relation_id": relation["id"],
                            "drugs": relation["drugs"],
                            "evidence_ids": relation["evidence_ids"],
                        },
                        {
                            "text": case["description"],
                            "relation_id": None,
                            "drugs": relation["drugs"],
                            "evidence_ids": [],
                        },
                    ],
                    "supporting_evidence": [
                        "The medication pair has a source-linked interaction record; the synthetic timeline warrants assessment."
                    ],
                    "conflicting_evidence": [
                        "The case does not prove that the interaction caused the symptoms."
                    ],
                },
                {
                    "id": "H2",
                    "description": "A non-drug condition or another unrecorded exposure remains possible.",
                    "claims": [],
                    "supporting_evidence": [],
                    "conflicting_evidence": [
                        "A full clinical history and examination are missing."
                    ],
                },
            ],
            "missing_information": case["missing"],
            "assessment": "possible",
            "supplementary_concerns": [],
        }
    )
    if request.strategy == "rapid":
        draft.hypotheses = draft.hypotheses[:1]
        draft.hypotheses[0].claims = []
    elif request.strategy == "mechanism":
        draft.hypotheses = draft.hypotheses[:1]
    return analysis_service.assemble(
        request,
        names,
        [],
        evidence,
        draft,
        safety,
        "illustration",
        warnings=[
            "Preloaded synthetic teaching illustration. No model call was made; this is not an experimental output."
        ],
    )
