"""Pin the DailyMed SPL version/content underlying each reviewed source.

Only predeclared NLM set IDs are fetched. Downloads contain public label text,
never case inputs. Full XML stays in the ignored local evidence cache.
"""

import asyncio
import hashlib
import io
import json
from pathlib import Path
import re
from urllib.parse import parse_qs, urlparse
import xml.etree.ElementTree as ET
import zipfile

import httpx

ROOT = Path(__file__).resolve().parents[1]
NS = {"h": "urn:hl7-org:v3"}


async def main():
    path = ROOT / "app/data/curated_corpus.json"
    data = json.loads(path.read_text(encoding="utf-8"))
    cache = ROOT / ".cache/corpus_sources" / data["version"]
    cache.mkdir(parents=True, exist_ok=True)
    audits = {a["source_id"]: a for a in data["source_audits"]}
    lock = asyncio.Semaphore(3)

    async def pin(source, client):
        if urlparse(source["url"]).hostname != "dailymed.nlm.nih.gov":
            return
        query = {
            k.lower(): v for k, v in parse_qs(urlparse(source["url"]).query).items()
        }
        setid = query.get("setid", [""])[0]
        if not re.fullmatch(r"[a-f0-9-]{36}", setid):
            raise ValueError("Noncanonical DailyMed set ID")
        audit = audits[source["id"]]
        async with lock:
            try:
                xml_path = cache / f"{setid}.xml"
                if not xml_path.exists():
                    response = await client.get(
                        "https://dailymed.nlm.nih.gov/dailymed/downloadzipfile.cfm",
                        params={"setId": setid},
                    )
                    response.raise_for_status()
                    if len(response.content) > 25_000_000:
                        raise ValueError(
                            "Label archive exceeds the bounded download size"
                        )
                    with zipfile.ZipFile(io.BytesIO(response.content)) as archive:
                        content = None
                        for name in archive.namelist():
                            if not name.lower().endswith(".xml"):
                                continue
                            candidate = archive.read(name)
                            root = ET.fromstring(candidate)
                            node = root.find("h:setId", NS)
                            if (
                                node is not None
                                and node.get("root", "").lower() == setid
                            ):
                                content = candidate
                                break
                        if content is None:
                            raise ValueError(
                                "Archive contains no matching SPL document"
                            )
                    xml_path.write_bytes(content)
                content = xml_path.read_bytes()
                root = ET.fromstring(content)
                version = root.find("h:versionNumber", NS).get("value")
                effective = root.find("h:effectiveTime", NS).get("value")
                sha = hashlib.sha256(content).hexdigest()
                audit.update(
                    initial_web_version_note=audit.get(
                        "initial_web_version_note", audit.get("observed_label_version")
                    ),
                    observed_label_version=f"SPL v{version}, effective {effective}",
                    spl_version=version,
                    spl_effective_date=effective,
                    content_sha256=sha,
                    local_xml=str(xml_path.relative_to(ROOT)).replace("\\", "/"),
                    pin_status="xml_snapshot_pinned",
                    pinned_url=f"https://dailymed.nlm.nih.gov/dailymed/lookup.cfm?setid={setid}&version={version}",
                )
                source["url"] = audit["pinned_url"]
                source["version"] = (
                    f"SPL-{setid}-v{version}-{effective}-sha256:{sha[:16]}"
                )
                audit["source_url"] = source["url"]
                # Store text for the audit, not in model prompts or published outputs.
                text = " ".join(root.itertext())
                (cache / f"{setid}.txt").write_text(text, encoding="utf-8")
                print(
                    f"Pinned {source['id']}: SPL v{version}, effective {effective}",
                    flush=True,
                )
            except (
                httpx.HTTPError,
                ValueError,
                zipfile.BadZipFile,
                ET.ParseError,
                AttributeError,
            ) as exc:
                audit.update(
                    pin_status="download_unavailable",
                    pin_failure_type=type(exc).__name__,
                )
                print(
                    f"Source pin unavailable: {source['id']} ({type(exc).__name__}); web-reviewed citation retained",
                    flush=True,
                )

    async with httpx.AsyncClient(timeout=35, follow_redirects=True) as client:
        await asyncio.gather(*(pin(source, client) for source in data["sources"]))
    path.write_text(
        json.dumps(data, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )
    (ROOT / f"app/data/corpus_versions/{data['version']}.json").write_text(
        path.read_text(encoding="utf-8"), encoding="utf-8"
    )
    print(
        f"Pinned {sum(a.get('pin_status') == 'xml_snapshot_pinned' for a in data['source_audits'])} DailyMed source snapshots"
    )


if __name__ == "__main__":
    asyncio.run(main())
