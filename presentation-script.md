# AdverseIQ Presentation Script

## Opening

Hi everyone. Today we are presenting AdverseIQ, a medication-safety research prototype for exploring possible adverse drug events.

It helps organize three questions: Do these medicines interact? How could an interaction lead to the reported symptoms? And which explanation best fits the available evidence?

We demonstrate those questions through three distinct modes: Rapid Check, Mechanism Trace, and Mystery Solver. Live analysis uses GPT-OSS 120B through Groq, supported by a curated interaction corpus and relevant literature.

## Problem Statement

Medication review involves connecting several kinds of information: medicines and supplements, symptoms, recent treatment changes, patient context, and measured findings.

A documented interaction is one part of that picture. Explaining a particular case also requires considering the mechanism, the timing, competing causes, and the information that is still missing.

AdverseIQ brings these elements into a structured assessment that can be inspected and discussed.

## What AdverseIQ Does

Users can enter up to ten medications or supplements and up to ten symptoms. They can also record doses, frequencies, medication start or change dates, symptom onset, patient context, laboratory measurements, and observed clinical findings.

The system normalizes medication names and common aliases, checks every unique medication pair, and gathers available source records. Every mode considers the complete submitted case and applies the same configured safety checks.

The selected mode determines the main question and the structure of the result.

## The Three Analysis Modes

### 1. Rapid Check: Do these drugs interact?

Rapid Check focuses on detecting known interactions across the submitted medicines and supplements. Symptoms are optional.

The result is a concise interaction summary, with source references, a brief explanation of the relevant drug effects, and basic case context when symptoms or dates are supplied.

This mode suits a focused medication-pair review. For example, with warfarin and fluconazole, it identifies the documented interaction and possible increased anticoagulation and bleeding risk, while keeping any missing measurements visible.

### 2. Mechanism Trace: Why could these drugs cause these symptoms?

Mechanism Trace focuses on the proposed causal pathway.

It presents ordered steps connecting medication exposure, a pharmacological effect, and a possible symptom link. Each step carries its own evidence label and references where available.

The assessment examines how the recorded symptoms and timeline fit that pathway, and where the proposed connection remains uncertain. Relevant PubMed evidence can supplement the curated records.

This mode is useful for explaining pharmacology and identifying which missing findings or measurements would help assess a suspected interaction.

### 3. Mystery Solver: What is the most plausible explanation for these symptoms?

Mystery Solver focuses on comparing competing explanations.

It ranks plausible medication-related and non-drug hypotheses, considering their supporting evidence, conflicting findings, symptom fit, and relationship to the recorded timeline.

The result includes a branching reasoning tree that organizes the hypotheses and their mechanism claims. The ranking is qualitative, and the system can return an inconclusive or insufficient-evidence assessment when the case cannot support a clear explanation.

This mode suits complex cases in which several causes remain possible.

## Agents Live: Following the Analysis

During a live run, the Agents Live tab shows the current workflow activity with timestamps and status updates.

The audience can follow medication normalization, safety review, interaction lookup, evidence retrieval, the selected analysis mode, evidence verification, and report preparation.

These updates come from the actual stages of one shared analysis pipeline. Completed work, interruptions, and cancellations remain visible in the activity log. When a run succeeds, the interface opens the results, and the log remains available for review.

## Evidence, Uncertainty, and Safety

The current curated corpus contains 42 interaction relations backed by 17 sources. Each relation records its mechanism, source provenance, supporting summary, and severity context. It is a deliberately selected snapshot with explicit coverage limits.

Results distinguish documented relations from indirect, insufficiently supported, and unverified claims. A documented relation supports the drug interaction; it does not establish that the interaction caused this patient's symptoms. Retrieved papers and generated explanations remain subject to claim-support review.

The system also identifies missing information. Unrecorded findings remain unknown, and unresolved medication identities lead to an explicit incomplete assessment.

Safety warnings use structured observations recorded as present, absent, or unknown. Configured rules cover selected serious presentations, including bleeding, concerning cardiac or neurological findings, and Hunter-pattern assessment. These checks run in every mode, and model output cannot lower a predefined warning.

The prototype has no independent clinical validation. Its assessments are intended for research, teaching, and professional review.

## The Three Teaching Scenarios

### Demo 1: Warfarin and Fluconazole

This case describes new bruising and prolonged minor bleeding after fluconazole was added.

It demonstrates a documented interaction associated with increased anticoagulation and bleeding risk. The result highlights the need for a measured INR and assessment of the recorded bleeding.

### Demo 2: St John's Wort and Ciclosporin

This case describes fatigue after a supplement was introduced during ciclosporin treatment.

It demonstrates how a supplement can reduce ciclosporin exposure through enzyme and transporter induction. The case also illustrates an uncertainty: fatigue is nonspecific, and the drug concentration has not been measured.

### Demo 3: Sertraline and Tramadol

This case describes agitation, sweating, and tremor after tramadol was added.

It demonstrates investigation of possible serotonergic toxicity and competing explanations. Clonus and reflex findings are missing, so the available information is insufficient for a complete Hunter-pattern assessment.

Each scenario is available in all three modes. Users can load its inputs for a new live analysis or view a clearly identified preloaded illustration.

## Reports and Traceability

Results can be downloaded as PDF or JSON reports containing the submitted inputs, final assessment, evidence labels, references, safety wording, and missing information.

Reports also include provenance such as the model, application, prompt, corpus, and safety-rule versions. The backend rechecks evidence labels and safety findings before export, preserving a traceable record of the assessment.

## Suggested Live Demo Flow

First, select Rapid Check and load the warfarin-fluconazole inputs. Run the analysis and show the interaction summary and recorded safety findings.

Next, select Mechanism Trace and load the St John's wort-ciclosporin inputs. Walk through the mechanism steps, symptom and timeline context, and missing measurements.

Finally, select Mystery Solver and load the sertraline-tramadol inputs. Open Agents Live during the run, then compare the ranked explanations and inspect the reasoning tree.

Finish by downloading a PDF or JSON report. If a live request is unavailable, show its recorded status and use the separate preloaded-illustration action for the teaching example.

## Closing

AdverseIQ brings interaction detection, mechanism explanation, and comparison of possible causes into one review workflow.

Its three modes answer different questions, while the evidence labels, missing-information prompts, live activity log, and traceable reports help the audience inspect how an assessment was produced.

Thank you. We can now walk through the demonstration or discuss the project and its evaluation.
