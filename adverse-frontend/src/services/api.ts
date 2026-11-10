import { z } from "zod";
import {
  AnalysisRequest,
  AnalysisResult,
  AnalysisStrategy,
  Medication,
  SafetyAssessment,
  StageEvent,
} from "../types";
import { illustrations, illustrationModes } from "./demoData";

const baseUrl = () =>
  process.env.NEXT_PUBLIC_API_BASE_URL || "http://127.0.0.1:8000";
const support = z.enum([
  "documented",
  "indirect",
  "insufficient_support",
  "unverified",
]);
const safetySchema = z.object({
  urgency: z.enum(["routine", "urgent", "emergent"]),
  message: z.string(),
  warnings: z.array(
    z.object({
      rule_id: z.string(),
      urgency: z.enum(["routine", "urgent", "emergent"]),
      message: z.string(),
      evidence_ids: z.array(z.string()),
    }),
  ),
  hunter_status: z.enum([
    "pattern_identified",
    "not_assessable",
    "no_recorded_pattern",
  ]),
  independently_validated: z.literal(false),
});
const claimSchema = z.object({
  id: z.string(), text: z.string(), relation_id: z.string().nullable(),
  drugs: z.array(z.string()), evidence_ids: z.array(z.string()), support,
  verification_note: z.string(),
});
const resultSchema = z.object({
  schema_version: z.literal("2.0"),
  status: z.enum(["complete", "unavailable"]),
  strategy: z.enum(["rapid", "mechanism", "hypothesis"]),
  request: z
    .object({
      medications: z.array(z.object({ displayName: z.string() }).passthrough()),
      symptoms: z.array(
        z
          .object({
            description: z.string(),
            severity: z.enum(["mild", "moderate", "severe"]),
          })
          .passthrough(),
      ),
      strategy: z.enum(["rapid", "mechanism", "hypothesis"]),
      syntheticAcknowledged: z.literal(true),
    })
    .passthrough(),
  normalized_medications: z.array(z.string()),
  unresolved_medications: z.array(z.string()),
  pairs_checked: z.number(),
  interactions: z.array(z.object({
    relation_id: z.string(), drugs: z.array(z.string()), summary: z.string(),
    pathway: z.string(), evidence_ids: z.array(z.string()), support: z.literal("documented"),
  })),
  interaction_context: z.string().nullable(),
  mechanism_chains: z.array(z.object({
    id: z.string(), description: z.string(), steps: z.array(claimSchema),
    supporting_context: z.array(z.string()), limiting_context: z.array(z.string()),
    narrative_status: z.enum(["model_generated_unaudited", "preloaded_illustration"]),
  })),
  timeline: z.array(z.object({
    date: z.string(), kind: z.enum(["medication_start", "medication_change", "symptom_onset"]),
    description: z.string(),
  })),
  hypotheses: z.array(
    z.object({
      id: z.string(),
      description: z.string(),
      support,
      narrative_status: z.enum([
        "model_generated_unaudited",
        "preloaded_illustration",
      ]),
      claims: z.array(claimSchema),
      supporting_evidence: z.array(z.string()),
      conflicting_evidence: z.array(z.string()),
    }),
  ),
  evidence: z.array(
    z.object({
      id: z.string(),
      title: z.string(),
      year: z.string(),
      url: z.url().refine((url) => url.startsWith("https://")),
      source: z.enum(["label", "regulator", "literature", "guideline"]),
      passage: z.string(),
      retrieved_at: z.string(),
      version: z.string(),
      identity_status: z.enum(["curated", "retrieved"]),
    }),
  ),
  assessment: z.enum(["possible", "inconclusive", "insufficient_evidence"]),
  missing_information: z.array(z.string()),
  safety: safetySchema,
  supplementary_concerns: z.array(z.string()),
  recommendation: z.string(),
  disclaimer: z.string(),
  provenance: z.object({
    execution: z.enum(["live", "illustration"]),
    generated_at: z.string(),
    provider: z.literal("groq"),
    model: z.literal("openai/gpt-oss-120b"),
    prompt_version: z.string(),
    corpus_version: z.string(),
    rules_version: z.string(),
    app_version: z.string(),
    input_sha256: z.string(),
    evidence_sha256: z.string(),
    provider_attempts: z.number(),
  }),
  warnings: z.array(z.string()),
  tree_nodes: z.array(
    z.object({
      id: z.string(),
      type: z.enum(["patientNode", "hypothesisNode", "mechanismNode"]),
      data: z.object({ label: z.string() }).passthrough(),
      position: z.object({ x: z.number(), y: z.number() }),
    }),
  ),
  tree_edges: z.array(
    z.object({ id: z.string(), source: z.string(), target: z.string() }),
  ),
}).superRefine((result, ctx) => {
  const issue = (message: string) => ctx.addIssue({ code: "custom", message });
  if (result.strategy !== result.request.strategy) issue("Result mode does not match request");
  if (result.strategy !== "hypothesis" && (result.hypotheses.length || result.tree_nodes.length || result.tree_edges.length))
    issue("Only Mystery Solver returns ranked hypotheses and a reasoning tree");
  if (result.strategy !== "mechanism" && result.mechanism_chains.length)
    issue("Only Mechanism Trace returns standalone mechanism chains");
  if (result.strategy !== "rapid" && result.interaction_context !== null)
    issue("Only Rapid Check returns brief interaction context");
});
export function parseResult(value: unknown): AnalysisResult {
  return resultSchema.parse(value) as AnalysisResult;
}

export async function searchDrugs(query: string): Promise<Medication[]> {
  if (!query.trim()) return [];
  const response = await fetch(
    `${baseUrl()}/api/drugs/search?q=${encodeURIComponent(query)}`,
  );
  if (!response.ok) throw new Error("Medication lookup unavailable");
  return response.json();
}
export async function analyzeCase(
  request: AnalysisRequest,
  signal?: AbortSignal,
): Promise<AnalysisResult> {
  const response = await fetch(`${baseUrl()}/api/analyze`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(request),
    signal,
  });
  if (!response.ok)
    throw new Error(
      response.status === 429
        ? "The demo is busy or its request limit has been reached. Try later."
        : `Analysis request failed (${response.status}).`,
    );
  return parseResult(await response.json());
}

export async function streamAnalyzeCase(
  request: AnalysisRequest,
  handlers: {
    stage: (stage: StageEvent) => void;
    safety: (safety: SafetyAssessment) => void;
    result: (result: AnalysisResult) => void;
  },
  signal: AbortSignal,
): Promise<void> {
  const response = await fetch(`${baseUrl()}/api/analyze/stream`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(request),
    signal,
  });
  if (!response.ok || !response.body)
    throw new Error(
      response.status === 429
        ? "Demo capacity or request limit reached. Try later or view a labelled illustration."
        : `Analysis stream failed (${response.status}).`,
    );
  const reader = response.body.getReader();
  const decoder = new TextDecoder();
  let buffer = "",
    received = false;
  const dispatch = (block: string) => {
    if (!block || block.startsWith(":")) return;
    let kind = "message";
    const lines: string[] = [];
    for (const line of block.split("\n")) {
      if (line.startsWith("event:")) kind = line.slice(6).trim();
      if (line.startsWith("data:")) lines.push(line.slice(5).trimStart());
    }
    if (!lines.length) return;
    const payload: unknown = JSON.parse(lines.join("\n"));
    if (kind === "stage")
      handlers.stage(
        z.object({ stage: z.string(), message: z.string(),
          status: z.enum(["running", "complete", "skipped", "error"]).optional(),
          timestamp: z.iso.datetime({ offset: true }).optional(),
        }).parse(payload),
      );
    else if (kind === "safety") handlers.safety(safetySchema.parse(payload));
    else if (kind === "result") {
      if (received) throw new Error("Duplicate final result");
      received = true;
      handlers.result(parseResult(payload));
    } else if (kind === "error")
      throw new Error("Analysis interrupted; no final result is available.");
  };
  try {
    while (true) {
      const { done, value } = await reader.read();
      buffer += done
        ? decoder.decode()
        : decoder.decode(value, { stream: true });
      buffer = buffer.replace(/\r\n/g, "\n");
      let boundary: number;
      while ((boundary = buffer.indexOf("\n\n")) >= 0) {
        dispatch(buffer.slice(0, boundary));
        buffer = buffer.slice(boundary + 2);
      }
      if (done) {
        if (buffer.trim()) dispatch(buffer);
        break;
      }
    }
    if (!received && !signal.aborted)
      throw new Error(
        "The stream ended before a final result. Safety warnings above still apply.",
      );
  } finally {
    await reader.cancel().catch(() => undefined);
    reader.releaseLock();
  }
}

export type DemoId = "warfarin" | "stjohnswort" | "serotonin";
export async function loadDemoCase(
  id: DemoId,
  signal?: AbortSignal,
  strategy?: AnalysisStrategy,
): Promise<AnalysisResult> {
  // Explicit preloaded illustrations are packaged with the app and work offline.
  if (signal?.aborted) throw new DOMException("Aborted", "AbortError");
  const result = parseResult(strategy ? illustrationModes[id][strategy] : illustrations[id]);
  if (result.provenance.execution !== "illustration")
    throw new Error("Expected a labelled illustration");
  return result;
}
export async function downloadReport(
  result: AnalysisResult,
  format: "pdf" | "json",
) {
  const response = await fetch(`${baseUrl()}/api/export/${format}`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ request: result.request, result }),
  });
  if (!response.ok)
    throw new Error(
      "Export unavailable or report verification failed. Your result remains on screen.",
    );
  const url = URL.createObjectURL(await response.blob());
  const link = document.createElement("a");
  link.href = url;
  link.download = `AdverseIQ_${result.provenance.execution}.${format}`;
  document.body.appendChild(link);
  link.click();
  link.remove();
  setTimeout(() => URL.revokeObjectURL(url), 1000);
}
