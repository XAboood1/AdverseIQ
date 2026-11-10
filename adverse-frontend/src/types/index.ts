export type AnalysisStrategy = "rapid" | "mechanism" | "hypothesis";
export type Observation = "present" | "absent" | "unknown";
export type Impairment =
  | "unknown"
  | "none"
  | "present_unspecified"
  | "mild"
  | "moderate"
  | "severe";
export type Support =
  | "documented"
  | "indirect"
  | "insufficient_support"
  | "unverified";
export type Urgency = "routine" | "urgent" | "emergent";
export interface Medication {
  id?: string;
  displayName: string;
  genericName?: string;
  dose?: string | null;
  frequency?: string | null;
  isHerb?: boolean;
  startDate?: string | null;
  changeDate?: string | null;
}
export interface Symptom {
  id?: string;
  description: string;
  severity: "mild" | "moderate" | "severe";
  onset?: string | null;
}
export interface LabResult {
  name: string;
  value: number;
  unit: string;
  dateTaken: string;
}
export type FindingKey =
  | "spontaneousClonus"
  | "inducibleClonus"
  | "ocularClonus"
  | "agitation"
  | "diaphoresis"
  | "tremor"
  | "hyperreflexia"
  | "hypertonia"
  | "activeBleeding"
  | "majorBleeding"
  | "chestPain"
  | "fainting"
  | "seizure"
  | "severeConfusion";
export type ObservedFindings = Partial<Record<FindingKey, Observation>> & {
  temperatureC?: number | null;
};
export interface PatientContext {
  age?: number | null;
  sex?: "M" | "F" | "Other" | "unknown";
  renalImpairment?: Impairment;
  hepaticImpairment?: Impairment;
  pregnant?: boolean | null;
  recentLabs?: LabResult[];
  observedFindings?: ObservedFindings;
}
export interface AnalysisRequest {
  medications: Medication[];
  symptoms: Symptom[];
  patientContext?: PatientContext;
  strategy: AnalysisStrategy;
  recentlyAdded?: string | null;
  syntheticAcknowledged: true;
}
export interface EvidenceRecord {
  id: string;
  title: string;
  year: string;
  url: string;
  source: "label" | "regulator" | "literature" | "guideline";
  passage: string;
  retrieved_at: string;
  version: string;
  identity_status: "curated" | "retrieved";
}
export interface VerifiedClaim {
  id: string;
  text: string;
  relation_id: string | null;
  drugs: string[];
  evidence_ids: string[];
  support: Support;
  verification_note: string;
}
export interface Hypothesis {
  id: string;
  description: string;
  claims: VerifiedClaim[];
  supporting_evidence: string[];
  conflicting_evidence: string[];
  support: Support;
  narrative_status: "model_generated_unaudited" | "preloaded_illustration";
}
export interface InteractionSummary {
  relation_id: string;
  drugs: string[];
  summary: string;
  pathway: string;
  evidence_ids: string[];
  support: "documented";
}
export interface MechanismChain {
  id: string;
  description: string;
  steps: VerifiedClaim[];
  supporting_context: string[];
  limiting_context: string[];
  narrative_status: Hypothesis["narrative_status"];
}
export interface TimelineEvent {
  date: string;
  kind: "medication_start" | "medication_change" | "symptom_onset";
  description: string;
}
export interface SafetyWarning {
  rule_id: string;
  urgency: Urgency;
  message: string;
  evidence_ids: string[];
}
export interface SafetyAssessment {
  urgency: Urgency;
  message: string;
  warnings: SafetyWarning[];
  hunter_status:
    | "pattern_identified"
    | "not_assessable"
    | "no_recorded_pattern";
  independently_validated: false;
}
export interface TreeNode {
  id: string;
  type: "patientNode" | "hypothesisNode" | "mechanismNode";
  data: {
    label: string;
    support?: Support;
    color?: string;
    status?: string;
    evidence_ids?: string[];
  };
  position: { x: number; y: number };
}
export interface TreeEdge {
  id: string;
  source: string;
  target: string;
}
export interface Provenance {
  execution: "live" | "illustration";
  generated_at: string;
  provider: "groq";
  model: "openai/gpt-oss-120b";
  prompt_version: string;
  corpus_version: string;
  rules_version: string;
  app_version: string;
  input_sha256: string;
  evidence_sha256: string;
  provider_attempts: number;
}
export interface AnalysisResult {
  schema_version: "2.0";
  status: "complete" | "unavailable";
  strategy: AnalysisStrategy;
  request: AnalysisRequest;
  normalized_medications: string[];
  unresolved_medications: string[];
  pairs_checked: number;
  interactions: InteractionSummary[];
  interaction_context: string | null;
  mechanism_chains: MechanismChain[];
  timeline: TimelineEvent[];
  hypotheses: Hypothesis[];
  evidence: EvidenceRecord[];
  assessment: "possible" | "inconclusive" | "insufficient_evidence";
  missing_information: string[];
  safety: SafetyAssessment;
  supplementary_concerns: string[];
  recommendation: string;
  disclaimer: string;
  provenance: Provenance;
  warnings: string[];
  tree_nodes: TreeNode[];
  tree_edges: TreeEdge[];
}
export interface StageEvent {
  stage: string;
  message: string;
  status?: "running" | "complete" | "skipped" | "error";
  timestamp?: string;
}
export interface AgentEvent {
  type: string;
  message?: string;
}
