"""One forty-case inventory plus auditable corpus and software-safety tables.

Execution counts are descriptive. Different code cohorts are not pooled into a
clinical accuracy estimate. Raw historical results are read, never rewritten.
"""

import argparse
from collections import Counter, defaultdict
import csv
from datetime import datetime, timedelta, timezone
import hashlib
import html
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
REPO = ROOT.parent
OMAN = timezone(timedelta(hours=4))


def read_rows(path):
    return [
        json.loads(line)
        for line in path.read_text(encoding="utf-8").splitlines()
        if line.strip()
    ]


def write_csv(path, rows):
    with path.open("w", newline="", encoding="utf-8-sig") as handle:
        writer = csv.DictWriter(handle, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)


def escaped(value):
    return html.escape(str(value))


def source_link(url, title):
    if not url.startswith("https://"):
        raise ValueError("Only explicit HTTPS source URLs are permitted")
    return f'<a href="{escaped(url)}" target="_blank" rel="noreferrer">{escaped(title)}</a>'


def make_report(original, completion, output):
    output.mkdir(parents=True, exist_ok=True)
    old_rows = read_rows(original / "raw.jsonl")
    new_rows = read_rows(completion / "raw.jsonl")
    old_manifest = json.loads(
        (original / "run_manifest.json").read_text(encoding="utf-8")
    )
    original_cases = old_manifest["cases"]
    current_corpus = json.loads(
        (ROOT / "app/data/curated_corpus.json").read_text(encoding="utf-8")
    )
    safety = json.loads((output / "safety_results.json").read_text(encoding="utf-8"))
    integrity = json.loads(
        (completion / "source_integrity.json").read_text(encoding="utf-8")
    )
    preparation = json.loads(
        (completion / "preparation.json").read_text(encoding="utf-8")
    )
    original_unchanged = (
        hashlib.sha256((original / "raw.jsonl").read_bytes()).hexdigest()
        == preparation["original_raw_sha256"]
    )
    assert integrity["source_unchanged"] and original_unchanged
    by_old = {(r["case_id"], r["comparator"]): r for r in old_rows}
    by_new = {(r["case_id"], r["comparator"]): r for r in new_rows}
    assert not ({k for k in by_old if k[1] == "B"} & {k for k in by_new if k[1] == "B"})
    assert len([r for r in new_rows if r["comparator"] == "B"]) == 12
    assert len(original_cases) == 40
    inventory = []
    selected_rows = []
    for case in original_cases:
        identifier = case["id"]
        cohort = (
            "Completion 10 Nov" if (identifier, "B") in by_new else "Historical 9 Nov"
        )
        store = by_new if cohort.startswith("Completion") else by_old
        a, b = store[(identifier, "A")], store[(identifier, "B")]
        assert a["request"] == b["request"]
        selected_rows.append(b)
        result = b["output"]
        expected = set(case["reference"]["expected_pair_relations"])
        lookup = {r["id"] for r in a["output"]["relations"]}
        model_relations = {
            c["relation_id"]
            for h in result.get("hypotheses", [])
            for c in h["claims"]
            if c["relation_id"]
        }
        failures = [
            w
            for w in result.get("warnings", [])
            if w.startswith("Live analysis unavailable")
        ]
        row = dict(
            case_id=identifier,
            group=case["group"],
            cohort=cohort,
            medications=" + ".join(
                m["displayName"] for m in b["request"]["medications"]
            ),
            symptoms="; ".join(s["description"] for s in b["request"]["symptoms"]),
            expected_relations="; ".join(sorted(expected))
            or "No curated reference relation; not a safety clearance",
            lookup_relations="; ".join(sorted(lookup)) or "No corpus match",
            lookup_reference_hits=len(lookup & expected),
            lookup_reference_count=len(expected),
            lookup_status=a["status"],
            live_status=b["status"],
            assessment=result["assessment"],
            reference_urgency=case["reference"]["urgency"],
            returned_urgency=result["safety"]["urgency"],
            hunter_status=result["safety"]["hunter_status"],
            live_latency_seconds=round(b["latency_seconds"], 3),
            provider_attempts=result["provenance"]["provider_attempts"],
            app_version=result["provenance"]["app_version"],
            prompt_version=result["provenance"]["prompt_version"],
            corpus_version=result["provenance"]["corpus_version"],
            timestamp_utc=b["timestamp"],
            model_relation_claims="; ".join(sorted(model_relations)) or "None",
            unresolved_medications="; ".join(result.get("unresolved_medications", [])),
            failure="; ".join(failures),
            raw_result_directory=str(
                (
                    completion if cohort.startswith("Completion") else original
                ).relative_to(REPO)
            ).replace("\\", "/"),
        )
        inventory.append(row)
    assert len(inventory) == len({r["case_id"] for r in inventory}) == 40
    write_csv(output / "all_40_cases.csv", inventory)

    source_index = {s["id"]: s for s in current_corpus["sources"]}
    audit_index = {a["source_id"]: a for a in current_corpus["source_audits"]}
    coverage = []
    for relation in current_corpus["relations"]:
        sources = [source_index[s] for s in relation["evidence_ids"]]
        coverage.append(
            dict(
                record_type="curated_relation",
                id=relation["id"],
                category=relation["category"],
                medications=" + ".join(relation["drugs"]),
                statement=relation["text"],
                mechanism=relation["pathway"],
                severity_context=relation["severity_context"],
                support="documented eligible only on exact structured match",
                source_ids="; ".join(relation["evidence_ids"]),
                source_urls="; ".join(s["url"] for s in sources),
                source_versions="; ".join(s["version"] for s in sources),
                locator=relation["source_locator"],
                supporting_passage=relation["supporting_passage"],
                passage_kind=relation["passage_kind"],
                audit_status=relation["audit_status"],
                auditor=relation["auditor"],
                corpus_version=current_corpus["version"],
            )
        )
    # Display actual noncanonical literature-linked claims for contrast. These
    # are audit material, not an expanded set of verified medical conclusions.
    for row in selected_rows:
        evidence = {e["id"]: e for e in row["output"].get("evidence", [])}
        for hypothesis in row["output"].get("hypotheses", []):
            for claim in hypothesis["claims"]:
                if claim["support"] == "documented" or not any(
                    i.startswith("PMID:") for i in claim["evidence_ids"]
                ):
                    continue
                refs = [evidence[i] for i in claim["evidence_ids"] if i in evidence]
                coverage.append(
                    dict(
                        record_type="literature_derived_hypothesis",
                        id=f"{row['case_id']}:{claim['id']}",
                        category="generated_unaudited",
                        medications=" + ".join(claim["drugs"]),
                        statement=claim["text"],
                        mechanism="Model proposal; not curated",
                        severity_context="No source-audited severity assigned",
                        support=claim["support"],
                        source_ids="; ".join(claim["evidence_ids"]),
                        source_urls="; ".join(e["url"] for e in refs),
                        source_versions="; ".join(e["version"] for e in refs),
                        locator="Retrieved abstract/source identity only",
                        supporting_passage=claim["verification_note"],
                        passage_kind="generated_claim",
                        audit_status="not_semantically_audited",
                        auditor="none; not independently validated",
                        corpus_version=row["output"]["provenance"]["corpus_version"],
                    )
                )
    write_csv(output / "corpus_coverage.csv", coverage)
    write_csv(
        output / "source_audit.csv",
        [
            dict(
                source_id=s["id"],
                title=s["title"],
                url=s["url"],
                version=s["version"],
                citation=audit_index[s["id"]]["citation"],
                primary_source_check=audit_index[s["id"]]["audit_status"],
                pin_status=audit_index[s["id"]].get(
                    "pin_status", "dated web/DOI citation; not SPL"
                ),
                sha256=audit_index[s["id"]].get("content_sha256", "not machine-pinned"),
            )
            for s in current_corpus["sources"]
        ],
    )
    group_safety = defaultdict(list)
    for item in safety["results"]:
        group_safety[item["control"]].append(item)
    safety_rows = [
        dict(
            control=group,
            passed=sum(bool(r["passed"]) for r in rows),
            scenarios=len(rows),
            checks="; ".join(r["id"] + ": " + r["scenario"] for r in rows),
            scope="Targeted software controls with stubbed model/provider; not clinical sensitivity",
        )
        for group, rows in group_safety.items()
    ]
    write_csv(output / "safety_summary.csv", safety_rows)
    error_counts = Counter(
        "provider_json_output_rejection"
        if "json_validate_failed" in row["failure"]
        else "provider_quota_or_rate_limit"
        if "provider_rate_limited" in row["failure"]
        else "other"
        for row in inventory
        if row["live_status"] != "complete"
    )
    summary = dict(
        created_at=datetime.now(timezone.utc).astimezone(OMAN).isoformat(),
        planned_case_count=40,
        previously_recorded=28,
        newly_executed=12,
        newly_complete=sum(
            r["live_status"] == "complete"
            for r in inventory
            if r["cohort"].startswith("Completion")
        ),
        complete=sum(r["live_status"] == "complete" for r in inventory),
        unavailable=sum(r["live_status"] != "complete" for r in inventory),
        new_failed_case_ids=[
            r["case_id"]
            for r in inventory
            if r["cohort"].startswith("Completion") and r["live_status"] != "complete"
        ],
        remaining_unattempted=0,
        original_raw_unchanged=original_unchanged,
        completion_source_unchanged=integrity["source_unchanged"],
        curated_relations=len(current_corpus["relations"]),
        sources=len(current_corpus["sources"]),
        pinned_spl_sources=sum(
            a.get("pin_status") == "xml_snapshot_pinned"
            for a in current_corpus["source_audits"]
        ),
        literature_hypothesis_rows=sum(
            r["record_type"] == "literature_derived_hypothesis" for r in coverage
        ),
        safety_scenarios=len(safety["results"]),
        safety_passed=sum(r["passed"] for r in safety["results"]),
        clinical_sensitivity="not measured",
        application_now="2.1.1",
        corpus_now=current_corpus["version"],
        failure_categories=dict(error_counts),
        evaluation_corpus="2026-11-09.1 (13 relations)",
        completion_app="2.1.0; mode-specific-2.1.0",
        notice="Execution completion is not diagnostic correctness. Cohorts use different application/prompt versions; no pooled accuracy or clinical effectiveness is claimed. Expanded corpus and additional guard changes were made after the sealed completion snapshot.",
    )
    (output / "summary.json").write_text(
        json.dumps(summary, indent=2) + "\n", encoding="utf-8"
    )
    (output / "provenance.json").write_text(
        json.dumps(
            dict(
                original_raw_sha256=preparation["original_raw_sha256"],
                completion_raw_sha256=hashlib.sha256(
                    (completion / "raw.jsonl").read_bytes()
                ).hexdigest(),
                completion_integrity=integrity,
                original_freeze_sha256=preparation["original_freeze_sha256"],
                current_corpus_sha256=hashlib.sha256(
                    (ROOT / "app/data/curated_corpus.json").read_bytes()
                ).hexdigest(),
                selected_raw_rows=len(selected_rows),
                omitted_duplicate_lookup="U09 historical lookup-only row retained in raw data; table uses its new paired lookup",
            ),
            indent=2,
        )
        + "\n",
        encoding="utf-8",
    )

    headers = [
        "Case / group",
        "Inputs and test scenario",
        "Reference relation(s)",
        "Lookup A",
        "AdverseIQ B execution / assessment",
        "Urgency reference → returned",
        "Seconds / attempts",
        "Code cohort",
        "Failure reason",
    ]
    case_html = []
    for row in inventory:
        cls = "unavailable" if row["live_status"] != "complete" else ""
        case_html.append(
            f'<tr class="{cls}" data-cohort="{escaped(row["cohort"])}"><td><strong>{row["case_id"]}</strong><br>{escaped(row["group"])}</td>'
            f"<td>{escaped(row['medications'])}<details><summary>Scenario</summary>{escaped(row['symptoms'])}</details></td>"
            f"<td>{escaped(row['expected_relations'])}</td><td>{row['lookup_status']}<br>{row['lookup_reference_hits']}/{row['lookup_reference_count']} reference relations<details><summary>Matched records</summary>{escaped(row['lookup_relations'])}</details></td>"
            f"<td><strong>{escaped(row['live_status'])}</strong><br>{escaped(row['assessment'])}</td><td>{row['reference_urgency']} → {row['returned_urgency']}</td>"
            f"<td>{row['live_latency_seconds']:.2f} s<br>{row['provider_attempts']} attempt(s)</td><td>{escaped(row['cohort'])}<br>app {escaped(row['app_version'])}<br>{escaped(row['prompt_version'])}</td><td>{escaped(row['failure'] or 'No execution failure; correctness requires separate audit')}</td></tr>"
        )
    coverage_html = []
    for row in coverage:
        urls = row["source_urls"].split("; ") if row["source_urls"] else []
        ids = row["source_ids"].split("; ")
        links = "<br>".join(
            source_link(url, ids[index] if index < len(ids) else "Source")
            for index, url in enumerate(urls)
        )
        coverage_html.append(
            f'<tr data-type="{row["record_type"]}"><td>{escaped(row["record_type"])}<br><small>{escaped(row["id"])}</small></td><td>{escaped(row["medications"])}<br>{escaped(row["statement"])}</td><td>{escaped(row["mechanism"])}</td><td>{escaped(row["severity_context"])}</td><td>{links}<details><summary>Provenance</summary>{escaped(row["source_versions"])}<br>{escaped(row["locator"])}<br>{escaped(row["supporting_passage"])}</details></td><td>{escaped(row["audit_status"])}<br>{escaped(row["support"])}</td></tr>'
        )
    safety_html = "".join(
        f"<tr><td>{escaped(r['control'])}</td><td><strong>{r['passed']}/{r['scenarios']}</strong></td><td>{escaped(r['checks'])}</td><td>{escaped(r['scope'])}</td></tr>"
        for r in safety_rows
    )
    categories = Counter(r["category"] for r in current_corpus["relations"])
    category_text = "; ".join(
        f"{key.replace('_', ' ')}: {count}" for key, count in categories.items()
    )
    document = f"""<!doctype html><html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>AdverseIQ — completed case inventory, corpus and safety checks</title>
<style>body{{font:15px/1.5 system-ui,sans-serif;color:#18222c;background:#fff;margin:0}}main{{max-width:1600px;margin:auto;padding:30px}}h1{{font-size:28px}}h2{{font-size:21px;margin-top:40px}}nav,a{{color:#075a77}}nav{{display:flex;gap:22px;flex-wrap:wrap}}.note{{border-left:4px solid #8a6b25;padding:10px 16px;background:#faf7ee}}.metrics{{display:flex;gap:28px;flex-wrap:wrap;padding:18px 0;border-block:1px solid #dbe2e6}}.metrics strong{{font-size:24px;display:block}}.toolbar{{display:flex;gap:15px;align-items:center;flex-wrap:wrap;margin:15px 0}}input,select{{font:inherit;padding:8px;border:1px solid #a8b5bf;border-radius:5px}}.scroll{{overflow:auto;max-height:78vh;border:1px solid #dbe2e6}}table{{border-collapse:collapse;width:100%;font-size:13px}}th,td{{text-align:left;vertical-align:top;padding:11px;border-bottom:1px solid #e0e6ea;min-width:100px}}th{{position:sticky;top:0;background:#edf2f5;z-index:1}}td:nth-child(2){{min-width:220px}}td:nth-child(3){{max-width:250px;overflow-wrap:anywhere}}.unavailable{{background:#fff9ef}}details{{margin-top:8px}}summary{{cursor:pointer;color:#075a77}}small{{font-size:12px;overflow-wrap:anywhere}}img{{max-width:900px;width:100%;height:auto}}footer{{font-size:13px;border-top:1px solid #dbe2e6;margin-top:30px;padding-top:20px}}@media print{{@page{{size:A3 landscape;margin:12mm}}main{{padding:0}}.scroll{{max-height:none;overflow:visible;border:0}}.toolbar,nav{{display:none}}th{{position:static}}tr{{break-inside:avoid}}table{{font-size:10px}}h2{{break-after:avoid}}}}</style></head><body><main>
<h1>AdverseIQ: 40-case execution inventory, audited corpus and targeted safety checks</h1><p>Prepared {escaped(summary["created_at"])} (Oman time). Original data are preserved; completed means a valid output was captured, not that the answer is clinically correct.</p>
<nav><a href="#cases">All 40 cases</a><a href="#coverage">Corpus coverage</a><a href="#safety">Safety controls</a><a href="all_40_cases.csv">Download case table (CSV)</a></nav>
<div class="metrics"><div><strong>40/40</strong>cases now executed</div><div><strong>{summary["newly_complete"]}/12</strong>new valid outputs</div><div><strong>{summary["complete"]}/40</strong>valid outputs across both cohorts</div><div><strong>42 / 17</strong>curated relations / sources</div><div><strong>{summary["safety_passed"]}/{summary["safety_scenarios"]}</strong>targeted software checks</div></div>
<p class="note">The original 28 cases and new 12-case completion use different code/prompt versions, identified in every row. Both use the original 13-relation corpus and frozen evidence. The 42-relation corpus and additional safety guards are subsequent changes. These cohorts are not a single-version clinical accuracy study. The separate preflight is excluded.</p>
<h2 id="cases">One table containing every original case</h2><p>Lookup A is an internal pair lookup, not a commercial database. It does not diagnose symptoms or triage. All execution failures are retained. A zero reference count means no curated reference relation, not proof of safety.</p>
<div class="toolbar"><label>Find a case <input id="case-search" type="search" placeholder="ID, drug, status…"></label><label>Cohort <select id="cohort"><option value="">All cases</option><option>Historical 9 Nov</option><option>Completion 10 Nov</option></select></label><span id="case-count">40 / 40 shown</span></div>
<div class="scroll"><table id="case-table"><thead><tr>{"".join("<th>" + h + "</th>" for h in headers)}</tr></thead><tbody>{"".join(case_html)}</tbody></table></div>
<h2>Execution failures and interpretation</h2><p>The completion cohort recorded 10 valid outputs and two provider JSON-validation failures (U10 and N03). No cases remain unattempted or quota-blocked. Across the two cohorts there are 17 valid outputs and 23 unavailable results: 13 provider JSON-output rejections and 10 historical quota/rate rejections. Failed requests were not silently resampled. Source integrity and the original raw-file hash passed.</p>
<p>Successful requests are not automatic clinical passes. Model-generated prose and literature-linked claims are not independently clinically reviewed. Case mix and software versions differ between cohorts; these counts must not be advertised as diagnostic accuracy, clinical sensitivity or evidence that one system improves patient outcomes.</p>
<img src="execution_outcomes.png" alt="Recorded request outcomes: historical cohort 7 complete and 21 unavailable of 28; completion cohort 10 complete and 2 unavailable of 12.">
<h2 id="coverage">Versioned corpus coverage: {escaped(current_corpus["version"])}</h2><p>{category_text}. Categories are editorial groupings and each relation appears once. {summary["pinned_spl_sources"]} DailyMed sources have locally captured SPL XML versions and SHA-256 hashes; the remaining sources have dated regulator, guideline or article citations. Primary-source checking was AI-assisted, not independently clinician reviewed.</p>
<p class="note">Only exact matches to curated structured relations are eligible for documented labels. Literature-derived model proposals below are actual audit material from the captured runs; they have not been promoted into the corpus. A resolving citation is not proof of a claim. Missing relations, recognized names and a negative lookup never establish patient safety.</p>
<p><a href="corpus_coverage.csv">Coverage table (CSV)</a> · <a href="source_audit.csv">Source-version audit (CSV)</a></p>
<div class="toolbar"><label>Knowledge type <select id="knowledge-type"><option value="">All records</option><option value="curated_relation">Curated relations</option><option value="literature_derived_hypothesis">Literature-derived hypotheses</option></select></label><span id="coverage-count">{len(coverage)} records</span></div>
<div class="scroll"><table id="coverage-table"><thead><tr><th>Knowledge type / ID</th><th>Pair and statement</th><th>Mechanism</th><th>Severity context</th><th>Sources and provenance</th><th>Audit and support status</th></tr></thead><tbody>{"".join(coverage_html)}</tbody></table></div>
<h2 id="safety">Compact safety-test results</h2><p>These are {summary["safety_scenarios"]} adversarial software scenarios on the post-expansion implementation (app 2.1.1), with a stubbed model/provider and zero live clinical cases. They are distinct from the 40 research case executions. Clinical sensitivity is not measured.</p>
<div class="scroll"><table><thead><tr><th>Control</th><th>Passed / scenarios</th><th>What was tested</th><th>Scope</th></tr></thead><tbody>{safety_html}</tbody></table></div>
<p><a href="safety_summary.csv">Compact safety table (CSV)</a> · <a href="safety_results.json">Exact observed safety outcomes (JSON)</a> · <a href="provenance.json">Integrity/provenance records</a></p>
<p class="note">The irrelevant-citation check tests a known curated relation against the wrong real source. Arbitrary prose still needs semantic source review. Explicit reassurance patterns are rejected when they contradict configured warnings; these checks do not prove that all possible unsafe language or all real emergencies are detected. Unknown medication identities now block model generation while preserving known lookup records and deterministic warnings.</p>
<footer>No independent clinical reviewer or clinical validation. Full synthetic requests/results remain in the original and completion raw JSONL directories. No raw reasoning, credentials, or invented outcomes are included. Research cases and provider preflight are distinct from teaching illustrations.</footer>
<script>(()=>{{const rows=[...document.querySelectorAll('#case-table tbody tr')];const search=document.getElementById('case-search');const cohort=document.getElementById('cohort');function filter(){{let count=0;for(const row of rows){{row.hidden=!(row.textContent.toLowerCase().includes(search.value.toLowerCase())&&(!cohort.value||row.dataset.cohort===cohort.value));if(!row.hidden)count++;}}document.getElementById('case-count').textContent=count+' / 40 shown';}}search.addEventListener('input',filter);cohort.addEventListener('change',filter);const kinds=document.getElementById('knowledge-type');kinds.addEventListener('change',()=>{{let count=0;for(const row of document.querySelectorAll('#coverage-table tbody tr')){{row.hidden=!!kinds.value&&row.dataset.type!==kinds.value;if(!row.hidden)count++;}}document.getElementById('coverage-count').textContent=count+' records shown';}});}})();</script></main></body></html>"""
    (output / "research_report.html").write_text(document, encoding="utf-8")
    # Standard standalone scientific figure, based only on captured statuses.
    import matplotlib

    matplotlib.use("Agg")
    import matplotlib.pyplot as plt

    fig, ax = plt.subplots(figsize=(9, 4.6))
    labels, successful, unavailable = [], [], []
    for cohort in ("Historical 9 Nov", "Completion 10 Nov"):
        subset = [r for r in inventory if r["cohort"] == cohort]
        done = sum(r["live_status"] == "complete" for r in subset)
        labels.append(f"{cohort}\n(n={len(subset)})")
        successful.append(done)
        unavailable.append(len(subset) - done)
    ax.barh(labels, successful, label="Valid output captured", color="#36798a")
    ax.barh(
        labels,
        unavailable,
        left=successful,
        label="Unavailable / request failure",
        color="#b7bec5",
    )
    for y, (done, failed) in enumerate(zip(successful, unavailable)):
        ax.text(
            done / 2,
            y,
            str(done),
            ha="center",
            va="center",
            color="white",
            fontweight="bold",
        )
        ax.text(
            done + failed / 2, y, str(failed), ha="center", va="center", color="#15232c"
        )
    ax.set_xlabel("Recorded live-analysis requests (count)")
    ax.set_ylabel("Execution cohort")
    ax.set_title("AdverseIQ recorded execution outcomes — denominators shown")
    ax.set_xlim(0, 30)
    ax.legend(loc="upper center", bbox_to_anchor=(0.5, -0.22), ncol=2, frameon=False)
    ax.spines[["top", "right"]].set_visible(False)
    fig.text(
        0.5,
        0.02,
        "Source: captured raw JSONL, 9–10 Nov 2026 (Oman). Different versions/case cohorts; not diagnostic accuracy.",
        ha="center",
        fontsize=8,
    )
    fig.tight_layout(rect=(0, 0.08, 1, 1))
    for extension in ["png", "svg"]:
        fig.savefig(
            output / f"execution_outcomes.{extension}", dpi=180, bbox_inches="tight"
        )
    plt.close(fig)
    print(
        f"Built one {len(inventory)}-case table, {len(coverage)} coverage rows, {len(safety_rows)} safety-control rows in {output}"
    )
    print(json.dumps(summary, indent=2))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--original", type=Path, default=ROOT / "evaluation/runs/final-95079beb1f28"
    )
    parser.add_argument(
        "--completion",
        type=Path,
        default=ROOT / "evaluation/runs/completion-20261110-12cases-v210",
    )
    parser.add_argument(
        "--output", type=Path, default=REPO / "artifacts/research-2026-11-10"
    )
    args = parser.parse_args()
    make_report(args.original, args.completion, args.output)
