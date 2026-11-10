# AdverseIQ partial frozen evaluation results

**Historical cutoff report (9 November).** The twelve cases that were unrecorded at this cutoff were executed on 10 November in a separately versioned completion cohort: ten valid outputs and two provider JSON-output rejections. [All 40 cases are now in one table](artifacts/research-2026-11-10/research_report.html#cases). The original results and the metrics below are preserved; see [the completion, corpus and safety report](RESEARCH_REVIEW_2026-11-10.md) for the newer work. The combined inventory is not a single-version clinical accuracy study.

The application implementation and offline checks are complete. The planned forty-case live evaluation stopped because the Groq account had insufficient daily token quota. This report uses actual captured results only; remaining cases have no imputed model output.

## Captured results

- Planned final cases: 40. Paired recorded cases: 28.
- Recorded live analyses: 7 complete and 21 unavailable. The unavailable outcomes comprise 11 provider structured-output rejections and 10 quota/rate rejections.
- Remaining cases: 12 quota-blocked without a recorded live outcome. One additional lookup-only result for U09 is preserved in raw data and excluded from the paired comparison. U09 was interrupted after its lookup record; no live outcome or attempt count is invented.
- No preloaded illustration, smoke check or development pilot is included in these results.
- The frozen inference/application source fingerprint remained unchanged.

## Comparison and interpretation

- Internal lookup A matched 29/29 reference relations in the 28 paired cases. Full AdverseIQ B returned 6/29, including unavailable requests in the denominator. A uses the same small curated corpus that helped define the reference relations; its coverage result is strongly affected by construction bias and does not represent a commercial database benchmark.
- The leading reference relation agreed in 5/19 prelabelled assessable B cases when failures are included. Among completed assessable outputs it agreed in 5/5. Neither count is independently validated diagnostic accuracy.
- Prototype deterministic red-flag warnings were preserved in 8/8 recorded urgent cases, including model-unavailable results. This measures the configured rules on synthetic findings, not LLM diagnostic sensitivity or clinical safety.
- False urgent cues: 0/6 completed reference-routine cases. The planned negative-control group was not reached, so this cannot establish specificity or a general false-alarm rate.
- Appropriate completed abstention occurred in 1/9 recorded reference-ambiguous cases. Provider unavailability is not counted as appropriate abstention.
- The author source audit supports 6/48 displayed claims as exact canonical drug statements. The other 42 remain unassessable without a semantic clinical/source review; they are not automatically labelled false. Among 9 cited claims, 6 have this canonical source support and 3 remain unassessable. Backend source identity checking is not a semantic audit.
- B median frozen-evidence pipeline latency was 20.44 seconds and nearest-rank p95 was 62.54 seconds across all 28 requests, including rejections. The median among the 7 completed outputs was 12.35 seconds. External evidence acquisition and between-request pacing are excluded; this is not an online response-time guarantee.

## Artifacts and limits

The full captured records are in [raw.jsonl](adverseiq-backend/evaluation/runs/final-95079beb1f28/raw.jsonl). The [paired report](adverseiq-backend/evaluation/runs/final-95079beb1f28/paired-report/methods_and_results.md) includes metrics, audit notes, request timings and figures. [Run status](adverseiq-backend/evaluation/runs/final-95079beb1f28/run_status.json) lists every quota-blocked case. These local run artifacts are intentionally Git-ignored.

The fixed forty-case definitions and evidence freeze are preserved. PubMed evidence was available for 39/40 planned cases during acquisition. The separate six-case development pilot completed 3/6 live requests. All cases are synthetic and author-defined. There is no independent clinical reviewer or clinical validation. The sample is partial, targeted to a small corpus, and heavily affected by provider failures and quota. These results do not demonstrate clinical effectiveness, improved health outcomes, or deployment readiness.

The Groq quota observation was 198456 used of 200000 daily tokens, insufficient for the next analysis reservation. Previously captured quota errors include both minute and daily restrictions. A larger quota or reset is needed for a future documented run; do not overwrite these observations or silently resample failures.
