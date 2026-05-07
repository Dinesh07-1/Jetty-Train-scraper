"""
scraper/blog_scraper.py
Scrapes structured content from blog / article URLs.
"""

import re
import sys
import json
import requests
from datetime import datetime
from typing import Optional
from pathlib import Path
from bs4 import BeautifulSoup

# Fix imports for both running directly and as a module
ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from utils.tagging import extract_tags
from utils.chunking import chunk_text
from scoring.trust_score import calculate_trust_score

HEADERS = {
    "User-Agent": (
        "Mozilla/5.0 (compatible; ResearchBot/1.0; "
        "+https://github.com/example/scraper)"
    )
}

try:
    from langdetect import detect as _detect
    def detect_language(text: str) -> str:
        try:
            return _detect(text[:2000])
        except Exception:
            return "en"
except ImportError:
    def detect_language(text: str) -> str:
        return "en"


def _extract_author(soup: BeautifulSoup, url: str) -> str:
    for script in soup.find_all("script", {"type": "application/ld+json"}):
        try:
            data = json.loads(script.string or "{}")
            if isinstance(data, list):
                data = data[0]
            author = data.get("author") or data.get("creator")
            if isinstance(author, dict):
                author = author.get("name")
            if isinstance(author, list):
                author = ", ".join(
                    a.get("name", str(a)) if isinstance(a, dict) else str(a)
                    for a in author
                )
            if author:
                return str(author).strip()
        except Exception:
            pass

    meta = soup.find("meta", attrs={"name": re.compile(r"author", re.I)})
    if meta and meta.get("content"):
        return meta["content"].strip()

    for selector in [
        "[class*='author']", "[rel='author']", "[itemprop='author']",
        ".byline", ".post-author", ".entry-author",
    ]:
        try:
            el = soup.select_one(selector)
            if el and el.get_text(strip=True):
                return el.get_text(strip=True)[:100]
        except Exception:
            pass

    return "Unknown"


def _extract_date(soup: BeautifulSoup) -> str:
    for script in soup.find_all("script", {"type": "application/ld+json"}):
        try:
            data = json.loads(script.string or "{}")
            if isinstance(data, list):
                data = data[0]
            for key in ("datePublished", "dateCreated", "date"):
                val = data.get(key)
                if val:
                    return str(val)[:10]
        except Exception:
            pass

    for attr in [
        {"property": "article:published_time"},
        {"name": "pubdate"},
        {"name": "publish_date"},
        {"itemprop": "datePublished"},
    ]:
        tag = soup.find("meta", attrs=attr)
        if tag and tag.get("content"):
            return tag["content"][:10]

    time_el = soup.find("time")
    if time_el:
        dt = time_el.get("datetime") or time_el.get_text(strip=True)
        if dt:
            return dt[:10]

    return "Unknown"


def _extract_body(soup: BeautifulSoup) -> str:
    for tag in soup(["script", "style", "nav", "footer", "header",
                     "aside", "form", "noscript", "iframe"]):
        tag.decompose()

    for selector in ["article", "main", "[role='main']",
                      ".post-content", ".entry-content", ".article-body",
                      ".content", "#content"]:
        try:
            container = soup.select_one(selector)
            if container:
                return container.get_text(separator="\n", strip=True)
        except Exception:
            pass

    return soup.get_text(separator="\n", strip=True)


def scrape_blog(url: str) -> dict:
    try:
        resp = requests.get(url, headers=HEADERS, timeout=15)
        resp.raise_for_status()
    except Exception as e:
        return {"source_url": url, "error": str(e)}

    soup = BeautifulSoup(resp.text, "lxml")

    title_tag = soup.find("title")
    title = title_tag.get_text(strip=True) if title_tag else "Unknown"

    author = _extract_author(soup, url)
    published_date = _extract_date(soup)
    body = _extract_body(soup)
    language = detect_language(body)

    combined_text = f"{title} {body}"
    topic_tags = extract_tags(combined_text)
    content_chunks = chunk_text(body)

    trust_result = calculate_trust_score(
        source_url=url,
        source_type="blog",
        author=author,
        published_date=published_date,
        content=body,
    )

    return {
        "source_url": url,
        "source_type": "blog",
        "title": title,
        "author": author,
        "published_date": published_date,
        "language": language,
        "region": "Unknown",
        "topic_tags": topic_tags,
        "trust_score": trust_result["trust_score"],
        "trust_label": trust_result["trust_label"],
        "trust_explanation": trust_result["explanation"],
        "trust_sub_scores": trust_result["sub_scores"],
        "content_chunks": content_chunks,
        "scraped_at": datetime.utcnow().isoformat() + "Z",
    }


def scrape_multiple_blogs(urls: list) -> list:
    results = []
    for url in urls:
        print(f"  Scraping blog: {url}")
        result = scrape_blog(url)
        results.append(result)
    return results
