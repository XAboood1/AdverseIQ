# AdverseIQ implementation status

Current update (10 November): app 2.1.1 uses corpus `2026-11-10.1` with 42 curated relations and 17 sources. All twelve previously unrecorded cases have been executed in a sealed, separately labelled completion cohort: ten valid outputs and two provider JSON failures. The [40-case table, corpus coverage and 13 targeted safety-check results](artifacts/research-2026-11-10/research_report.html) and [methodological notes](RESEARCH_REVIEW_2026-11-10.md) distinguish historical results, completion results and subsequent safety/corpus changes.

The version 2 prototype uses one GPT-OSS 120B model via GroqCloud and one evidence-first backend pipeline for all three workflows. It supports custom synthetic cases, three corrected teaching illustrations, structured observations, qualitative evidence labels, missing information, a hypothesis tree and reverified PDF/JSON exports. Saved-case routes are disabled and no database migration was executed.

The workflows have distinct provider schemas and outputs. Rapid Check asks whether the medicines interact and returns all known corpus matches plus brief case context; symptoms are optional. Mechanism Trace returns ordered causal mechanism steps with symptom/timeline fit and limits on the causal link. Mystery Solver compares ranked explanations with supporting/conflicting context and the reasoning tree. Only Mystery Solver returns ranked hypotheses or a tree. All modes retain the full input snapshot, inspect every medication pair and apply the same deterministic safety rules. Teaching inputs preserve the selected mode, and all three scenarios have illustrations for each mode.

The analysis workspace now has an Agents Live tab with real timestamped backend stage updates and per-activity states. It opens during live requests and retains the log after completion, cancellation or failure. Illustrations produce no simulated activity. The prominent synthetic-data banner was removed at the user's request; test-data acknowledgment and result/export caveats remain.

## Run locally

Start the backend from `adverseiq-backend` with `..\.venv\Scripts\python.exe scripts/dev_server.py`, then start the frontend from `adverse-frontend` with `npm.cmd run dev`. The local server binds only to 127.0.0.1 and uses explicit localhost CORS. The frontend now points to this local API; its previous local URL is preserved in the ignored `.env.before-v2` backup. Hosting environment variables must be set separately for a public release.

Keep both servers running in separate terminals. Starting the frontend alone does not start the API. Check `http://127.0.0.1:8000/health` if live requests or exports report a refused connection. The explicit preloaded illustration action uses packaged data and requires no API connection.

The Groq key belongs only in the backend `.env`. Live requests require a synthetic-data acknowledgment. A live error never substitutes an illustration. Provider limits can still cause unavailable results; already identified deterministic safety warnings remain available.

## Verification

- Backend: 115 offline tests pass, including 42 relation-level corpus tests and 13 targeted adversarial safety scenarios, activity event ordering/failure states, mode-specific provider contracts, input preservation, Hunter combinations, negation, chronology, provider retries, HTTP/SSE parity, disconnect cleanup, retired routes and reverified exports.
- Frontend: sixteen tests cover live activity states, cancellation/failure handling, distinction from illustrations, mode rendering, selected-mode illustrations, rejection of mixed-mode responses, stream framing, UTF-8, premature closure and duplicate results. Typecheck, lint and the static production build pass.
- Python static checks pass. A generated synthetic PDF was rendered and inspected for layout problems.
- Browser automation is unavailable in this session; final browser interaction and responsive visual review remain a release gate. Docker is not installed here, so a container build was not executed.

## Evaluation artifacts

The separate six-case development pilot and frozen forty-case study live under `adverseiq-backend/evaluation/runs`. They are intentionally Git-ignored. The frozen protocol is `adverseiq-backend/evaluation/frozen/20261109T075617335357Z.json`; the final run directory is `adverseiq-backend/evaluation/runs/final-95079beb1f28`.

The development pilot completed three live analyses out of six requests; all failures are preserved. The final comparison records each predeclared request and actual outcomes, rather than resampling failed cases until success. The frozen evidence includes PubMed records for 39 of 40 cases. The quota-constrained report contains 28 paired cases: 7 live outputs completed and 21 were unavailable (11 provider structured-output rejections and 10 quota/rate rejections). The remaining 12 have no recorded live outcome and are marked quota-blocked. One extra lookup-only result is preserved separately. See EVALUATION_RESULTS.md and the paired-report subdirectory for actual denominators, the audit worksheet and measured figures.

That paragraph describes the original 9 November cutoff. The 10 November completion adds the twelve missing live outcomes without overwriting the original files. The full inventory now has 17 valid model outputs and 23 unavailable outcomes across two code cohorts; no cases remain unattempted. The completion used the corrected 2.1.0 app and original 13-relation corpus. App 2.1.1, the 42-relation corpus and the new safety guards were prepared separately afterward and are not claimed to be evaluated by this mixed-version inventory.

The mode corrections use application version 2.1.0 and prompt `mode-specific-2.1.0`. The existing study artifacts describe their original frozen source/configuration, not these subsequent corrections. No new live study results were generated for the mode fixes.

This is an internal lookup comparison on an author-defined synthetic set, not a commercial-database comparison or independent clinical validation. Canonical curated drug statements were source-checked; arbitrary generated narrative remains unaudited. Noncanonical claims without a completed semantic review must remain pending or explicitly unassessable in the audit worksheet.

## Before publishing

1. Revoke/rotate previously tracked credentials in the relevant provider consoles. Environment files and bytecode are now untracked; Git history was not rewritten, and credential rotation cannot be inferred from that cleanup.
2. Confirm actual Groq organization data controls, jurisdiction and spend limits. Do not advertise zero retention without verifying the setting.
3. Review provider quota capacity and the observed structured-output rejection rate before enabling public live inference. Configure the new Render backend with an explicit HTTPS frontend origin and configure Netlify's public API URL to that backend. Live inference is disabled by default in the Render manifest until these gates are complete.
4. Check the three illustrations, custom inputs, source links, cancellation, quota failures and PDF/JSON downloads in an actual browser on desktop and mobile.
5. Present actual evaluated counts, unavailable requests, source-audit coverage and the absence of an independent clinical reviewer. Keep teaching illustrations separate from experimental results.

No public deployment, credential rotation, real-patient collection, autonomous prescribing or clinical validation is claimed. The existing untracked presentation script was preserved.
