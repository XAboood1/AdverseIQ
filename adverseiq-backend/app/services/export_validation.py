"""Rebuild verification and safety from supplied v2 reports before downloading."""

import json
from pydantic import Field
from app.schemas.analysis import AnalysisRequest, AnalysisResult, ModelDraft
from app.services.analysis import analysis_service
from app.services.corpus import corpus, canonical_hash
from app.services.pubmed_client import CACHE_DIR
from app.services.safety import assess_safety


class ExportDraft(ModelDraft):
    """Final reports include server-added facts beyond the model's item budget.

    The export body-size limit and the validated result contract still apply.
    Provider output keeps ModelDraft's original bounds.
    """

    missing_information: list[str] = Field()


def validate_export(
    request: AnalysisRequest, result: AnalysisResult, normalized=None
) -> AnalysisResult:
    expected = canonical_hash(request.model_dump(mode="json"))
    if result.provenance.input_sha256 != expected or result.request != request:
        raise ValueError("Report inputs do not match the analyzed input snapshot")
    # Never trust client-supplied titles, URLs, passages or 'documented' labels.
    trusted = dict(corpus.sources)
    if CACHE_DIR.exists():
        for path in CACHE_DIR.glob("*.json"):
            try:
                from app.schemas.analysis import EvidenceRecord

                for record in json.loads(path.read_text(encoding="utf-8")).get(
                    "records", []
                ):
                    evidence = EvidenceRecord.model_validate(record)
                    if evidence.id.startswith("PMID:"):
                        trusted[evidence.id] = evidence
            except (ValueError, OSError):
                continue
    evidence = [trusted[e.id] for e in result.evidence if e.id in trusted]
    if normalized is None:
        names = [corpus.normalize_local(m.displayName)[0] for m in request.medications]
        unresolved = [n for n in names if n not in corpus.names]
    else:
        names, unresolved = normalized
    safety = assess_safety(request, names)
    evidence = list(
        {
            e.id: e
            for e in evidence
            + corpus.evidence_for(
                [], {s for w in safety.warnings for s in w.evidence_ids}
            )
        }.values()
    )
    items = [
        {
            "id": h.id,
            "description": h.description,
            "claims": h.claims,
            "supporting_evidence": h.supporting_evidence,
            "conflicting_evidence": h.conflicting_evidence,
        }
        for h in result.hypotheses
    ]
    if request.strategy == "rapid":
        items = (
            [
                {
                    "id": "R1",
                    "description": result.interaction_context,
                    "claims": [],
                    "supporting_evidence": [],
                    "conflicting_evidence": [],
                }
            ]
            if result.interaction_context
            else []
        )
    elif request.strategy == "mechanism":
        items = [
            {
                "id": c.id,
                "description": c.description,
                "claims": c.steps,
                "supporting_evidence": c.supporting_context,
                "conflicting_evidence": c.limiting_context,
            }
            for c in result.mechanism_chains
        ]
    draft = ExportDraft.model_validate(
        {
            "hypotheses": [
                {
                    "id": h["id"],
                    "description": h["description"],
                    "claims": [
                        {
                            "text": c.text,
                            "relation_id": c.relation_id,
                            "drugs": c.drugs,
                            "evidence_ids": c.evidence_ids,
                        }
                        for c in h["claims"]
                    ],
                    "supporting_evidence": h["supporting_evidence"],
                    "conflicting_evidence": h["conflicting_evidence"],
                }
                for h in items
            ],
            "missing_information": result.missing_information,
            "assessment": result.assessment,
            "supplementary_concerns": result.supplementary_concerns,
        }
    )
    rebuilt = analysis_service.assemble(
        request,
        list(dict.fromkeys(names)),
        unresolved,
        evidence,
        draft,
        safety,
        result.provenance.execution,
        result.provenance.provider_attempts,
        result.warnings
        + [
            "Export verification was recomputed. Client-supplied model narrative is unaudited; this report is not an authenticated clinical record."
        ],
        result.status == "unavailable",
    )
    # Preserve the analysis timestamp/configuration; identify export time separately.
    rebuilt.provenance = result.provenance.model_copy(
        update={
            "evidence_sha256": canonical_hash(
                [e.model_dump() for e in rebuilt.evidence]
            )
        }
    )
    return rebuilt
