"""Immutable, source-linked corpus; legacy datasets are deliberately not loaded."""

import hashlib
import json
from itertools import combinations
from pathlib import Path

from app.schemas.analysis import EvidenceRecord

DATA_DIR = Path(__file__).resolve().parent.parent / "data"


def canonical_hash(value) -> str:
    return hashlib.sha256(
        json.dumps(
            value, sort_keys=True, separators=(",", ":"), ensure_ascii=False
        ).encode()
    ).hexdigest()


class Corpus:
    def __init__(self):
        self.data = json.loads(
            (DATA_DIR / "curated_corpus.json").read_text(encoding="utf-8")
        )
        self.version = self.data["version"]
        self.sources = {
            s["id"]: EvidenceRecord.model_validate(s) for s in self.data["sources"]
        }
        self.relations = {
            r["id"]: r
            for r in self.data["relations"]
            if all(self.sources[s].version != "pending-pin" for s in r["evidence_ids"])
        }
        self.names = set(self.data["known_names"])
        self.aliases = self.data["aliases"]

    def normalize_local(self, name: str) -> tuple[str, bool]:
        key = " ".join(name.lower().replace("\u2019", "'").split())
        key = self.aliases.get(key, key)
        return key, key in self.names

    def lookup(self, names: list[str]) -> list[dict]:
        pairs = {frozenset(pair) for pair in combinations(dict.fromkeys(names), 2)}
        return [
            r.copy() for r in self.relations.values() if frozenset(r["drugs"]) in pairs
        ]

    def evidence_for(self, relations: list[dict], extra_ids=()) -> list[EvidenceRecord]:
        ids = set(extra_ids) | {s for r in relations for s in r["evidence_ids"]}
        return [self.sources[s] for s in sorted(ids) if s in self.sources]


corpus = Corpus()
