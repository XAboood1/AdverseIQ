"""Local ingredient aliases, with optional RxNorm ingredient normalization."""

import re
import httpx
from app.core.config import get_settings
from app.services.corpus import corpus

RXNAV_BASE = "https://rxnav.nlm.nih.gov/REST"


class DrugLookupService:
    async def load(self):
        return None

    async def normalize_with_status(self, name: str) -> tuple[str, bool]:
        normalized, known = corpus.normalize_local(name)
        if known or not get_settings().rxnav_enabled:
            return normalized, known
        # Queries contain medication names only, never symptom or patient narratives.
        if not re.fullmatch(r"[a-z0-9 .'-]{1,100}", normalized):
            return normalized, False
        try:
            async with httpx.AsyncClient(timeout=4, follow_redirects=False) as client:
                response = await client.get(
                    f"{RXNAV_BASE}/rxcui.json", params={"name": normalized}
                )
                response.raise_for_status()
                ids = response.json().get("idGroup", {}).get("rxnormId", [])
                if ids:
                    response = await client.get(
                        f"{RXNAV_BASE}/rxcui/{ids[0]}/related.json",
                        params={"tty": "IN"},
                    )
                    response.raise_for_status()
                    ingredients = {
                        c["name"].lower()
                        for g in response.json()
                        .get("relatedGroup", {})
                        .get("conceptGroup", [])
                        for c in g.get("conceptProperties", [])
                    }
                    # A combination product is never silently collapsed into one ingredient.
                    if len(ingredients) == 1:
                        return corpus.normalize_local(ingredients.pop())[0], True
        except (httpx.HTTPError, ValueError, KeyError):
            pass
        return normalized, False

    async def normalize(self, name: str) -> str:
        return (await self.normalize_with_status(name))[0]

    def lookup_interaction(self, drug_a: str, drug_b: str):
        return corpus.lookup([drug_a, drug_b])

    def search_drugs(self, query: str, limit=10):
        q = query.lower().strip()
        return [
            {"display": n.title(), "generic": n, "is_herb": n == "st. john's wort"}
            for n in sorted(corpus.names)
            if q and q in n
        ][:limit]


drug_lookup = DrugLookupService()
