"""Version 2 contract shared by HTTP, SSE, illustrations, and exports."""

from datetime import date, datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator

Strategy = Literal["rapid", "mechanism", "hypothesis"]
Observation = Literal["present", "absent", "unknown"]
Impairment = Literal[
    "unknown", "none", "present_unspecified", "mild", "moderate", "severe"
]
Support = Literal["documented", "indirect", "insufficient_support", "unverified"]
Urgency = Literal["routine", "urgent", "emergent"]


class StrictModel(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)


class Medication(StrictModel):
    id: str = Field(default="", max_length=80)
    displayName: str = Field(min_length=1, max_length=100)
    genericName: str = Field(default="", max_length=100)
    dose: str | None = Field(default=None, max_length=80)
    frequency: str | None = Field(default=None, max_length=80)
    isHerb: bool = False
    startDate: date | None = None
    changeDate: date | None = None


class Symptom(StrictModel):
    id: str = Field(default="", max_length=80)
    description: str = Field(min_length=1, max_length=500)
    severity: Literal["mild", "moderate", "severe"] = "moderate"
    onset: date | None = None


class LabResult(StrictModel):
    name: str = Field(min_length=1, max_length=80)
    value: float = Field(allow_inf_nan=False)
    unit: str = Field(min_length=1, max_length=40)
    dateTaken: date


class ObservedFindings(StrictModel):
    spontaneousClonus: Observation = "unknown"
    inducibleClonus: Observation = "unknown"
    ocularClonus: Observation = "unknown"
    agitation: Observation = "unknown"
    diaphoresis: Observation = "unknown"
    tremor: Observation = "unknown"
    hyperreflexia: Observation = "unknown"
    hypertonia: Observation = "unknown"
    activeBleeding: Observation = "unknown"
    majorBleeding: Observation = "unknown"
    chestPain: Observation = "unknown"
    fainting: Observation = "unknown"
    seizure: Observation = "unknown"
    severeConfusion: Observation = "unknown"
    temperatureC: float | None = Field(default=None, ge=30, le=45)


class PatientContext(StrictModel):
    age: int | None = Field(default=None, ge=0, le=120)
    sex: Literal["M", "F", "Other", "unknown"] = "unknown"
    renalImpairment: Impairment = "unknown"
    hepaticImpairment: Impairment = "unknown"
    pregnant: bool | None = None
    recentLabs: list[LabResult] = Field(default_factory=list, max_length=10)
    observedFindings: ObservedFindings = Field(default_factory=ObservedFindings)

    @field_validator("renalImpairment", "hepaticImpairment", mode="before")
    @classmethod
    def legacy_impairment(cls, value):
        if isinstance(value, bool):
            return "present_unspecified" if value else "none"
        return value

    @field_validator("sex", mode="before")
    @classmethod
    def legacy_sex(cls, value):
        return {"male": "M", "female": "F", "other": "Other", None: "unknown"}.get(
            value, value
        )


class AnalysisRequest(StrictModel):
    medications: list[Medication] = Field(min_length=2, max_length=10)
    symptoms: list[Symptom] = Field(default_factory=list, max_length=10)
    strategy: Strategy
    patientContext: PatientContext = Field(default_factory=PatientContext)
    recentlyAdded: str | None = Field(default=None, max_length=100)
    syntheticAcknowledged: Literal[True]

    @model_validator(mode="after")
    def symptom_workflows(self):
        if self.strategy != "rapid" and not self.symptoms:
            raise ValueError("Mechanism Trace and Mystery Solver require a symptom.")
        return self


class EvidenceRecord(StrictModel):
    id: str
    title: str
    year: str
    url: str
    source: Literal["label", "regulator", "literature", "guideline"]
    passage: str
    retrieved_at: str
    version: str
    identity_status: Literal["curated", "retrieved"]


class ClaimDraft(StrictModel):
    text: str = Field(min_length=1, max_length=1200)
    relation_id: str | None
    drugs: list[str] = Field(max_length=10)
    evidence_ids: list[str] = Field(max_length=10)


class HypothesisDraft(StrictModel):
    id: str = Field(min_length=1, max_length=30)
    description: str = Field(min_length=1, max_length=1000)
    claims: list[ClaimDraft] = Field(max_length=12)
    supporting_evidence: list[str] = Field(max_length=12)
    conflicting_evidence: list[str] = Field(max_length=12)


class ModelDraft(StrictModel):
    hypotheses: list[HypothesisDraft] = Field(max_length=4)
    missing_information: list[str] = Field(max_length=15)
    assessment: Literal["possible", "inconclusive", "insufficient_evidence"]
    supplementary_concerns: list[str] = Field(max_length=8)


class MysteryDraft(ModelDraft):
    @model_validator(mode="after")
    def require_comparison_when_assessable(self):
        if self.assessment != "insufficient_evidence" and len(self.hypotheses) < 2:
            raise ValueError(
                "An assessable Mystery Solver output requires competing explanations."
            )
        return self


class RapidDraft(StrictModel):
    interaction_context: str = Field(min_length=1, max_length=1000)
    missing_information: list[str] = Field(max_length=8)
    assessment: Literal["possible", "inconclusive", "insufficient_evidence"]
    supplementary_concerns: list[str] = Field(max_length=8)


class MechanismDraftItem(StrictModel):
    id: str = Field(min_length=1, max_length=30)
    description: str = Field(min_length=1, max_length=1000)
    steps: list[ClaimDraft] = Field(min_length=2, max_length=6)
    supporting_context: list[str] = Field(max_length=8)
    limiting_context: list[str] = Field(max_length=8)


class MechanismDraft(StrictModel):
    mechanism_chains: list[MechanismDraftItem] = Field(max_length=3)
    missing_information: list[str] = Field(max_length=15)
    assessment: Literal["possible", "inconclusive", "insufficient_evidence"]
    supplementary_concerns: list[str] = Field(max_length=8)


class VerifiedClaim(StrictModel):
    id: str
    text: str
    relation_id: str | None
    drugs: list[str]
    evidence_ids: list[str]
    support: Support
    verification_note: str


class Hypothesis(StrictModel):
    id: str
    description: str
    claims: list[VerifiedClaim]
    supporting_evidence: list[str]
    conflicting_evidence: list[str]
    support: Support
    narrative_status: Literal["model_generated_unaudited", "preloaded_illustration"]


class InteractionSummary(StrictModel):
    relation_id: str
    drugs: list[str]
    summary: str
    pathway: str
    evidence_ids: list[str]
    support: Literal["documented"] = "documented"


class MechanismChain(StrictModel):
    id: str
    description: str
    steps: list[VerifiedClaim]
    supporting_context: list[str]
    limiting_context: list[str]
    narrative_status: Literal["model_generated_unaudited", "preloaded_illustration"]


class TimelineEvent(StrictModel):
    date: date
    kind: Literal["medication_start", "medication_change", "symptom_onset"]
    description: str


class SafetyWarning(StrictModel):
    rule_id: str
    urgency: Urgency
    message: str
    evidence_ids: list[str]


class SafetyAssessment(StrictModel):
    urgency: Urgency
    message: str
    warnings: list[SafetyWarning]
    hunter_status: Literal[
        "pattern_identified", "not_assessable", "no_recorded_pattern"
    ]
    independently_validated: Literal[False] = False


class Provenance(StrictModel):
    execution: Literal["live", "illustration"]
    generated_at: datetime
    provider: Literal["groq"] = "groq"
    model: Literal["openai/gpt-oss-120b"] = "openai/gpt-oss-120b"
    prompt_version: str
    corpus_version: str
    rules_version: str
    app_version: str = "2.1.1"
    input_sha256: str
    evidence_sha256: str
    provider_attempts: int = Field(ge=0)


class AnalysisResult(StrictModel):
    schema_version: Literal["2.0"] = "2.0"
    status: Literal["complete", "unavailable"]
    strategy: Strategy
    request: AnalysisRequest
    normalized_medications: list[str]
    unresolved_medications: list[str]
    pairs_checked: int
    interactions: list[InteractionSummary] = Field(default_factory=list)
    interaction_context: str | None = None
    mechanism_chains: list[MechanismChain] = Field(default_factory=list)
    timeline: list[TimelineEvent] = Field(default_factory=list)
    hypotheses: list[Hypothesis]
    evidence: list[EvidenceRecord]
    assessment: Literal["possible", "inconclusive", "insufficient_evidence"]
    missing_information: list[str]
    safety: SafetyAssessment
    supplementary_concerns: list[str]
    recommendation: str
    disclaimer: str
    provenance: Provenance
    warnings: list[str]
    tree_nodes: list[dict]
    tree_edges: list[dict]

    @model_validator(mode="after")
    def distinct_mode_outputs(self):
        if self.strategy != self.request.strategy:
            raise ValueError("Result mode does not match the submitted mode")
        if self.strategy != "hypothesis" and (
            self.hypotheses or self.tree_nodes or self.tree_edges
        ):
            raise ValueError(
                "Ranked hypotheses and the reasoning tree belong to Mystery Solver"
            )
        if self.strategy != "mechanism" and self.mechanism_chains:
            raise ValueError("Standalone mechanism chains belong to Mechanism Trace")
        if self.strategy != "rapid" and self.interaction_context is not None:
            raise ValueError("Brief interaction context belongs to Rapid Check")
        return self
