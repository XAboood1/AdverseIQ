"use client";
import { useEffect, useRef, useState } from "react";
import {
  AnalysisRequest,
  AnalysisResult,
  AnalysisStrategy,
  FindingKey,
  Impairment,
  Medication,
  Observation,
  PatientContext,
  SafetyAssessment,
  StageEvent,
  Symptom,
} from "@/types";
import {
  DemoId,
  downloadReport,
  loadDemoCase,
  streamAnalyzeCase,
} from "@/services/api";
import { illustrations } from "@/services/demoData";
import ModeResults from "@/components/analysis/ModeResults";
import ModeSelector, { modes } from "@/components/analysis/ModeSelector";
import AgentActivity, { ActivityStatus } from "@/components/analysis/AgentActivity";
import Link from "next/link";

const demos: { id: DemoId; title: string }[] = [
  { id: "warfarin", title: "Warfarin + fluconazole" },
  { id: "stjohnswort", title: "St Johns wort + ciclosporin" },
  { id: "serotonin", title: "Sertraline + tramadol" },
];
const findingLabels: Record<FindingKey, string> = {
  spontaneousClonus: "Spontaneous clonus",
  inducibleClonus: "Inducible clonus",
  ocularClonus: "Ocular clonus",
  agitation: "Agitation",
  diaphoresis: "Sweating",
  tremor: "Tremor",
  hyperreflexia: "Hyperreflexia",
  hypertonia: "Hypertonia",
  activeBleeding: "Active bleeding",
  majorBleeding: "Major, recurrent or unstoppable bleeding",
  chestPain: "Chest pain",
  fainting: "Fainting",
  seizure: "Current, first, prolonged or repeated seizure",
  severeConfusion: "Severe confusion",
};
const input =
  "w-full rounded-lg border border-white/15 bg-slate-950 px-3 py-2 text-sm text-white focus:outline-none focus:ring-2 focus:ring-cyan-400";
const panel = "rounded-2xl border border-white/10 bg-[#0c1422] p-5 md:p-7";
const button =
  "rounded-lg border border-white/20 px-4 py-2 text-sm font-semibold hover:bg-white/10 disabled:opacity-40 disabled:cursor-not-allowed";

function SafetyPanel({ safety }: { safety: SafetyAssessment }) {
  return (
    <section
      className={`${panel} ${safety.urgency === "emergent" ? "!border-red-400/60" : safety.urgency === "urgent" ? "!border-amber-400/60" : ""}`}
      aria-live="polite"
    >
      <h2 className="text-lg font-semibold">
        {safety.urgency === "routine"
          ? "No configured red flag identified"
          : safety.urgency === "emergent"
            ? "Immediate professional assessment"
            : "Prompt professional review"}
      </h2>
      <p className="text-sm text-slate-300 mt-2">{safety.message}</p>
      {safety.warnings.map((w) => (
        <p className="mt-3 text-sm" key={w.rule_id}>
          {w.message}{" "}
          <span className="text-slate-400">[{w.evidence_ids.join(", ")}]</span>
        </p>
      ))}
      <p className="mt-3 text-xs text-slate-400">
        Hunter findings: {safety.hunter_status.replaceAll("_", " ")}. Rules have
        no independent clinical validation.
      </p>
    </section>
  );
}

export default function AnalyzePage() {
  const [medications, setMedications] = useState<Medication[]>([
    { displayName: "" },
    { displayName: "" },
  ]);
  const [symptoms, setSymptoms] = useState<Symptom[]>([
    { description: "", severity: "moderate" },
  ]);
  const [context, setContext] = useState<PatientContext>({});
  const [strategy, setStrategy] = useState<AnalysisStrategy>("hypothesis");
  const [recentlyAdded, setRecentlyAdded] = useState("");
  const [ack, setAck] = useState(false);
  const [result, setResult] = useState<AnalysisResult>();
  const [safety, setSafety] = useState<SafetyAssessment>();
  const [stages, setStages] = useState<StageEvent[]>([]);
  const [activityStatus, setActivityStatus] = useState<ActivityStatus>("idle");
  const [activeTab, setActiveTab] = useState<"case" | "activity">("case");
  const [pending, setPending] = useState(false);
  const [exporting, setExporting] = useState(false);
  const [error, setError] = useState("");
  const controller = useRef<AbortController>();
  const generation = useRef(0);
  useEffect(
    () => () => {
      generation.current++;
      controller.current?.abort();
    },
    [],
  );
  const reset = () => {
    generation.current++;
    controller.current?.abort();
    setPending(false);
    setResult(undefined);
    setSafety(undefined);
    setError("");
    setStages([]);
    setActivityStatus("idle");
    setActiveTab("case");
  };
  const loadInputs = (id: DemoId) => {
    reset();
    const req = structuredClone(illustrations[id].request);
    setMedications(req.medications);
    setSymptoms(req.symptoms);
    setContext(req.patientContext || {});
    setRecentlyAdded(req.recentlyAdded || "");
    setAck(false);
  };
  const viewIllustration = async (id: DemoId) => {
    reset();
    const token = ++generation.current;
    const abort = new AbortController();
    controller.current = abort;
    setPending(true);
    try {
      const report = await loadDemoCase(id, abort.signal, strategy);
      if (generation.current === token) {
        setResult(report);
        setActivityStatus("illustration");
        setSafety(report.safety);
        setMedications(structuredClone(report.request.medications));
        setSymptoms(structuredClone(report.request.symptoms));
        setContext(structuredClone(report.request.patientContext || {}));
        setStrategy(report.strategy);
        setRecentlyAdded(report.request.recentlyAdded || "");
        setAck(false);
      }
    } catch (e) {
      if (generation.current === token && !abort.signal.aborted)
        setError(e instanceof Error ? e.message : "Illustration unavailable");
    } finally {
      if (generation.current === token) setPending(false);
    }
  };
  const analyze = async (event: React.FormEvent) => {
    event.preventDefault();
    if (!ack) return;
    reset();
    setActiveTab("activity");
    setActivityStatus("running");
    const token = ++generation.current;
    const abort = new AbortController();
    controller.current = abort;
    setPending(true);
    const request: AnalysisRequest = {
      medications: structuredClone(medications),
      symptoms: structuredClone(symptoms.filter((s) => s.description.trim())),
      patientContext: structuredClone(context),
      strategy,
      recentlyAdded: recentlyAdded || null,
      syntheticAcknowledged: true,
    };
    try {
      await streamAnalyzeCase(
        request,
        {
          stage: (s) => {
            if (generation.current === token)
              setStages((previous) => [...previous, s]);
          },
          safety: (s) => {
            if (generation.current === token) setSafety(s);
          },
          result: (r) => {
            if (generation.current === token) {
              setResult(r);
              setActivityStatus(r.status === "unavailable" ? "unavailable" : "complete");
              if (r.status === "complete") setActiveTab("case");
            }
          },
        },
        abort.signal,
      );
    } catch (e) {
      if (generation.current === token && !abort.signal.aborted) {
        setResult(undefined);
        setActiveTab("activity");
        setActivityStatus("error");
        setError(e instanceof Error ? e.message : "Analysis unavailable");
      }
    } finally {
      if (generation.current === token) setPending(false);
    }
  };
  const cancel = () => {
    generation.current++;
    controller.current?.abort();
    setPending(false);
    setResult(undefined);
    setActivityStatus("cancelled");
    setError(
      "Analysis cancelled. Any safety warning already shown still applies.",
    );
  };
  const exportResult = async (format: "pdf" | "json") => {
    if (!result) return;
    setExporting(true);
    setError("");
    try {
      await downloadReport(result, format);
    } catch (e) {
      setError(e instanceof Error ? e.message : "Export failed");
    } finally {
      setExporting(false);
    }
  };
  const updateMedication = (index: number, patch: Partial<Medication>) =>
    setMedications((previous) =>
      previous.map((m, i) => (i === index ? { ...m, ...patch } : m)),
    );
  const updateSymptom = (index: number, patch: Partial<Symptom>) =>
    setSymptoms((previous) =>
      previous.map((s, i) => (i === index ? { ...s, ...patch } : s)),
    );
  const setFinding = (key: FindingKey, value: Observation) =>
    setContext((previous) => ({
      ...previous,
      observedFindings: { ...previous.observedFindings, [key]: value },
    }));

  return (
    <main className="max-w-6xl mx-auto px-5 py-10 space-y-6">
      <div>
        <Link href="/" className="text-sm text-cyan-300">
          Back to AdverseIQ
        </Link>
        <h1 className="text-3xl md:text-4xl font-bold mt-4">
          Explore a synthetic case
        </h1>
        <p className="text-slate-400 mt-3 max-w-3xl">
          Compare possible explanations, inspect source-linked mechanisms and
          identify missing information for professional review.
        </p>
      </div>
      <ModeSelector strategy={strategy} disabled={pending || exporting} onChange={(next) => {
        reset();
        setStrategy(next);
        setAck(false);
      }} />
      <section className={panel}>
        <h2 className="font-semibold text-lg">
          Three synthetic teaching scenarios
        </h2>
        <p className="text-sm text-slate-400 mt-1">
          Load inputs to run a new analysis, or explicitly open an illustration.
          Inputs and illustrations use the selected mode. Illustrations are not evaluation results.
        </p>
        <div className="grid md:grid-cols-3 gap-4 mt-5">
          {demos.map((d) => (
            <div key={d.id} className="rounded-xl border border-white/10 p-4">
              <h3 className="font-medium text-sm min-h-10">{d.title}</h3>
              <div className="flex flex-wrap gap-2 mt-3">
                <button className={button} onClick={() => loadInputs(d.id)}>
                  Load synthetic inputs
                </button>
                <button
                  className={`${button} text-cyan-300`}
                  onClick={() => viewIllustration(d.id)}
                >
                  View preloaded illustration
                </button>
              </div>
            </div>
          ))}
        </div>
      </section>
      {error && (
        <div
          role="alert"
          className="p-4 border border-red-400/40 rounded-xl text-red-200 text-sm"
        >
          {error}
        </div>
      )}
      {safety && <SafetyPanel safety={safety} />}
      <div role="tablist" aria-label="Analysis workspace" className="flex gap-2 border-b border-white/10 pb-3" onKeyDown={(event) => {
        if (!["ArrowLeft", "ArrowRight", "Home", "End"].includes(event.key)) return;
        event.preventDefault();
        const next = event.key === "Home" ? "case" : event.key === "End" ? "activity" : activeTab === "case" ? "activity" : "case";
        setActiveTab(next);
        document.getElementById(`${next}-tab`)?.focus();
      }}>
        <button type="button" role="tab" id="case-tab" aria-controls="case-panel" aria-selected={activeTab === "case"} tabIndex={activeTab === "case" ? 0 : -1} onClick={() => setActiveTab("case")} className={`${button} ${activeTab === "case" ? "!border-cyan-400/60 text-cyan-300 bg-cyan-400/5" : "text-slate-400"}`}>
          {result ? "Results" : "Case inputs"}
        </button>
        <button type="button" role="tab" id="activity-tab" aria-controls="activity-panel" aria-selected={activeTab === "activity"} tabIndex={activeTab === "activity" ? 0 : -1} onClick={() => setActiveTab("activity")} className={`${button} flex items-center gap-2 ${activeTab === "activity" ? "!border-cyan-400/60 text-cyan-300 bg-cyan-400/5" : "text-slate-400"}`}>
          <span className={`h-2 w-2 rounded-full ${activityStatus === "running" ? "bg-cyan-400 motion-safe:animate-pulse" : "bg-slate-500"}`} />Agents Live
        </button>
      </div>
      <div role="tabpanel" id="activity-panel" aria-labelledby="activity-tab" hidden={activeTab !== "activity"}>
        <AgentActivity events={stages} status={activityStatus} strategy={strategy} onCancel={cancel} />
      </div>
      <div role="tabpanel" id="case-panel" aria-labelledby="case-tab" hidden={activeTab !== "case"} className="space-y-6">
      {result ? (
        <>
          <section className={panel}>
            <div className="flex flex-wrap items-center justify-between gap-4">
              <div>
                <p className="text-xs tracking-wider uppercase text-cyan-300">
                  {result.provenance.execution === "illustration"
                    ? "Preloaded illustration - no model call"
                    : "Live analysis"}{" "}
                  / {result.status}
                </p>
                <h2 className="text-2xl font-semibold mt-2">
                  {modes.find((mode) => mode.value === result.strategy)?.label}
                </h2>
                <p className="text-sm text-slate-400 mt-2">Assessment: {result.assessment.replaceAll("_", " ")}</p>
              </div>
              <div className="flex gap-2 flex-wrap">
                <button className={button} disabled={pending} onClick={reset}>
                  Edit synthetic case
                </button>
                <button
                  className={button}
                  disabled={pending || exporting}
                  onClick={() => exportResult("pdf")}
                >
                  Download PDF
                </button>
                <button
                  className={button}
                  disabled={pending || exporting}
                  onClick={() => exportResult("json")}
                >
                  Download JSON
                </button>
              </div>
            </div>
            <p className="text-sm text-slate-300 mt-4">
              {result.recommendation}
            </p>
            <p className="text-xs text-slate-400 mt-3">
              {result.pairs_checked} unique pairs checked against the limited
              local corpus.{" "}
              {result.unresolved_medications.length > 0 &&
                `Unresolved: ${result.unresolved_medications.join(", ")}`}
            </p>
          </section>
          <ModeResults result={result} />
          <section className={panel}>
            <h2 className="font-semibold text-lg">What is missing?</h2>
            <ul className="list-disc pl-5 text-sm text-slate-300 mt-4 space-y-2">
              {result.missing_information.map((t, i) => (
                <li key={i}>{t}</li>
              ))}
            </ul>
            {result.supplementary_concerns.length > 0 && (
              <>
                <h3 className="font-semibold mt-5">
                  Supplementary model concerns - unaudited
                </h3>
                <ul className="text-sm text-slate-300 mt-2 space-y-2">
                  {result.supplementary_concerns.map((t, i) => (
                    <li key={i}>{t}</li>
                  ))}
                </ul>
              </>
            )}
          </section>
          <section className={panel}>
            <h2 className="font-semibold text-lg">Evidence records</h2>
            <p className="text-sm text-slate-400 mt-2">
              A resolving source identifies a record. Only canonical curated
              relations receive the documented label; retrieved prose requires
              human claim-support review.
            </p>
            <div className="space-y-5 mt-5">
              {result.evidence.map((e) => (
                <article
                  key={e.id}
                  id={`source-${e.id}`}
                  className="scroll-mt-24 border-t border-white/10 pt-4"
                >
                  <a
                    className="text-cyan-300 underline text-sm"
                    href={e.url}
                    target="_blank"
                    rel="noreferrer"
                  >
                    {e.title} ({e.year})
                  </a>
                  <p className="text-xs text-slate-400 mt-2">
                    {e.id} / {e.identity_status} / version {e.version}
                  </p>
                  <p className="text-sm text-slate-300 mt-2 whitespace-pre-wrap">
                    {e.passage ||
                      "No abstract or supporting passage available."}
                  </p>
                </article>
              ))}
            </div>
          </section>
          <section className={panel}>
            <h2 className="font-semibold">Limitations and provenance</h2>
            <ul className="text-sm text-slate-400 mt-3 space-y-2">
              {result.warnings.map((w, i) => (
                <li key={i}>{w}</li>
              ))}
            </ul>
            <p className="text-xs text-slate-500 mt-5 break-words">
              {result.provenance.model} via Groq / prompt{" "}
              {result.provenance.prompt_version} / corpus{" "}
              {result.provenance.corpus_version} / rules{" "}
              {result.provenance.rules_version} /{" "}
              {result.provenance.generated_at}
            </p>
            <p className="text-sm text-amber-100 mt-4">{result.disclaimer}</p>
          </section>
        </>
      ) : (
        <form onSubmit={analyze} className="space-y-6">
          <fieldset
            disabled={pending}
            className="space-y-6 disabled:opacity-60"
          >
            <section className={panel}>
              <h2 className="text-lg font-semibold">Medication history</h2>
              <p className="text-sm text-slate-400 mt-1">
                Include supplements. Dates and doses are optional; missing
                details remain unknown. Up to 10 medicines.
              </p>
              <div className="space-y-4 mt-5">
                {medications.map((m, i) => (
                  <div
                    key={i}
                    className="grid md:grid-cols-12 gap-3 rounded-xl border border-white/10 p-4"
                  >
                    <label className="md:col-span-4 text-xs text-slate-400">
                      Medication or supplement
                      <input
                        required
                        maxLength={100}
                        className={`${input} mt-1`}
                        value={m.displayName}
                        onChange={(e) =>
                          updateMedication(i, {
                            displayName: e.target.value,
                            genericName: "",
                          })
                        }
                      />
                    </label>
                    <label className="md:col-span-2 text-xs text-slate-400">
                      Dose
                      <input
                        maxLength={80}
                        className={`${input} mt-1`}
                        value={m.dose || ""}
                        onChange={(e) =>
                          updateMedication(i, { dose: e.target.value || null })
                        }
                      />
                    </label>
                    <label className="md:col-span-2 text-xs text-slate-400">
                      Frequency
                      <input
                        maxLength={80}
                        className={`${input} mt-1`}
                        value={m.frequency || ""}
                        onChange={(e) =>
                          updateMedication(i, {
                            frequency: e.target.value || null,
                          })
                        }
                      />
                    </label>
                    <label className="md:col-span-2 text-xs text-slate-400">
                      Started
                      <input
                        type="date"
                        className={`${input} mt-1`}
                        value={m.startDate || ""}
                        onChange={(e) =>
                          updateMedication(i, {
                            startDate: e.target.value || null,
                          })
                        }
                      />
                    </label>
                    <label className="md:col-span-2 text-xs text-slate-400">
                      Changed
                      <input
                        type="date"
                        className={`${input} mt-1`}
                        value={m.changeDate || ""}
                        onChange={(e) =>
                          updateMedication(i, {
                            changeDate: e.target.value || null,
                          })
                        }
                      />
                    </label>
                    <button
                      type="button"
                      disabled={medications.length <= 2}
                      className="text-xs text-red-300 text-left"
                      onClick={() =>
                        setMedications((previous) =>
                          previous.filter((_, j) => j !== i),
                        )
                      }
                    >
                      Remove
                    </button>
                  </div>
                ))}
              </div>
              <button
                type="button"
                className={`${button} mt-4`}
                disabled={medications.length >= 10}
                onClick={() =>
                  setMedications((previous) => [
                    ...previous,
                    { displayName: "" },
                  ])
                }
              >
                Add medication
              </button>
              <label className="block text-xs text-slate-400 mt-5">
                Recently added or changed medication (optional)
                <input
                  maxLength={100}
                  className={`${input} mt-1`}
                  value={recentlyAdded}
                  onChange={(e) => setRecentlyAdded(e.target.value)}
                />
              </label>
            </section>
            <section className={panel}>
              <h2 className="text-lg font-semibold">Symptoms and timeline</h2>
              <div className="space-y-4 mt-5">
                {symptoms.map((s, i) => (
                  <div key={i} className="grid md:grid-cols-12 gap-3">
                    <label className="md:col-span-7 text-xs text-slate-400">
                      Symptom description
                      <input
                        required={strategy !== "rapid"}
                        maxLength={500}
                        className={`${input} mt-1`}
                        value={s.description}
                        onChange={(e) =>
                          updateSymptom(i, { description: e.target.value })
                        }
                      />
                    </label>
                    <label className="md:col-span-2 text-xs text-slate-400">
                      Severity
                      <select
                        className={`${input} mt-1`}
                        value={s.severity}
                        onChange={(e) =>
                          updateSymptom(i, {
                            severity: e.target.value as Symptom["severity"],
                          })
                        }
                      >
                        <option>mild</option>
                        <option>moderate</option>
                        <option>severe</option>
                      </select>
                    </label>
                    <label className="md:col-span-2 text-xs text-slate-400">
                      Onset
                      <input
                        type="date"
                        className={`${input} mt-1`}
                        value={s.onset || ""}
                        onChange={(e) =>
                          updateSymptom(i, { onset: e.target.value || null })
                        }
                      />
                    </label>
                    <button
                      type="button"
                      disabled={symptoms.length <= 1}
                      className="text-xs text-red-300"
                      onClick={() =>
                        setSymptoms((previous) =>
                          previous.filter((_, j) => j !== i),
                        )
                      }
                    >
                      Remove
                    </button>
                  </div>
                ))}
              </div>
              <button
                type="button"
                className={`${button} mt-4`}
                disabled={symptoms.length >= 10}
                onClick={() =>
                  setSymptoms((previous) => [
                    ...previous,
                    { description: "", severity: "moderate" },
                  ])
                }
              >
                Add symptom
              </button>
            </section>
            <section className={panel}>
              <h2 className="text-lg font-semibold">
                Optional synthetic context
              </h2>
              <div className="grid md:grid-cols-5 gap-4 mt-5">
                <label className="text-xs text-slate-400">
                  Age
                  <input
                    type="number"
                    min={0}
                    max={120}
                    step={1}
                    className={`${input} mt-1`}
                    value={context.age ?? ""}
                    onChange={(e) =>
                      setContext({
                        ...context,
                        age:
                          e.target.value === "" ? null : Number(e.target.value),
                      })
                    }
                  />
                </label>
                <label className="text-xs text-slate-400">
                  Sex
                  <select
                    className={`${input} mt-1`}
                    value={context.sex || "unknown"}
                    onChange={(e) =>
                      setContext({
                        ...context,
                        sex: e.target.value as PatientContext["sex"],
                      })
                    }
                  >
                    {["unknown", "M", "F", "Other"].map((v) => (
                      <option key={v}>{v}</option>
                    ))}
                  </select>
                </label>
                {(["renalImpairment", "hepaticImpairment"] as const).map(
                  (key) => (
                    <label key={key} className="text-xs text-slate-400">
                      {key === "renalImpairment"
                        ? "Renal impairment"
                        : "Hepatic impairment"}
                      <select
                        className={`${input} mt-1`}
                        value={context[key] || "unknown"}
                        onChange={(e) =>
                          setContext({
                            ...context,
                            [key]: e.target.value as Impairment,
                          })
                        }
                      >
                        {[
                          "unknown",
                          "none",
                          "present_unspecified",
                          "mild",
                          "moderate",
                          "severe",
                        ].map((v) => (
                          <option value={v} key={v}>
                            {v.replaceAll("_", " ")}
                          </option>
                        ))}
                      </select>
                    </label>
                  ),
                )}
                <label className="text-xs text-slate-400">
                  Pregnancy
                  <select
                    className={`${input} mt-1`}
                    value={
                      context.pregnant === true
                        ? "yes"
                        : context.pregnant === false
                          ? "no"
                          : "unknown"
                    }
                    onChange={(e) =>
                      setContext({
                        ...context,
                        pregnant:
                          e.target.value === "unknown"
                            ? null
                            : e.target.value === "yes",
                      })
                    }
                  >
                    <option value="unknown">unknown</option>
                    <option value="yes">yes</option>
                    <option value="no">no</option>
                  </select>
                </label>
              </div>
              <details className="mt-6">
                <summary className="cursor-pointer text-cyan-300 text-sm">
                  Structured observed findings and measurements
                </summary>
                <p className="text-xs text-slate-400 mt-3">
                  Free-text symptoms do not trigger deterministic rules. Record
                  observed findings explicitly; unknown does not mean absent.
                  Severe confusion alone is not a validated standalone rule
                  here.
                </p>
                <div className="grid md:grid-cols-3 gap-4 mt-4">
                  {(
                    Object.entries(findingLabels) as [FindingKey, string][]
                  ).map(([key, label]) => (
                    <label className="text-xs text-slate-400" key={key}>
                      {label}
                      <select
                        className={`${input} mt-1`}
                        value={context.observedFindings?.[key] || "unknown"}
                        onChange={(e) =>
                          setFinding(key, e.target.value as Observation)
                        }
                      >
                        {["unknown", "present", "absent"].map((v) => (
                          <option key={v}>{v}</option>
                        ))}
                      </select>
                    </label>
                  ))}
                  <label className="text-xs text-slate-400">
                    Measured temperature (C)
                    <input
                      type="number"
                      min={30}
                      max={45}
                      step={0.1}
                      className={`${input} mt-1`}
                      value={context.observedFindings?.temperatureC ?? ""}
                      onChange={(e) =>
                        setContext({
                          ...context,
                          observedFindings: {
                            ...context.observedFindings,
                            temperatureC:
                              e.target.value === ""
                                ? null
                                : Number(e.target.value),
                          },
                        })
                      }
                    />
                  </label>
                </div>
                <h3 className="font-semibold text-sm mt-6">
                  Recorded laboratory measurements
                </h3>
                {(context.recentLabs || []).map((lab, i) => (
                  <div className="grid md:grid-cols-5 gap-3 mt-3" key={i}>
                    {(["name", "value", "unit", "dateTaken"] as const).map(
                      (key) => (
                        <label className="text-xs text-slate-400" key={key}>
                          {key}
                          <input
                            required
                            type={
                              key === "value"
                                ? "number"
                                : key === "dateTaken"
                                  ? "date"
                                  : "text"
                            }
                            step={key === "value" ? "any" : undefined}
                            maxLength={
                              key === "name"
                                ? 80
                                : key === "unit"
                                  ? 40
                                  : undefined
                            }
                            className={`${input} mt-1`}
                            value={lab[key]}
                            onChange={(e) =>
                              setContext({
                                ...context,
                                recentLabs: context.recentLabs?.map((l, j) =>
                                  i === j
                                    ? {
                                        ...l,
                                        [key]:
                                          key === "value"
                                            ? Number(e.target.value)
                                            : e.target.value,
                                      }
                                    : l,
                                ),
                              })
                            }
                          />
                        </label>
                      ),
                    )}
                    <button
                      className="text-xs text-red-300"
                      type="button"
                      onClick={() =>
                        setContext({
                          ...context,
                          recentLabs: context.recentLabs?.filter(
                            (_, j) => j !== i,
                          ),
                        })
                      }
                    >
                      Remove
                    </button>
                  </div>
                ))}
                <button
                  type="button"
                  className={`${button} mt-4`}
                  disabled={(context.recentLabs?.length || 0) >= 10}
                  onClick={() =>
                    setContext({
                      ...context,
                      recentLabs: [
                        ...(context.recentLabs || []),
                        { name: "", value: 0, unit: "", dateTaken: "" },
                      ],
                    })
                  }
                >
                  Add measured lab
                </button>
              </details>
            </section>
            <section className={panel}>
              <h2 className="text-lg font-semibold">Run {modes.find((mode) => mode.value === strategy)?.label}</h2>
              <p className="text-sm text-slate-400 mt-2">{modes.find((mode) => mode.value === strategy)?.question}</p>
              <label className="flex gap-3 text-sm text-slate-300 mt-6">
                <input
                  required
                  type="checkbox"
                  checked={ack}
                  onChange={(e) => setAck(e.target.checked)}
                />
                I confirm these are synthetic inputs and contain no real patient
                information.
              </label>
              <button
                type="submit"
                className={`${button} mt-5 !bg-cyan-400 !text-slate-950 !border-cyan-400 px-6`}
                disabled={!ack}
              >
                Run live analysis
              </button>
            </section>
          </fieldset>
        </form>
      )}
      </div>
    </main>
  );
}
