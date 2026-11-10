"""Readable paginated v2 reports, generated without persistent case files."""

from fpdf import FPDF
import re
from app.schemas.analysis import AnalysisResult


class Report(FPDF):
    def footer(self):
        self.set_y(-13)
        self.set_font("Helvetica", size=8)
        self.set_text_color(90, 100, 115)
        self.cell(
            0,
            6,
            f"AdverseIQ synthetic research prototype | Page {self.page_no()}",
            align="C",
        )


def safe_text(value):
    # Core PDF fonts do not cover arbitrary Unicode. Escape rather than drop it.
    return str(value).encode("latin-1", errors="backslashreplace").decode("latin-1")


def generate_pdf(result: AnalysisResult) -> bytes:
    pdf = Report()
    pdf.set_margins(18, 18, 18)
    pdf.set_auto_page_break(auto=True, margin=20)
    pdf.add_page()
    pdf.set_title("AdverseIQ synthetic medication safety report")
    pdf.set_author("AdverseIQ research prototype")

    def paragraph(text, heading=False):
        if heading and pdf.will_page_break(22):
            pdf.add_page()
        pdf.set_x(18)
        pdf.set_font(
            "Helvetica", style="B" if heading else "", size=12 if heading else 10
        )
        pdf.set_text_color(15, 23, 42)
        pdf.multi_cell(
            0,
            5.5 if not heading else 7,
            safe_text(text),
            align="L",
            new_x="LMARGIN",
            new_y="NEXT",
        )
        pdf.ln(2)

    paragraph("AdverseIQ medication safety report", True)
    paragraph(
        result.provenance.execution.upper()
        + " | "
        + result.status.upper()
        + " | "
        + result.strategy
    )
    paragraph(result.disclaimer)
    paragraph("Clinical review and urgency", True)
    paragraph(result.safety.urgency.upper() + ": " + result.safety.message)
    paragraph("Hunter assessment: " + result.safety.hunter_status.replace("_", " "))
    for warning in result.safety.warnings:
        paragraph(
            f"{warning.rule_id}: {warning.message} [{', '.join(warning.evidence_ids)}]"
        )
    paragraph("Exact submitted synthetic inputs", True)
    request = result.request

    def recorded(value):
        return "unknown / not recorded" if value is None or value == "" else str(value)

    for medication in request.medications:
        paragraph(medication.displayName, True)
        paragraph(
            f"Input ID: {recorded(medication.id)}; supplied generic name: {recorded(medication.genericName)}; marked supplement: {medication.isHerb}"
        )
        paragraph(
            f"Dose: {recorded(medication.dose)}; frequency: {recorded(medication.frequency)}; started: {recorded(medication.startDate)}; changed: {recorded(medication.changeDate)}"
        )
    for symptom in request.symptoms:
        paragraph(
            f"Symptom: {symptom.description}\nSeverity: {symptom.severity}; onset: {recorded(symptom.onset)}; input ID: {recorded(symptom.id)}"
        )
    context = request.patientContext
    paragraph(
        f"Age: {recorded(context.age)}; sex: {context.sex}; pregnancy: {recorded(context.pregnant)}\nRenal impairment: {context.renalImpairment}; hepatic impairment: {context.hepaticImpairment}"
    )
    observations = context.observedFindings.model_dump(exclude={"temperatureC"})
    for state in ["present", "absent", "unknown"]:
        labels = [
            re.sub(r"(?<!^)(?=[A-Z])", " ", k).lower()
            for k, v in observations.items()
            if v == state
        ]
        paragraph(
            "Observed findings " + state + ": " + (", ".join(labels) or "none recorded")
        )
    paragraph(
        "Measured temperature C: " + recorded(context.observedFindings.temperatureC)
    )
    for lab in context.recentLabs:
        paragraph(
            f"Measured lab: {lab.name} = {lab.value} {lab.unit}; recorded {lab.dateTaken}"
        )
    if not context.recentLabs:
        paragraph("Laboratory results: not recorded")
    paragraph(
        f"Recently added/changed: {recorded(request.recentlyAdded)}; workflow: {request.strategy}; synthetic acknowledgment: {request.syntheticAcknowledged}"
    )
    paragraph(
        {
            "rapid": "Rapid Check - interaction summary",
            "mechanism": "Mechanism Trace - causal mechanism chains",
            "hypothesis": "Mystery Solver - ranked hypotheses",
        }[result.strategy],
        True,
    )
    paragraph("Overall assessment: " + result.assessment.replace("_", " "))
    paragraph("Known interactions in the local corpus", True)
    for interaction in result.interactions:
        paragraph(" + ".join(interaction.drugs) + " [documented relation]", True)
        paragraph(interaction.summary)
        paragraph("Sources: " + ", ".join(interaction.evidence_ids))
    if not result.interactions:
        paragraph(
            "No matching relation in this limited corpus. This does not establish safety."
        )
    if result.interaction_context:
        paragraph(
            "Brief case context (unaudited narrative): " + result.interaction_context
        )
    for chain in result.mechanism_chains:
        paragraph(chain.description, True)
        paragraph("Narrative: " + chain.narrative_status.replace("_", " "))
        for index, step in enumerate(chain.steps, 1):
            paragraph(f"Step {index} [{step.support}]: {step.text}")
            paragraph(
                f"Sources: {', '.join(step.evidence_ids) or 'none'}. {step.verification_note}"
            )
        for text in chain.supporting_context:
            paragraph("Symptom/timeline fit (unaudited): " + text)
        for text in chain.limiting_context:
            paragraph("Causal limits (unaudited): " + text)
    if result.strategy != "rapid":
        paragraph("Recorded timeline", True)
        for event in result.timeline:
            paragraph(
                f"{event.date}: {event.kind.replace('_', ' ')} - {event.description}"
            )
        paragraph(
            "Only recorded dates are shown; chronology alone does not establish causality."
        )
    for rank, hypothesis in enumerate(result.hypotheses, 1):
        paragraph(f"Rank {rank} ({hypothesis.id}): {hypothesis.description}", True)
        paragraph("Narrative: " + hypothesis.narrative_status.replace("_", " "))
        for claim in hypothesis.claims:
            paragraph(f"{claim.id} [{claim.support}] {claim.text}")
            paragraph(
                f"Sources: {', '.join(claim.evidence_ids) or 'none'}. {claim.verification_note}"
            )
        for text in hypothesis.supporting_evidence:
            paragraph("Supporting context (unaudited): " + text)
        for text in hypothesis.conflicting_evidence:
            paragraph("Conflicting context (unaudited): " + text)
    paragraph("Missing information", True)
    for text in result.missing_information:
        paragraph("- " + text)
    paragraph("Supplementary model concerns (unaudited)", True)
    if not result.supplementary_concerns:
        paragraph("No supplementary model concerns were returned.")
    for text in result.supplementary_concerns:
        paragraph("- " + text)
    paragraph("Professional review", True)
    paragraph(result.recommendation)
    paragraph("Source records", True)
    for evidence in result.evidence:
        paragraph(f"{evidence.id}: {evidence.title} ({evidence.year})", True)
        paragraph(evidence.url)
        paragraph(f"Version: {evidence.version}; retrieved: {evidence.retrieved_at}")
        paragraph(
            evidence.passage[:1200]
            + (
                " [Excerpt; full retrieved record is available in the JSON export.]"
                if len(evidence.passage) > 1200
                else ""
            )
        )
    paragraph("Limitations and warnings", True)
    for text in result.warnings:
        paragraph("- " + text)
    paragraph("Execution provenance", True)
    for key, value in result.provenance.model_dump(mode="json").items():
        paragraph(f"{key.replace('_', ' ')}: {value}")
    return bytes(pdf.output())
