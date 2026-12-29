"""
BM25 RETRIEVER FOR THE CLINIC KNOWLEDGE BASE

Loads markdown documents from data/clinic_docs, splits each document
into Passages by Heading and returns the most relevant passages for a query.

"""

from __future__ import annotations

import math 
import re
from pathlib import Path

DOCS_DIR = Path(__file__).parent / "data" / "clinic_docs"

STOPWORDS = set(
    "a an the is are was were do does did what when where who how can could "
    "should would will shall may might i you he she we they it its this that "
    "these those and or but of in on at to for with from by as be been being "
    "have has had my your his her our their me him us them please hello hi "
    "sir madam want need get got know tell".split()
)

def tokens(text: str) -> list[str]:
    text = text.lower()
    words = re.findall(r"[a-z0-9]+", text)
    result = []
    for t in words:
        if t not in STOPWORDS:
            result.append(t)
    return result



# Patient word -> word the clinic documents actually use.
# Patients say "knee pain", the documents say "Orthopaedics".
SYNONYMS = {
    "knee": "orthopaedics",
    "joint": "orthopaedics",
    "bone": "orthopaedics",
    "fracture": "orthopaedics",
    "child": "paediatrics",
    "baby": "paediatrics",
    "kid": "paediatrics",
    "skin": "dermatology",
    "rash": "dermatology",
    "acne": "dermatology",
    "tooth": "dental",
    "teeth": "dental",
    "dentist": "dental",
    "bill": "pricing",
    "cost": "pricing",
    "charges": "pricing",
    "surgery": "ot scheduling",
    "operation": "ot scheduling",
}


def expand_query(query: str) -> str:
    """Expand query with synonyms."""
    words = tokens(query)
    extra = []
    for word in words:
        if word in SYNONYMS:
            extra.append(SYNONYMS[word])
        else:
            continue
    return query + " " + " ".join(extra)


def split_passages(text: str) -> list[str]:
    parts = re.split(r"\n## ", text)
    passages = []
    for part in parts:
        part = part.strip()
        if part:
            passages.append(part if part.startswith("#") else "## " + part)
    return passages or [text]

class Retriever:
    def __init__(self, docs_dir: Path | str = DOCS_DIR):
        self.docs_dir = Path(docs_dir)
        self.passages : list[str] = []
        self._load()
        
    def _load(self):
        for path in sorted(self.docs_dir.glob("*.md")):
            text = path.read_text(encoding = "utf-8")
            title = next(
                (line.lstrip("# ").strip() for line in text.splitlines() if line.startswith("#")),
                path.stem,
            )
            for passage in split_passages(text):
                self.passages.append({
                    "source": path.name,
                    "title": title,
                    "text": passage,
                })
                
    def retrieve(self, query:str , k :int=3) -> list[dict]:
        query_tokens = tokens(expand_query(query))
        if not query_tokens or not self.passages:
            return []
        
        total = len(self.passages)
        print(total)
        doc_freq : dict[str, int] = {}
        passage_tokens: list[list[str]] = []
        
        for passage in self.passages:
            toks = tokens(passage["text"])
            passage_tokens.append(toks)
            for token in set(toks):
                doc_freq[token] = doc_freq.get(token, 0) + 1
                
                
        avg_len = sum(len(toks) for toks in passage_tokens) / max(total, 1)
        scored = []
        
        for passage, toks in zip(self.passages, passage_tokens):
            frequencies : dict[str, int] = {}
            for token in toks:
                frequencies[token] = frequencies.get(token, 0) + 1
                
# -----------------###--------------REPEAT BELOW----------------   
            score = 0.0
            for token in set(query_tokens):
                if token not in frequencies:
                    continue
                idf = math.log(
                    1 + (total - doc_freq.get(token, 0) + 0.5) / (doc_freq.get(token, 0) + 0.5)
                )
                denominator = frequencies[token] + 1.5 * (
                    1 - 0.75 + 0.75 * len(toks) / max(avg_len, 1)
                )
                score += idf * (frequencies[token] * 2.5) / denominator

            scored.append((score, passage))

        scored.sort(key=lambda item: item[0], reverse=True)
        return [
            {
                "source": passage["source"],
                "title": passage["title"],
                "text": passage["text"],
                "score": round(score, 3),
            }
            for score, passage in scored[:k]
            if score > 0
        ]