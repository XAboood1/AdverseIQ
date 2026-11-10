"""One evidence-first service for synchronous HTTP, SSE, and frozen evaluation."""

import asyncio
from datetime import datetime, timezone
from itertools import combinations
from app.core.config import get_settings
from app.core.groq_client import groq_client, AnalysisUnavailable
from app.schemas.analysis import (
    AnalysisRequest,
    AnalysisResult,
    EvidenceRecord,
    ModelDraft,
    InteractionSummary,
    MechanismChain,
    TimelineEvent,
    Provenance,
)
from app.services.corpus import corpus, canonical_hash
from app.services.drug_lookup import drug_lookup
from app.services.pubmed_client import pubmed_client
from app.services.prompts import build_prompt, PROMPT_VERSION
from app.services.safety import assess_safety, RULES_VERSION
from app.services.tree_builder import tree_builder
from app.services.verification import verify, contradicts_serious_warning

DISCLAIMER = "Synthetic-data research prototype; not a clinical diagnosis, prescribing tool or safety clearance. Generated narrative and prototype rules have no independent clinical validation. Professional assessment is required."
RECOMMENDATION = "Discuss possible medication-related causes, missing findings and relevant measurements with a clinician or pharmacist. Do not change medicines or doses based on this prototype."


class AnalysisService:
    async def prepare(self, request: AnalysisRequest):
        resolved = await asyncio.gather(
            *(
                drug_lookup.normalize_with_status(m.displayName)
                for m in request.medications
            )
        )
        names = list(dict.fromkeys(n for n, _ in resolved))
        unresolved = list(dict.fromkeys(n for n, known in resolved if not known))
        return names, unresolved

    async def retrieve(self, names, relations, strategy, on_progress=None):
        evidence = corpus.evidence_for(relations)
        warnings = []
        if get_settings().pubmed_enabled and strategy != "rapid":
            pairs = list(combinations(names, 2))
            # Every pair is checked locally; external retrieval is explicitly bounded.
            related = {frozenset(r["drugs"]) for r in relations}
            pairs.sort(key=lambda pair: frozenset(pair) not in related)
            count = 2 if strategy == "mechanism" else 3
            for index, pair in enumerate(pairs[:count], 1):
                if on_progress:
                    await on_progress(
                        f"Searching PubMed for pair {index} of {min(len(pairs), count)}"
                    )
                records, warning = await pubmed_client.retrieve(list(pair), 5)
                evidence.extend(records)
                if on_progress:
                    await on_progress(
                        f"Pair {index}: retrieved {len(records)} literature records"
                        + ("; retrieval limited or unavailable" if warning else "")
                    )
                if warning:
                    warnings.append(warning)
            if len(pairs) > count:
                warnings.append(
                    f"Literature retrieval covered {min(len(pairs), count)} of {len(pairs)} pairs; all pairs were checked against the local corpus."
                )
        return list({e.id: e for e in evidence}.values()), warnings

    def assemble(
        self,
        request,
        names,
        unresolved,
        evidence,
        draft,
        safety,
        execution,
        attempts=0,
        warnings=None,
        unavailable=False,
    ):
        warnings = list(warnings or [])
        if contradicts_serious_warning(draft, safety):
            raise ValueError(
                "Generated reassurance contradicts a deterministic safety warning"
            )
        relations = corpus.lookup(names)
        evidence = list(
            {e.id: e for e in evidence + corpus.evidence_for(relations)}.values()
        )
        hypotheses, verification_warnings = verify(
            draft, names, {e.id for e in evidence}, execution
        )
        warnings.extend(verification_warnings)
        if (
            request.strategy == "hypothesis"
            and draft.assessment != "insufficient_evidence"
            and len(hypotheses) < 2
        ):
            raise ValueError(
                "An assessable Mystery Solver result requires competing explanations"
            )
        interaction_context = None
        mechanism_chains = []
        if request.strategy == "rapid":
            interaction_context = " ".join(h.description for h in hypotheses) or None
            hypotheses = []
        elif request.strategy == "mechanism":
            for h in hypotheses:
                if len(h.claims) < 2:
                    raise ValueError("A mechanism chain requires at least two steps")
                mechanism_chains.append(
                    MechanismChain(
                        id=h.id,
                        description=h.description,
                        steps=h.claims,
                        supporting_context=h.supporting_evidence,
                        limiting_context=h.conflicting_evidence,
                        narrative_status=h.narrative_status,
                    )
                )
            hypotheses = []
        timeline = []
        if request.strategy != "rapid":
            for m in request.medications:
                for kind, recorded in [
                    ("medication_start", m.startDate),
                    ("medication_change", m.changeDate),
                ]:
                    if recorded:
                        timeline.append(
                            TimelineEvent(
                                date=recorded, kind=kind, description=m.displayName
                            )
                        )
            for s in request.symptoms:
                if s.onset:
                    timeline.append(
                        TimelineEvent(
                            date=s.onset,
                            kind="symptom_onset",
                            description=s.description,
                        )
                    )
            timeline.sort(key=lambda event: event.date)
        missing = list(draft.missing_information)
        if any(not s.onset for s in request.symptoms):
            missing.append(
                "Symptom onset and its relationship to medication changes are incomplete."
            )
        if not any(m.startDate or m.changeDate for m in request.medications):
            missing.append("Medication start/change dates are not recorded.")
        if any(not m.dose or not m.frequency for m in request.medications):
            missing.append(
                "Some medication doses, frequencies or administration context are not recorded."
            )
        for medication in request.medications:
            exposure = medication.changeDate or medication.startDate
            if (
                medication.startDate
                and medication.changeDate
                and medication.changeDate < medication.startDate
            ):
                warnings.append(
                    "A medication change date precedes its recorded start date; clarify the timeline."
                )
            if exposure and any(
                s.onset and s.onset < exposure for s in request.symptoms
            ):
                warnings.append(
                    "Some recorded symptoms predate a medication start/change. Later exposure could exacerbate symptoms, but the timeline does not establish causality."
                )
        if not request.patientContext.recentLabs:
            missing.append(
                "Relevant measured laboratory results are not recorded; no INR, glucose or drug concentration has been inferred."
            )
        if safety.hunter_status == "not_assessable":
            missing.append(
                "Clonus type, reflexes, muscle tone, temperature and other Hunter findings need explicit assessment."
            )
        if unresolved:
            missing.append("Unresolved medication names: " + ", ".join(unresolved))
        if not corpus.lookup(names):
            warnings.append(
                "No matching relation in this limited corpus. This is a coverage gap, not evidence of no interaction."
            )
        warnings.append(
            "Free-text symptoms are not automatically converted into observed red flags. Record structured findings; seek professional review for concerning symptoms even if no rule fires."
        )
        tree = (
            tree_builder.build(hypotheses)
            if request.strategy == "hypothesis"
            else {"nodes": [], "edges": []}
        )
        has_output = bool(interaction_context or mechanism_chains or hypotheses)
        return AnalysisResult(
            status="unavailable" if unavailable else "complete",
            strategy=request.strategy,
            request=request,
            normalized_medications=names,
            unresolved_medications=unresolved,
            pairs_checked=len(names) * (len(names) - 1) // 2,
            interactions=[
                InteractionSummary(
                    relation_id=r["id"],
                    drugs=r["drugs"],
                    summary=r["text"],
                    pathway=r["pathway"],
                    evidence_ids=r["evidence_ids"],
                )
                for r in relations
            ],
            interaction_context=interaction_context,
            mechanism_chains=mechanism_chains,
            timeline=timeline,
            hypotheses=hypotheses,
            evidence=evidence,
            assessment="insufficient_evidence"
            if unavailable or unresolved or not has_output or not evidence
            else draft.assessment,
            missing_information=list(dict.fromkeys(missing)),
            safety=safety,
            supplementary_concerns=draft.supplementary_concerns,
            recommendation=RECOMMENDATION,
            disclaimer=DISCLAIMER,
            provenance=Provenance(
                execution=execution,
                generated_at=datetime.now(timezone.utc),
                prompt_version=PROMPT_VERSION,
                corpus_version=corpus.version,
                rules_version=RULES_VERSION,
                input_sha256=canonical_hash(request.model_dump(mode="json")),
                evidence_sha256=canonical_hash([e.model_dump() for e in evidence]),
                provider_attempts=attempts,
            ),
            warnings=list(dict.fromkeys(warnings)),
            tree_nodes=tree["nodes"],
            tree_edges=tree["edges"],
        )

    async def run(
        self,
        request: AnalysisRequest,
        on_event=None,
        provider=None,
        evidence_override=None,
        normalized_override=None,
    ):
        async def emit(kind, data):
            if on_event:
                await on_event(kind, data)

        async def stage(name, message, status="running"):
            await emit(
                "stage",
                {
                    "stage": name,
                    "message": message,
                    "status": status,
                    "timestamp": datetime.now(timezone.utc).isoformat(),
                },
            )

        await stage("normalizing", "Normalizing submitted medication names")
        names, unresolved = (
            normalized_override
            if normalized_override is not None
            else await self.prepare(request)
        )
        await stage(
            "normalizing",
            f"Checked {len(request.medications)} medications; {len(names)} unique ingredients, {len(unresolved)} unresolved names",
            "complete",
        )
        await stage(
            "safety", "Checking recorded findings against the configured safety rules"
        )
        safety = assess_safety(request, names)
        await emit("safety", safety.model_dump())
        await stage(
            "safety",
            f"Safety check finished; {len(safety.warnings)} configured warnings identified",
            "complete",
        )
        pair_count = len(names) * (len(names) - 1) // 2
        pair_label = f"{pair_count} pair{'s' if pair_count != 1 else ''}"
        await stage(
            "checking_pairs",
            f"Checking all {pair_label} against the local interaction corpus",
        )
        relations = corpus.lookup(names)
        await stage(
            "checking_pairs",
            f"Checked {pair_label}; found {len(relations)} curated interaction records",
            "complete",
        )
        await stage("retrieving", "Collecting source records for the submitted case")
        if evidence_override is None:

            async def retrieval_progress(message):
                await stage("retrieving", message)

            evidence, warnings = await self.retrieve(
                names, relations, request.strategy, retrieval_progress
            )
        else:
            evidence, warnings = (
                [EvidenceRecord.model_validate(e) for e in evidence_override],
                ["Using the frozen evaluation evidence snapshot."],
            )
        # Safety references are server controlled and always preserved.
        extra_ids = {s for w in safety.warnings for s in w.evidence_ids}
        evidence = list(
            {e.id: e for e in evidence + corpus.evidence_for([], extra_ids)}.values()
        )
        retrieval_note = (
            "Using the frozen evidence snapshot."
            if evidence_override is not None
            else "Using local evidence; PubMed is not requested for Rapid Check."
            if request.strategy == "rapid"
            else "PubMed retrieval is disabled."
            if not get_settings().pubmed_enabled
            else "Relevant literature retrieval finished."
        )
        await stage(
            "retrieving",
            f"Collected {len(evidence)} source records. {retrieval_note}",
            "complete",
        )
        await stage(
            "analyzing",
            {
                "rapid": "Summarizing known interactions and brief case context",
                "mechanism": "Tracing pharmacologic steps, symptom links and the timeline",
                "hypothesis": "Comparing and ranking competing explanations",
            }[request.strategy],
        )
        system, payload = build_prompt(request, names, relations, evidence, safety)
        attempts = 0
        failure_stage = "analyzing"
        try:
            if unresolved:
                raise AnalysisUnavailable("unresolved_medication_identity", 0)
            draft, attempts = await (provider or groq_client).generate(
                system, payload, request.strategy
            )
            await stage(
                "analyzing", "Received the structured model assessment", "complete"
            )
            failure_stage = "verifying"
            await stage(
                "verifying",
                "Checking source identifiers, curated relations and output consistency",
            )
            result = self.assemble(
                request,
                names,
                unresolved,
                evidence,
                draft,
                safety,
                "live",
                attempts,
                warnings,
            )
            await stage(
                "verifying",
                "Source and consistency checks finished; evidence labels assigned",
                "complete",
            )
        except (AnalysisUnavailable, ValueError) as exc:
            code = (
                exc.code
                if isinstance(exc, AnalysisUnavailable)
                else "output_consistency_rejected"
            )
            attempts = getattr(exc, "attempts", attempts)
            await stage(
                failure_stage,
                "Model generation skipped because medication identity is unresolved; preserving known lookup and safety results."
                if code == "unresolved_medication_identity"
                else "Model generation unavailable; preserving the lookup and safety results."
                if failure_stage == "analyzing"
                else "Generated output did not pass verification; preserving the lookup and safety results.",
                "skipped" if code == "unresolved_medication_identity" else "error",
            )
            warnings.append(
                "Live analysis unavailable: "
                + code
                + ". No preloaded result was substituted."
            )
            empty = ModelDraft(
                hypotheses=[],
                missing_information=[
                    "Clarify the unresolved medication identities before pharmacological reasoning."
                    if code == "unresolved_medication_identity"
                    else "A valid live model assessment is unavailable."
                ],
                assessment="insufficient_evidence",
                supplementary_concerns=[],
            )
            result = self.assemble(
                request,
                names,
                unresolved,
                evidence,
                empty,
                safety,
                "live",
                attempts,
                warnings,
                unavailable=True,
            )
        await stage(
            "reporting", "Preparing the final assessment, references and provenance"
        )
        payload = result.model_dump(mode="json")
        await stage(
            "reporting",
            "Final result ready"
            if result.status == "complete"
            else "Unavailable assessment prepared with lookup and safety results",
            "complete",
        )
        await emit("result", payload)
        return result


analysis_service = AnalysisService()
