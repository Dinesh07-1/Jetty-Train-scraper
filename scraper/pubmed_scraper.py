"""
scraper/pubmed_scraper.py
Extracts structured article metadata from PubMed using NCBI E-utilities API.
"""

import re
import sys
import json
import time
import requests
from datetime import datetime
from typing import Optional, List
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from utils.tagging import extract_tags
from utils.chunking import chunk_text
from scoring.trust_score import calculate_trust_score

EUTILS_BASE = "https://eutils.ncbi.nlm.nih.gov/entrez/eutils"
HEADERS = {"User-Agent": "ResearchBot/1.0 (mailto:research@example.com)"}


def _pmid_from_url(url: str) -> Optional[str]:
    m = re.search(r"pubmed\.ncbi\.nlm\.nih\.gov/(\d+)", url)
    if m:
        return m.group(1)
    if re.match(r"^\d{5,9}$", url.strip()):
        return url.strip()
    return None


def _fetch_summary(pmid: str) -> dict:
    try:
        r = requests.get(
            f"{EUTILS_BASE}/esummary.fcgi",
            params={"db": "pubmed", "id": pmid, "retmode": "json"},
            headers=HEADERS, timeout=15,
        )
        r.raise_for_status()
        data = r.json()
        return data.get("result", {}).get(pmid, {})
    except Exception as e:
        return {"error": str(e)}


def _fetch_abstract(pmid: str) -> str:
    try:
        r = requests.get(
            f"{EUTILS_BASE}/efetch.fcgi",
            params={"db": "pubmed", "id": pmid, "rettype": "abstract", "retmode": "text"},
            headers=HEADERS, timeout=15,
        )
        r.raise_for_status()
        return r.text.strip()
    except Exception:
        return ""


def _parse_authors(author_list: list) -> List[str]:
    names = []
    for a in author_list:
        name = a.get("name") or a.get("authtype")
        if name and name != "Author":
            names.append(name)
    return names


def scrape_pubmed(url_or_pmid: str) -> dict:
    pmid = _pmid_from_url(url_or_pmid)
    if not pmid:
        return {"source_url": url_or_pmid, "error": "Could not extract PMID"}

    canonical_url = f"https://pubmed.ncbi.nlm.nih.gov/{pmid}/"
    print(f"    PMID: {pmid}")

    summary = _fetch_summary(pmid)
    time.sleep(0.4)
    abstract_text = _fetch_abstract(pmid)

    if "error" in summary:
        return {"source_url": canonical_url, "error": summary["error"]}

    title = summary.get("title", "Unknown")
    authors = _parse_authors(summary.get("authors", []))
    journal = summary.get("source", "Unknown Journal")
    volume = summary.get("volume", "")
    issue = summary.get("issue", "")
    pages = summary.get("pages", "")
    pub_date = summary.get("pubdate", "Unknown")
    doi = summary.get("elocationid", "")

    combined = f"{title} {abstract_text}"
    topic_tags = extract_tags(combined)
    content_chunks = chunk_text(abstract_text)

    trust_result = calculate_trust_score(
        source_url=canonical_url,
        source_type="pubmed",
        author=", ".join(authors) if authors else None,
        authors=authors,
        published_date=pub_date,
        content=abstract_text,
    )

    return {
        "source_url": canonical_url,
        "source_type": "pubmed",
        "pmid": pmid,
        "doi": doi,
        "title": title,
        "author": ", ".join(authors) if authors else "Unknown",
        "authors": authors,
        "journal": journal,
        "volume": volume,
        "issue": issue,
        "pages": pages,
        "published_date": pub_date,
        "language": "en",
        "region": "Unknown",
        "topic_tags": topic_tags,
        "abstract": abstract_text[:1000] if abstract_text else "Not available",
        "trust_score": trust_result["trust_score"],
        "trust_label": trust_result["trust_label"],
        "trust_explanation": trust_result["explanation"],
        "trust_sub_scores": trust_result["sub_scores"],
        "content_chunks": content_chunks,
        "scraped_at": datetime.utcnow().isoformat() + "Z",
    }


def scrape_multiple_pubmed(urls: list) -> list:
    results = []
    for url in urls:
        print(f"  Scraping PubMed: {url}")
        results.append(scrape_pubmed(url))
    return results
