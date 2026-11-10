"""Source-linked prototype rules. No free-text diagnosis or demographic escalation."""

from app.schemas.analysis import AnalysisRequest, SafetyAssessment, SafetyWarning

RULES_VERSION = "2026-11-09.1"
SEROTONERGIC = {"sertraline", "tramadol", "st. john's wort"}
RANK = {"routine": 0, "urgent": 1, "emergent": 2}


def assess_safety(request: AnalysisRequest, names: list[str]) -> SafetyAssessment:
    f = request.patientContext.observedFindings

    def present(key):
        return getattr(f, key) == "present"

    warnings = []

    def add(rule_id, urgency, message, evidence_id):
        warnings.append(
            SafetyWarning(
                rule_id=rule_id,
                urgency=urgency,
                message=message,
                evidence_ids=[evidence_id],
            )
        )

    serotonergic_exposure = bool(set(names) & SEROTONERGIC)
    patterns = [
        (present("spontaneousClonus"), "spontaneous clonus"),
        (
            present("inducibleClonus")
            and (present("agitation") or present("diaphoresis")),
            "inducible clonus with agitation or sweating",
        ),
        (
            present("ocularClonus")
            and (present("agitation") or present("diaphoresis")),
            "ocular clonus with agitation or sweating",
        ),
        (present("tremor") and present("hyperreflexia"), "tremor with hyperreflexia"),
        (
            present("hypertonia")
            and f.temperatureC is not None
            and f.temperatureC > 38
            and (present("ocularClonus") or present("inducibleClonus")),
            "hypertonia with temperature above 38 C and ocular or inducible clonus",
        ),
    ]
    matched = [description for matched, description in patterns if matched]
    relevant = [
        "spontaneousClonus",
        "inducibleClonus",
        "ocularClonus",
        "agitation",
        "diaphoresis",
        "tremor",
        "hyperreflexia",
        "hypertonia",
    ]
    if serotonergic_exposure and matched:
        hunter = "pattern_identified"
        add(
            "SAFETY-HUNTER",
            "emergent",
            "Recorded findings match a Hunter decision-rule pattern in the context of serotonergic exposure: "
            + "; ".join(matched)
            + ". Suspected toxicity requires immediate professional assessment; this is not a confirmed diagnosis.",
            "SRC-HUNTER",
        )
    elif serotonergic_exposure and (
        any(getattr(f, k) == "unknown" for k in relevant) or f.temperatureC is None
    ):
        hunter = "not_assessable"
        if (
            present("agitation")
            or present("diaphoresis")
            or present("tremor")
            or present("severeConfusion")
            or (f.temperatureC is not None and f.temperatureC > 38)
        ):
            add(
                "SAFETY-SEROTONERGIC-REVIEW",
                "urgent",
                "Serotonergic exposure with concerning recorded findings needs prompt professional review. Hunter findings are incomplete; do not count nonspecific symptoms as diagnostic criteria.",
                "SRC-HUNTER",
            )
    else:
        hunter = "no_recorded_pattern"

    if present("majorBleeding"):
        add(
            "SAFETY-MAJOR-BLEEDING",
            "emergent",
            "Major, recurrent or unstoppable bleeding is recorded. Seek immediate professional assessment; do not wait for an AI analysis or change doses autonomously.",
            "SRC-BLEEDING",
        )
    elif present("activeBleeding"):
        add(
            "SAFETY-ACTIVE-BLEEDING",
            "urgent",
            "Active bleeding is recorded and needs prompt clinical assessment. Severity and relevant measurements are not established by this prototype.",
            "SRC-BLEEDING",
        )

    if present("chestPain"):
        severe = present("fainting") or present("diaphoresis")
        add(
            "SAFETY-CHEST",
            "emergent" if severe else "urgent",
            "Chest pain is recorded"
            + (" with fainting or sweating" if severe else "")
            + ". Obtain prompt professional assessment; persistent sudden pain or concerning associated symptoms need emergency assessment.",
            "SRC-CHEST",
        )
    if present("seizure"):
        add(
            "SAFETY-SEIZURE",
            "emergent",
            "A current, first, prolonged or repeated seizure is recorded. Immediate professional assessment is needed.",
            "SRC-SEIZURE",
        )

    urgency = max((w.urgency for w in warnings), key=RANK.get, default="routine")
    return SafetyAssessment(
        urgency=urgency,
        warnings=warnings,
        hunter_status=hunter,
        message=(
            "Professional assessment is required for the recorded red flags."
            if warnings
            else "No configured red flag identified in the recorded structured findings. Missing findings and uncovered risks remain; this does not establish safety."
        ),
    )
