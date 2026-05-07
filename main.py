"""
main.py  –  Master pipeline runner
Run from ANY directory:  python main.py  OR  python project/main.py
"""

import sys
import json
from pathlib import Path

# Make sure the project root is on sys.path regardless of where the script
# is launched from (fixes the ModuleNotFoundError on Windows too).
ROOT = Path(__file__).resolve().parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from scraper.blog_scraper    import scrape_multiple_blogs
from scraper.youtube_scraper import scrape_multiple_youtube
from scraper.pubmed_scraper  import scrape_multiple_pubmed

# ── Source URLs ───────────────────────────────────────────────────────────────
BLOG_URLS = [
    "https://realpython.com/python-web-scraping-practical-introduction/",
    "https://www.dataquest.io/blog/web-scraping-tutorial-python/",
    "https://towardsdatascience.com/web-scraping-basics-with-python-beautifulsoup-requests-d1eeceee2b6c",
]
YOUTUBE_URLS = [
    "https://www.youtube.com/watch?v=XcgH1KW4lDI",
    "https://www.youtube.com/watch?v=ng2o98k983k",
]
PUBMED_URLS = [
    "https://pubmed.ncbi.nlm.nih.gov/37612456/",
]

OUTPUT_DIR = ROOT / "output" / "scraped_data"
OUTPUT_DIR.mkdir(parents=True, exist_ok=True)


def _save(data: list, path: Path) -> None:
    with open(path, "w", encoding="utf-8") as f:
        json.dump(data, f, indent=2, ensure_ascii=False)
    print(f"    Saved → {path}")


def run_pipeline() -> None:
    print("=" * 60)
    print("  Data Scraping & Trust Scoring Pipeline")
    print("=" * 60)

    all_records: list = []

    # 1. Blogs
    print("\n[1/3] Scraping blog posts …")
    blogs = scrape_multiple_blogs(BLOG_URLS)
    _save(blogs, OUTPUT_DIR / "blogs.json")
    all_records.extend(blogs)

    # 2. YouTube
    print("\n[2/3] Scraping YouTube videos …")
    videos = scrape_multiple_youtube(YOUTUBE_URLS)
    _save(videos, OUTPUT_DIR / "youtube.json")
    all_records.extend(videos)

    # 3. PubMed
    print("\n[3/3] Scraping PubMed article …")
    papers = scrape_multiple_pubmed(PUBMED_URLS)
    _save(papers, OUTPUT_DIR / "pubmed.json")
    all_records.extend(papers)

    # Combined single file
    combined_path = ROOT / "output" / "scraped_data.json"
    _save(all_records, combined_path)

    print("\n" + "=" * 60)
    print(f"  Pipeline complete — {len(all_records)} records scraped.")
    print(f"  Combined output  → {combined_path}")
    print("=" * 60)

    # Trust score summary
    print("\n  Trust Score Summary")
    print("  " + "-" * 55)
    for rec in all_records:
        url   = rec.get("source_url", "")[:52]
        score = rec.get("trust_score", 0)
        label = rec.get("trust_label", "?")
        src   = rec.get("source_type", "?")
        score_str = f"{score:.4f}" if isinstance(score, float) else str(score)
        print(f"  [{src:7s}]  {score_str}  ({label:9s})  {url}")


if __name__ == "__main__":
    run_pipeline()
