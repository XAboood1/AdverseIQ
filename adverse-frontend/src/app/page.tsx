import Link from "next/link";
import { ArrowRight, BookOpen, GitBranch, ShieldCheck } from "lucide-react";

export default function Home() {
  return (
    <main>
      <section className="relative overflow-hidden border-b border-white/10 medical-grid-bg">
        <div className="container max-w-6xl mx-auto px-6 py-20 md:py-28 grid md:grid-cols-2 gap-14 items-center">
          <div>
            <p className="text-xs font-semibold uppercase tracking-[0.2em] text-cyan-300">
              Medication safety / research prototype
            </p>
            <h1 className="text-4xl md:text-6xl font-bold leading-tight mt-6 tracking-tight">
              Possible causes.
              <br />
              <span className="text-cyan-300">Traceable evidence.</span>
              <br />
              Visible uncertainty.
            </h1>
            <p className="text-slate-300 leading-relaxed mt-6 max-w-xl">
              AdverseIQ connects synthetic medication histories and symptom
              timelines to source-linked drug information, competing
              explanations and missing clinical findings.
            </p>
            <div className="flex flex-wrap gap-3 mt-8">
              <Link
                href="/analyze"
                className="inline-flex items-center gap-2 rounded-lg bg-cyan-400 text-slate-950 font-semibold px-6 py-3"
              >
                Explore a synthetic case <ArrowRight size={18} />
              </Link>
              <a
                href="#method"
                className="rounded-lg border border-white/20 px-6 py-3 text-sm"
              >
                How the evidence is checked
              </a>
            </div>
            <p className="text-xs text-slate-400 mt-6">
              GPT-OSS 120B via GroqCloud / FastAPI / RxNorm / PubMed
            </p>
          </div>
          <div className="rounded-3xl border border-white/15 bg-slate-950/90 p-7 md:p-9 shadow-2xl">
            <p className="text-xs uppercase tracking-widest text-slate-400">
              Illustrative workflow
            </p>
            <h2 className="text-xl font-semibold mt-3">
              A medication pair is a starting point
            </h2>
            <div className="space-y-3 mt-6">
              {[
                {
                  title: "Synthetic case",
                  text: "Medication history, symptoms, timing and observed findings.",
                },
                {
                  title: "Evidence first",
                  text: "Known relations and retrieved literature with explicit source IDs.",
                },
                {
                  title: "Competing explanations",
                  text: "Medication-related possibilities alongside clinical alternatives.",
                },
                {
                  title: "Professional review",
                  text: "Missing information, source support and independent prototype safety rules.",
                },
              ].map((step, i) => (
                <div
                  key={step.title}
                  className="flex gap-4 border border-white/10 rounded-xl p-4"
                >
                  <span className="text-cyan-300 text-sm font-mono pt-0.5">
                    0{i + 1}
                  </span>
                  <div>
                    <h3 className="font-semibold text-sm">{step.title}</h3>
                    <p className="text-xs text-slate-400 mt-1 leading-relaxed">
                      {step.text}
                    </p>
                  </div>
                </div>
              ))}
            </div>
            <p className="text-xs text-amber-200 mt-5">
              Organizing evidence does not establish a diagnosis or prove a
              causal relationship.
            </p>
          </div>
        </div>
      </section>
      <section id="features" className="container max-w-6xl mx-auto px-6 py-16">
        <p className="text-xs uppercase tracking-widest text-cyan-300">
          Three workflows / one model
        </p>
        <h2 className="text-3xl font-semibold mt-3">
          Three questions, three distinct outputs
        </h2>
        <div className="grid md:grid-cols-3 gap-5 mt-8">
          {[
            {
              name: "Rapid Check",
              text: "Do these drugs interact? Detect known interactions across every pair and return a brief interaction summary. Symptoms are optional.",
              icon: ShieldCheck,
            },
            {
              name: "Mechanism Trace",
              text: "Why could these drugs cause these symptoms? Follow ordered causal mechanism steps with detailed symptom and timeline context.",
              icon: BookOpen,
            },
            {
              name: "Mystery Solver",
              text: "What is the most plausible explanation? Compare and rank multiple causes using evidence, timeline fit and a branching reasoning tree.",
              icon: GitBranch,
            },
          ].map((mode) => (
            <article
              key={mode.name}
              className="rounded-2xl border border-white/10 bg-[#0c1422] p-6"
            >
              <mode.icon className="text-cyan-300" size={25} />
              <h3 className="text-lg font-semibold mt-5">{mode.name}</h3>
              <p className="text-sm text-slate-400 mt-3 leading-relaxed">
                {mode.text}
              </p>
            </article>
          ))}
        </div>
      </section>
      <section id="method" className="border-y border-white/10 bg-[#0c1422]">
        <div className="container max-w-6xl mx-auto px-6 py-16 grid md:grid-cols-2 gap-12">
          <div>
            <p className="text-xs uppercase tracking-widest text-cyan-300">
              Evidence and uncertainty
            </p>
            <h2 className="text-3xl font-semibold mt-3">
              See what supports each mechanism
            </h2>
            <p className="text-sm text-slate-400 leading-relaxed mt-5">
              The backend checks source identifiers and exact curated drug
              relations independently of generated explanations. A citation
              alone does not establish that a claim is supported.
            </p>
            <p className="text-sm text-slate-400 leading-relaxed mt-4">
              Generated clinical narrative requires human review. The prototype
              does not provide calibrated diagnostic probabilities, prescribe
              changes or clear a patient as safe.
            </p>
          </div>
          <div className="space-y-4">
            {[
              {
                label: "Documented",
                text: "A canonical drug relation matches a source-linked corpus record.",
              },
              {
                label: "Indirect",
                text: "A source is identified, but the generated claim has not been audited.",
              },
              {
                label: "Insufficient support / unverified",
                text: "Evidence is missing or a claimed source or drug relation does not match.",
              },
            ].map((item) => (
              <div
                key={item.label}
                className="rounded-xl border border-white/10 p-4"
              >
                <h3 className="text-sm text-cyan-200 font-semibold">
                  {item.label}
                </h3>
                <p className="text-sm text-slate-400 mt-2">{item.text}</p>
              </div>
            ))}
          </div>
        </div>
      </section>
      <section
        id="demo-cases"
        className="container max-w-6xl mx-auto px-6 py-16"
      >
        <h2 className="text-3xl font-semibold">Synthetic teaching scenarios</h2>
        <p className="text-slate-400 mt-4">
          Choose a clearly labelled illustration or run a new live analysis from
          the supplied inputs.
        </p>
        <div className="grid md:grid-cols-3 gap-5 mt-8">
          {[
            {
              title: "Warfarin + fluconazole",
              text: "Bleeding symptoms, a known interaction and the need for measured INR review.",
            },
            {
              title: "St Johns wort + ciclosporin",
              text: "Supplement history, reduced exposure and the limits of nonspecific symptoms.",
            },
            {
              title: "Sertraline + tramadol",
              text: "Possible serotonergic toxicity and the precise findings needed for assessment.",
            },
          ].map((c) => (
            <article
              className="rounded-2xl border border-white/10 p-6"
              key={c.title}
            >
              <h3 className="font-semibold">{c.title}</h3>
              <p className="text-sm text-slate-400 mt-3">{c.text}</p>
              <Link
                href="/analyze"
                className="inline-flex gap-2 text-sm text-cyan-300 mt-6"
              >
                Open teaching scenarios <ArrowRight size={16} />
              </Link>
            </article>
          ))}
        </div>
      </section>
      <section id="trust" className="container max-w-6xl mx-auto px-6 pb-16">
        <div className="rounded-2xl border border-amber-400/25 p-7">
          <h2 className="text-xl font-semibold">
            Built for transparent research
          </h2>
          <p className="text-sm text-slate-400 mt-4 leading-relaxed">
            AdverseIQ explores explainable medication-safety support relevant to
            health innovation and patient safety in Oman. It has no Ministry of
            Health integration, clinical deployment or independent clinical
            validation.
          </p>
          <p className="text-sm text-slate-400 mt-3 leading-relaxed">
            The evaluation compares an internal conventional lookup baseline
            with the full prototype on a predefined synthetic case set.
            Performance claims will only be published from completed, audited
            runs. Teaching illustrations are excluded from experimental results.
          </p>
          <p className="text-sm text-amber-100 mt-5">
            Use synthetic data only. No server-side case storage. Inputs are
            processed by external inference and public drug-information
            services; provider data controls require separate review.
          </p>
        </div>
      </section>
    </main>
  );
}
