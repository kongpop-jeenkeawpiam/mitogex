from __future__ import annotations

import threading
import time
from typing import Any

import httpx
from fastapi import HTTPException, status

from app.core.config import Settings

CACHE_TTL_SECONDS = 24 * 60 * 60

# Curated landmark mtDNA papers for fast offline fallback on demo/clinical variants
CURATED_FALLBACK_PMIDS: dict[str, dict[str, Any]] = {
    "2102678": {
        "title": "A mutation in the tRNA(Leu)(UUR) gene associated with the MELAS subgroup of mitochondrial encephalomyopathies",
        "authors": ["Goto Y", "Nonaka I", "Horai S"],
        "journal": "Nature",
        "pubdate": "1990 Dec 13",
    },
    "2111600": {
        "title": "Myoclonic epilepsy and ragged-red fiber disease (MERRF) is associated with a mitochondrial DNA tRNA(Lys) mutation",
        "authors": ["Shoffner JM", "Lott MT", "Lezza AM", "Seibel P", "Ballinger SW", "Wallace DC"],
        "journal": "Cell",
        "pubdate": "1990 Jun 1",
    },
    "3194737": {
        "title": "Mitochondrial DNA mutation associated with Leber's hereditary optic neuropathy",
        "authors": ["Wallace DC", "Singh G", "Lott MT", "Hodge JA", "Schurr TG", "Lezza AM"],
        "journal": "Science",
        "pubdate": "1988 Dec 9",
    },
    "1676239": {
        "title": "Leber hereditary optic neuropathy: identification of the same mitochondrial ND1 mutation in six pedigrees",
        "authors": ["Huoponen K", "Vilkki J", "Aula P", "Nikoskelainen EK", "Savontaus ML"],
        "journal": "Am J Hum Genet",
        "pubdate": "1991 Jun",
    },
}


class PubMedService:
    def __init__(self) -> None:
        self._lock = threading.Lock()
        self._cache: dict[str, tuple[float, dict[str, Any]]] = {}

    def _get_cached(self, pmid: str) -> dict[str, Any] | None:
        now = time.monotonic()
        with self._lock:
            entry = self._cache.get(pmid)
            if entry and entry[0] > now:
                return dict(entry[1])
            if entry:
                self._cache.pop(pmid, None)
        return None

    def _set_cached(self, pmid: str, data: dict[str, Any]) -> None:
        with self._lock:
            self._cache[pmid] = (time.monotonic() + CACHE_TTL_SECONDS, dict(data))

    def clear_cache(self) -> None:
        with self._lock:
            self._cache.clear()

    async def lookup_pmid(self, pmid: str, settings: Settings) -> dict[str, Any]:
        cleaned = pmid.strip()
        if not cleaned.isdigit() or not (1 <= len(cleaned) <= 12):
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="PMID must be a numeric PubMed identifier.",
            )

        cached = self._get_cached(cleaned)
        if cached is not None:
            return cached

        pubmed_url = f"https://pubmed.ncbi.nlm.nih.gov/{cleaned}/"
        api_url = (
            "https://eutils.ncbi.nlm.nih.gov/entrez/eutils/esummary.fcgi"
            f"?db=pubmed&id={cleaned}&retmode=json"
        )

        try:
            async with httpx.AsyncClient(timeout=settings.pubmed_timeout_seconds) as client:
                response = await client.get(api_url)
                response.raise_for_status()
                body = response.json()
            record = body.get("result", {}).get(cleaned)
            if isinstance(record, dict) and record.get("title"):
                authors = [
                    a.get("name", "")
                    for a in record.get("authors", [])
                    if isinstance(a, dict) and a.get("name")
                ]
                result = {
                    "pmid": cleaned,
                    "title": str(record.get("title", "")).strip(),
                    "authors": authors,
                    "journal": str(record.get("fulljournalname") or record.get("source") or ""),
                    "pubdate": str(record.get("pubdate") or ""),
                    "url": pubmed_url,
                    "source": "ncbi",
                }
                self._set_cached(cleaned, result)
                return result
        except Exception:
            pass

        curated = CURATED_FALLBACK_PMIDS.get(cleaned)
        if curated:
            result = {
                "pmid": cleaned,
                "title": curated["title"],
                "authors": list(curated["authors"]),
                "journal": curated["journal"],
                "pubdate": curated["pubdate"],
                "url": pubmed_url,
                "source": "curated_fallback",
            }
            self._set_cached(cleaned, result)
            return result

        return {
            "pmid": cleaned,
            "title": f"PubMed Record PMID:{cleaned} (live NCBI metadata unavailable offline)",
            "authors": [],
            "journal": "NCBI PubMed",
            "pubdate": "",
            "url": pubmed_url,
            "source": "offline_fallback",
        }


pubmed_service = PubMedService()
