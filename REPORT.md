# Short Report: Data Scraping & Trust Scoring System

---

## 1. Scraping Strategy

The pipeline targets three distinct content platforms, each requiring a different extraction approach.

**Blog posts** are scraped with `requests` + `BeautifulSoup`. Author and publish date are extracted via a four-tier fallback cascade: (1) JSON-LD structured data embedded in `<script type="application/ld+json">` tags — the most reliable source on modern sites; (2) OpenGraph/Dublin Core `<meta>` tags; (3) semantic HTML attributes like `itemprop="author"` or `rel="author"`; (4) CSS class heuristics (`.byline`, `.post-author`, `.entry-content`). Boilerplate elements (nav, footer, ads, scripts) are stripped before extracting the article body using a priority-ordered selector chain (`article > main > [role="main"] > .post-content`).

**YouTube videos** are scraped without an API key using two sources: the official oEmbed endpoint for title and channel name, and the video watch page for the description and publish date (extracted from the embedded `ytInitialData` JSON blob using regex). Transcripts are fetched via the `youtube-transcript-api` library, which retrieves both human-submitted and auto-generated captions. The full content field is the concatenation of description and transcript.

**PubMed articles** are extracted using the NCBI E-utilities REST API — a free, structured interface that requires no API key for low-volume use. ESummary returns a JSON object with title, author list, journal, and publication date. EFetch returns the plain-text abstract. Requests are spaced 400 ms apart to stay within NCBI's rate limit of 3 requests per second.

---

## 2. Topic Tagging Method

Topic tagging uses a **keyword-frequency taxonomy approach** with no external API dependency.

A hand-curated taxonomy maps 15 topic labels (AI, machine learning, healthcare, NLP, cybersecurity, etc.) to a list of representative keywords per topic. For a given piece of content, each keyword is searched using `str.count()` on the lowercased text. A topic score is computed as:

```
topic_score = Σ (occurrence_count × (1 + word_count_of_keyword × 0.5))
```

The multiplier rewards multi-word phrases (e.g. "large language model" scores higher per hit than "ai") because specificity implies a stronger topical signal. Topics are ranked by score and the top-N are returned as tags.

For texts where no taxonomy keyword matches, a fallback extracts capitalised nouns and returns the most frequent ones.

---

## 3. Trust Score Algorithm

The trust score is a weighted linear combination of five dimensions, passed through an abuse-prevention post-processor.

| Dimension | Weight | Scoring Method |
|---|---|---|
| Author Credibility | 0.20 | Checked against a set of known credible organisations (NIH, WHO, IEEE, etc.). Unknown = 0.2, plain name = 0.5, credible org = 1.0. Multiple authors averaged. |
| Citation Count | 0.15 | Logarithmic curve: `log10(n+1) / log10(1001)`. Zero citations = 0.1; 1000+ citations ≈ 1.0. None available = 0.3. |
| Domain Authority | 0.25 | Rule-based: .gov = 0.95, .edu = 0.85, known high-authority domains (pubmed, nature, nejm) = 1.0, YouTube = 0.55, generic .com = 0.4. |
| Recency | 0.20 | Exponential decay with a 2-year half-life: `exp(−0.693 × age_days / 730)`. Floors at 0.05. Unknown date = 0.3. |
| Medical Disclaimer | 0.20 | Only penalises health-related content without a disclaimer (score = 0.3). Non-health content and PubMed articles receive 1.0. |

The final score is then multiplied by penalty factors from the abuse-prevention module before being clamped to [0, 1].

**Score labels:** High ≥ 0.75 · Medium ≥ 0.50 · Low ≥ 0.25 · Very Low < 0.25

---

## 4. Edge Case Handling

| Scenario | Handling |
|---|---|
| **Missing author** | Default credibility = 0.2 (mild penalty, not zero — absence of a byline is common in legitimate institutional publishing). |
| **Missing publish date** | Recency score = 0.3 (neutral-penalty). The record is flagged for downstream review. |
| **Transcript unavailable** | `has_transcript: false` is set; content falls back to description only. Chunking works on whatever text is present. |
| **Multiple authors** | Each name is scored individually and the average is taken. |
| **Non-English content** | `langdetect` auto-detects the language and records it in the `language` field. Tagging still runs (English keywords may match zero times, returning fewer tags). |
| **Very long articles** | The chunker splits on paragraph → sentence boundaries with a configurable `chunk_size` (default 500 words) and 50-word overlap to preserve context. |
| **Short content (< 80 words)** | Abuse module applies a 0.75 penalty multiplier and sets `very_short_content` flag. |

---

## 5. Abuse Prevention Logic

Three categories of manipulation are addressed:

**Fake / suspicious authors.** Author names matching the pattern `[a-z]{3-8}\d{3+}` (e.g. `user123`) or generic handles like `admin` or `webmaster` are penalised with a 0.6–0.7 multiplier. A future enhancement would cross-check names against ORCID or a known-author graph.

**SEO spam / keyword stuffing.** If any single word appears in more than 5% of the total word count, keyword stuffing is flagged and a 0.7 multiplier is applied. High link density (more than 2 URLs per 100 words) is also penalised at 0.8×, as it is a common signal of affiliate or doorway pages.

**Misleading medical content.** If the body of a non-PubMed source contains health-related keywords (disease, treatment, drug, therapy, etc.) but lacks a medical disclaimer, the disclaimer sub-score is set to 0.3 rather than 1.0, substantially lowering the overall score. This ensures that health claims without professional guidance do not achieve high trust ratings.

**Outdated information.** The exponential decay function with a 2-year half-life is aggressive: a 5-year-old article scores only ~0.17 on recency, which limits the ceiling of the overall score even if all other dimensions are strong.
