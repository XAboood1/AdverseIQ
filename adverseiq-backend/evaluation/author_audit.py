"""Record an explicit source audit of unchanged canonical curated claims only.

This never claims independent clinical review. Noncanonical claims remain pending
unless --unassessable-others is explicitly supplied; no generated prose is inferred
to be supported merely because it has a citation or a backend evidence badge.
"""

import argparse
import csv
from pathlib import Path
from app.services.corpus import corpus


def audit(directory, auditor, unassessable_others=False):
    path = Path(directory) / "claim_audit.csv"
    rows = list(csv.DictReader(path.open(encoding="utf-8")))
    canonical = {
        (r["text"], ";".join(r["evidence_ids"])) for r in corpus.relations.values()
    }
    for row in rows:
        if (row["claim_text"], row["source_ids"]) in canonical:
            row.update(
                mechanism_valid="supported",
                citation_supported="supported",
                auditor=auditor,
                audit_note="Author source review of the canonical statement against the pinned label/regulator passage. Drug relation only; not patient causality or independent clinical validation.",
            )
        elif unassessable_others:
            row.update(
                mechanism_valid="unassessable",
                citation_supported="unassessable",
                auditor=auditor,
                audit_note="Noncanonical generated claim has not received a semantic source-support review. Conservatively unassessable and retained in all-claim denominators; no clinical validation implied.",
            )
    with path.open("w", newline="", encoding="utf-8") as handle:
        writer = csv.DictWriter(
            handle,
            fieldnames=list(rows[0])
            if rows
            else [
                "case_id",
                "hypothesis_id",
                "claim_id",
                "claim_text",
                "source_ids",
                "backend_support",
                "mechanism_valid",
                "citation_supported",
                "auditor",
                "audit_note",
            ],
        )
        writer.writeheader()
        writer.writerows(rows)
    print(
        f"Recorded author audit for {len(rows)} claim rows; independent clinical validation: none"
    )


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("run_directory")
    parser.add_argument("--auditor", required=True)
    parser.add_argument(
        "--attest-source-review",
        action="store_true",
        required=True,
        help="Affirm the pinned source passages have actually been reviewed",
    )
    parser.add_argument("--unassessable-others", action="store_true")
    args = parser.parse_args()
    audit(args.run_directory, args.auditor, args.unassessable_others)
