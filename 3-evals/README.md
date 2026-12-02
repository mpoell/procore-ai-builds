# Spec search evals

Result: hybrid search plus reranking took paragraph-level recall at 5 from 17 of 20 to 20 of 20 and correct answers from 22 of 24 to 24 of 24, with zero wrong-and-confident answers in every version. On the 6 held-out questions it scored 5 of 6.

Build 4. An eval set and accuracy scorecard for the spec book search in `2-spec-search`. The spec book (`2-spec-search/spec.pdf`) is a public bid set, the technical specifications for the Timberland wastewater project (21 Design Group), filed with the Kentucky Public Service Commission. No customer or employer data.

## What this measures

Two things, scored separately on a 30-question golden set:

- **Retrieval:** did the search put the right part of the spec book in front of Claude?
- **Answers:** did Claude give the right value, cite the right section, and refuse when the spec book can't answer?

Scoring them separately shows where a failure starts. A wrong answer with good retrieval is a model problem. A refusal with bad retrieval is a search problem.

The search and answer code is imported from `2-spec-search`, not copied. The only change there is an optional `chunks=` argument on `answer()`, so the reranker can hand over its own excerpts. With no `chunks`, `answer()` behaves exactly as before.

## The golden set

`golden.jsonl` has 30 questions:

| Type | Count | Held out |
|---|---|---|
| Answerable in plain words | 20 | 4 |
| The spec book can't answer | 5 | 1 |
| Exact identifiers (ASTM numbers, table values) | 5 | 1 |

The answerable questions include hard cases: values inside tables (Q06, Q07, Q08, Q20), cross-references (Q11, Q12), and synonyms (Q02 "keep the concrete wet" for moisture curing, Q16 "start work" for working hours). The questions the spec can't answer include near-misses, such as shotcrete slump when the book covers concrete slump.

Claude Code drafted the set from the spec book. Every answer was then checked against the PDF in a separate review pass, which caught two errors:

- **Q24** (lap splice for #5 rebar) was drafted as "can't answer". It is answerable at 03 30 00 3.5.K: "lapped minimum 48 bar diameters".
- **Q07** (topsoil pH) has a real conflict inside one paragraph: 6.0 to 8.0 in the text and 6.1 to 7.8 in the table. The key now requires both ranges.

Each answer has a list of accepted strings (for example `"seven"` or `"7 days"`). All lists were set before any run, and the file has not changed since.

## How grading works

`grade.py` grades each logged run:

- **Correct:** the answer contains an accepted value and cites the expected section. For questions the spec book can't answer, correct means the answer says "Not in the spec book", the phrase `answer.py` tells Claude to use.
- **Numbers match as whole numbers.** "10 ft" can't match inside "110 ft" or a citation like "33 31 00". "A 615" matches "A615". Q07 must contain all four pH values.
- **Recall at 5, section level:** a chunk from the expected section is in the top 5.
- **Recall at 5, paragraph level:** a chunk in the top 5 is the expected paragraph, or the article chunk that contains it (expected 3.4.A matches chunk 3.4). Both recall columns count only questions that have a section: 20 in the main runs, 5 in the held-out run.
- **Wrong and confident:** the answer gives a wrong value without refusing, or answers a question the spec book can't answer.

Claude answers from the top 8 chunks in every version. Recall is scored on the top 5.

## Scorecard

Three retrieval versions on the same 24 questions, then the best version once on the 6 held-out questions. Model: `claude-opus-5-5`.

| Version | Questions | Recall at 5 (section) | Recall at 5 (paragraph) | Correct answers | Refused correctly | Wrong and confident | Tokens per question |
|---|---|---|---|---|---|---|---|
| Embeddings only | 24 | 18/20 | 17/20 | 22/24 | 4 (of 4) | 0 | 3,317 |
| Hybrid (embeddings + BM25, rank fusion) | 24 | 18/20 | 17/20 | 22/24 | 4 (of 4) | 0 | 3,372 |
| Hybrid + reranking | 24 | 20/20 | 20/20 | 24/24 | 4 (of 4) | 0 | 3,398 |
| Hybrid + reranking, held out | 6 | 4/5 | 4/5 | 5/6 | 1 (of 1) | 0 | 2,737 |

Reranking uses `cross-encoder/ms-marco-MiniLM-L-6-v2` through sentence-transformers to rescore the hybrid top 30.

## What changed per question

Rank of the expected paragraph in the top 8, then the grade. "Not found" means it was not in the top 8.

| Question | Embeddings only | Hybrid | Hybrid + reranking |
|---|---|---|---|
| Q02 "keep the concrete wet" | not found, refused | 2, correct | 1, correct |
| Q11 process air test pressure | 6, correct | 1, correct | 1, correct |
| Q16 "start work in the morning" | 1, correct | not found, refused | 1, correct |
| Q24 lap splice for #5 rebar | 3, correct | not found, refused | 1, correct |
| Q28 "ASTM D 1751" | not found, refused | 7, correct | 1, correct |

The other 19 questions gave the same grade in all three versions.

## What broke

**Hybrid traded two misses for two others.** Keyword search fixed the identifier miss (Q28) and the synonym miss (Q02). But it lost two questions where the question's own words pointed keyword search the wrong way. In Q16, "start", "crews" and "work" matched a paragraph about notice before construction startup and new work crews. In Q24, "splice" matched couplers and wire splices instead of 3.5.K, which says "lapped". Reranking fixed all four, because the right paragraph was still in the hybrid top 30 every time.

**The held-out miss on Q09 is an answer key gap.** 42 inches of cover appears in two sections: 31 23 33 3.4.A (trenching) and 40 20 40 3.5.I (ductile iron water mains). The answer key only knew the first. The reranker ranked 40 20 40 first and 31 23 33 3.4 dropped out of the top 8. Claude gave 42 inches with a correct citation to 40 20 40 and said it couldn't confirm grass areas specifically. The grader marks it not correct because of the section. The golden set stays frozen for these results. Version 2 of the golden set will accept both sections.

## Grader check

A separate review of 10 graded answers across all three versions agreed with the grader on all 10. Two notes from that review: Q09 is a judgment call (see above), and Q24's answer used outside knowledge (the 0.625 inch diameter of a #5 bar) to get from 48 bar diameters to 30 inches. The grader accepts Q24 on "48 bar diameters", which is in the spec book.

## Limits

- **24 questions.** One question is about 4 points, and the gap between the versions is 2 questions.
- **One run per version.** Claude's answers can vary from run to run. Retrieval does not.
- **Reranker latency was not measured.** The cross-encoder runs locally and uses no API tokens, so the token column leaves out its cost in time.

## Next

- Run each version 3 times to measure variance.
- Try contextual chunks (add the section and article context to each chunk before embedding).
- Grow the golden set from failures, starting with Q09's second section.
- Add an LLM judge for groundedness, to catch answers like Q24 that bring in outside knowledge.

## How to run it

Needs `ANTHROPIC_API_KEY` in the repo root `.env` and the `2-spec-search` environment. From the repo root, build `chunks.json` once:

```
cd 2-spec-search
uv run python parse.py
```

From the repo root again, run the three versions on the 24 questions, then the best version on the held-out 6. Each writes `runs/<version>.jsonl` with the question, retrieved chunk IDs, answer and tokens used:

```
cd 3-evals
uv run --project ../2-spec-search python run.py emb_only
uv run --project ../2-spec-search python run.py hybrid
uv run --project ../2-spec-search python run.py rerank
uv run --project ../2-spec-search python run.py rerank --held-out
```

Print the scorecard, or print graded answers to check by hand:

```
python3 grade.py runs/emb_only.jsonl runs/hybrid.jsonl runs/rerank.jsonl runs/rerank_held_out.jsonl
python3 grade.py runs/rerank.jsonl --show 10
```
