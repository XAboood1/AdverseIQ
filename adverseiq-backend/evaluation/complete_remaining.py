"""Complete only the unrecorded historical cases using a sealed current-code copy.

Original raw records and the original freeze are never edited. Credentials are
passed in the child process environment and are never copied into the snapshot.
"""

import argparse
import asyncio
import hashlib
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
from datetime import datetime, timezone

ROOT = Path(__file__).resolve().parents[1]
REPO = ROOT.parent


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def json_write(path, value):
    path.write_text(
        json.dumps(value, indent=2, ensure_ascii=False) + "\n", encoding="utf-8"
    )


def snapshot_files(directory):
    return {
        p.relative_to(directory).as_posix(): digest(p)
        for p in sorted(directory.rglob("*"))
        if p.is_file()
        and "__pycache__" not in p.parts
        and p.suffix in {".py", ".json", ".txt"}
    }


def prepare(args):
    sys.path.insert(0, str(ROOT))
    from app.core.config import get_settings
    from app.services.corpus import canonical_hash
    from evaluation.run import source_fingerprint

    settings = get_settings()
    if not settings.groq_api_key:
        raise SystemExit("GROQ_API_KEY is not configured; no request was sent.")
    old = json.loads(Path(args.freeze).read_text(encoding="utf-8"))
    check = dict(old)
    expected = check.pop("freeze_sha256")
    if canonical_hash(check) != expected:
        raise SystemExit("Original freeze failed its integrity check")
    previous = [
        json.loads(line)
        for line in (Path(args.original_run) / "raw.jsonl")
        .read_text(encoding="utf-8")
        .splitlines()
    ]
    recorded = {r["case_id"] for r in previous if r["comparator"] == "B"}
    cases = [c for c in old["cases"] if c["id"] not in recorded]
    if len(cases) != 12:
        raise SystemExit(
            f"Expected exactly twelve unrecorded cases; found {len(cases)}"
        )
    corpus_path = ROOT / "app/data/curated_corpus.json"
    if (
        digest(corpus_path)
        != old["source"]["files"]["adverseiq-backend/app/data/curated_corpus.json"]
    ):
        raise SystemExit(
            "The corpus has changed; this completion requires the original corpus snapshot"
        )
    destination = Path(args.output).resolve()
    destination.mkdir(parents=True, exist_ok=False)
    snapshot = destination / "source"
    snapshot.mkdir()
    for folder in ["app", "evaluation"]:
        for path in (ROOT / folder).rglob("*"):
            if (
                path.is_file()
                and path.suffix in {".py", ".json"}
                and not (
                    {"runs", "frozen", "__pycache__"}
                    & set(path.relative_to(ROOT).parts)
                )
            ):
                target = snapshot / path.relative_to(ROOT)
                target.parent.mkdir(parents=True, exist_ok=True)
                shutil.copyfile(path, target)
    for name in ["requirements.txt", "requirements-dev.txt"]:
        shutil.copyfile(ROOT / name, snapshot / name)
    json_write(destination / "original_freeze.json", old)
    json_write(destination / "completion_cases.json", cases)
    json_write(destination / "source_manifest.json", snapshot_files(snapshot))
    json_write(
        destination / "preparation.json",
        {
            "prepared_at": datetime.now(timezone.utc).isoformat(),
            "original_freeze_sha256": expected,
            "original_raw_sha256": digest(Path(args.original_run) / "raw.jsonl"),
            "current_worktree_source": source_fingerprint(),
            "case_ids": [c["id"] for c in cases],
            "notice": "Completion cohort uses the corrected current app and original 13-relation corpus. It is not a continuation under the old source fingerprint. Historical failures remain recorded.",
        },
    )
    env = dict(os.environ)
    env.update(
        GROQ_API_KEY=settings.groq_api_key,
        GROQ_MODEL_ID=settings.groq_model_id,
        GROQ_TIMEOUT_SECONDS=str(settings.groq_timeout_seconds),
        LIVE_ANALYSIS_ENABLED="true",
        ENVIRONMENT="development",
        FRONTEND_URL="http://localhost:3000",
        PUBMED_ENABLED="false",
        RXNAV_ENABLED="false",
        PYTHONUNBUFFERED="1",
    )
    print(f"Sealed completion cohort: {destination}; cases={len(cases)}", flush=True)
    return subprocess.run(
        [
            sys.executable,
            str(Path(__file__).resolve()),
            "--child",
            "--output",
            str(destination),
        ],
        cwd=snapshot,
        env=env,
        check=False,
    ).returncode


async def child(args):
    destination = Path(args.output).resolve()
    snapshot = destination / "source"
    sys.path.insert(0, str(snapshot))
    from app.core.config import get_settings
    from app.core.groq_client import strict_schema
    from app.schemas.analysis import AnalysisRequest
    from app.services.analysis import analysis_service
    from app.services.corpus import canonical_hash, corpus
    from app.services.prompts import PROMPT_VERSION
    from app.services.safety import RULES_VERSION
    from evaluation.run import execute

    expected_manifest = json.loads(
        (destination / "source_manifest.json").read_text(encoding="utf-8")
    )
    if snapshot_files(snapshot) != expected_manifest:
        raise SystemExit("Sealed code snapshot changed")
    old = json.loads((destination / "original_freeze.json").read_text(encoding="utf-8"))
    cases = json.loads(
        (destination / "completion_cases.json").read_text(encoding="utf-8")
    )
    configuration = {
        "model": get_settings().groq_model_id,
        "temperature": 0.0,
        "reasoning_effort": "high",
        "max_completion_tokens": 6000,
        "provider_retries": 1,
        "provider_timeout_seconds": get_settings().groq_timeout_seconds,
        "structured_output_schema_sha256": canonical_hash(strict_schema()),
        "minimum_request_interval_seconds": 65,
        "prompt_version": PROMPT_VERSION,
        "corpus_version": corpus.version,
        "rules_version": RULES_VERSION,
        "clinical_validation": "none; author-defined synthetic cases",
        "evidence": "Original frozen evidence and normalized medication snapshots; no new acquisition",
    }
    protocol = {
        "phase": "historical_case_completion_on_corrected_source",
        "configuration": configuration,
        "source_snapshot_sha256": canonical_hash(expected_manifest),
        "original_freeze_sha256": old["freeze_sha256"],
        "case_sha256": canonical_hash(cases),
    }
    json_write(destination / "protocol.json", protocol)
    # Separate, recorded preflight; never counted among the forty experimental cases.
    pilot = json.loads(
        (snapshot / "evaluation/cases.json").read_text(encoding="utf-8")
    )["pilot"][0]
    print(
        "Running one separate preflight on the corrected provider contract", flush=True
    )
    request = AnalysisRequest.model_validate(pilot["request"])
    names, unresolved = await analysis_service.prepare(request)
    evidence = corpus.evidence_for(corpus.lookup(names))
    preflight = await analysis_service.run(
        request,
        evidence_override=[e.model_dump() for e in evidence],
        normalized_override=(names, unresolved),
    )
    json_write(destination / "preflight.json", preflight.model_dump(mode="json"))
    print(
        f"Preflight: {preflight.status}; provider attempts={preflight.provenance.provider_attempts}",
        flush=True,
    )
    if preflight.status != "complete":
        print(
            " ".join(
                w
                for w in preflight.warnings
                if w.startswith("Live analysis unavailable")
            ),
            flush=True,
        )
        json_write(
            destination / "run_status.json",
            {
                "status": "preflight_failed",
                "recorded_cases": 0,
                "unattempted_case_ids": [c["id"] for c in cases],
            },
        )
        return 2
    # The first final request also observes the explicit quota pacing after preflight.
    await asyncio.sleep(65)
    rows = await execute(cases, old["evidence_snapshots"], destination, protocol)
    unchanged = snapshot_files(snapshot) == expected_manifest
    json_write(
        destination / "source_integrity.json",
        {
            "source_unchanged": unchanged,
            "snapshot_sha256": canonical_hash(expected_manifest),
        },
    )
    completed = sum(r["comparator"] == "B" and r["status"] == "complete" for r in rows)
    json_write(
        destination / "run_status.json",
        {
            "status": "finished",
            "recorded_cases": 12,
            "complete": completed,
            "unavailable": 12 - completed,
            "source_unchanged": unchanged,
        },
    )
    return 0 if unchanged else 3


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--freeze", default=str(ROOT / "evaluation/frozen/20261109T075617335357Z.json")
    )
    parser.add_argument(
        "--original-run", default=str(ROOT / "evaluation/runs/final-95079beb1f28")
    )
    parser.add_argument("--output", required=True)
    parser.add_argument("--child", action="store_true")
    args = parser.parse_args()
    sys.exit(asyncio.run(child(args)) if args.child else prepare(args))
