# Spec search (Build 3)

## What it does

It turns a construction spec book (PDF) into one searchable chunk per lettered paragraph, each tagged with its section, article, paragraph and page. It finds the right chunks with hybrid search (local embeddings plus BM25, fused with reciprocal rank fusion), and has Claude answer questions only from those chunks, citing every claim. Code then checks that each citation points inside a chunk that was actually sent. The same pieces run a submittal check: a concrete mix design is compared against the spec, property by property, with a verbatim quote and citation behind each pass or fail. `search_specs` in `1-construction-mcp` exposes the search to Claude Desktop.

## The spec book

`spec.pdf` is a public bid set, the technical specifications for the Timberland wastewater project (21 Design Group), filed with the Kentucky Public Service Commission and downloaded from:

https://psc.ky.gov/pscecf/2022-00432/rateintervention%40ky.gov/08172023021845/KY0083755_Technical_Specifications_-_digitally_signed.pdf

It is kept in the repo as `spec.pdf`: 59 sections in 2968 chunks. The mix design in `mix_design.json` is dummy data.

## How to run

Needs [uv](https://docs.astral.sh/uv/) and Python 3.11 or later. `answer.py` and `submittal.py` read `ANTHROPIC_API_KEY` from `.env` in the repo root.

```bash
cd 2-spec-search

# 1. Parse spec.pdf into chunks.json and print the first 20 chunks
uv run python parse.py
uv run python parse.py --n 40 --start 100   # print a different slice

# 2. Search (the first run embeds every chunk and caches the vectors in chunk_vecs.npy)
uv run python search.py "maximum aggregate size"
uv run python search.py "maximum aggregate size" --emb-only
uv run python search.py "slump" --section "03 30 00"

# 3. Answer a question with citations
uv run python answer.py "What type of portland cement is required?"
uv run python answer.py "What type of portland cement is required?" --emb-only

# 4. Check the mix design submittal (writes submittal_result.json)
uv run python submittal.py
uv run python submittal.py other_mix.json
```

`chunks.json`, `chunk_vecs.npy` and `chunk_vecs.sha` are build outputs and are git-ignored. The vector cache rebuilds whenever `chunks.json` changes.

## Chunking choices

- **One chunk per lettered paragraph (2.4.A, 2.4.B).** That is the unit a spec citation points to, so every chunk is citable as it stands. An article whose whole body is under 600 characters becomes one chunk instead, so short articles aren't split into scraps.
- **Long paragraphs split at 1800 characters,** on sub-item lines (1., a.) or sentences, never mid-sentence. bge-small reads about 512 tokens, so text past that would be invisible to the embeddings.
- **Each chunk starts with its path,** for example `SECTION 03 30 00 CAST-IN-PLACE CONCRETE > PART 2 - PRODUCTS > 2.4 CONCRETE MATERIALS > Paragraph C (Normal-Weight Aggregates) (part 1 of 2)`. The paragraph title (the words before its first colon) is in the path, so split pieces keep it. Both the embeddings and BM25 see the path, which gives a bare sub-item its context.
- **Every line carries its own page label,** so a chunk that starts on one page and ends on the next cites the page it starts on and records all the pages it spans. The citation checker uses those pages.
- **Headers and footers are dropped.** The footer's page label (`03 30 00-5`) is read for the citation, then removed with the repeating header and footer lines so they don't pollute every chunk.
- **Odd sections are handled, not skipped.** 40 05 24 has no footers, so its page labels are derived and flagged `label_derived`. 46 02 01 is a vendor insert with 1.01-style articles and no PART headings, so its part is inferred. "Intentionally left blank" pages and pages 1 to 4 (cover with signature block, blank page, table of contents) are dropped.
- **Tables become rows.** Each table row is written as `- Header: value; Header: value`, so a row reads as a sentence. See "What broke" below.

## Ten sample questions

Run with `claude-opus-5-5` (effort medium), hybrid retrieval, top 8 chunks per question. Across all ten answers: 68 citations, 0 pointing outside the excerpts sent. Full answers are in `notes.md`.

| # | Question | Result | Cites (unsupported) |
|---|---|---|---|
| 1 | What 28-day compressive strength does the concrete need? | Answered: 4500 psi for footings/foundation walls (2.14.A.1), plus other elements' values | 11 (0) |
| 2 | How long does concrete have to be cured, and how? | **Partial, retrieval miss.** The 7-day moisture cure (3.14.F) wasn't in the top 8; Claude said so instead of guessing | 12 (0) |
| 3 | What type of portland cement is required? | Answered: ASTM C 150, Type I, gray (2.4.A.1) | 10 (0) |
| 4 | What's the maximum coarse aggregate size? | Answered: 1 inch nominal (2.4.C.1) | 6 (0) |
| 5 | How soon can wall forms be stripped? | Answered: 24 h cumulative curing at ≥ 50 °F (3.3.A) | 9 (0) |
| 6 | What grade of reinforcing bar is required? | Answered: ASTM A 615, Grade 60, deformed (2.2.B) | 4 (0) |
| 7 | What does 05 12 00 require for structural steel shapes? | Answered: W-shapes A992; channels, angles, M/S-shapes, plate, bars A 36 (2.1.C to D) | 7 (0) |
| 8 | What's the maximum water-cement ratio? | Answered: 0.5, footings/foundation walls only (2.14.A.2) | 3 (0) |
| 9 | What roofing membrane is specified? | Correctly "Not in the spec book" | 2 (0) |
| 10 | What elevator manufacturer is specified? | Correctly "Not in the spec book" | 4 (0) |

## Submittal check

The element is foundation walls, so the foundation-wall mixture paragraph (03 30 00 2.14.A) is always sent along with the search results for each property. Claude returns a structured verdict with a verbatim quote and citation. Code downgrades any pass to unclear unless the quote is word for word in a sent excerpt and the citation points inside it. The rules favor unclear over pass, because a wrong pass is the failure that matters.

| Property | Requirement | Spec citation | Submitted | Result |
|---|---|---|---|---|
| cement | ASTM C 150, Type I; gray | 03 30 00, 2.4.A.1, p. 03 30 00-4 | ASTM C150 Type I/II | ⚠️ unclear |
| fly_ash_percent | Fly ash 25 percent (not stated as a maximum or minimum) | 03 30 00, 2.13.B.1, p. 03 30 00-10 | 25 | ⚠️ unclear |
| water_cement_ratio | ≤ 0.5 | 03 30 00, 2.14.A.2, p. 03 30 00-11 | 0.48 | ✅ pass |
| strength_28_day_psi | ≥ 4500 psi at 28 days | 03 30 00, 2.14.A.1, p. 03 30 00-11 | 4000 | ❌ fail |
| air_content_percent | 6% ± 1.5% at point of delivery (for 1-in. nominal maximum aggregate) | 03 30 00, 2.14.A.4, p. 03 30 00-11 | 6.0 | ✅ pass |
| max_aggregate_in | ≤ 1 inch nominal | 03 30 00, 2.4.C.1, p. 03 30 00-5 | 1.0 | ✅ pass |
| slump_in | ≤ 5 in. (for concrete with verified slump of 2 to 4 in. before adding HRWR or plasticizing admixture) | 03 30 00, 2.14.A.3, p. 03 30 00-11 | 5 | ⚠️ unclear |

3 pass, 1 fail, 3 unclear. Don't approve as submitted: the 28-day strength is 500 psi short. The unclears are real questions for the engineer: Type I/II against a Type I spec, a fly ash figure that isn't stated as a maximum or minimum, and a slump limit that depends on an admixture the submittal doesn't list.

## What broke and how it was fixed

**Tables came out as word soup.** PyMuPDF's line text flattened the paint schedules and valve tables into single lines of 4000+ characters, with cells from different columns run together. Fix: detect tables with `page.find_tables()` and write each row as `- Header: value; Header: value`. Tables that run onto a second page have no header row there, so the last header seen is carried onto the continuation page.

**"ASTM C 150" didn't find the cement paragraph.** The starter tokenizer split `ASTM C 150` into `astm`, `c` and `150`. Those are common tokens (Class 150 flanges, `c.` list items), so BM25 favored ball-valve chunks. It was also inconsistent: `C150` stayed one token but `C 150` didn't. Fix: join standard designations before tokenizing, so `ASTM C 150`, `C150` and `C-150` all become `c150`.

```python
STD_RE = re.compile(r"\b([a-g])[\s-]?(\d{2,4}m?)\b")

def tok(s):
    return re.findall(r"[a-z0-9]+", STD_RE.sub(r"\1\2", s.lower()))
```

Top 3 for "ASTM C 150", hybrid (✓ = mentions C 150):

| # | Before | After |
|---|---|---|
| 1 | ✗ 40 05 63, 2.9.A (ball valves, part 8 of 12) | ✓ 40 20 40, 1.3.F (submittals) |
| 2 | ✗ 40 05 63, 2.9.A (ball valves, part 12 of 12) | ✗ 40 05 63, 2.9.A (ball valves, part 12 of 12) |
| 3 | ✓ 03 30 00, 2.4.A (cementitious material) | ✓ 03 30 00, 2.4.A (cementitious material) |

Six chunks mention C 150. Hybrid's top 8 went from 1 of 6 to 3 of 6. Embeddings alone find 1 of 6 either way, which is the case for the hybrid. One ball-valve chunk still ranks #2 because the embedding model ranks it #2 on its own, and RRF adds the two rankings.

**Q2 (curing) is a retrieval miss, left for Build 4.** The answer is in 03 30 00 3.14.F (keep surfaces moist for at least seven days). Hybrid ranks it #15, so it never reaches Claude; embeddings alone rank it #3. Here BM25 hurt: "long" and "cured" match many paragraphs about cure times for forms and panels. Claude said the curing period wasn't in its excerpts instead of guessing. Possible fixes (larger k, weighted fusion, article context in the path) should be measured first, not guessed.

**The before/after comparison script had a bug.** The first "after" run showed hybrid getting worse: 0 of 6 relevant chunks in the top 8, with a different top 3. The tokenizer itself was fine. The script had patched in the old tokenizer for the "before" run and never put the new one back, so the "after" queries ran on the old tokenizer. Fix: keep a reference to the new tokenizer before patching and restore it for the "after" run. The tables above are from the corrected script.

**Air content came back unclear when it should pass.** The first submittal run judged each property alone. The air content requirement is written "for 1-inch nominal maximum aggregate size", and the model couldn't see that the same submittal lists 1.0 inch aggregate. Fix: send the full mix design with every property. Air content now passes (6.0% is inside 4.5 to 7.5%). The model stayed cautious when it lacked context, which is the right way to fail.

## Next

Build 4 measures it: a labeled question set with the chunks that answer each one, scored for retrieval (is the answering chunk in the top 8?) and for answers, so changes like the Q2 fix are judged by numbers instead of one example.
