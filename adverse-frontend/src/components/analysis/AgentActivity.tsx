"use client";

import { useEffect, useRef } from "react";
import { AnalysisStrategy, StageEvent } from "@/types";

export type ActivityStatus = "idle" | "running" | "complete" | "unavailable" | "cancelled" | "error" | "illustration";
type StepStatus = "waiting" | "running" | "complete" | "skipped" | "error" | "cancelled";

const analysisLabels = {
  rapid: "Rapid Check",
  mechanism: "Mechanism Trace",
  hypothesis: "Mystery Solver",
};
const labels: Record<StepStatus, string> = {
  waiting: "Waiting", running: "Working", complete: "Done", skipped: "Skipped", error: "Interrupted", cancelled: "Cancelled",
};
const colors: Record<StepStatus, string> = {
  waiting: "text-slate-500", running: "text-cyan-300", complete: "text-emerald-300",
  skipped: "text-slate-400", error: "text-amber-200", cancelled: "text-slate-400",
};
const steps = [
  { id: "normalizing", label: "Medication check" },
  { id: "safety", label: "Safety review" },
  { id: "checking_pairs", label: "Interaction lookup" },
  { id: "retrieving", label: "Evidence search" },
  { id: "analyzing", label: "Analysis" },
  { id: "verifying", label: "Evidence verification" },
  { id: "reporting", label: "Report preparation" },
];

export function activitySteps(events: StageEvent[], status: ActivityStatus, strategy: AnalysisStrategy) {
  return steps.map((step) => {
    const event = events.filter((entry) => entry.stage === step.id).at(-1);
    let state: StepStatus = event ? event.status || "running" : "waiting";
    if (state === "running" && status !== "running") {
      if (status === "cancelled") state = "cancelled";
      else if (status === "error" || status === "unavailable") state = "error";
    }
    return { ...step, label: step.id === "analyzing" ? analysisLabels[strategy] : step.label, event, state };
  });
}

export default function AgentActivity({ events, status, strategy, onCancel }: {
  events: StageEvent[]; status: ActivityStatus; strategy: AnalysisStrategy; onCancel: () => void;
}) {
  const log = useRef<HTMLDivElement>(null);
  useEffect(() => {
    if (log.current) log.current.scrollTop = log.current.scrollHeight;
  }, [events]);
  const activities = activitySteps(events, status, strategy);
  const statusText = {
    idle: "Ready for a live analysis", running: "Live activity", complete: "Analysis complete",
    unavailable: "Live assessment unavailable", cancelled: "Analysis cancelled", error: "Connection or analysis interrupted",
    illustration: "Preloaded illustration",
  }[status];
  const emptyText = status === "illustration"
    ? "This illustration was preloaded. No live analysis ran."
    : status === "cancelled"
      ? "Cancelled before any activity updates arrived."
      : status === "error"
        ? "The analysis was interrupted before any activity updates arrived."
        : status === "running"
          ? "Connecting to the analysis stream…"
          : "Waiting for a live analysis. Load inputs, then run your selected mode.";

  return (
    <section className="rounded-2xl border border-cyan-400/25 bg-[#0a1320] p-5 md:p-7 shadow-[0_0_35px_rgba(6,182,212,0.04)]" aria-label="Agents Live">
      <div className="flex flex-wrap items-center justify-between gap-4">
        <div>
          <p className="text-xs font-semibold tracking-[0.2em] uppercase text-cyan-300">Agents Live</p>
          <h2 className="flex items-center gap-3 text-xl font-semibold mt-4">
            <span className={`h-2.5 w-2.5 rounded-full ${status === "running" ? "bg-cyan-400 motion-safe:animate-pulse" : status === "complete" ? "bg-emerald-400" : "bg-slate-500"}`} />
            {statusText}
          </h2>
          <p className="text-sm text-slate-400 mt-2">{analysisLabels[strategy]} · live workflow activity</p>
        </div>
        {status === "running" && <button type="button" onClick={onCancel} className="rounded-lg border border-white/20 px-4 py-2 text-sm hover:bg-white/5">Cancel analysis</button>}
      </div>
      {(events.length > 0 || status === "running") && <div className="grid sm:grid-cols-2 lg:grid-cols-4 gap-3 mt-6">
        {activities.map((step) => (
          <article key={step.id} className={`rounded-xl border p-4 ${step.state === "running" ? "border-cyan-400/50 bg-cyan-400/5" : "border-white/10 bg-slate-950/30"}`}>
            <div className="flex items-center justify-between gap-2">
              <h3 className="text-sm font-medium">{step.label}</h3>
              <span className={`text-[11px] ${colors[step.state]}`}>{labels[step.state]}</span>
            </div>
            <p className="text-xs leading-relaxed text-slate-400 mt-3">{step.event?.message || (status === "illustration" ? "No live activity" : "Not started")}</p>
          </article>
        ))}
      </div>}
      <div ref={log} role="log" aria-live="polite" aria-relevant="additions" aria-label="Live workflow activity" className="mt-5 max-h-72 min-h-36 overflow-y-auto rounded-xl border border-cyan-500/20 bg-[#050c12] p-4 md:p-5 font-mono text-xs leading-relaxed">
        {!events.length ? <p className="text-cyan-500/70">{emptyText}</p> : (
          <ol className="space-y-3">
            {events.map((event, index) => {
              const actor = activities.find((step) => step.id === event.stage)?.label || "Workflow";
              return <li key={`${event.stage}-${index}`} className="flex gap-3">
                <time dateTime={event.timestamp} className="shrink-0 text-slate-500">{event.timestamp ? new Date(event.timestamp).toLocaleTimeString([], { hour12: false }) : "—"}</time>
                <p><span className="text-cyan-300">{actor}</span><span className="text-slate-500"> / {event.status || "update"}</span><span className="block text-slate-300 mt-1">{event.message}</span></p>
              </li>;
            })}
          </ol>
        )}
      </div>
      {(status === "error" || status === "unavailable") && <p className="text-sm text-amber-100 mt-4">The live run was interrupted. Any completed lookup and safety checks remain visible; unfinished activities have not been marked complete.</p>}
      {status === "cancelled" && <p className="text-sm text-slate-400 mt-4">The run was cancelled. Any safety warning already shown still applies.</p>}
    </section>
  );
}
