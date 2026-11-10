import { AnalysisResult, VerifiedClaim } from "@/types";
import ReasoningTree from "@/components/tree/ReasoningTree";

const panel = "rounded-2xl border border-white/10 bg-[#0c1422] p-5 md:p-7";

function Claim({ claim }: { claim: VerifiedClaim }) {
  return (
    <div className="border-l-2 border-cyan-500/50 pl-4">
      <span className={`text-xs uppercase tracking-wide ${claim.support === "documented" ? "text-emerald-300" : "text-amber-200"}`}>
        {claim.support.replaceAll("_", " ")}
      </span>
      <p className="text-sm text-slate-200 mt-1">{claim.text}</p>
      <p className="text-xs text-slate-400 mt-2">{claim.verification_note}</p>
      <div className="flex flex-wrap gap-3 mt-2">
        {claim.evidence_ids.map((id) => <a key={id} href={`#source-${id}`} className="text-xs text-cyan-300 underline">{id}</a>)}
      </div>
    </div>
  );
}

function Context({ supporting, limiting, mechanism = false }: {
  supporting: string[]; limiting: string[]; mechanism?: boolean;
}) {
  return (
    <div className="grid md:grid-cols-2 gap-5 mt-5 text-sm">
      {[
        { title: mechanism ? "Symptom and timeline fit" : "Supporting context", entries: supporting },
        { title: mechanism ? "Limits on the causal link" : "Conflicting context and alternatives", entries: limiting },
      ].map(({ title, entries }) => (
        <div key={title}>
          <h3 className="font-semibold">{title}</h3>
          <p className="text-xs text-slate-500">Unaudited narrative</p>
          <ul className="mt-2 space-y-2 text-slate-300">
            {entries.map((text, i) => <li key={i}>{text}</li>)}
            {!entries.length && <li>No additional context returned.</li>}
          </ul>
        </div>
      ))}
    </div>
  );
}

export default function ModeResults({ result }: { result: AnalysisResult }) {
  return (
    <>
      <section className={panel}>
        <h2 className="font-semibold text-lg">{result.strategy === "rapid" ? "Interaction summary" : "Known interaction records"}</h2>
        <p className="text-sm text-slate-400 mt-2">All {result.pairs_checked} unique medication pairs were checked against the same limited local corpus. A documented relation does not prove the cause of symptoms.</p>
        <div className="space-y-4 mt-4">
          {result.interactions.map((interaction) => (
            <article key={interaction.relation_id} className="border-l-2 border-emerald-500/50 pl-4">
              <h3 className="font-semibold">{interaction.drugs.join(" + ")}</h3>
              <p className="text-xs text-emerald-300 mt-1">Documented interaction relation</p>
              <p className="text-sm text-slate-200 mt-2">{interaction.summary}</p>
              <div className="flex gap-3 mt-2">{interaction.evidence_ids.map((id) => <a key={id} href={`#source-${id}`} className="text-xs text-cyan-300 underline">{id}</a>)}</div>
            </article>
          ))}
          {!result.interactions.length && <p className="text-sm text-amber-100">No matching relation in this limited corpus. This is a coverage gap and does not establish safety.</p>}
        </div>
        {result.strategy === "rapid" && result.interaction_context && (
          <div className="mt-5 border-t border-white/10 pt-4">
            <h3 className="font-semibold">Brief case context</h3>
            <p className="text-xs text-slate-500 mt-1">{result.provenance.execution === "illustration" ? "Preloaded teaching narrative" : "Model-generated narrative; unaudited"}</p>
            <p className="text-sm text-slate-300 mt-2">{result.interaction_context}</p>
          </div>
        )}
        {result.status === "unavailable" && <p className="text-sm text-amber-100 mt-4">Live assessment unavailable. The interaction records above are deterministic corpus matches.</p>}
      </section>
      {result.strategy === "mechanism" && (
        <section className={panel}>
          <h2 className="font-semibold text-xl">Causal mechanism chains</h2>
          <p className="text-sm text-slate-400 mt-2">How could the medication effects lead to the recorded symptoms? Each step has its own evidence status; a proposed link is not established patient causality.</p>
          {!result.mechanism_chains.length && <p className="text-sm text-amber-100 mt-4">No supported mechanism chain was returned. Review the missing information and coverage limits.</p>}
          {result.mechanism_chains.map((chain) => (
            <article key={chain.id} className="mt-6 border-t border-white/10 pt-5">
              <h3 className="font-semibold text-lg">{chain.description}</h3>
              <p className="text-xs text-slate-500 mt-1">{chain.narrative_status.replaceAll("_", " ")}</p>
              <ol className="mt-5 space-y-5">
                {chain.steps.map((step, index) => <li key={step.id}><p className="text-xs font-semibold text-cyan-300 mb-2">Step {index + 1}</p><Claim claim={step} /></li>)}
              </ol>
              <Context supporting={chain.supporting_context} limiting={chain.limiting_context} mechanism />
            </article>
          ))}
        </section>
      )}
      {result.strategy === "hypothesis" && (
        <section className="space-y-5">
          <h2 className="font-semibold text-xl">Ranked hypotheses</h2>
          <p className="text-sm text-slate-400">What is the most plausible explanation? Rank is a qualitative comparison for review, not a diagnostic probability.</p>
          {!result.hypotheses.length && <p className={`${panel} text-sm text-amber-100`}>No assessable ranked explanation was returned.</p>}
          {result.hypotheses.map((hypothesis, index) => (
            <article key={hypothesis.id} className={panel}>
              <p className="text-xs text-cyan-300">Rank {index + 1} / {hypothesis.narrative_status.replaceAll("_", " ")}</p>
              <h3 className="font-semibold text-lg mt-2">{hypothesis.description}</h3>
              <div className="space-y-4 mt-4">{hypothesis.claims.map((claim) => <Claim key={claim.id} claim={claim} />)}</div>
              <Context supporting={hypothesis.supporting_evidence} limiting={hypothesis.conflicting_evidence} />
            </article>
          ))}
          {result.tree_nodes.length > 0 && (
            <div>
              <h3 className="font-semibold text-lg mb-3">Reasoning tree</h3>
              <p className="text-sm text-slate-400 mb-4">This diagram organizes competing explanations and mechanism claims. It does not establish causality; full text is shown above.</p>
              <ReasoningTree nodes={result.tree_nodes} edges={result.tree_edges} />
            </div>
          )}
        </section>
      )}
      {result.strategy !== "rapid" && (
        <section className={panel}>
          <h2 className="font-semibold text-lg">Recorded timeline</h2>
          <ol className="space-y-3 mt-4 text-sm text-slate-300">
            {result.timeline.map((event, i) => <li key={i}><time className="text-cyan-300">{event.date}</time> · {event.kind.replaceAll("_", " ")}: {event.description}</li>)}
          </ol>
          <p className="text-xs text-slate-400 mt-4">Only recorded dates are shown. Missing dates remain unknown; timing alone does not prove a causal relationship.</p>
        </section>
      )}
    </>
  );
}
