# Reproducible synthetic-case evaluation

This is an author-defined, source-audited research exercise with no independent clinical reviewer. It is not a clinical validation study. The fixed corpus and repeated interaction families introduce construction and selection bias.

## Protocol

Comparator A is an internal conventional pair lookup over `curated_corpus.json`. Comparator B is Mystery Solver, using the same normalized medication input and corpus plus frozen PubMed evidence. A does not generate symptom diagnoses or triage; those metrics are not applicable to A. Neither is a commercial clinical database.

`cases.json` declares six development pilot cases and forty separate final cases: ten established relations, ten complex multidrug/supplement scenarios, ten urgent presentations and ten negative/ambiguous controls. The three teaching illustrations are excluded. Cases have source-backed relation references, acceptable alternatives, uncertainty labels and predeclared urgency. These are research reference answers, not independently established clinical ground truth. Nothing in the reference object is passed to the model.

The primary leading-explanation metric tests the reference-supported canonical relation in the first hypothesis on prelabelled assessable cases. It is relation agreement, not diagnostic accuracy. Absence of a corpus match is never a negative clinical diagnosis.

## Commands

From `adverseiq-backend`, with a configured server-side Groq key:

```powershell
..\.venv\Scripts\python.exe -m evaluation.build_cases
..\.venv\Scripts\python.exe -m evaluation.run pilot --output evaluation/runs/pilot-development-01
..\.venv\Scripts\python.exe -m evaluation.run freeze --pilot-dir evaluation/runs/pilot-development-01
..\.venv\Scripts\python.exe -m evaluation.run final --freeze evaluation/frozen/RETURNED_FREEZE_NAME.json
..\.venv\Scripts\python.exe -m evaluation.report evaluation/runs/RETURNED_RUN_NAME
```

Do not regenerate case definitions after freezing. A pilot retry following a code/configuration change needs a new run directory, preserving the previous failures. All six predeclared pilot requests must be exercised before a final freeze; failures are documented rather than repeatedly sampled until success. The freeze records attempted, completed and failed pilot counts, and at least one valid live output is required. A failed API request is not substituted with a demonstration or counted as a successful abstention.

The freeze includes the case/rubric definitions, full evidence records, medication normalization outcomes, source/configuration versions, dependency/source hashes, current HEAD commit and a source-worktree digest. The worktree digest identifies uncommitted implementation exactly without creating a commit. A final run refuses a changed freeze, source tree or configuration.

A final run records one A and one B request per case. `--resume` skips every already recorded request, including failures. It never silently retries a recorded failed case. Provider-level transient retries are limited and counted in each result's provenance. New experiments need a new documented freeze/run, not overwritten outputs.

## Artifacts and auditing

Each local run produces raw.jsonl, run_manifest.json, evidence_snapshots.json (pilot), results.csv, claim_audit.csv, metrics.json, methods_and_results.md, comparison.png and comparison.svg. Evaluation directories are Git-ignored because they can be large and must remain distinct from teaching fixtures.

The audit worksheet contains every displayed mechanism claim and its actual sources. `supported`, `unsupported`, `unassessable` and `pending` are the only audit values. Backend support labels do not count as an independent audit. Review exact source passages and document the auditor and rationale. Do not judge arbitrary model-generated prose supported merely because a source ID resolves.

After actually reviewing the pinned canonical corpus passages, an author can record that review using:

```powershell
..\.venv\Scripts\python.exe -m evaluation.author_audit RUN_DIRECTORY --auditor AUTHOR_NAME --attest-source-review
```

This only records support for exact canonical source-checked statements. Noncanonical prose remains pending for a semantic review. `--unassessable-others` explicitly records those items as unassessable, retaining them in denominators; it does not turn them into validated claims. Regenerate the report after completing or revising the worksheet. Preserve this limitation in poster wording.

Counts and denominators are always reported. Pending/unassessable claims are not treated as valid. Source-identity checking, curated relation verification and an author clinical-content audit are different activities. No clinician-reviewed terminology or clinical-grade accuracy claim is permitted here.

Timing uses monotonic elapsed seconds. The paired run measures the frozen-evidence pipeline; the original external normalization/retrieval acquisition is separately recorded. Results do not imply online latency guarantees. Failures, retry counts and partial/uncertain outcomes must accompany any speed figure.

Do not upload real patient data, share `.env`, invent missing metrics or combine smoke/demo/development-pilot outputs with the final study. If fewer than forty final cases execute, report the actual case count.
