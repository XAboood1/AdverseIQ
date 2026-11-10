"""PubMed XML records keyed by their actual PMID, never record position."""

import hashlib
import json
import re
import uuid
from datetime import datetime, timezone
from pathlib import Path
from defusedxml import ElementTree as ET
from defusedxml.common import DefusedXmlException
import httpx
from app.schemas.analysis import EvidenceRecord

PARSER_VERSION = "pubmed-xml-v2"
CACHE_DIR = Path(__file__).resolve().parents[2] / ".cache" / "pubmed-v2"
BASE = "https://eutils.ncbi.nlm.nih.gov/entrez/eutils"


def make_query(drugs: list[str], max_results=5) -> str:
    terms = [
        re.sub(r"[^a-zA-Z0-9 .'-]", " ", n).strip()[:100]
        for n in sorted(set(drugs))[:2]
    ]
    return (
        " AND ".join(f'"{n}"[Title/Abstract]' for n in terms if n)
        + " AND (interaction OR adverse)"
    )


def parse_pubmed_xml(raw: str, retrieved_at: str) -> list[EvidenceRecord]:
    root = ET.fromstring(raw)
    records = []
    for article in root.findall(".//PubmedArticle"):
        pmid = article.findtext("./MedlineCitation/PMID", "").strip()
        if not pmid.isdigit():
            continue
        title_node = article.find(".//ArticleTitle")
        title = (
            "".join(title_node.itertext()).strip()
            if title_node is not None
            else "Untitled PubMed record"
        )
        parts = []
        for section in article.findall(".//Abstract/AbstractText"):
            label = section.attrib.get("Label", "")
            parts.append(
                (label + ": " if label else "") + "".join(section.itertext()).strip()
            )
        year = (
            article.findtext(".//JournalIssue/PubDate/Year")
            or article.findtext(".//JournalIssue/PubDate/MedlineDate")
            or "Unknown"
        )
        records.append(
            EvidenceRecord(
                id=f"PMID:{pmid}",
                title=title,
                year=year,
                url=f"https://pubmed.ncbi.nlm.nih.gov/{pmid}/",
                source="literature",
                passage="\n".join(parts)[:6000],
                retrieved_at=retrieved_at,
                version=PARSER_VERSION,
                identity_status="retrieved",
            )
        )
    return list({r.id: r for r in records}.values())


class PubMedClient:
    async def retrieve(
        self, drugs: list[str], max_results=5
    ) -> tuple[list[EvidenceRecord], str | None]:
        query = make_query(drugs)
        key = hashlib.sha256(
            f"{PARSER_VERSION}|{max_results}|{query}".encode()
        ).hexdigest()
        path = CACHE_DIR / f"{key}.json"
        if path.exists():
            try:
                cached = json.loads(path.read_text(encoding="utf-8"))
                if (
                    cached["parser_version"] == PARSER_VERSION
                    and cached["query"] == query
                ):
                    return [
                        EvidenceRecord.model_validate(r) for r in cached["records"]
                    ], None
            except (ValueError, KeyError):
                pass
        try:
            async with httpx.AsyncClient(timeout=8) as client:
                found = await client.get(
                    f"{BASE}/esearch.fcgi",
                    params={
                        "db": "pubmed",
                        "term": query,
                        "retmax": max_results,
                        "sort": "relevance",
                        "retmode": "json",
                    },
                )
                found.raise_for_status()
                pmids = [
                    p
                    for p in found.json().get("esearchresult", {}).get("idlist", [])
                    if str(p).isdigit()
                ]
                records = []
                if pmids:
                    fetched = await client.get(
                        f"{BASE}/efetch.fcgi",
                        params={
                            "db": "pubmed",
                            "id": ",".join(pmids),
                            "retmode": "xml",
                        },
                    )
                    fetched.raise_for_status()
                    records = parse_pubmed_xml(
                        fetched.text, datetime.now(timezone.utc).isoformat()
                    )
            CACHE_DIR.mkdir(parents=True, exist_ok=True)
            payload = json.dumps(
                {
                    "parser_version": PARSER_VERSION,
                    "query": query,
                    "records": [r.model_dump() for r in records],
                },
                ensure_ascii=False,
                indent=2,
            )
            # Only public evidence is cached; case narratives are never written.
            temporary = path.with_suffix(f".{uuid.uuid4().hex}.tmp")
            temporary.write_text(payload, encoding="utf-8")
            temporary.replace(path)
            return records, None
        except (
            httpx.HTTPError,
            ValueError,
            ET.ParseError,
            DefusedXmlException,
            OSError,
        ):
            return (
                [],
                "PubMed retrieval unavailable; no literature evidence was fabricated.",
            )

    async def search_and_fetch(self, drugs, symptom_text="", max_results=5):
        records, _ = await self.retrieve(drugs, max_results)
        return [r.model_dump() for r in records]


pubmed_client = PubMedClient()
