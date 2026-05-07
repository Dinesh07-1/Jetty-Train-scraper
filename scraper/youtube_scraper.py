"""
scraper/youtube_scraper.py
Extracts structured metadata + transcript from YouTube videos.
"""

import re
import sys
import json
import requests
from datetime import datetime
from typing import Optional
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from utils.tagging import extract_tags
from utils.chunking import chunk_text
from scoring.trust_score import calculate_trust_score

HEADERS = {"User-Agent": "Mozilla/5.0 (compatible; ResearchBot/1.0)"}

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


def _video_id(url: str) -> Optional[str]:
    m = re.search(r"(?:v=|youtu\.be/|embed/|shorts/)([A-Za-z0-9_-]{11})", url)
    return m.group(1) if m else None


def _fetch_oembed(url: str) -> dict:
    try:
        r = requests.get(
            "https://www.youtube.com/oembed",
            params={"url": url, "format": "json"},
            headers=HEADERS, timeout=10,
        )
        r.raise_for_status()
        return r.json()
    except Exception:
        return {}


def _fetch_page_meta(url: str) -> dict:
    try:
        r = requests.get(url, headers=HEADERS, timeout=15)
        r.raise_for_status()
        html = r.text
        meta = {}
        desc_m = re.search(r'"shortDescription":"(.*?)"(?:,"isCrawlable")', html, re.DOTALL)
        if desc_m:
            meta["description"] = desc_m.group(1).encode("utf-8").decode("unicode_escape")
        date_m = re.search(r'"publishDate":"(\d{4}-\d{2}-\d{2})"', html)
        if date_m:
            meta["published_date"] = date_m.group(1)
        return meta
    except Exception:
        return {}


def _fetch_transcript(video_id: str) -> tuple:
    try:
        from youtube_transcript_api import YouTubeTranscriptApi
        entries = YouTubeTranscriptApi.get_transcript(video_id)
        text = " ".join(e["text"] for e in entries)
        return text, True
    except Exception:
        return "", False


def scrape_youtube(url: str) -> dict:
    video_id = _video_id(url)
    if not video_id:
        return {"source_url": url, "error": "Could not extract video ID"}

    print(f"    Video ID: {video_id}")
    oembed = _fetch_oembed(url)
    page_meta = _fetch_page_meta(url)

    channel_name = oembed.get("author_name", "Unknown Channel")
    title = oembed.get("title", "Unknown Title")
    description = page_meta.get("description", "")
    published_date = page_meta.get("published_date", "Unknown")

    transcript_text, has_transcript = _fetch_transcript(video_id)
    full_content = "\n\n".join(filter(None, [description, transcript_text]))
    language = detect_language(full_content or title)

    topic_tags = extract_tags(f"{title} {full_content}")
    content_chunks = chunk_text(full_content) if full_content else []

    trust_result = calculate_trust_score(
        source_url=url,
        source_type="youtube",
        author=channel_name,
        published_date=published_date,
        content=full_content,
    )

    return {
        "source_url": url,
        "source_type": "youtube",
        "video_id": video_id,
        "title": title,
        "author": channel_name,
        "published_date": published_date,
        "language": language,
        "region": "Unknown",
        "topic_tags": topic_tags,
        "has_transcript": has_transcript,
        "description": description[:500] if description else "",
        "trust_score": trust_result["trust_score"],
        "trust_label": trust_result["trust_label"],
        "trust_explanation": trust_result["explanation"],
        "trust_sub_scores": trust_result["sub_scores"],
        "content_chunks": content_chunks,
        "scraped_at": datetime.utcnow().isoformat() + "Z",
    }


def scrape_multiple_youtube(urls: list) -> list:
    results = []
    for url in urls:
        print(f"  Scraping YouTube: {url}")
        results.append(scrape_youtube(url))
    return results
