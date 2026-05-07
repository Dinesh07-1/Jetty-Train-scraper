"""
utils/tagging.py
Automatic topic tagging using keyword frequency and a predefined taxonomy.
"""

import re
from collections import Counter
from typing import List

# Domain taxonomy: topic -> keywords
TOPIC_TAXONOMY = {
    "AI": ["artificial intelligence", "ai", "neural network", "deep learning", "llm",
           "large language model", "generative", "gpt", "transformer"],
    "machine learning": ["machine learning", "ml", "supervised", "unsupervised",
                         "classification", "regression", "random forest", "xgboost",
                         "scikit", "training data", "model"],
    "healthcare": ["healthcare", "health care", "medical", "clinical", "patient",
                   "hospital", "disease", "treatment", "therapy", "diagnosis",
                   "physician", "doctor", "medicine"],
    "data science": ["data science", "data analysis", "analytics", "visualization",
                     "pandas", "numpy", "statistics", "dataset", "pipeline"],
    "data scraping": ["scraping", "web scraper", "crawler", "beautifulsoup",
                      "selenium", "playwright", "extraction", "parsing", "requests"],
    "NLP": ["natural language processing", "nlp", "text mining", "sentiment",
            "tokenization", "bert", "embedding", "language model"],
    "cybersecurity": ["cybersecurity", "security", "privacy", "encryption",
                      "vulnerability", "threat", "malware", "phishing"],
    "research": ["study", "research", "experiment", "findings", "methodology",
                 "hypothesis", "peer-reviewed", "journal", "publication", "abstract"],
    "technology": ["technology", "software", "programming", "developer", "api",
                   "cloud", "infrastructure", "open source"],
    "biology": ["biology", "genomics", "protein", "cell", "molecular", "gene",
                "dna", "rna", "organism"],
    "mental health": ["mental health", "anxiety", "depression", "cognitive",
                      "psychology", "wellbeing", "stress", "therapy"],
    "nutrition": ["nutrition", "diet", "food", "vitamin", "mineral", "obesity",
                  "calorie", "eating"],
    "ethics": ["ethics", "bias", "fairness", "accountability", "transparency",
               "responsible ai", "algorithmic"],
    "education": ["education", "learning", "teaching", "student", "school",
                  "university", "curriculum", "training"],
    "environment": ["climate", "environment", "sustainability", "carbon",
                    "renewable", "ecology", "pollution"],
}


def extract_tags(text: str, max_tags: int = 6) -> List[str]:
    """
    Return a ranked list of topic tags for the given text.
    Works purely on keyword matching — no external API needed.
    """
    if not text:
        return []

    lower = text.lower()
    # Normalise whitespace so multi-word phrases match
    lower = re.sub(r"\s+", " ", lower)

    scores: Counter = Counter()
    for topic, keywords in TOPIC_TAXONOMY.items():
        for kw in keywords:
            count = lower.count(kw)
            if count:
                # Weight by keyword specificity (longer keyword = more specific)
                scores[topic] += count * (1 + len(kw.split()) * 0.5)

    if not scores:
        # Fallback: extract capitalised nouns / frequent words
        words = re.findall(r"\b[A-Z][a-z]{3,}\b", text)
        freq = Counter(words)
        return [w for w, _ in freq.most_common(max_tags)]

    return [topic for topic, _ in scores.most_common(max_tags)]
