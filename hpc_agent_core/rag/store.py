"""Search over a facility's packaged documentation chunks.

The index directory holds chunks.json, a list of {id, breadcrumb, url, text}.

Vector search uses the endpoint the user's settings name, with vectors built on
their machine (see vectors.py). Whenever that is not possible, queries fall back
to BM25 keyword search and say why, so the docs server works without any
serving infrastructure.
"""
import json
import math
import re
from collections import Counter
from dataclasses import dataclass
from pathlib import Path

from hpc_agent_core.config import EmbedSettings
from hpc_agent_core.rag.embed import get_client
from hpc_agent_core.rag.vectors import VectorStore, VectorsUnavailable, chunk_text


@dataclass(frozen=True)
class SearchResult:
    hits: list[dict]  # chunks with 'score' and 'method' added
    notice: str = ""  # a bracketed line for the agent; empty if nothing to tell


def _tokenize(text: str) -> list[str]:
    return re.findall(r"[a-z0-9_]+", text.lower())


class _BM25:
    K1 = 1.5
    B = 0.75

    def __init__(self, documents: list[str]):
        doc_tokens = [_tokenize(d) for d in documents]
        self.doc_lens = [len(t) for t in doc_tokens]
        self.avg_len = sum(self.doc_lens) / max(len(self.doc_lens), 1)
        self.doc_freqs = [Counter(t) for t in doc_tokens]
        df = Counter()
        for tokens in doc_tokens:
            df.update(set(tokens))
        n = len(documents)
        self.idf = {term: math.log(1 + (n - f + 0.5) / (f + 0.5)) for term, f in df.items()}

    def score(self, query: str) -> list[float]:
        q_tokens = _tokenize(query)
        scores = []
        for freqs, length in zip(self.doc_freqs, self.doc_lens):
            s = 0.0
            for term in q_tokens:
                if term not in freqs:
                    continue
                tf = freqs[term]
                norm = tf * (self.K1 + 1) / (tf + self.K1 * (1 - self.B + self.B * length / self.avg_len))
                s += self.idf.get(term, 0.0) * norm
            scores.append(s)
        return scores


class DocsIndex:
    def __init__(self, index_dir: Path, slug: str):
        self.index_dir = Path(index_dir)
        with open(self.index_dir / "chunks.json") as f:
            self.chunks: list[dict] = json.load(f)
        self._bm25 = _BM25([chunk_text(c) for c in self.chunks])
        try:
            self._vectors = VectorStore(slug, self.chunks)
        except Exception:  # no home directory: reading and keywords still work
            self._vectors = None

    def search(self, query: str, top_k: int, settings: EmbedSettings) -> SearchResult:
        """The top_k chunks, by vectors if `settings` allows, else by keywords."""
        top_k = max(top_k, 0)  # a negative slice would return nearly everything
        reason = settings.problem
        if not reason:
            try:
                return SearchResult(*self._vectors.query(query, top_k, get_client(settings)))
            except VectorsUnavailable as exc:
                reason = exc.reason
            except Exception:  # embeddings must never fail a search
                reason = "vector search failed"
        return SearchResult(self._keyword_search(query, top_k),
                            f"[search_method: bm25; {reason}]")

    def _keyword_search(self, query: str, top_k: int) -> list[dict]:
        scores = self._bm25.score(query)
        order = sorted(range(len(scores)), key=lambda i: -scores[i])[:top_k]
        return [
            {**self.chunks[i], "score": scores[i], "method": "bm25"}
            for i in order
            if scores[i] > 0
        ]
