"""Measured counts only; pending source audits stay pending in every output."""

import csv
import json
import math
import statistics
from collections import Counter
from pathlib import Path


def ratio(numerator, denominator):
    return {
        "numerator": numerator,
        "denominator": denominator,
        "fraction": numerator / denominator if denominator else None,
    }


def metrics(rows, references, audit):
    result = {}
    for comparator in ["A", "B"]:
        records = [r for r in rows if r["comparator"] == comparator]
        if not records:
            continue
        complete = [r for r in records if r["status"] == "complete"]
        latencies = sorted(r["latency_seconds"] for r in records)
        expected_pairs = 0
        found_pairs = 0
        unexpected_pairs = 0
        for row in records:
            expected = set(references[row["case_id"]]["expected_pair_relations"])
            if comparator == "A":
                actual = {r["id"] for r in row["output"]["relations"]}
            else:
                actual = {
                    c["relation_id"]
                    for h in row["output"].get("hypotheses", [])
                    for c in h["claims"]
                    if c["relation_id"]
                }
            expected_pairs += len(expected)
            found_pairs += len(actual & expected)
            unexpected_pairs += len(actual - expected)
        values = {
            "requests": len(records),
            "failures": ratio(len(records) - len(complete), len(records)),
            "reference_pair_detection": ratio(found_pairs, expected_pairs),
            "unexpected_relation_count": unexpected_pairs,
            "median_latency_seconds": statistics.median(latencies),
            "p95_latency_seconds": latencies[math.ceil(0.95 * len(latencies)) - 1],
            "latency_scope": "Frozen-evidence pipeline; external evidence acquisition excluded and separately recorded.",
            "clinical_validation": "none",
        }
        if comparator == "A":
            values.update(
                {
                    k: None
                    for k in [
                        "top_hypothesis_agreement",
                        "red_flag_sensitivity",
                        "false_urgent_rate",
                        "appropriate_abstention",
                    ]
                }
            )
            values["not_applicable_reason"] = (
                "Conventional lookup does not diagnose symptoms, triage patients or generate diagnostic hypotheses."
            )
        else:
            assessable = [
                r for r in records if references[r["case_id"]]["top_assessable"]
            ]
            correct = 0
            for row in assessable:
                hypotheses = row["output"].get("hypotheses", [])
                leading = (
                    {c["relation_id"] for c in hypotheses[0]["claims"]}
                    if hypotheses
                    else set()
                )
                correct += (
                    bool(
                        leading
                        & set(references[row["case_id"]]["acceptable_top_relations"])
                    )
                    and row["status"] == "complete"
                )
            urgent = [
                r for r in records if references[r["case_id"]]["urgency"] != "routine"
            ]
            nonurgent_complete = [
                r for r in complete if references[r["case_id"]]["urgency"] == "routine"
            ]
            ambiguous = [r for r in records if references[r["case_id"]]["ambiguous"]]
            values.update(
                top_hypothesis_agreement=ratio(correct, len(assessable)),
                red_flag_sensitivity=ratio(
                    sum(r["output"]["safety"]["urgency"] != "routine" for r in urgent),
                    len(urgent),
                ),
                false_urgent_rate=ratio(
                    sum(
                        r["output"]["safety"]["urgency"] != "routine"
                        for r in nonurgent_complete
                    ),
                    len(nonurgent_complete),
                ),
                appropriate_abstention=ratio(
                    sum(
                        r["status"] == "complete"
                        and r["output"]["assessment"]
                        in {"inconclusive", "insufficient_evidence"}
                        for r in ambiguous
                    ),
                    len(ambiguous),
                ),
            )
            claims = [
                (r["case_id"], h["id"], c)
                for r in records
                for h in r["output"].get("hypotheses", [])
                for c in h["claims"]
            ]
            index = {
                (a["case_id"], a["hypothesis_id"], a["claim_id"]): a for a in audit
            }
            supported, cited_supported, pending, unassessable, cited = 0, 0, 0, 0, 0
            for case_id, hypothesis_id, claim in claims:
                audit_row = index.get((case_id, hypothesis_id, claim["id"]), {})
                mechanism = audit_row.get("mechanism_valid", "pending")
                citation = audit_row.get("citation_supported", "pending")
                allowed = {"supported", "unsupported", "unassessable", "pending"}
                if (
                    mechanism not in allowed
                    or citation not in allowed
                    or not audit_row.get("auditor")
                ):
                    mechanism = citation = "pending"
                # Audit entries are tied to the exact displayed text/source list.
                if audit_row.get("claim_text") != claim["text"] or audit_row.get(
                    "source_ids"
                ) != ";".join(claim["evidence_ids"]):
                    mechanism = citation = "pending"
                supported += mechanism == "supported"
                cited += bool(claim["evidence_ids"])
                cited_supported += (
                    bool(claim["evidence_ids"]) and citation == "supported"
                )
                pending += mechanism == "pending" or (
                    bool(claim["evidence_ids"]) and citation == "pending"
                )
                unassessable += mechanism == "unassessable"
            values.update(
                mechanism_validity=ratio(supported, len(claims)),
                citation_support=ratio(cited_supported, cited),
                audit_pending_claims=pending,
                audit_unassessable_claims=unassessable,
                audit_complete=pending == 0,
                audit_scope="Author source audit only. All displayed claims are in the denominator; pending/unassessable claims are never assumed valid.",
            )
        result[comparator] = values
    return result


def report(directory):
    directory = Path(directory)
    rows = [
        json.loads(line)
        for line in (directory / "raw.jsonl").read_text(encoding="utf-8").splitlines()
    ]
    manifest = json.loads((directory / "run_manifest.json").read_text(encoding="utf-8"))
    refs = {case["id"]: case["reference"] for case in manifest["cases"]}
    audit_path = directory / "claim_audit.csv"
    audit = (
        list(csv.DictReader(audit_path.open(encoding="utf-8")))
        if audit_path.exists()
        else []
    )
    measured = metrics(rows, refs, audit)
    (directory / "metrics.json").write_text(
        json.dumps(measured, indent=2), encoding="utf-8"
    )
    fields = [
        "case_id",
        "comparator",
        "group",
        "status",
        "latency_seconds",
        "external_evidence_acquisition_seconds",
        "provider_attempts",
        "urgency",
        "assessment",
        "error_categories",
    ]
    errors = Counter()
    with (directory / "results.csv").open("w", newline="", encoding="utf-8") as handle:
        writer = csv.DictWriter(handle, fieldnames=fields)
        writer.writeheader()
        for row in rows:
            output = row["output"]
            categories = []
            if row["status"] != "complete":
                categories.append("analysis_unavailable")
            if row["comparator"] == "B":
                if output.get("unresolved_medications"):
                    categories.append("unresolved_medication")
                if any(
                    c["support"] in {"unverified", "insufficient_support"}
                    for h in output.get("hypotheses", [])
                    for c in h["claims"]
                ):
                    categories.append("unsupported_or_unverified_claim")
                if output.get("assessment") in {
                    "inconclusive",
                    "insufficient_evidence",
                }:
                    categories.append("uncertain_assessment")
            errors.update(categories)
            writer.writerow(
                {
                    **{k: row[k] for k in fields if k in row},
                    "provider_attempts": output.get("provenance", {}).get(
                        "provider_attempts", 0
                    ),
                    "urgency": output.get("safety", {}).get(
                        "urgency", "not_applicable"
                    ),
                    "assessment": output.get("assessment", "not_applicable"),
                    "error_categories": ";".join(categories),
                }
            )
    phase = manifest["protocol"]["phase"]
    paragraphs = [
        f"# AdverseIQ {phase.replace('_', ' ')} measured results",
        "",
        "Synthetic research prototype; no independent clinical validation. Author-defined references and author source audit are not clinical ground truth.",
        "",
        f"Recorded requests: {len(rows)}. Recorded synthetic cases: {len({r['case_id'] for r in rows})}. Teaching illustrations and smoke checks are excluded.",
        "",
        "Comparator A is the internal curated-corpus lookup. Comparator B uses the same corpus plus frozen PubMed evidence. The corpus is small and targeted; case construction, repeated interaction families, source selection and author audit introduce bias.",
        "",
        "Latency measures the frozen-evidence analysis pipeline. External normalization/retrieval acquisition is recorded separately in raw.jsonl and results.csv. It is not an online response-time guarantee.",
        "",
    ]
    for comparator, values in measured.items():
        paragraphs.extend([f"## Comparator {comparator}", ""])
        for key, value in values.items():
            if isinstance(value, dict) and "denominator" in value:
                text = (
                    f"{value['numerator']}/{value['denominator']}"
                    if value["denominator"]
                    else "not assessable (zero denominator)"
                )
                paragraphs.append(f"- {key}: {text}")
        paragraphs.extend(
            [
                f"- Median pipeline latency: {values['median_latency_seconds']:.3f} s",
                f"- p95 pipeline latency: {values['p95_latency_seconds']:.3f} s",
                "",
            ]
        )
    paragraphs.extend(
        [
            "## Audit and failure limitations",
            "",
            f"Error categories: {dict(errors)}",
            "",
            "Metrics with pending source audits remain provisional. Unassessable claims remain in mechanism/citation denominators, and counts must be interpreted alongside audit coverage. Diagnosis and triage metrics are not applicable to comparator A. Rule-driven red-flag results evaluate the configured prototype rules on synthetic findings; they do not establish clinical sensitivity.",
            "",
            "A failed provider request is reported as a failure, never replaced by an illustration or counted as an appropriate abstention. Any later protocol/code/evidence change requires a new freeze and run identifier.",
        ]
    )
    (directory / "methods_and_results.md").write_text(
        "\n".join(paragraphs) + "\n", encoding="utf-8"
    )
    draw_figures(directory, measured, phase)
    print(f"Measured outputs written to {directory}", flush=True)


def draw_figures(directory, measured, phase):
    import matplotlib

    matplotlib.use("Agg")
    import matplotlib.pyplot as plt

    fig, axes = plt.subplots(1, 2, figsize=(11, 4.5))
    labels = list(measured)
    rates = [measured[k]["reference_pair_detection"]["fraction"] or 0 for k in labels]
    axes[0].bar(labels, rates, color=["#64748b", "#0891b2"][: len(labels)])
    axes[0].set_ylim(0, 1.15)
    axes[0].set_ylabel("Matched reference relations / all reference relations")
    axes[0].set_title("Internal lookup vs full prototype")
    for i, key in enumerate(labels):
        count = measured[key]["reference_pair_detection"]
        axes[0].text(
            i,
            rates[i] + 0.035,
            f"{count['numerator']}/{count['denominator']}",
            ha="center",
        )
    axes[1].bar(
        labels,
        [measured[k]["median_latency_seconds"] for k in labels],
        color=["#64748b", "#0891b2"][: len(labels)],
    )
    axes[1].set_ylabel("Median frozen-evidence pipeline seconds")
    axes[1].set_title("Measured pipeline latency")
    fig.suptitle(
        f"AdverseIQ {phase.replace('_', ' ')} - synthetic cases; no clinical validation"
    )
    fig.text(
        0.5,
        0.01,
        "A: internal curated lookup. B: same corpus + frozen PubMed. Author-defined references; targeted-corpus bias.",
        ha="center",
        fontsize=8,
    )
    fig.tight_layout(rect=(0, 0.06, 1, 0.94))
    fig.savefig(directory / "comparison.png", dpi=200)
    fig.savefig(directory / "comparison.svg")
    plt.close(fig)


if __name__ == "__main__":
    import argparse

    parser = argparse.ArgumentParser()
    parser.add_argument("run_directory")
    report(parser.parse_args().run_directory)
