"""Pilot, immutable evidence/code freeze, and resumable paired final evaluation.

Examples (from backend): python -m evaluation.run pilot
  python -m evaluation.run freeze --pilot-dir evaluation/runs/<pilot>
  python -m evaluation.run final --freeze evaluation/frozen/<freeze>.json
"""

import argparse
import asyncio
import csv
import hashlib
import json
import subprocess
import time
from datetime import datetime, timezone
from pathlib import Path

from app.core.config import get_settings
from app.schemas.analysis import AnalysisRequest
from app.services.analysis import analysis_service
from app.services.corpus import corpus, canonical_hash
from app.services.safety import RULES_VERSION
from app.services.prompts import PROMPT_VERSION
from app.core.groq_client import strict_schema

ROOT = Path(__file__).resolve().parents[1]
REPO = ROOT.parent
CASES = ROOT / "evaluation" / "cases.json"


def definitions():
    if not CASES.exists():
        raise SystemExit("Generate definitions first: python -m evaluation.build_cases")
    data = json.loads(CASES.read_text(encoding="utf-8"))
    if len(data["pilot"]) != 6 or len(data["final"]) != 40:
        raise SystemExit(
            "Study definitions must contain six pilot and forty final cases"
        )
    return data


def source_fingerprint():
    paths = []
    for directory in [
        ROOT / "app",
        ROOT / "evaluation",
        ROOT / "scripts",
        ROOT / "tests",
        REPO / "adverse-frontend" / "src",
    ]:
        paths.extend(
            p
            for p in directory.rglob("*")
            if p.is_file()
            and p.suffix in {".py", ".json", ".ts", ".tsx", ".css"}
            and not any(
                part in {"runs", "frozen", "__pycache__"}
                for part in p.relative_to(REPO).parts
            )
        )
    paths.extend(
        p
        for p in [
            ROOT / "requirements.txt",
            ROOT / "requirements-dev.txt",
            ROOT / "render.yaml",
            REPO / "netlify.toml",
            REPO / "adverse-frontend" / "package.json",
            REPO / "adverse-frontend" / "package-lock.json",
        ]
        if p.exists()
    )
    files = {
        p.relative_to(REPO).as_posix(): hashlib.sha256(p.read_bytes()).hexdigest()
        for p in sorted(set(paths))
    }
    return {"sha256": canonical_hash(files), "files": files}


def stamp():
    return datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%S%fZ")


def baseline(names):
    relations = corpus.lookup(names)
    return {
        "method": "internal conventional lookup",
        "relations": relations,
        "evidence": [e.model_dump() for e in corpus.evidence_for(relations)],
        "scope_notice": "No symptom diagnosis or urgency assessment. A missing record is a corpus coverage gap.",
        "corpus_version": corpus.version,
    }


async def snapshot_case(case):
    request = AnalysisRequest.model_validate(case["request"])
    started = time.monotonic()
    names, unresolved = await analysis_service.prepare(request)
    records, warnings = await analysis_service.retrieve(
        names, corpus.lookup(names), request.strategy
    )
    return {
        "normalized_medications": names,
        "unresolved_medications": unresolved,
        "evidence": [e.model_dump() for e in records],
        "acquisition_seconds": time.monotonic() - started,
        "warnings": warnings,
    }


def audit_template(directory, rows):
    target = directory / "claim_audit.csv"
    if target.exists():
        return
    fields = [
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
    ]
    with target.open("w", newline="", encoding="utf-8") as handle:
        writer = csv.DictWriter(handle, fieldnames=fields)
        writer.writeheader()
        for row in rows:
            if row["comparator"] != "B":
                continue
            for hypothesis in row["output"].get("hypotheses", []):
                for claim in hypothesis["claims"]:
                    writer.writerow(
                        {
                            "case_id": row["case_id"],
                            "hypothesis_id": hypothesis["id"],
                            "claim_id": claim["id"],
                            "claim_text": claim["text"],
                            "source_ids": ";".join(claim["evidence_ids"]),
                            "backend_support": claim["support"],
                            "mechanism_valid": "pending",
                            "citation_supported": "pending",
                            "auditor": "",
                            "audit_note": "Backend verification is not an independent claim audit.",
                        }
                    )


async def execute(cases, snapshots, destination, protocol, resume=False):
    destination.mkdir(parents=True, exist_ok=True)
    raw = destination / "raw.jsonl"
    if raw.exists() and not resume:
        raise SystemExit(
            "Run already exists; use --resume to skip recorded requests, including failures"
        )
    rows = (
        [json.loads(line) for line in raw.read_text(encoding="utf-8").splitlines()]
        if raw.exists()
        else []
    )
    recorded = {(r["case_id"], r["comparator"]) for r in rows}
    manifest_path = destination / "run_manifest.json"
    if manifest_path.exists():
        if json.loads(manifest_path.read_text())["protocol_sha256"] != canonical_hash(
            protocol
        ):
            raise SystemExit("Resume protocol mismatch")
    else:
        manifest_path.write_text(
            json.dumps(
                {
                    "created_at": datetime.now(timezone.utc).isoformat(),
                    "protocol_sha256": canonical_hash(protocol),
                    "protocol": protocol,
                    "cases": cases,
                },
                indent=2,
            ),
            encoding="utf-8",
        )
    last_provider_start = 0.0
    for case in cases:
        request = AnalysisRequest.model_validate(case["request"])
        snapshot = snapshots.get(case["id"])
        if snapshot is None:
            snapshot = await snapshot_case(case)
            snapshots[case["id"]] = snapshot
            (destination / "evidence_snapshots.json").write_text(
                json.dumps(snapshots, indent=2), encoding="utf-8"
            )
        for comparator in ["A", "B"]:
            if (case["id"], comparator) in recorded:
                continue
            print(f"{case['id']} comparator {comparator}", flush=True)
            start = time.monotonic()
            if comparator == "A":
                output = baseline(snapshot["normalized_medications"])
                status = "complete"
            else:
                # Account quotas apply to input plus reserved completion tokens.
                # Pacing is explicit protocol metadata, not a retry or extra sample.
                interval = protocol["configuration"].get(
                    "minimum_request_interval_seconds", 35
                )
                wait = max(0, interval - (time.monotonic() - last_provider_start))
                if wait:
                    await asyncio.sleep(wait)
                last_provider_start = time.monotonic()
                start = time.monotonic()
                result = await analysis_service.run(
                    request,
                    evidence_override=snapshot["evidence"],
                    normalized_override=(
                        snapshot["normalized_medications"],
                        snapshot["unresolved_medications"],
                    ),
                )
                output, status = result.model_dump(mode="json"), result.status
            row = {
                "case_id": case["id"],
                "group": case["group"],
                "comparator": comparator,
                "timestamp": datetime.now(timezone.utc).isoformat(),
                "request": request.model_dump(mode="json"),
                "output": output,
                "status": status,
                "latency_seconds": time.monotonic() - start,
                "external_evidence_acquisition_seconds": snapshot[
                    "acquisition_seconds"
                ],
                "protocol_sha256": canonical_hash(protocol),
            }
            with raw.open("a", encoding="utf-8") as handle:
                handle.write(json.dumps(row, ensure_ascii=False) + "\n")
            rows.append(row)
            print(f"  {status}; {row['latency_seconds']:.2f}s", flush=True)
    audit_template(destination, rows)
    from evaluation.report import report

    report(destination)
    return rows


async def main(args):
    cases = definitions()
    if args.command in {"pilot", "final"} and not get_settings().groq_api_key:
        raise SystemExit(
            "GROQ_API_KEY is required; a blocked live request is not an experimental result"
        )
    config = {
        "model": get_settings().groq_model_id,
        "temperature": 0.0,
        "reasoning_effort": "high",
        "max_completion_tokens": 6000,
        "provider_retries": 1,
        "provider_timeout_seconds": get_settings().groq_timeout_seconds,
        "structured_output_schema_sha256": canonical_hash(strict_schema()),
        "pubmed_enabled_during_acquisition": get_settings().pubmed_enabled,
        "rxnav_enabled_during_acquisition": get_settings().rxnav_enabled,
        "minimum_request_interval_seconds": 35,
        "prompt_version": PROMPT_VERSION,
        "corpus_version": corpus.version,
        "rules_version": RULES_VERSION,
        "latency_scope": "Frozen-evidence pipeline; external acquisition and between-request pacing are recorded separately/excluded.",
        "clinical_validation": "none; author-source audit only",
    }
    if args.command == "pilot":
        destination = (
            Path(args.output)
            if args.output
            else ROOT / "evaluation" / "runs" / ("pilot-" + stamp())
        )
        snapshots = (
            json.loads((destination / "evidence_snapshots.json").read_text())
            if (destination / "evidence_snapshots.json").exists()
            else {}
        )
        await execute(
            cases["pilot"],
            snapshots,
            destination,
            {
                "phase": "development_pilot",
                "configuration": config,
                "source": source_fingerprint()["sha256"],
                "case_sha256": canonical_hash(cases["pilot"]),
            },
            args.resume,
        )
    elif args.command == "freeze":
        if not args.pilot_dir:
            raise SystemExit(
                "--pilot-dir must identify the completed separate development pilot"
            )
        pilot_path = Path(args.pilot_dir)
        pilot_rows = [
            json.loads(line)
            for line in (pilot_path / "raw.jsonl")
            .read_text(encoding="utf-8")
            .splitlines()
        ]
        attempted = {r["case_id"] for r in pilot_rows if r["comparator"] == "B"}
        completed = {
            r["case_id"]
            for r in pilot_rows
            if r["comparator"] == "B" and r["status"] == "complete"
        }
        if attempted != {c["id"] for c in cases["pilot"]} or not completed:
            raise SystemExit(
                "All six separate pilot cases must be exercised, with at least one valid live result, before the final freeze"
            )
        # A pilot is complete when its predeclared requests have been exercised
        # and failures documented. Requiring perfect provider success would hide
        # resilience failures and encourage repeated sampling until success.
        snapshots = {}
        for case in cases["final"]:
            print("Freezing evidence " + case["id"], flush=True)
            snapshots[case["id"]] = await snapshot_case(case)
        head = subprocess.check_output(
            ["git", "rev-parse", "HEAD"], cwd=REPO, text=True
        ).strip()
        frozen = {
            "phase": "final",
            "frozen_at": datetime.now(timezone.utc).isoformat(),
            "head_commit": head,
            "source": source_fingerprint(),
            "configuration": config,
            "cases": cases["final"],
            "evidence_snapshots": snapshots,
            "pilot_raw_sha256": hashlib.sha256(
                (pilot_path / "raw.jsonl").read_bytes()
            ).hexdigest(),
            "pilot_summary": {
                "attempted": len(attempted),
                "complete": len(completed),
                "failed": len(attempted - completed),
            },
            "rubric": json.loads((ROOT / "evaluation" / "rubric.json").read_text()),
        }
        frozen["freeze_sha256"] = canonical_hash(frozen)
        target = ROOT / "evaluation" / "frozen" / (stamp() + ".json")
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(
            json.dumps(frozen, indent=2, ensure_ascii=False), encoding="utf-8"
        )
        print(f"Frozen protocol: {target}", flush=True)
    elif args.command == "final":
        if not args.freeze:
            raise SystemExit("--freeze is required")
        frozen = json.loads(Path(args.freeze).read_text(encoding="utf-8"))
        digest = frozen.pop("freeze_sha256")
        if (
            canonical_hash(frozen) != digest
            or source_fingerprint()["sha256"] != frozen["source"]["sha256"]
        ):
            raise SystemExit(
                "Frozen protocol or source code changed. Create a new documented freeze; never overwrite a final run."
            )
        if config != frozen["configuration"]:
            raise SystemExit(
                "Provider or evaluation configuration changed after freeze"
            )
        frozen["freeze_sha256"] = digest
        destination = (
            Path(args.output)
            if args.output
            else ROOT / "evaluation" / "runs" / ("final-" + digest[:12])
        )
        await execute(
            frozen["cases"],
            frozen["evidence_snapshots"],
            destination,
            {"phase": "final", "freeze_sha256": digest, "configuration": config},
            args.resume,
        )
        source_valid = source_fingerprint()["sha256"] == frozen["source"]["sha256"]
        (destination / "source_integrity.json").write_text(
            json.dumps({"source_unchanged": source_valid, "freeze_sha256": digest}),
            encoding="utf-8",
        )
        if not source_valid:
            raise SystemExit(
                "Source changed during the run. Preserve outputs but do not present this as a valid frozen experiment."
            )


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("command", choices=["pilot", "freeze", "final"])
    parser.add_argument("--output")
    parser.add_argument("--pilot-dir")
    parser.add_argument("--freeze")
    parser.add_argument("--resume", action="store_true")
    asyncio.run(main(parser.parse_args()))
