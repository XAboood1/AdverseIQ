# AdverseIQ backend

AdverseIQ is a synthetic-data medication-safety research prototype using exactly one LLM: GPT-OSS 120B (`openai/gpt-oss-120b`) via GroqCloud. It supports Rapid Check, Mechanism Trace and Mystery Solver through one evidence-first pipeline. It has no independent clinical validation and must not be used for real patient care.

## Setup

Use Python 3.13, create a virtual environment, and install `requirements-dev.txt` for local development/evaluation (`requirements.txt` is the smaller deployment dependency set). Copy `.env.example` to `.env`, set the server-side `GROQ_API_KEY`, and set explicit frontend origins. Settings always load the backend `.env`, regardless of the current directory. Never put secrets in frontend environment variables.

From this directory:

```powershell
..\.venv\Scripts\python.exe -m pip install -r requirements-dev.txt
..\.venv\Scripts\python.exe scripts/dev_server.py
..\.venv\Scripts\python.exe -m pytest tests -q
..\.venv\Scripts\python.exe scripts/build_illustrations.py
..\.venv\Scripts\python.exe scripts/smoke_live.py
```

Missing provider credentials or a disabled kill switch produce an explicit unavailable result while deterministic safety findings remain visible. Health checks do not spend inference tokens.

## Version 2 API

- `GET /health`: local readiness, configured provider/model and corpus version; no upstream model call.
- `GET /api/drugs/search?q=`: autocomplete from the local snapshot.
- `POST /api/analyze`: typed synthetic request and one structured result.
- `POST /api/analyze/stream`: the same service, with `stage`, `safety`, `result`, `error` events. There are no model-token or chain-of-thought events.
- `GET /api/cases/warfarin`, `/stjohnswort`, `/serotonin`: explicitly labelled teaching illustrations; optional `?strategy=rapid|mechanism|hypothesis` selects the mode. Never a live-analysis fallback.
- `POST /api/export/pdf` and `/json`: validated v2 input/result envelope with recomputed safety and evidence labels.
- Profile-analysis routes return 410. Saved-case routes are not registered. No Supabase configuration is required or used.

Every request must contain `syntheticAcknowledged: true`, 2-10 medications and one of `rapid`, `mechanism`, `hypothesis`. Symptoms are optional for Rapid Check (0-10) and required for the causal workflows (1-10). See `/docs` for the exact schema. Optional medication dates, symptom onset, lab measurements and structured present/absent/unknown findings are supported. Old renal/hepatic booleans map to `present_unspecified` or `none`; the adapter never infers severity. Unknown fields are rejected.

A request example is available in `app/data/teaching_cases.json`. Every result includes `schema_version: "2.0"`, the exact validated input snapshot, deterministic `interactions`, evidence, missing information, deterministic urgency, model concerns, and execution/configuration provenance. Mode-specific fields are `interaction_context` for Rapid Check, ordered `mechanism_chains` for Mechanism Trace, and ranked `hypotheses` with `tree_nodes`/`tree_edges` for Mystery Solver. Other mode outputs stay empty. Detailed modes include a `timeline` built only from recorded dates. Numeric diagnostic confidence and automated medicine/dose changes are absent.

The Groq response uses a separate strict schema for each workflow, normalized internally for the common source verifier. Rapid Check gives brief interaction context, Mechanism Trace explains 2-6 ordered steps per relevant chain without ranking diagnoses, and Mystery Solver compares competing drug/non-drug explanations. Assessable Mystery Solver results require at least two explanations; insufficient evidence permits abstention. All modes receive every submitted medication, symptom and context field in one generation.

Stage events carry a backend timestamp, activity identifier, message and status (`running`, `complete`, `error`; the client also accepts `skipped`). They report actual normalization, safety checks, pair counts, bounded retrieval progress, mode-specific generation, verification and final delivery. Provider/verification failures mark the relevant activity as interrupted and still deliver an explicit unavailable result with deterministic safety findings. These events add no model calls or artificial delays and do not expose private reasoning.

## Evidence and safety

Only `app/data/curated_corpus.json` supplies documented drug relations. A matching relation is rendered using its canonical source-checked text rather than a generated paraphrase. A resolving source alone does not establish semantic claim support. Other prose is visibly labelled as unaudited; the verifier does not claim to prove arbitrary clinical statements.

Corpus `2026-11-10.1` contains 42 curated relations and 17 sources. Relation-level section locators, supporting summaries, severity context and AI-assisted review metadata are included. Twelve DailyMed SPL versions are pinned with XML hashes; historical corpus snapshots are retained in `app/data/corpus_versions`. See the root `RESEARCH_REVIEW_2026-11-10.md` for the coverage table and limits. The model prompt receives only compact relation fields, keeping audit metadata out of the prompt token budget.

Unresolved medication identities now prevent pharmacological model generation and return an explicit unavailable/insufficient assessment while preserving known pair matches and deterministic safety warnings. Specified generated reassurance patterns that contradict a configured serious warning are rejected; this does not claim general semantic clinical verification.

PubMed XML is parsed by each article's actual PMID. Versioned caches contain public evidence only, keyed by the complete query, parser version and result limit. Old plain-text caches are not used. Queries contain drug names, never case narratives. Retrieval is bounded to two pairs for Mechanism Trace and three for Mystery Solver; all pairs are inspected against the local corpus. Prompt excerpts are bounded and truncation is explicit. Full retrieved records remain in outputs and frozen snapshots.

Safety uses explicit observations rather than substring matching in free text. Missing signs stay unknown. Hunter patterns require the actual combinations and serotonergic exposure. No demographic-only escalation exists. No triggered rule is not evidence that a patient is safe. This limited rule set has no independent clinical validation.

## Evaluation

See `evaluation/README.md`. Six separate development cases precede a frozen 40-case set. The baseline is an internal local lookup, not a commercial interaction product. Reference answers are stored outside inference payloads. Final requests consume frozen evidence and require unchanged code/configuration fingerprints. Raw results, all attempts/failures, audit worksheets, exact denominators and measured figures are saved locally. Source audits may remain pending and must never be counted as verified results.

## Public release configuration

Render uses one worker, explicit HTTPS CORS origins, no access log, no server-side case storage and `LIVE_ANALYSIS_ENABLED=false` until the release checks are complete. Netlify continues to build the static frontend. Application rate/concurrency limits are process-local and reset on restart; the actual peer address is used, not untrusted forwarding headers. Deploy behind infrastructure-level abuse protection and provider spend limits before inviting public traffic. The limits are not durable billing controls.

The API limits analysis bodies to 64 KiB and exports to 256 KiB. The browser holds current inputs/results only in memory. Requests/results are not persisted by the app. Operational in-memory rate counters retain hashed peer IDs and timestamps only. Public literature caches contain no case narratives. Evaluation artifacts intentionally retain synthetic inputs/results locally and are Git-ignored. App code does not log case bodies, provider response bodies or secrets; hosting/provider logging must also be checked.

Previously tracked credentials must be revoked/rotated in their respective provider consoles. Removing `.env` from Git tracking does not remove historical secrets. This change does not rewrite history, delete existing database records or claim rotation has occurred.

Review Groq organization Data Controls and jurisdiction before launch. Do not claim zero retention unless the actual setting is confirmed: https://console.groq.com/docs/your-data . No real identifiable patient information is permitted, even if a provider control is enabled.
