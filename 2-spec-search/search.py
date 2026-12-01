"""Hybrid search over the spec-book chunks: local embeddings + BM25, fused with reciprocal rank fusion.

Run:  uv run python search.py "maximum aggregate size"            (hybrid)
      uv run python search.py "maximum aggregate size" --emb-only (embeddings only)
"""

import argparse
import hashlib
import json
import re
from pathlib import Path

import numpy as np
from rank_bm25 import BM25Okapi

HERE = Path(__file__).parent
CHUNKS = HERE / "chunks.json"
VEC_CACHE = HERE / "chunk_vecs.npy"
MODEL_NAME = "BAAI/bge-small-en-v1.5"  # small, runs locally
RRF_K = 60


# "ASTM C 150", "C150", "C-150" -> one token "c150", so a standard number isn't diluted into
# the common tokens "c" and "150". Letters A-G cover the ASTM designations used in spec books.
STD_RE = re.compile(r"\b([a-g])[\s-]?(\d{2,4}m?)\b")


def tok_v1(s):
    """Starter-code tokenizer, kept for before/after comparisons."""
    return re.findall(r"[a-z0-9]+", s.lower())


def tok(s):
    return re.findall(r"[a-z0-9]+", STD_RE.sub(r"\1\2", s.lower()))


class SpecIndex:
    def __init__(self, chunks_path=CHUNKS):
        from sentence_transformers import SentenceTransformer  # slow import; keep it out of module load

        raw = Path(chunks_path).read_bytes()
        self.chunks = json.loads(raw)
        self.model = SentenceTransformer(MODEL_NAME)
        texts = [c["path"] + "\n" + c["text"] for c in self.chunks]
        self.vecs = self._load_or_encode(texts, hashlib.sha256(raw).hexdigest()[:16])
        self.bm25 = BM25Okapi([tok(t) for t in texts])

    def _load_or_encode(self, texts, digest):
        """Embeddings are cached next to chunks.json and rebuilt whenever chunks.json changes."""
        meta = VEC_CACHE.with_suffix(".sha")
        if VEC_CACHE.exists() and meta.exists() and meta.read_text() == f"{MODEL_NAME} {digest}":
            return np.load(VEC_CACHE)
        vecs = self.model.encode(texts, normalize_embeddings=True, batch_size=64, show_progress_bar=False)
        np.save(VEC_CACHE, vecs)
        meta.write_text(f"{MODEL_NAME} {digest}")
        return vecs

    def search(self, q, k=8, pool=50, embeddings_only=False, section=None):
        """Top-k chunks for q. section (e.g. '03 30 00' or '033000') restricts results to one section."""
        allowed = None
        if section:
            want = re.sub(r"\s", "", section)
            allowed = np.array([re.sub(r"\s", "", c["section"]).startswith(want) for c in self.chunks])
            if not allowed.any():
                return []

        sem_scores = self.vecs @ self.model.encode(q, normalize_embeddings=True, show_progress_bar=False)
        rankings = [sem_scores]
        if not embeddings_only:
            rankings.append(self.bm25.get_scores(tok(q)))

        score = {}
        for s in rankings:  # reciprocal rank fusion
            if allowed is not None:
                s = np.where(allowed, s, -np.inf)
            ranked = [i for i in np.argsort(-s)[:pool] if np.isfinite(s[i])]
            for rank, i in enumerate(ranked):
                score[i] = score.get(i, 0) + 1 / (RRF_K + rank + 1)
        top = sorted(score, key=score.get, reverse=True)[:k]
        return [dict(self.chunks[i], score=round(score[i], 5)) for i in top]


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("query")
    ap.add_argument("-k", type=int, default=8)
    ap.add_argument("--section")
    ap.add_argument("--emb-only", action="store_true")
    a = ap.parse_args()
    for c in SpecIndex().search(a.query, a.k, embeddings_only=a.emb_only, section=a.section):
        print(f"[{c['cite']}] {c['path']}\n  {c['text'][:200]!r}\n")


if __name__ == "__main__":
    main()
