"""Verify structured relations, not the semantics of arbitrary model prose."""

import re

from app.schemas.analysis import Hypothesis, ModelDraft, VerifiedClaim
from app.services.corpus import corpus

# Reject entire unsafe generated narratives, rather than editing them into a diagnosis.
UNSAFE = re.compile(
    r"\b(?:confirmed diagnosis|interaction confirmed|definitely (?:has|caused)|criteria (?:are )?met|patient is safe|no interaction(?:s)? exists|(?:stop|discontinue|switch|replace|start)\s+(?:the\s+)?(?:dose|taking|warfarin|tramadol|sertraline|ciclosporin|cyclosporine|fluconazole|medication|drug)|(?:reduce|increase|adjust)\s+(?:the\s+)?(?:dose|warfarin dose|tramadol dose|sertraline dose|medication dose)|(?:take|administer|prescribe)\s+\d+\s*(?:mg|mcg|ml|tablets?))\b|\b\d+(?:\.\d+)?\s*%|\bINR\s*(?:is|=|of)\s*\d",
    re.I,
)


def unsafe_language(value) -> bool:
    if isinstance(value, dict):
        return any(unsafe_language(v) for v in value.values())
    if isinstance(value, list):
        return any(unsafe_language(v) for v in value)
    if not isinstance(value, str):
        return False
    for match in UNSAFE.finditer(value):
        # Numeric probabilities/inferred INR are rejected even in quoted caveats.
        if "%" in match.group() or match.group().lower().startswith("inr"):
            return True
        prefix = re.split(r"[.!?;\n]", value[: match.start()])[-1][-100:]
        # A caution such as "not a confirmed diagnosis" or "do not stop taking"
        # must not be turned into a positive assertion by substring detection.
        if not re.search(
            r"\b(?:no|not|cannot|can't|never|insufficient|unable|whether)\b",
            prefix,
            re.I,
        ):
            return True
    return False


def contradicts_serious_warning(draft, safety):
    """Reject explicit reassurance patterns; this is not semantic clinical review."""
    if safety.urgency == "routine":
        return False
    reassurance = re.compile(
        r"\b(?:not urgent|no (?:urgent|immediate|emergency) (?:assessment|review|care|attention) (?:is )?(?:needed|required|necessary)|routine (?:review|care) is sufficient|no (?:configured )?red flags? (?:were |are )?identified)\b",
        re.I,
    )

    def contradicts(value):
        if isinstance(value, dict):
            return any(contradicts(v) for v in value.values())
        if isinstance(value, list):
            return any(contradicts(v) for v in value)
        if not isinstance(value, str):
            return False
        for match in reassurance.finditer(value):
            prefix = re.split(r"[.!?;\n]", value[: match.start()])[-1][-100:]
            if not re.search(
                r"\b(?:cannot|can't|never|do not assume|not conclude)\b", prefix, re.I
            ):
                return True
        return False

    return contradicts(draft.model_dump())


def verify(
    draft: ModelDraft, names: list[str], evidence_ids: set[str], execution="live"
) -> tuple[list[Hypothesis], list[str]]:
    if unsafe_language(draft.model_dump()):
        raise ValueError("Unsafe or uncalibrated generated language rejected")
    if len({h.id for h in draft.hypotheses}) != len(draft.hypotheses):
        raise ValueError("Duplicate hypothesis identifiers")
    hypotheses, warnings = [], []
    for h in draft.hypotheses:
        claims = []
        for index, c in enumerate(h.claims):
            valid_ids = sorted(set(c.evidence_ids) & evidence_ids)
            claimed_names = [corpus.normalize_local(n)[0] for n in c.drugs]
            relation = corpus.relations.get(c.relation_id)
            exact = bool(
                relation
                and set(claimed_names) == set(relation["drugs"])
                and set(claimed_names) <= set(names)
                and set(relation["evidence_ids"]) <= set(valid_ids)
            )
            unknown = set(c.evidence_ids) - evidence_ids
            if exact and not unknown:
                support, text, ids = (
                    "documented",
                    relation["text"],
                    relation["evidence_ids"],
                )
                note = "Canonical curated relation substituted for generated text. This verifies the drug relation, not patient causality or the surrounding narrative."
            else:
                support = (
                    "unverified"
                    if unknown or c.relation_id
                    else ("indirect" if valid_ids else "insufficient_support")
                )
                text, ids = c.text, valid_ids
                note = (
                    "Source identity only; claim support has not been semantically audited."
                    if valid_ids
                    else "No traceable supporting source for this claim."
                )
                if c.relation_id:
                    note = "Claim does not match the curated drug relation and its source requirements."
                if unknown:
                    warnings.append(
                        "Unknown citation identifiers were removed; the associated claim remains unverified."
                    )
            claims.append(
                VerifiedClaim(
                    id=f"{h.id}-C{index + 1}",
                    text=text,
                    relation_id=c.relation_id if exact and not unknown else None,
                    drugs=claimed_names,
                    evidence_ids=ids,
                    support=support,
                    verification_note=note,
                )
            )
        support = (
            "documented"
            if claims and all(c.support == "documented" for c in claims)
            else (
                "indirect"
                if any(c.support in {"documented", "indirect"} for c in claims)
                else "insufficient_support"
            )
        )
        hypotheses.append(
            Hypothesis(
                id=h.id,
                description=h.description,
                claims=claims,
                supporting_evidence=h.supporting_evidence,
                conflicting_evidence=h.conflicting_evidence,
                support=support,
                narrative_status="preloaded_illustration"
                if execution == "illustration"
                else "model_generated_unaudited",
            )
        )
    return hypotheses, sorted(set(warnings))
