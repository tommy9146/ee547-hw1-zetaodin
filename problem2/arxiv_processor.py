#!/usr/bin/env python3
import sys
import os
import json
import re
import time
import logging
from datetime import datetime, timezone
from urllib import request, parse
import xml.etree.ElementTree as ET
from collections import Counter, defaultdict

# ---------------- Config ----------------
ARXIV_API_TMPL = "http://export.arxiv.org/api/query?search_query={query}&max_results={max_results}"
MAX_RESULTS = 5                  # per query; change if needed
REQUEST_TIMEOUT = 10             # seconds
RETRIES = 3
RETRY_DELAY = 6                  # seconds between retries
BETWEEN_QUERIES_SLEEP = 3        # seconds
USER_AGENT = "EE547-HW1/1.0 (mailto:your-email@usc.edu)"

# Tokenizer: letters / digits / hyphen (to capture "state-of-the-art", "ResNet50")
TOKEN_RE = re.compile(r"[A-Za-z0-9-]+")
# Sentence splitter: on . ! ?
SENT_SPLIT_RE = re.compile(r"[.!?]+")
# ----------------------------------------


def utc_now_iso() -> str:
    """Return current UTC timestamp in ISO-8601 ending with 'Z'."""
    return datetime.now(timezone.utc).isoformat().replace("+00:00", "Z")


def log_line(msg: str) -> None:
    """Write a single log line with required prefix [ISO-8601 UTC]."""
    logging.info(f"[{utc_now_iso()}] {msg}")


def fetch_arxiv_feed(query: str) -> bytes | None:
    """Fetch Atom XML for a query with retries and polite UA."""
    q = parse.quote_plus(query)
    url = ARXIV_API_TMPL.format(query=q, max_results=MAX_RESULTS)

    for attempt in range(1, RETRIES + 1):
        try:
            req = request.Request(url, headers={"User-Agent": USER_AGENT}, method="GET")
            with request.urlopen(req, timeout=REQUEST_TIMEOUT) as resp:
                if resp.status != 200:
                    raise RuntimeError(f"HTTP {resp.status}")
                return resp.read()
        except Exception as e:
            log_line(f"Fetch failed (attempt {attempt}) for query '{query}': {e}")
            time.sleep(RETRY_DELAY)
    return None


def parse_feed(xml_bytes: bytes) -> list[dict]:
    """Parse Atom XML into a list of entry dicts with required fields."""
    papers: list[dict] = []
    try:
        root = ET.fromstring(xml_bytes)
    except Exception as e:
        log_line(f"XML parse error: {e}")
        return papers

    ns = {"atom": "http://www.w3.org/2005/Atom"}
    for entry in root.findall("atom:entry", ns):
        # Fields per spec
        arxiv_id = _text(entry.find("atom:id", ns))
        title = _text(entry.find("atom:title", ns)).strip()
        abstract = _text(entry.find("atom:summary", ns)).strip()
        published = _text(entry.find("atom:published", ns)) or utc_now_iso()
        updated = _text(entry.find("atom:updated", ns)) or published

        authors = []
        for a in entry.findall("atom:author", ns):
            name = _text(a.find("atom:name", ns))
            if name:
                authors.append(name)

        categories = []
        for c in entry.findall("atom:category", ns):
            term = c.attrib.get("term")
            if term:
                categories.append(term)

        papers.append({
            "arxiv_id": arxiv_id,
            "title": title,
            "authors": authors,
            "abstract": abstract,
            "categories": categories,
            "published": published,
            "updated": updated,
        })
    return papers


def _text(el) -> str:
    return "" if el is None or el.text is None else el.text


# ---------- Per-abstract stats (for papers.json) ----------
def abstract_stats(abstract: str) -> dict:
    tokens = TOKEN_RE.findall(abstract)
    total_words = len(tokens)
    unique_words = len(set(t.lower() for t in tokens))
    sentences = [s.strip() for s in SENT_SPLIT_RE.split(abstract) if s.strip()]
    total_sentences = len(sentences)
    avg_words_per_sentence = (total_words / total_sentences) if total_sentences else 0.0
    avg_word_length = (sum(len(t) for t in tokens) / total_words) if total_words else 0.0
    return {
        "total_words": total_words,
        "unique_words": unique_words,
        "total_sentences": total_sentences,
        "avg_words_per_sentence": avg_words_per_sentence,
        "avg_word_length": avg_word_length
    }


# ---------- Corpus-level stats (for corpus_analysis.json) ----------
def corpus_aggregate(papers: list[dict], query_string: str) -> dict:
    processing_timestamp = utc_now_iso()
    papers_processed = len(papers)

    # For corpus_stats
    abstract_word_counts: list[int] = []
    all_tokens: list[str] = []

    # For top_50_words with document counts
    freq_counter: Counter = Counter()
    doc_presence: defaultdict[str, int] = defaultdict(int)

    # Technical terms & categories
    uppercase_counter: Counter = Counter()
    numeric_counter: Counter = Counter()
    hyphen_counter: Counter = Counter()
    category_counter: Counter = Counter()

    for p in papers:
        abstract = p.get("abstract", "") or ""
        # tokens and sentences
        tokens = TOKEN_RE.findall(abstract)
        all_tokens.extend(tokens)

        # corpus_stats (abstract lengths)
        abstract_word_counts.append(len(tokens))

        # top words frequency and doc presence
        if tokens:
            seen_in_doc: set[str] = set()
            for t in tokens:
                lw = t.lower()
                freq_counter[lw] += 1
                seen_in_doc.add(lw)
            for lw in seen_in_doc:
                doc_presence[lw] += 1

        # technical terms
        for t in tokens:
            if any(c.isupper() for c in t):
                uppercase_counter[t] += 1
            if any(c.isdigit() for c in t):
                numeric_counter[t] += 1
            if "-" in t and len(t) > 1:
                hyphen_counter[t] += 1

        # categories
        for c in p.get("categories", []) or []:
            category_counter[c] += 1

    total_abstracts = len(abstract_word_counts)
    total_words = len(all_tokens)
    unique_words_global = len(set(t.lower() for t in all_tokens))
    avg_abstract_length = (sum(abstract_word_counts) / total_abstracts) if total_abstracts else 0.0
    longest_abstract_words = max(abstract_word_counts) if abstract_word_counts else 0
    shortest_abstract_words = min(abstract_word_counts) if abstract_word_counts else 0

    # Build top_50_words with documents counts
    top_items = freq_counter.most_common(50)
    top_50_words = [
        {"word": w, "frequency": f, "documents": doc_presence.get(w, 0)}
        for w, f in top_items
    ]

    # technical_terms lists (unique terms, sorted by frequency desc; capped for size)
    def uniq_sorted(counter: Counter, cap: int = 200):
        return [w for w, _ in counter.most_common(cap)]

    technical_terms = {
        "uppercase_terms": uniq_sorted(uppercase_counter),
        "numeric_terms": uniq_sorted(numeric_counter),
        "hyphenated_terms": uniq_sorted(hyphen_counter),
    }

    category_distribution = dict(sorted(category_counter.items(), key=lambda kv: (-kv[1], kv[0])))

    return {
        "query": query_string,
        "papers_processed": papers_processed,
        "processing_timestamp": processing_timestamp,
        "corpus_stats": {
            "total_abstracts": total_abstracts,
            "total_words": total_words,
            "unique_words_global": unique_words_global,
            "avg_abstract_length": avg_abstract_length,
            "longest_abstract_words": longest_abstract_words,
            "shortest_abstract_words": shortest_abstract_words
        },
        "top_50_words": top_50_words,
        "technical_terms": technical_terms,
        "category_distribution": category_distribution
    }


def main() -> None:
    if len(sys.argv) != 3:
        print("Usage: python arxiv_processor.py <query_file> <output_dir>", file=sys.stderr)
        sys.exit(2)

    query_file, out_dir = sys.argv[1], sys.argv[2]
    if not os.path.isfile(query_file):
        print(f"Error: Input file {query_file} does not exist", file=sys.stderr)
        sys.exit(1)

    os.makedirs(out_dir, exist_ok=True)
    papers_path = os.path.join(out_dir, "papers.json")
    corpus_path = os.path.join(out_dir, "corpus_analysis.json")
    log_path = os.path.join(out_dir, "processing.log")

    logging.basicConfig(filename=log_path, level=logging.INFO)

    with open(query_file, "r", encoding="utf-8") as f:
        queries = [ln.strip() for ln in f if ln.strip()]

    # Join queries into a single string (spec expects a string for "query")
    query_string = " | ".join(queries)

    all_papers: list[dict] = []
    t0 = time.perf_counter()

    for idx, q in enumerate(queries, start=1):
        if idx > 1:
            time.sleep(BETWEEN_QUERIES_SLEEP)

        log_line(f"Starting ArXiv query: {q}")
        xml_bytes = fetch_arxiv_feed(q)
        if xml_bytes is None:
            log_line(f"Fetched 0 results from ArXiv API")
            continue

        # Parse entries
        parsed = parse_feed(xml_bytes)
        log_line(f"Fetched {len(parsed)} results from ArXiv API")

        # Per-paper logging and per-abstract stats
        for p in parsed:
            log_line(f"Processing paper: {p.get('arxiv_id', '')}")
            p["abstract_stats"] = abstract_stats(p.get("abstract", "") or "")

        all_papers.extend(parsed)

    # Write papers.json (spec structure)
    with open(papers_path, "w", encoding="utf-8") as f:
        json.dump(all_papers, f, indent=2)

    # Write corpus_analysis.json (spec structure)
    corpus = corpus_aggregate(all_papers, query_string=query_string)
    with open(corpus_path, "w", encoding="utf-8") as f:
        json.dump(corpus, f, indent=2)

    elapsed = time.perf_counter() - t0
    log_line(f"Completed processing: {len(all_papers)} papers in {elapsed:.2f} seconds")


if __name__ == "__main__":
    main()