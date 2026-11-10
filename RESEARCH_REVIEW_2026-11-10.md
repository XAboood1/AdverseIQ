# AdverseIQ evaluation completion, corpus expansion and safety demonstrations

Prepared 10 November 2026, Asia/Muscat. This report separates live synthetic research-case executions, corpus source checks and adversarial software tests. None is independent clinical validation.

## Requested deliverables

- [One table containing all 40 original cases](artifacts/research-2026-11-10/research_report.html#cases), with the [complete CSV](artifacts/research-2026-11-10/all_40_cases.csv).
- [Corpus coverage table](artifacts/research-2026-11-10/research_report.html#coverage), [coverage CSV](artifacts/research-2026-11-10/corpus_coverage.csv), and [source-version audit](artifacts/research-2026-11-10/source_audit.csv).
- [Compact safety-test table](artifacts/research-2026-11-10/research_report.html#safety), [five-row CSV](artifacts/research-2026-11-10/safety_summary.csv), and [individual observed results](artifacts/research-2026-11-10/safety_results.json).
- [Execution-outcome figure](artifacts/research-2026-11-10/execution_outcomes.png), also available as [SVG](artifacts/research-2026-11-10/execution_outcomes.svg). It measures captured execution outcomes, not diagnostic accuracy.

## Completion of the twelve previously unrecorded cases

U09, U10 and N01–N10 were each executed once as final requests through Mystery Solver, with one paired internal lookup per case. A separate, recorded successful provider preflight is excluded from the forty-case table. Requests were spaced by 65 seconds; provider-level transient retries remained bounded.

Ten new cases returned valid structured outputs. U10 and N03 returned explicit unavailable results after provider `json_validate_failed` rejections. No quota-blocked or unattempted cases remain. These failures are retained rather than silently resampled or replaced with illustrations.

Across the original 28 and new 12 there are 17 valid outputs and 23 unavailable outcomes. The failures comprise 13 structured-output rejections and 10 historical quota/rate rejections. A valid output is not an automatic correctness judgment.

The original raw file and freeze were not changed. The completion cohort used a sealed copy of the corrected application (app 2.1.0, prompt `mode-specific-2.1.0`) with the original 13-relation corpus and original frozen normalization/literature snapshots. Its source integrity check passed. Every table row identifies its code cohort, actual result, reference/returned urgency, timing, attempt count and failure reason. The original U09 lookup-only record remains in raw data; the consolidated table uses the new paired U09 lookup.

The table is an inventory spanning two software cohorts, not a homogeneous single-version accuracy experiment. Do not pool it into diagnostic accuracy or compare cohort completion rates as proof of model improvement: the cases and code differ. Lookup does not attempt symptom diagnosis or triage.

Raw completion records: `adverseiq-backend/evaluation/runs/completion-20261110-12cases-v210/raw.jsonl`. Its protocol, original freeze, source copy, manifest, preflight, status and integrity records are preserved beside it. These directories remain Git-ignored. Artifact hashes are in [provenance.json](artifacts/research-2026-11-10/provenance.json).

## Expanded corpus

Corpus `2026-11-10.1` contains 42 curated relations backed by 17 primary/regulatory/guideline/article sources, expanded from 13 relations and seven sources. Its snapshot is [2026-11-10.1.json](adverseiq-backend/app/data/corpus_versions/2026-11-10.1.json); the original corpus version is retained separately.

Each relation has a stable ID, exact drug pair, mechanism/pathway, canonical statement, qualitative severity context, source IDs, section/table locator, supporting source summary, review provenance and relation version. Supporting passages are explicitly identified as paraphrased summaries, not verbatim quotations. The major-risk category is a prototype qualitative grouping, not a validated commercial-database grade or patient urgency score.

The selection covers anticoagulants, serotonergic medicines, cardiovascular medicines, immunosuppressants, common supplements and selected established metabolic interactions. Twelve DailyMed sources have pinned SPL versions, effective dates and SHA-256 hashes; full public XML is retained in the ignored `.cache/corpus_sources/2026-11-10.1` evidence cache. The other five sources have dated regulator, guideline or article citations.

The coverage table contains 42 curated rows and three actual noncanonical literature-linked model proposals from the captured records. Those three are explicitly unaudited hypotheses and are not eligible for documented status. Retrieved papers do not automatically enlarge curated interaction coverage. All primary-source checking here is AI-assisted; no independent clinical reviewer is claimed.

The 42-relation expansion was made outside the sealed completion run. The forty-case table therefore must not be described as an evaluation of the expanded corpus.

## Targeted software safety checks

Thirteen adversarial scenarios passed, grouped into five controls:

- Unsupported mechanisms: 2/2, covering unstructured unsupported claims and wrong-pair borrowing of a curated relation.
- Citation support: 2/2, covering a real but irrelevant source for a known structured relation and a fabricated citation ID.
- Missing findings: 2/2, preserving unknown examination/laboratory information and refusing to infer a Hunter combination from tremor alone.
- Warning precedence: 4/4, preserving emergency warnings for major bleeding, cardiac findings, seizure and a recorded Hunter pattern despite generated reassurance.
- Transparent incompleteness: 3/3, covering unfamiliar medication, an unfamiliar third medicine alongside a known interaction, and provider outage.

The current app (2.1.1) now blocks model generation while a medication identity remains unresolved, retains known interaction records/red flags, and returns an explicit incomplete assessment with zero provider attempts. Explicit reassurance patterns that conflict with a configured serious warning are rejected. These changes and the expanded corpus are subsequent to the sealed completion cohort.

These are controlled software tests with a stubbed provider and zero live clinical cases. The wrong-real-citation test checks a known structured relation against an inappropriate real source; it does not establish automatic semantic verification of arbitrary prose. The reassurance checks cover specified patterns, not every possible unsafe statement. No clinical sensitivity, specificity or clinical effectiveness estimate follows from 13/13 passes.

## Reproduction

From `adverseiq-backend`, use the project virtual environment:

```powershell
..\.venv\Scripts\python.exe -m pytest -q
..\.venv\Scripts\python.exe -m evaluation.safety_checks --output ..\artifacts\research-2026-11-10
..\.venv\Scripts\python.exe -m evaluation.completion_report
```

The source-audit build is `scripts/expand_corpus.py`, followed by `scripts/pin_corpus_sources.py` and `scripts/build_illustrations.py`. Pinning fetches only predeclared public DailyMed set IDs and never case inputs. These build steps preserve the original corpus snapshot.

The live completion runner is `python -m evaluation.complete_remaining --output NEW_DIRECTORY`. It creates a sealed source/corpus copy, refuses a reused destination, selects only the original unrecorded case IDs and never rewrites the historical results. Executing it again is a new experiment, not a way to overwrite failed cases.
