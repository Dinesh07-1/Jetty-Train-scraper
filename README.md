# Data Scraping & Trust Scoring Pipeline

A multi-source content scraping pipeline with an automated trust scoring system for evaluating the reliability of scraped content.

---

## Project Structure

```
project/
├── main.py                        # Master pipeline runner
├── scraper/
│   ├── blog_scraper.py            # Blog / article scraper
│   ├── youtube_scraper.py         # YouTube video + transcript scraper
│   └── pubmed_scraper.py          # PubMed article scraper (NCBI E-utilities)
├── scoring/
│   └── trust_score.py             # Trust Score algorithm
├── utils/
│   ├── tagging.py                 # Automatic topic tagging
│   └── chunking.py                # Content chunking
└── output/
    ├── scraped_data.json          # Combined output (all 6 sources)
    └── scraped_data/
        ├── blogs.json             # 3 blog articles
        ├── youtube.json           # 2 YouTube videos
        └── pubmed.json            # 1 PubMed article
```

---

## Tools & Libraries

| Library | Purpose |
|---|---|
| `requests` | HTTP client for fetching web pages and APIs |
| `beautifulsoup4` | HTML parsing and DOM traversal |
| `lxml` | Fast HTML/XML parser backend for BeautifulSoup |
| `langdetect` | Automatic language detection from text |
| `youtube-transcript-api` | Fetch YouTube video transcripts |
| Python standard library (`re`, `json`, `math`, `datetime`) | Regex, JSON I/O, scoring math, date handling |

---

## How to Run

### 1. Install dependencies

```bash
pip install requests beautifulsoup4 lxml langdetect youtube-transcript-api
```

### 2. Run the full pipeline

```bash
cd project/
python main.py
```

This will scrape all 6 sources (3 blogs, 2 YouTube, 1 PubMed) and write:
- `output/scraped_data/blogs.json`
- `output/scraped_data/youtube.json`
- `output/scraped_data/pubmed.json`
- `output/scraped_data.json` (combined)

### 3. Run individual scrapers

```bash
# From project/ directory:
python -c "
from scraper.blog_scraper import scrape_blog
import json
result = scrape_blog('https://example.com/article')
print(json.dumps(result, indent=2))
"
```

---

## Scraping Approach

### Blogs
1. HTTP GET via `requests` with a descriptive User-Agent.
2. BeautifulSoup parses the response with the `lxml` backend.
3. Author extracted in priority order: JSON-LD structured data → `<meta name="author">` → CSS selectors (`.byline`, `[itemprop="author"]`, etc.).
4. Publish date extracted from JSON-LD, `<meta property="article:published_time">`, or `<time>` elements.
5. Navigation, ads, scripts, and footers are stripped before extracting article body text.

### YouTube
1. oEmbed API (`youtube.com/oembed`) retrieves title and channel name without needing an API key.
2. The video watch page is fetched and regex-matched against embedded `ytInitialData` JSON to extract the description and publish date.
3. `youtube-transcript-api` fetches the auto-generated or human-submitted transcript.
4. Description + transcript are concatenated as the full content for tagging and chunking.

### PubMed
1. PMID is extracted from the URL.
2. NCBI ESummary API (`eutils.ncbi.nlm.nih.gov/entrez/eutils/esummary.fcgi`) returns structured metadata (title, authors, journal, volume, date) in JSON.
3. NCBI EFetch API returns the plain-text abstract.
4. A 400 ms delay is added between requests to respect NCBI's rate limits.

---

## Trust Score Design

```
Trust Score = w1·author_credibility
            + w2·citation_count
            + w3·domain_authority
            + w4·recency
            + w5·medical_disclaimer_presence
```

**Weights:** author=0.20, citations=0.15, domain=0.25, recency=0.20, disclaimer=0.20

After the weighted sum, an **abuse-prevention pass** applies penalty multipliers for keyword stuffing, suspicious author patterns, high link density, and stub articles.

See `scoring/trust_score.py` for the full algorithm, edge case handling, and abuse prevention logic.

---

## Output Schema

Each record follows this JSON schema:

```json
{
  "source_url": "https://...",
  "source_type": "blog | youtube | pubmed",
  "title": "...",
  "author": "...",
  "published_date": "YYYY-MM-DD",
  "language": "en",
  "region": "Unknown",
  "topic_tags": ["AI", "machine learning", "..."],
  "trust_score": 0.74,
  "trust_label": "High | Medium | Low | Very Low",
  "trust_explanation": "Human-readable breakdown",
  "trust_sub_scores": { "author_credibility": 0.5, "..." : "..." },
  "content_chunks": ["Paragraph 1...", "Paragraph 2...", "..."],
  "scraped_at": "2024-12-01T09:14:22Z"
}
```

---

## Limitations

- **JavaScript-heavy sites**: `requests` cannot execute JavaScript; some modern blog platforms (e.g. Medium behind a paywall) may not yield full content. Playwright or Selenium would be needed for full JS rendering.
- **YouTube transcripts**: Some videos disable transcripts or only provide auto-generated captions with lower accuracy.
- **YouTube metadata**: Without an official YouTube Data API key, metadata is scraped from the watch page, which can break if Google changes the page structure.
- **PubMed citation counts**: The NCBI ESummary API does not include citation counts. An additional call to iCite (`icite.od.nih.gov`) or a third-party bibliometric source would be needed.
- **Language detection**: `langdetect` accuracy drops for very short texts (< 100 characters).
- **Domain authority**: A real implementation would query the Moz or Majestic API for DA/PA scores. This project uses a curated domain allowlist as a proxy.
- **Rate limits**: The pipeline adds polite delays for PubMed. For large-scale scraping, a rotating proxy and exponential backoff would be advisable.
