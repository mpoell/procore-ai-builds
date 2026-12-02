"""Run one retrieval version over golden.jsonl and log every answer to runs/<version>.jsonl.

Run (from 3-evals, using 2-spec-search's environment):
  uv run --project ../2-spec-search python run.py emb_only            # the 24 questions not held out
  uv run --project ../2-spec-search python run.py rerank --held-out   # the 6 held-out questions

Versions:
  emb_only  embeddings only, top 8
  hybrid    embeddings + BM25, reciprocal rank fusion, top 8
  rerank    hybrid top 30, rescored by cross-encoder/ms-marco-MiniLM-L-6-v2, top 8
Claude answers from the top 8 in every version; recall is scored on the top 5.
"""

import argparse
import json
import sys
from pathlib import Path

HERE = Path(__file__).parent
sys.path.insert(0, str(HERE.parent / "2-spec-search"))

from answer import answer, get_index  # noqa: E402  (imported from 2-spec-search, not copied)

K = 8
RERANK_POOL = 30
RERANK_MODEL = "cross-encoder/ms-marco-MiniLM-L-6-v2"
_reranker = None


def retrieve(version, q):
    index = get_index()
    if version == "emb_only":
        return index.search(q, k=K, embeddings_only=True)
    if version == "hybrid":
        return index.search(q, k=K)
    if version == "rerank":
        global _reranker
        if _reranker is None:
            from sentence_transformers import CrossEncoder

            _reranker = CrossEncoder(RERANK_MODEL)
        pool = index.search(q, k=RERANK_POOL)
        scores = _reranker.predict([(q, c["path"] + "\n" + c["text"]) for c in pool])
        ranked = sorted(zip(scores, range(len(pool))), key=lambda t: -t[0])
        return [pool[i] for _, i in ranked[:K]]
    raise ValueError(version)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("version", choices=["emb_only", "hybrid", "rerank"])
    ap.add_argument("--held-out", action="store_true", help="run the 6 held-out questions instead of the 24")
    a = ap.parse_args()

    cases = [json.loads(line) for line in open(HERE / "golden.jsonl")]
    cases = [c for c in cases if bool(c.get("held_out")) == a.held_out]
    name = a.version + ("_held_out" if a.held_out else "")
    out = HERE / "runs" / f"{name}.jsonl"
    out.parent.mkdir(exist_ok=True)

    with open(out, "w") as f:
        for c in cases:
            chunks = retrieve(a.version, c["question"])
            r = answer(c["question"], chunks=chunks)
            row = {
                "id": c["id"],
                "question": c["question"],
                "retrieved_ids": [ch["id"] for ch in chunks],
                "answer": r["answer"],
                "tokens": r["usage"],
                "model": r["model"],
                "unverified_cites": r["unverified"],
            }
            f.write(json.dumps(row) + "\n")
            f.flush()
            print(f"{c['id']} done ({r['usage']['in']}+{r['usage']['out']} tokens)", flush=True)
    print(f"wrote {out}")


if __name__ == "__main__":
    main()
