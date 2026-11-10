import { AnalysisStrategy } from "@/types";

export const modes = [
  { value: "rapid", label: "Rapid Check", question: "Do these drugs interact?", text: "Detect known interactions. Brief mechanism and basic symptom context; symptoms are optional.", output: "Interaction summary" },
  { value: "mechanism", label: "Mechanism Trace", question: "Why could these drugs cause these symptoms?", text: "Explain relevant pathways with detailed symptom and timeline analysis. Use PubMed when relevant; keep alternatives focused.", output: "Causal mechanism chain" },
  { value: "hypothesis", label: "Mystery Solver", question: "What is the most plausible explanation for these symptoms?", text: "Compare multiple possible causes, symptom and timeline fit, supporting evidence and conflicts. Use PubMed when relevant.", output: "Ranked hypotheses and reasoning tree" },
] as const;

export default function ModeSelector({ strategy, onChange, disabled }: {
  strategy: AnalysisStrategy; onChange: (strategy: AnalysisStrategy) => void; disabled: boolean;
}) {
  return (
    <fieldset disabled={disabled} className="rounded-2xl border border-white/10 bg-[#0c1422] p-5 md:p-7">
      <legend className="sr-only">Choose an analysis mode</legend>
      <h2 className="text-lg font-semibold">Choose an analysis mode</h2>
      <div className="grid md:grid-cols-3 gap-3 mt-4">
        {modes.map((mode) => (
          <label className={`cursor-pointer rounded-xl border p-4 ${strategy === mode.value ? "border-cyan-400 bg-cyan-400/5" : "border-white/15"}`} key={mode.value}>
            <input type="radio" name="strategy" checked={strategy === mode.value} onChange={() => onChange(mode.value)} className="mr-2" />
            <span className="font-semibold">{mode.label}</span>
            <p className="text-sm text-cyan-200 mt-3">{mode.question}</p>
            <p className="text-xs text-slate-400 mt-2">{mode.text}</p>
            <p className="text-xs text-slate-300 mt-3">Output: {mode.output}</p>
          </label>
        ))}
      </div>
      <p className="text-xs text-slate-400 mt-4">All modes check every medication pair in the same local corpus and use the same safety rules. Live analyses use GPT-OSS 120B via Groq; retrieval and output structure depend on the selected mode.</p>
    </fieldset>
  );
}
