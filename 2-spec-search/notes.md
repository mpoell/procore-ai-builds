# Spec search: retrieval notes

Generated 2026-12-01 from `chunks.json` (2968 chunks), model `BAAI/bge-small-en-v1.5`, RRF k=60, pool=50.
✓ = the chunk contains the answer (checked by reading it). Embeddings-only results don't use the tokenizer, so they are identical before and after.

## Tokenizer change

Before (starter code): `re.findall(r"[a-z0-9]+", s.lower())` splits `ASTM C 150` into `astm`, `c`, `150`. `c` and `150` are common tokens (Class 150 flanges, stray `c.` list items), so BM25 rewarded chunks dense in `astm`/`c`/`150`, ball-valve specs, over the cement paragraph. It was also inconsistent: `C150` stayed one token but `C 150` didn't.

After: standard designations are joined before tokenizing (`ASTM C 150`, `C150`, `C-150` → `c150`; `C 94/C 94M` → `c94`, `c94m`):

```python
STD_RE = re.compile(r"\b([a-g])[\s-]?(\d{2,4}m?)\b")

def tok(s):
    return re.findall(r"[a-z0-9]+", STD_RE.sub(r"\1\2", s.lower()))
```

## Top 3, before the tokenizer fix

**"ASTM C 150"**

| # | Hybrid (embeddings + BM25, RRF) | Embeddings only |
|---|---|---|
| 1 | ✗ `40 05 63, 2.9.A, p. 40 05 63-6` 2.9 VALVES ¶ A (Ball Valves (Air and Water Service)) (part 8 of 12) | ✗ `03 30 00, 1.5.C, p. 03 30 00-2` 1.5 INFORMATIONAL SUBMITTALS ¶ C (Material Test Reports) |
| 2 | ✗ `40 05 63, 2.9.A, p. 40 05 63-7` 2.9 VALVES ¶ A (Ball Valves (Air and Water Service)) (part 12 of 12) | ✗ `40 05 63, 2.9.A, p. 40 05 63-7` 2.9 VALVES ¶ A (Ball Valves (Air and Water Service)) (part 12 of 12) |
| 3 | ✓ `03 30 00, 2.4.A, p. 03 30 00-4` 2.4 CONCRETE MATERIALS ¶ A (Cementitious Material) | ✗ `03 30 00, 3.18.D, p. 03 30 00-23` 3.18 FIELD QUALITY CONTROL ¶ D (Concrete Tests) (part 1 of 3) |

**"how long before we can strip the forms"**

| # | Hybrid (embeddings + BM25, RRF) | Embeddings only |
|---|---|---|
| 1 | ✗ `03 30 00, 3.9.M, p. 03 30 00-17` 3.9 CONCRETE PLACEMENT ¶ M | ✗ `01 78 00, 1.3.E, p. 01 78 00-2` 1.3 OPERATION AND MAINTENANCE DATA ¶ E |
| 2 | ✓ `03 30 00, 3.3.A, p. 03 30 00-13` 3.3 REMOVING AND REUSING FORMS ¶ A (General) | ✗ `01 33 00, 1.9.A, p. 01 33 00-3` 1.9 RESUBMITTALS ¶ A |
| 3 | ✗ `03 30 00, 3.1.J, p. 03 30 00-12` 3.1 FORMWORK ¶ J | ✓ `03 30 00, 3.3.A, p. 03 30 00-13` 3.3 REMOVING AND REUSING FORMS ¶ A (General) |

**"maximum aggregate size"**

| # | Hybrid (embeddings + BM25, RRF) | Embeddings only |
|---|---|---|
| 1 | ✓ `03 30 00, 2.4.D, p. 03 30 00-5` 2.4 CONCRETE MATERIALS ¶ D (Lightweight Aggregate) | ✓ `03 30 00, 2.4.D, p. 03 30 00-5` 2.4 CONCRETE MATERIALS ¶ D (Lightweight Aggregate) |
| 2 | ✗ `31 23 33, 2.3.A, p. 31 23 33-2` 2.3 AGGREGATE PIPE BASE MATERIAL ¶ A | ✗ `31 20 00, 2.4, p. 31 20 00-3` 2.4 AGGREGATE BASE MATERIAL |
| 3 | ✓ `03 30 00, 2.4.C, p. 03 30 00-5` 2.4 CONCRETE MATERIALS ¶ C (Normal-Weight Aggregates) (part 1 of 2) | ✓ `03 30 00, 2.4.C, p. 03 30 00-5` 2.4 CONCRETE MATERIALS ¶ C (Normal-Weight Aggregates) (part 1 of 2) |

## Top 3, after the tokenizer fix

**"ASTM C 150"**

| # | Hybrid (embeddings + BM25, RRF) | Embeddings only |
|---|---|---|
| 1 | ✓ `40 20 40, 1.3.F, p. 40 20 40-1` 1.3 SUBMITTALS ¶ F | ✗ `03 30 00, 1.5.C, p. 03 30 00-2` 1.5 INFORMATIONAL SUBMITTALS ¶ C (Material Test Reports) |
| 2 | ✗ `40 05 63, 2.9.A, p. 40 05 63-7` 2.9 VALVES ¶ A (Ball Valves (Air and Water Service)) (part 12 of 12) | ✗ `40 05 63, 2.9.A, p. 40 05 63-7` 2.9 VALVES ¶ A (Ball Valves (Air and Water Service)) (part 12 of 12) |
| 3 | ✓ `03 30 00, 2.4.A, p. 03 30 00-4` 2.4 CONCRETE MATERIALS ¶ A (Cementitious Material) | ✗ `03 30 00, 3.18.D, p. 03 30 00-23` 3.18 FIELD QUALITY CONTROL ¶ D (Concrete Tests) (part 1 of 3) |

**"how long before we can strip the forms"**

| # | Hybrid (embeddings + BM25, RRF) | Embeddings only |
|---|---|---|
| 1 | ✗ `03 30 00, 3.9.M, p. 03 30 00-17` 3.9 CONCRETE PLACEMENT ¶ M | ✗ `01 78 00, 1.3.E, p. 01 78 00-2` 1.3 OPERATION AND MAINTENANCE DATA ¶ E |
| 2 | ✓ `03 30 00, 3.3.A, p. 03 30 00-13` 3.3 REMOVING AND REUSING FORMS ¶ A (General) | ✗ `01 33 00, 1.9.A, p. 01 33 00-3` 1.9 RESUBMITTALS ¶ A |
| 3 | ✗ `03 30 00, 3.1.J, p. 03 30 00-12` 3.1 FORMWORK ¶ J | ✓ `03 30 00, 3.3.A, p. 03 30 00-13` 3.3 REMOVING AND REUSING FORMS ¶ A (General) |

**"maximum aggregate size"**

| # | Hybrid (embeddings + BM25, RRF) | Embeddings only |
|---|---|---|
| 1 | ✓ `03 30 00, 2.4.D, p. 03 30 00-5` 2.4 CONCRETE MATERIALS ¶ D (Lightweight Aggregate) | ✓ `03 30 00, 2.4.D, p. 03 30 00-5` 2.4 CONCRETE MATERIALS ¶ D (Lightweight Aggregate) |
| 2 | ✗ `31 23 33, 2.3.A, p. 31 23 33-2` 2.3 AGGREGATE PIPE BASE MATERIAL ¶ A | ✗ `31 20 00, 2.4, p. 31 20 00-3` 2.4 AGGREGATE BASE MATERIAL |
| 3 | ✓ `03 30 00, 2.4.C, p. 03 30 00-5` 2.4 CONCRETE MATERIALS ¶ C (Normal-Weight Aggregates) (part 1 of 2) | ✓ `03 30 00, 2.4.C, p. 03 30 00-5` 2.4 CONCRETE MATERIALS ¶ C (Normal-Weight Aggregates) (part 1 of 2) |

## ASTM C 150: relevant chunks in the top 8 (what `answer()` sends Claude)

Six chunks mention C 150: `03 30 00, 2.4.A, p. 03 30 00-4`, `03 30 00, 2.12.A, p. 03 30 00-10`, `03 30 00, 2.12.B, p. 03 30 00-10`, `33 05 16, 2.9, p. 33 05 16-3`, `40 20 40, 1.3.F, p. 40 20 40-1`, `40 20 40, 2.6.A, p. 40 20 40-2`.

| Mode | Before | After |
|---|---|---|
| Hybrid | 1 of 6 | 3 of 6 |
| Embeddings only | 1 of 6 | 1 of 6 |

## Findings

- **The tokenizer fix helps hybrid on standard-number queries, but doesn't fully fix them.** For "ASTM C 150", hybrid's top 8 goes from 1 to 3 of the 6 relevant chunks, and the top 3 goes from 1 to 2 relevant (`40 20 40 1.3.F` is now #1). A ball-valve chunk still holds #2 because the embedding model ranks it #2 on its own; RRF adds the two lists, so a confident wrong embedding hit can survive a correct BM25 ranking.
- **Embeddings alone can't find standard numbers.** For "ASTM C 150" they return 1 of 6 relevant chunks either way. `bge-small` treats "C 150" as generic "ASTM-ish materials text". This is the main argument for the hybrid.
- **Hybrid also wins on the natural-language forms question.** It ranks the answer (`03 30 00 3.3.A`: wall forms may come off after 24 h of curing at ≥ 50 °F) #2; embeddings alone rank it #3, behind two Division 01 chunks.
- **Aggregate size ties.** Both modes return `2.4.D` (lightweight, 1-inch nominal max) and `2.4.C` (normal-weight, 1 inch nominal max). 2.4.D ranks first because its text literally says "nominal maximum aggregate size".
- **Everything above is top 3; `answer()` gets the top 8.** In every case at least one answering chunk is in the top 8 in both modes.

## answer(): ten test questions

Run 2026-12-01 with `claude-opus-5-5` (effort `medium`), hybrid retrieval, top 8 chunks per question. Each excerpt is sent as `<excerpt id="n" cite="03 30 00, 2.4.A, p. 03 30 00-4">path + text</excerpt>` under the answer prompt.

**Citation check:** `answer()` parses every `[bracketed]` cite and confirms it falls inside an excerpt that was actually sent: same section, the chunk's article/paragraph as a prefix (`2.4.A` covers `2.4.A.1.c`), and a page the chunk spans. Across all ten answers: 68 cites, 0 unsupported.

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

### Findings

- **No invented citations, and no invented answers.** Every cite resolves to an excerpt that was sent. Questions 9 and 10 (roofing membrane, elevator) correctly return "Not in the spec book", and Claude explains why the near-misses it saw (a curing compound "membrane", an elevator-pit ladder) aren't answers.
- **Q2 is the one real miss, and it's a retrieval failure, not a model failure.** The answer is in `03 30 00, 3.14.F, p. 03 30 00-20` ("Keep surfaces continuously moist for not less than seven days" and the allowed methods). Hybrid ranked it #15, so it was never sent; embeddings alone rank it #3. Here BM25 *hurt*: the question's words ("long", "cured") match many 03 30 00 paragraphs about cure times for forms, wall panels and grinding. Claude answered with what it had and said explicitly that the general curing period wasn't in its excerpts.
- **Claude cites finer than the chunks.** It cites sub-items like `2.4.A.1.c` even though the chunk is `2.4.A`. That's more useful to a reader, and it's why the citation check matches by prefix.
- **The prompt's conflict rule works as intended.** In Q1 several strengths appear (4500, 4000, 3000, 5000 psi). Claude labels them as different elements, not conflicts, and says slabs and basin walls have no value in the excerpts.
- Cost: about 1.4k to 3.4k input tokens and 0.3k to 1.2k output tokens per question.

### Q1. What 28-day compressive strength does the concrete need?

**It depends on the concrete's use. The excerpts give different minimum 28-day strengths for different applications:**

| Application | Minimum 28-day strength | Source |
|---|---|---|
| Footings and foundation walls (normal-weight concrete) | **4500 psi** | [03 30 00, 2.14.A.1, p. 03 30 00-11] |
| Manhole inverts (Type II cement) | **4000 psi** | [33 05 16, 3.3.A, p. 33 05 16-6] |
| Concrete used with metal fabrications (normal-weight, air-entrained) | **3000 psi** | [05 50 00, 2.5.J, p. 05 50 00-4] |
| Nonshrink grout in precast utility structures | **5000 psi** | [33 05 16, 2.10.B, p. 33 05 16-4] |

These are different values for different elements, not conflicting requirements for the same element. If you're asking about another element, such as slabs, beams or basin walls, its strength value is not in the spec book excerpts provided.

**How strength is tested and accepted**
- Compressive-strength tests follow ASTM C 39. One set of two laboratory-cured specimens is tested at 7 days and one set of two at 28 days. One additional specimen is held for future testing if those tests fail [03 30 00, 3.18.D.8, p. 03 30 00-23].
- A "test" is the average of two specimens from the same composite sample [03 30 00, 3.18.D.8.b, p. 03 30 00-23].
- Strength is satisfactory if both of these are true [03 30 00, 3.18.D.10, p. 03 30 00-23]:
  - every average of any three consecutive tests equals or exceeds the specified strength, and
  - no single test falls more than 500 psi below the specified strength.
- Acceptance must also follow ACI 318, Chapter 5 [03 30 00, 1.6.H.1, p. 03 30 00-2].
- Concrete that fails is subject to removal and replacement at the Contractor's cost [03 30 00, 1.6.H.3, p. 03 30 00-2].

**Where reaching the 28-day design strength matters**
- Formwork that supports the weight of concrete must stay in place until the concrete reaches its 28-day design compressive strength [03 30 00, 3.3.A.1, p. 03 30 00-13].
- Leak testing of hydraulic basins cannot start until the cast-in-place concrete reaches its full 28-day compressive strength [03 05 10, 3.1.A, p. 03 05 10-1].

<details><summary>Chunks sent (top 8, in rank order)</summary>

1. `03 30 00, 3.18.D, p. 03 30 00-23`
2. `05 50 00, 2.5.J, p. 05 50 00-4`
3. `33 05 16, 3.3.A, p. 33 05 16-6`
4. `03 30 00, 2.14.A, p. 03 30 00-11`
5. `33 05 16, 2.10.B, p. 33 05 16-4`
6. `03 30 00, 3.3.A, p. 03 30 00-13`
7. `03 05 10, 3.1.A, p. 03 05 10-1`
8. `03 30 00, 1.6.H, p. 03 30 00-2`

</details>

### Q2. How long does concrete have to be cured, and how?

**The excerpts don't give a general curing duration or method.** Only paragraph E of Section 3.14 (Concrete Protecting and Curing) is included, so any general curing period or other curing methods are not in the spec book excerpts. Here is what they do say.

**How concrete is cured**
- All concrete in liquid-containing structures shall be water cured. [03 30 00, 3.14.E, p. 03 30 00-20]
- No curing method is given for other concrete.

**Waiting periods tied to curing**
- **Side forms that don't carry concrete weight** (sides of beams, walls, columns and similar) may be removed after curing at not less than 50 deg F for a cumulative 24 hours after placement. [03 30 00, 3.3.A, p. 03 30 00-13]
  - The concrete must be hard enough not to be damaged by form removal. [03 30 00, 3.3.A, p. 03 30 00-13]
  - Curing and protection must continue. [03 30 00, 3.3.A, p. 03 30 00-13]
- **Forms that support concrete weight** (beam soffits, joists, slabs and similar) stay in place until the concrete reaches its 28-day design compressive strength. [03 30 00, 3.3.A.1, p. 03 30 00-13]
- **Adjacent placement units:** each unit must cure at least 7 days before the unit next to it is placed. [03 30 00, 3.9.L, p. 03 30 00-17]
- **Wall corners:** corner sections of vertical walls can't be placed until the 2 adjacent wall panels have cured at least 14 days. [03 30 00, 3.9.L, p. 03 30 00-17]
- **Grinding high spots:** high areas on unformed surfaces are ground only after the concrete has cured at least 14 days. [03 30 00, 3.17.D.2, p. 03 30 00-22]
- **Leak testing:** testing of hydraulic structures happens after the concrete has reached the specified compressive strength and has cured, and after joint sealants have set and cured at least 14 days. [03 05 10, 3.1.C, p. 03 05 10-1] Section 3.1.A states the strength requirement as the full 28-day compressive strength. [03 05 10, 3.1.A, p. 03 05 10-1] These two paragraphs are consistent.

**Checking that curing is adequate**
- If field-cured cylinders test below 85 percent of the companion laboratory-cured cylinders, the Contractor must evaluate its operations. [03 30 00, 3.18.D.9, p. 03 30 00-23]
- The Contractor must also provide corrective procedures for protecting and curing the in-place concrete. [03 30 00, 3.18.D.9, p. 03 30 00-23]

For the general minimum curing period and acceptable methods, check the rest of Section 3.14, which isn't in these excerpts.

<details><summary>Chunks sent (top 8, in rank order)</summary>

1. `03 30 00, 3.3.A, p. 03 30 00-13`
2. `03 30 00, 3.14.E, p. 03 30 00-20`
3. `03 05 10, 3.1.C, p. 03 05 10-1`
4. `03 30 00, 3.9.L, p. 03 30 00-17`
5. `03 05 10, 3.1.A, p. 03 05 10-1`
6. `03 30 00, 3.18.D, p. 03 30 00-23`
7. `03 30 00, 3.15.B, p. 03 30 00-21`
8. `03 30 00, 3.17.D, p. 03 30 00-22`

</details>

### Q3. What type of portland cement is required?

For cast-in-place concrete, the spec requires **ASTM C 150, Type I, gray** portland cement [03 30 00, 2.4.A.1, p. 03 30 00-4].

**Additional requirements for that cement**
- Alkalies must not exceed 0.60%. Alkalies are defined as Na₂O + 0.658 K₂O and are determined by ASTM C 114 [03 30 00, 2.4.A.1.c, p. 03 30 00-4].
- Tricalcium aluminate must not exceed 8% [03 30 00, 2.4.A.1.d, p. 03 30 00-4].
- Cementitious materials must be the same type, brand, and source throughout the Project [03 30 00, 2.4.A, p. 03 30 00-4]. A single brand of cement must be used throughout the Work, and the Engineer must accept the brand before use [03 30 00, 2.4.A.1.e, p. 03 30 00-4].
- Cement must be protected from moisture, and lumpy cement must not be used [03 30 00, 2.4.A.1.f, p. 03 30 00-4].
- If requested, certified mill test reports for each shipment must be submitted [03 30 00, 2.4.A.1.g, p. 03 30 00-4].

**Other uses with different requirements**
- **Repair overlayment:** The cement binder may be ASTM C 150 portland cement, or hydraulic or blended hydraulic cement as defined in ASTM C 219. No type is specified [03 30 00, 2.12.B.1, p. 03 30 00-10].
- **Ductile-iron pipe mortar lining:** A certificate is required showing the cement complies with ASTM C150 "designating type." However, this excerpt does not say which type is required [40 20 40, 1.3.F, p. 40 20 40-1].
- **Patching mortar:** The spec calls for "portland cement" without naming a type [03 30 00, 3.17.B, p. 03 30 00-21].

<details><summary>Chunks sent (top 8, in rank order)</summary>

1. `03 30 00, 2.4.A, p. 03 30 00-4`
2. `03 30 00, 1.3, p. 03 30 00-1`
3. `03 30 00, 3.17.B, p. 03 30 00-21`
4. `40 20 90, 2.7, p. 40 20 90-2`
5. `03 30 00, 2.13.B, p. 03 30 00-10`
6. `03 30 00, 2.12.B, p. 03 30 00-10`
7. `40 20 40, 2.6.G, p. 40 20 40-3`
8. `40 20 40, 1.3.F, p. 40 20 40-1`

</details>

### Q4. What's the maximum coarse aggregate size?

**For cast-in-place concrete, the maximum coarse aggregate size is 1 inch nominal.**

- **Normal-weight concrete aggregate:** "Maximum Coarse-Aggregate Size: 1 inch nominal." [03 30 00, 2.4.C.1, p. 03 30 00-5]
- **Lightweight concrete aggregate:** "ASTM C 330, 1-inch; nominal maximum aggregate size." [03 30 00, 2.4.D, p. 03 30 00-5]
- **Footings and foundation walls:** The air content requirement is written for a 1-inch size: "6 percent, plus or minus 1.5 percent at point of delivery for 1-inch nominal maximum aggregate size." [03 30 00, 2.14.A.4, p. 03 30 00-11]

**Other aggregates have different size limits.** These are for different materials, so they don't conflict with the concrete requirement:

- **Pipe base (trenching):** It must meet "ASTM C33 for No. 76 coarse aggregate or the following gradation," starting with "Sieve Size 3/4 inch; Percent Passing By Weight: 100%." [31 23 33, 2.3.A, p. 31 23 33-2]
- **Granular base (earth moving):** The gradation starts with "Sieve Size: 1 1/2 inch; Percent Passing by Weight: 100" and "1 inch; Percent Passing by Weight: 95-100." [31 20 00, 2.4.B, p. 31 20 00-3]
- **Crushed stone paving:** No maximum size is given in the excerpts. The gradation is "shown on Drawings (Type A, Type B, or Type C) per Table 703:1 Aggregate Base Gradation of the KYTC." [32 15 40, 2.1.A.1, p. 32 15 40-2] That table and the drawings are not included.

<details><summary>Chunks sent (top 8, in rank order)</summary>

1. `03 30 00, 2.4.C, p. 03 30 00-5`
2. `31 23 33, 2.3.A, p. 31 23 33-2`
3. `03 30 00, 2.4.D, p. 03 30 00-5`
4. `31 20 00, 2.4, p. 31 20 00-3`
5. `03 30 00, 2.14.A, p. 03 30 00-11`
6. `03 30 00, 1.5.C, p. 03 30 00-2`
7. `03 30 00, 2.4.C, p. 03 30 00-5`
8. `32 15 40, 2.1.A, p. 32 15 40-2`

</details>

### Q5. How soon can wall forms be stripped?

**Wall forms can be stripped after the concrete has cured for a cumulative 24 hours at not less than 50°F after placement** [03 30 00, 3.3.A, p. 03 30 00-13]. This applies because the spec covers "formwork for sides of beams, walls, columns, and similar parts of the Work that does not support weight of concrete" [03 30 00, 3.3.A, p. 03 30 00-13].

The 24 hours must be at 50°F or warmer. Time below 50°F doesn't count toward the total, because the curing is measured "cumulatively" [03 30 00, 3.3.A, p. 03 30 00-13].

**Conditions that still apply after 24 hours:**
- The concrete "has to be hard enough to not be damaged by form-removal operations" [03 30 00, 3.3.A, p. 03 30 00-13].
- "Curing and protection operations need to be maintained" [03 30 00, 3.3.A, p. 03 30 00-13].

**Related requirements:**
- Forms must be built so they can be removed "without hammering or prying against concrete surfaces." Crush or wrecking plates are required where stripping could damage cast concrete surfaces [03 30 00, 3.1.E, p. 03 30 00-12].
- If any formwork supports the weight of concrete (beam soffits, joists, slabs and similar elements), it must stay in place until the concrete reaches its 28-day design compressive strength [03 30 00, 3.3.A.1, p. 03 30 00-13]. Forms may be removed only if shores are arranged so they won't be loosened or disturbed [03 30 00, 3.3.A.2, p. 03 30 00-13].
- Wall forms you plan to reuse must be cleaned and repaired, and given new form-release agent. Damaged form-facing material is not acceptable for exposed surfaces [03 30 00, 3.3.B, p. 03 30 00-13].

<details><summary>Chunks sent (top 8, in rank order)</summary>

1. `03 30 00, 3.9.F, p. 03 30 00-16`
2. `03 30 00, 3.3.A, p. 03 30 00-13`
3. `03 30 00, 3.1.E, p. 03 30 00-12`
4. `03 30 00, 3.3.B, p. 03 30 00-13`
5. `09 90 00, 3.3.F, p. 09 90 00-4`
6. `03 30 00, 3.9.P, p. 03 30 00-17`
7. `03 30 00, 3.1.G, p. 03 30 00-12`
8. `40 07 62, 2.3.A, p. 40 07 62-2`

</details>

### Q6. What grade of reinforcing bar is required?

**Reinforcing bars must be ASTM A 615, Grade 60, deformed** [03 30 00, 2.2.B, p. 03 30 00-4].

Related requirements:

- **Low-alloy-steel reinforcing bars:** ASTM A 706, deformed. No grade is stated for these [03 30 00, 2.2.C, p. 03 30 00-4].
- **Steel bar mats:** ASTM A 184, made from ASTM A 615, Grade 60, deformed bars, assembled with clips [03 30 00, 2.2.D, p. 03 30 00-4].
- **Mechanical couplers:** These must develop 125% of the specified yield strength of the reinforcing bars [03 30 00, 2.3.F, p. 03 30 00-4]. For Grade 60 bars, this ties the coupler capacity to that grade.

<details><summary>Chunks sent (top 8, in rank order)</summary>

1. `03 30 00, 2.2, p. 03 30 00-4`
2. `03 30 00, 3.5.K, p. 03 30 00-13`
3. `03 30 00, 2.3.F, p. 03 30 00-4`
4. `03 30 00, 3.5.H, p. 03 30 00-13`
5. `03 30 00, 3.5.C, p. 03 30 00-13`
6. `03 30 00, 2.3.E, p. 03 30 00-4`
7. `03 30 00, 3.5.L, p. 03 30 00-13`
8. `03 30 00, 3.5.I, p. 03 30 00-13`

</details>

### Q7. What does 05 12 00 require for structural steel shapes?

Section 05 12 00 sets these material standards for structural steel shapes:

- **W-shapes:** ASTM A992 [05 12 00, 2.1.C, p. 05 12 00-3].
- **Channels, angles, M-shapes, S-shapes, plate and bars:** ASTM A 36 [05 12 00, 2.1.D, p. 05 12 00-3].

The same article covers two related non-shape materials:
- **Steel castings:** ASTM A 216, Grade WCB, with supplementary requirement S11 [05 12 00, 2.1.I, p. 05 12 00-3].
- **Steel forgings:** ASTM A 668 [05 12 00, 2.1.J, p. 05 12 00-3].

Other requirements in the excerpts:
- **Erection:** Set structural steel accurately in the locations and at the elevations indicated, following AISC 303 and AISC 360 [05 12 00, 3.3.A, p. 05 12 00-7].
- **Quality control:** Correct any work that test reports and inspections show does not comply with the Contract Documents. This applies to both source quality control [05 12 00, 2.9.B, p. 05 12 00-7] and field quality control [05 12 00, 3.7.G, p. 05 12 00-9]. The two paragraphs say the same thing and do not conflict.

The excerpts don't address other shapes, such as hollow structural sections (HSS) or pipe. For those, the answer is not in the spec book excerpts provided.

<details><summary>Chunks sent (top 8, in rank order)</summary>

1. `05 12 00, 2.1.C, p. 05 12 00-3`
2. `05 12 00, 2.1.I, p. 05 12 00-3`
3. `05 12 00, 1.2, p. 05 12 00-1`
4. `05 12 00, 2.1.D, p. 05 12 00-3`
5. `05 12 00, 2.9.B, p. 05 12 00-7`
6. `05 12 00, 3.7.G, p. 05 12 00-9`
7. `05 12 00, 2.1.J, p. 05 12 00-3`
8. `05 12 00, 3.3.A, p. 05 12 00-7`

</details>

### Q8. What's the maximum water-cement ratio?

**The maximum water-cementitious materials ratio is 0.5, but only for footings and foundation walls.** That is the one element these excerpts give a value for. [03 30 00, 2.14.A.2, p. 03 30 00-11]

- **Which mixture:** It applies to normal-weight concrete for "Footings, Foundation Walls." [03 30 00, 2.14.A, p. 03 30 00-11]
- **Other elements:** For any other concrete element, the ratio is not in the spec book excerpts provided. Section 2.14 likely lists other building elements in paragraphs not included here.
- **Related requirement:** A drying shrinkage test (ASTM C 157) must be run on the preliminary trial batch that uses the maximum water-cementitious materials ratio. This is done to qualify each proposed mix design. That paragraph doesn't give a ratio value itself. [03 30 00, 3.18.I, p. 03 30 00-24]

The excerpts don't conflict on this point.

<details><summary>Chunks sent (top 8, in rank order)</summary>

1. `03 30 00, 2.14.A, p. 03 30 00-11`
2. `31 20 00, 2.5, p. 31 20 00-3`
3. `03 30 00, 2.13.C, p. 03 30 00-10`
4. `33 05 16, 2.3.B, p. 33 05 16-2`
5. `03 30 00, 3.18.I, p. 03 30 00-24`
6. `03 05 10, 3.2.B, p. 03 05 10-1`
7. `03 05 10, 3.2.A, p. 03 05 10-1`
8. `33 05 16, 3.6.E, p. 33 05 16-7`

</details>

### Q9. What roofing membrane is specified?

**Not in the spec book.** None of the provided excerpts specify a roofing membrane product, type, or manufacturer.

The only mention of roofing is in the painting section, which lists "Roofing" among the "Miscellaneous Items" that are surfaces not to be coated [09 90 00, 3.15.I, p. 09 90 00-8]. That excludes roofing from painting work but says nothing about the roofing system itself.

The cast-in-place concrete section refers to a "Clear, Waterborne, Membrane-Forming Curing Compound: ASTM C 309, Type 1, Class B, nondissipating" [03 30 00, 2.9.E, p. 03 30 00-8]. That is a concrete curing material, not a roofing membrane.

A roofing section (typically in Division 07) may exist elsewhere in the project manual, but it is not among these excerpts.

<details><summary>Chunks sent (top 8, in rank order)</summary>

1. `09 90 00, 3.15.I, p. 09 90 00-8`
2. `03 30 00, 2.9.E, p. 03 30 00-8`
3. `09 90 00, 1.3.B, p. 09 90 00-1`
4. `33 05 16, 2.13.A, p. 33 05 16-5`
5. `43 33 00, 1.3, p. 43 33 00-1`
6. `33 05 16, 3.2.I, p. 33 05 16-5`
7. `01 33 00, 1.9.E, p. 01 33 00-3`
8. `40 07 64, 2.1.T, p. 40 07 64-5`

</details>

### Q10. What elevator manufacturer is specified?

**Not in the spec book.**

None of the excerpts name an elevator manufacturer. The only mention of elevators is a ladder requirement: "For elevator pit ladders, comply with ASME A17.1" [05 50 00, 2.9.A.2, p. 05 50 00-5]. That is a code reference for pit ladders, not an elevator manufacturer.

The manufacturer lists in the excerpts cover other products:
- Shunt trip switches [26 28 16, 2.4.A, p. 26 28 16-4]
- Electrical boxes, enclosures, and cabinets [26 05 33, 2.6.A, p. 26 05 33-4]
- Aluminum ladders for precast concrete utility structures [33 05 16, 2.6.B, p. 33 05 16-3]

<details><summary>Chunks sent (top 8, in rank order)</summary>

1. `05 50 00, 2.9.A, p. 05 50 00-5`
2. `01 64 00, 1.5.C, p. 01 64 00-2`
3. `40 05 24, 2.1.I, p. 40 05 24-2`
4. `26 28 16, 2.4.A, p. 26 28 16-4`
5. `43 33 00, 1.3, p. 43 33 00-1`
6. `33 05 16, 2.6.B, p. 33 05 16-3`
7. `26 05 33, 2.6.A, p. 26 05 33-4`
8. `01 33 00, 1.9.E, p. 01 33 00-3`

</details>

## Submittal check: dummy mix design (foundation walls)

`submittal.py` checks each property in `mix_design.json`:

1. Run one hybrid search per property (top 8). Always add the element's own mixture paragraph, `03 30 00 2.14.A` (Footings, Foundation Walls), so foundation-wall values are always in view.
2. Ask `claude-opus-5-5` for a structured verdict: requirement, verbatim spec quote, cite, and pass/fail/unclear. The full submittal is given as context. The rules bias toward **unclear**: pass only on an explicit, unconditional, applicable value.
3. Verify in code: a **pass** is downgraded to **unclear** unless its quote appears word for word in a sent excerpt and its cite points inside that excerpt. In this run every quote and cite checked out, so nothing was downgraded.

**Submitted:** `{"element": "foundation walls", "cement": "ASTM C150 Type I/II", "fly_ash_percent": 25, "water_cement_ratio": 0.48, "strength_28_day_psi": 4000, "air_content_percent": 6.0, "max_aggregate_in": 1.0, "slump_in": 5}`

| Property | Requirement | Spec citation | Submitted | Result |
|---|---|---|---|---|
| cement | ASTM C 150, Type I; gray | 03 30 00, 2.4.A.1, p. 03 30 00-4 | ASTM C150 Type I/II | ⚠️ unclear |
| fly_ash_percent | Fly ash 25 percent (not stated as a maximum or minimum) | 03 30 00, 2.13.B.1, p. 03 30 00-10 | 25 | ⚠️ unclear |
| water_cement_ratio | ≤ 0.5 | 03 30 00, 2.14.A.2, p. 03 30 00-11 | 0.48 | ✅ pass |
| strength_28_day_psi | ≥ 4500 psi at 28 days | 03 30 00, 2.14.A.1, p. 03 30 00-11 | 4000 | ❌ fail |
| air_content_percent | 6% ± 1.5% at point of delivery (for 1-in. nominal maximum aggregate) | 03 30 00, 2.14.A.4, p. 03 30 00-11 | 6.0 | ✅ pass |
| max_aggregate_in | ≤ 1 inch nominal | 03 30 00, 2.4.C.1, p. 03 30 00-5 | 1.0 | ✅ pass |
| slump_in | ≤ 5 in. (for concrete with verified slump of 2 to 4 in. before adding HRWR or plasticizing admixture) | 03 30 00, 2.14.A.3, p. 03 30 00-11 | 5 | ⚠️ unclear |

**Summary: 3 pass, 1 fail, 3 unclear.** Do not approve as submitted: the 28-day strength is 500 psi short of the foundation-wall minimum.

### Why each unclear is unclear

- **Cement:** the spec says ASTM C 150 **Type I**; the submittal is dual-rated **Type I/II**. Type I/II cement normally meets Type I, but the spec doesn't say so, so it's the engineer's call. Not a pass.
- **Fly ash:** `2.13.B` says to reduce portland cement "by not less than 40 percent", then lists "Fly Ash: 25 percent" without saying maximum or minimum. 25% fly ash alone can't produce a 40% reduction. The paragraph is internally ambiguous, and the submitted value equals the number, so a naive check would pass it.
- **Slump:** the 5-inch limit in `2.14.A.3` applies only to concrete with a verified 2 to 4 inch slump before a high-range water reducer or plasticizer is added. The submittal lists no admixtures. (`2.5.C.4.b` separately requires 3 in. ± 1/2 in. before job-site HRWR.)

### Queries and retrieved cites

Each property also got the pinned `03 30 00, 2.14.A, p. 03 30 00-11`.

| Property | Query | Top 8 retrieved (rank order) |
|---|---|---|
| cement | `portland cement type ASTM C 150` | 1. 03 30 00, 2.4.A, p. 03 30 00-4<br>2. 40 20 40, 1.3.F, p. 40 20 40-1<br>3. 33 05 16, 2.9, p. 33 05 16-3<br>4. 03 30 00, 2.12.B, p. 03 30 00-10<br>5. 03 30 00, 2.12.A, p. 03 30 00-10<br>6. 40 20 90, 2.7, p. 40 20 90-2<br>7. 40 20 40, 2.6.A, p. 40 20 40-2<br>8. 40 20 40, 2.6.G, p. 40 20 40-3 |
| fly_ash_percent | `fly ash percent of cementitious materials limit` | 1. 03 30 00, 2.13.B, p. 03 30 00-10<br>2. 03 30 00, 2.4.A, p. 03 30 00-4<br>3. 03 30 00, 1.3, p. 03 30 00-1<br>4. 03 30 00, 2.14.B, p. 03 30 00-11<br>5. 03 30 00, 2.14.A, p. 03 30 00-11<br>6. 03 30 00, 2.13.C, p. 03 30 00-10<br>7. 03 30 00, 2.14.C, p. 03 30 00-11<br>8. 03 30 00, 2.13.F, p. 03 30 00-11 |
| water_cement_ratio | `foundation walls maximum water-cementitious materials ratio` | 1. 03 30 00, 2.14.A, p. 03 30 00-11<br>2. 33 05 16, 2.3.B, p. 33 05 16-2<br>3. 03 30 00, 2.14.B, p. 03 30 00-11<br>4. 03 30 00, 3.9.V, p. 03 30 00-18<br>5. 03 30 00, 3.18.I, p. 03 30 00-24<br>6. 03 30 00, 2.14.C, p. 03 30 00-11<br>7. 03 05 10, 3.2.A, p. 03 05 10-1<br>8. 03 30 00, 2.13.B, p. 03 30 00-10 |
| strength_28_day_psi | `foundation walls minimum compressive strength 28 days psi` | 1. 03 30 00, 2.14.A, p. 03 30 00-11<br>2. 33 05 16, 3.3.A, p. 33 05 16-6<br>3. 05 50 00, 2.5.J, p. 05 50 00-4<br>4. 33 05 16, 2.10.B, p. 33 05 16-4<br>5. 03 30 00, 2.14.B, p. 03 30 00-11<br>6. 03 05 10, 3.1.C, p. 03 05 10-1<br>7. 40 07 64, 2.1.O, p. 40 07 64-4<br>8. 03 30 00, 3.9.Q, p. 03 30 00-17 |
| air_content_percent | `foundation walls air content percent` | 1. 03 30 00, 2.14.A, p. 03 30 00-11<br>2. 03 30 00, 2.14.B, p. 03 30 00-11<br>3. 05 12 00, 2.1.B, p. 05 12 00-3<br>4. 03 30 00, 2.14.C, p. 03 30 00-11<br>5. 03 30 00, 2.13.B, p. 03 30 00-10<br>6. 05 12 00, 2.1.A, p. 05 12 00-3<br>7. 26 56 19, 2.3.F, p. 26 56 19-2<br>8. 31 23 16, 3.6, p. 31 23 16-7 |
| max_aggregate_in | `maximum coarse aggregate size inch` | 1. 03 30 00, 2.4.C, p. 03 30 00-5<br>2. 03 30 00, 2.4.D, p. 03 30 00-5<br>3. 31 20 00, 2.4, p. 31 20 00-3<br>4. 31 23 33, 2.3.A, p. 31 23 33-2<br>5. 03 30 00, 2.14.A, p. 03 30 00-11<br>6. 32 15 40, 3.5, p. 32 15 40-4<br>7. 32 15 40, 2.1.A, p. 32 15 40-2<br>8. 03 30 00, 2.14.B, p. 03 30 00-11 |
| slump_in | `foundation walls slump limit inches` | 1. 03 30 00, 2.14.A, p. 03 30 00-11<br>2. 03 30 00, 3.9.Q, p. 03 30 00-17<br>3. 31 23 33, 3.13.A, p. 31 23 33-6<br>4. 03 30 00, 2.14.B, p. 03 30 00-11<br>5. 03 30 00, 2.14.C, p. 03 30 00-11<br>6. 03 30 00, 3.1.C, p. 03 30 00-12<br>7. 03 30 00, 3.9.V, p. 03 30 00-18<br>8. 02 41 00, 3.5.C, p. 02 41 00-3 |

### Lessons from building it

- **Check properties together, not one by one.** On the first run each property was judged alone, and air content came back *unclear*: its requirement is written "for 1-inch nominal maximum aggregate size" and the model couldn't see that the same submittal lists 1.0 in. Passing the full submittal as context fixed it (now a pass: 6.0% is inside 4.5% to 7.5%). The model stayed cautious when it lacked context, which is the right failure direction.
- **Pin the element's paragraph.** Retrieval found `2.14.A` for most queries anyway, but not at #1 for aggregate size or fly ash. Pinning makes the foundation-wall values deterministic rather than a retrieval outcome.
