"""
scoring/trust_score.py
Trust Score Algorithm
=====================
Trust Score = f(author_credibility, citation_count, domain_authority,
                recency, medical_disclaimer_presence)

Final score is in [0, 1].
"""

import re
import math
from datetime import datetime, timezone
from typing import Optional, List
from urllib.parse import urlparse


# ── Known-credible author organisations ─────────────────────────────────────
CREDIBLE_ORGS = {
    "nih", "who", "cdc", "mayo clinic", "harvard", "stanford", "mit",
    "oxford", "cambridge", "nature", "science", "lancet", "bmj",
    "nejm", "ieee", "acm", "arxiv", "pubmed", "ncbi", "springer",
    "elsevier", "wiley", "american medical association", "ama",
}

# ── High-authority domain fragments ─────────────────────────────────────────
HIGH_AUTHORITY_DOMAINS = {
    "nih.gov", "who.int", "cdc.gov", "pubmed.ncbi.nlm.nih.gov",
    "nature.com", "science.org", "thelancet.com", "bmj.com",
    "nejm.org", "ieee.org", "acm.org", "arxiv.org",
    "harvard.edu", "mit.edu", "stanford.edu", "ox.ac.uk",
    "springer.com", "wiley.com", "elsevier.com",
}

# ── Domains known for low-quality / SEO-spam content ────────────────────────
LOW_AUTHORITY_DOMAINS = {
    "buzzfeed.com", "clickbait.com", "healthline-ads.com",
    # Add real offenders as needed
}

# ── Medical disclaimer markers ───────────────────────────────────────────────
DISCLAIMER_PATTERNS = [
    r"consult\s+(a\s+)?(?:doctor|physician|healthcare\s+provider|medical\s+professional)",
    r"not\s+medical\s+advice",
    r"for\s+informational\s+purposes\s+only",
    r"speak\s+with\s+your\s+(?:doctor|physician)",
    r"medical\s+disclaimer",
    r"this\s+(?:article|content|post)\s+is\s+not\s+intended\s+to\s+(?:diagnose|treat|cure)",
]


# ════════════════════════════════════════════════════════════════════════════
# Sub-scorers (each returns a value in [0, 1])
# ════════════════════════════════════════════════════════════════════════════

def score_author_credibility(
    author: Optional[str],
    authors: Optional[List[str]] = None,
) -> float:
    """
    Score author credibility.

    Rules
    -----
    * Unknown / anonymous author → 0.2  (not 0 — absence isn't proof of fraud)
    * Name matches a known credible org → 1.0
    * Multiple authors → average of individual scores
    * Plain name (no org signal) → 0.5  (neutral; no evidence either way)
    """
    if not author and not authors:
        return 0.2  # Missing metadata penalty

    all_authors = authors or [author]
    all_authors = [a for a in all_authors if a]

    if not all_authors:
        return 0.2

    individual_scores = []
    for a in all_authors:
        lower = a.lower()
        if any(org in lower for org in CREDIBLE_ORGS):
            individual_scores.append(1.0)
        elif re.match(r"^[a-z\s\-\.]{5,50}$", lower):
            # Looks like a real human name
            individual_scores.append(0.5)
        elif re.match(r"^[a-z]{3,10}\d{2,4}$", lower):
            # Pattern like "user1234" → suspicious
            individual_scores.append(0.1)
        else:
            individual_scores.append(0.4)

    return sum(individual_scores) / len(individual_scores)


def score_citation_count(citation_count: Optional[int]) -> float:
    """
    Map citation count to [0, 1] using a logarithmic curve.

    0 citations → 0.1  (not 0, because new legit papers start at 0)
    1–4         → ~0.3
    5–19        → ~0.5
    20–99       → ~0.7
    100+        → approaching 1.0
    """
    if citation_count is None:
        return 0.3  # Unknown: give mild benefit of the doubt
    if citation_count < 0:
        return 0.1
    if citation_count == 0:
        return 0.1
    # log10(citation_count + 1) / log10(1001) normalises so 1000 cit ≈ 1.0
    return min(1.0, math.log10(citation_count + 1) / math.log10(1001))


def score_domain_authority(source_url: Optional[str]) -> float:
    """
    Estimate domain authority from URL patterns.

    Returns a value in [0, 1].
    """
    if not source_url:
        return 0.3

    try:
        domain = urlparse(source_url).netloc.lower().lstrip("www.")
    except Exception:
        return 0.3

    # Penalise known low-quality domains
    if any(bad in domain for bad in LOW_AUTHORITY_DOMAINS):
        return 0.1

    # Reward known high-authority domains
    if any(good in domain for good in HIGH_AUTHORITY_DOMAINS):
        return 1.0

    # Government / edu / org TLDs
    if domain.endswith(".gov"):
        return 0.95
    if domain.endswith(".edu"):
        return 0.85
    if domain.endswith(".org"):
        return 0.65

    # YouTube & mainstream social
    if "youtube.com" in domain:
        return 0.55  # Varies widely by channel

    # Generic .com / unknown
    return 0.4


def score_recency(published_date: Optional[str]) -> float:
    """
    Penalise older content using an exponential decay.

    Half-life: ~2 years for general content; score floored at 0.05.
    """
    if not published_date:
        return 0.3  # Unknown date → mild penalty

    # Try several common date formats
    formats = [
        "%Y-%m-%d", "%Y-%m", "%Y",
        "%B %d, %Y", "%b %d, %Y",
        "%d %B %Y", "%d %b %Y",
        "%m/%d/%Y", "%d/%m/%Y",
    ]
    parsed = None
    for fmt in formats:
        try:
            parsed = datetime.strptime(published_date.strip(), fmt)
            break
        except ValueError:
            continue

    if parsed is None:
        # Last-ditch: try to extract a 4-digit year
        m = re.search(r"\b(19|20)\d{2}\b", published_date)
        if m:
            parsed = datetime(int(m.group()), 1, 1)
        else:
            return 0.3

    now = datetime.now()
    age_days = (now - parsed).days
    if age_days < 0:
        age_days = 0

    # Exponential decay: half-life = 730 days (≈2 years)
    half_life = 730
    score = math.exp(-0.693 * age_days / half_life)
    return max(0.05, round(score, 4))


def score_medical_disclaimer(
    content: Optional[str],
    source_type: str = "blog",
) -> float:
    """
    Check for a medical disclaimer in the content.

    Only penalises health/medical content that lacks a disclaimer.
    Returns 1.0 for non-medical sources.
    """
    if source_type == "pubmed":
        # Academic papers implicitly disclaim; no penalty
        return 1.0

    if not content:
        return 0.5

    lower = content.lower()

    # Detect if content is health-related
    health_keywords = [
        "health", "medical", "disease", "treatment", "symptom",
        "drug", "medicine", "therapy", "clinical", "diagnosis",
    ]
    is_health_content = any(kw in lower for kw in health_keywords)

    if not is_health_content:
        return 1.0  # Not medical → no disclaimer required

    has_disclaimer = any(re.search(p, lower) for p in DISCLAIMER_PATTERNS)
    return 1.0 if has_disclaimer else 0.3


# ════════════════════════════════════════════════════════════════════════════
# Abuse-prevention adjustments
# ════════════════════════════════════════════════════════════════════════════

def abuse_prevention_adjustments(
    score: float,
    source_url: Optional[str] = None,
    content: Optional[str] = None,
    author: Optional[str] = None,
) -> tuple[float, list]:
    """
    Apply penalty multipliers for known manipulation patterns.

    Returns (adjusted_score, list_of_flags).
    """
    flags = []
    multiplier = 1.0

    # ── 1. Keyword stuffing / SEO spam ──────────────────────────────────────
    if content:
        words = content.lower().split()
        if len(words) > 50:
            top_word_freq = max(Counter(words).values()) / len(words)
            if top_word_freq > 0.05:
                multiplier *= 0.7
                flags.append("keyword_stuffing_detected")

    # ── 2. Suspicious author name ────────────────────────────────────────────
    if author:
        if re.match(r"^[a-z]{3,8}\d{3,}$", author.lower()):
            multiplier *= 0.6
            flags.append("suspicious_author_pattern")
        if "admin" in author.lower() or "webmaster" in author.lower():
            multiplier *= 0.7
            flags.append("generic_author_name")

    # ── 3. Excessive outbound links (SEO farms) ──────────────────────────────
    if content:
        link_count = len(re.findall(r"https?://", content))
        words_count = max(len(content.split()), 1)
        link_density = link_count / words_count
        if link_density > 0.02:
            multiplier *= 0.8
            flags.append("high_link_density")

    # ── 4. Very short content (stub articles) ────────────────────────────────
    if content and len(content.split()) < 80:
        multiplier *= 0.75
        flags.append("very_short_content")

    adjusted = round(score * multiplier, 4)
    return adjusted, flags


# ════════════════════════════════════════════════════════════════════════════
# Master scorer
# ════════════════════════════════════════════════════════════════════════════

# Weights must sum to 1.0
WEIGHTS = {
    "author_credibility":          0.20,
    "citation_count":              0.15,
    "domain_authority":            0.25,
    "recency":                     0.20,
    "medical_disclaimer_presence": 0.20,
}


def calculate_trust_score(
    source_url: Optional[str] = None,
    source_type: str = "blog",
    author: Optional[str] = None,
    authors: Optional[List[str]] = None,
    published_date: Optional[str] = None,
    citation_count: Optional[int] = None,
    content: Optional[str] = None,
) -> dict:
    """
    Calculate a composite trust score for a content source.

    Returns
    -------
    dict with keys:
        trust_score      – final score in [0, 1]
        sub_scores       – breakdown of each dimension
        flags            – list of abuse-detection flags
        explanation      – human-readable rationale
    """
    # ── Sub-scores ───────────────────────────────────────────────────────────
    sub = {
        "author_credibility":
            score_author_credibility(author, authors),
        "citation_count":
            score_citation_count(citation_count),
        "domain_authority":
            score_domain_authority(source_url),
        "recency":
            score_recency(published_date),
        "medical_disclaimer_presence":
            score_medical_disclaimer(content, source_type),
    }

    # ── Weighted sum ─────────────────────────────────────────────────────────
    raw_score = sum(sub[k] * WEIGHTS[k] for k in WEIGHTS)

    # ── Abuse-prevention pass ─────────────────────────────────────────────────
    final_score, flags = abuse_prevention_adjustments(
        raw_score, source_url, content, author
    )
    final_score = round(max(0.0, min(1.0, final_score)), 4)

    # ── Human-readable label ─────────────────────────────────────────────────
    if final_score >= 0.75:
        label = "High"
    elif final_score >= 0.50:
        label = "Medium"
    elif final_score >= 0.25:
        label = "Low"
    else:
        label = "Very Low"

    explanation = (
        f"Trust: {label} ({final_score:.2f}). "
        f"Author={sub['author_credibility']:.2f}, "
        f"Citations={sub['citation_count']:.2f}, "
        f"Domain={sub['domain_authority']:.2f}, "
        f"Recency={sub['recency']:.2f}, "
        f"Disclaimer={sub['medical_disclaimer_presence']:.2f}."
    )
    if flags:
        explanation += f" Flags: {', '.join(flags)}."

    return {
        "trust_score": final_score,
        "trust_label": label,
        "sub_scores": sub,
        "flags": flags,
        "explanation": explanation,
    }


# ── Allow standalone import of Counter ──────────────────────────────────────
from collections import Counter
