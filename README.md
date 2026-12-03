# Procore AI builds

Three builds promised on 11/25, shipped 12/2.

## The three promised builds

**1. Procore sandbox MCP server** ([4-procore-sandbox-mcp](4-procore-sandbox-mcp/), built on [2-spec-search](2-spec-search/))
From one prompt in Claude Desktop, it finds a conflict between the spec book and sheet S-001, checks the RFI log for a duplicate, drafts the RFI, and creates it in the Procore sandbox only after approval. The conflict is planted for the demo. **[Watch the 3-minute recording](https://drive.google.com/file/d/1WVcJpr-IhtEqcJC9mAzqx3FlpXPeFgbw/view?usp=sharing)**

**2. Spec search scorecard** ([2-spec-search](2-spec-search/) and [3-evals](3-evals/))
Paragraph-level recall at 5 went from 17 of 20 with embeddings alone to 20 of 20 with hybrid search plus reranking, with 24 of 24 answers correct, zero wrong-and-confident answers, and 5 of 6 correct on the held-out set.

**3. Credit model** ([5-credit-model](5-credit-model/))
For a 20-project GC, the base case is about 104,000 to 186,000 credits a month at full use and 1.0M to 1.6M in year 1. Credits only, no prices.

## Supporting build

**Construction MCP server** ([1-construction-mcp](1-construction-mcp/))
A small MCP server over dummy RFI and submittal logs, watched on the wire in the MCP Inspector: initialize, tools/list and tools/call, message by message. It also exposes `search_specs` from 2-spec-search.

The folder READMEs use the build numbers from the original plan: 1-construction-mcp is Build 2, 2-spec-search is Build 3, 3-evals is Build 4, 4-procore-sandbox-mcp is Build 5 and 5-credit-model is Build 6.

## How to run each one

All need [uv](https://docs.astral.sh/uv/) and Python 3.11 or later. Builds that call Claude read `ANTHROPIC_API_KEY` from a `.env` in the repo root, which is git-ignored. Each folder README has the full steps.

**Spec search** (build the index once; the sandbox server, the evals and `search_specs` all use it)

```bash
cd 2-spec-search
uv run python parse.py
uv run python search.py "maximum aggregate size"
uv run python answer.py "What type of portland cement is required?"
uv run python submittal.py
```

**Evals** (re-grade the saved runs with no API key, or rerun a version)

```bash
cd 3-evals
python3 grade.py runs/emb_only.jsonl runs/hybrid.jsonl runs/rerank.jsonl runs/rerank_held_out.jsonl
uv run --project ../2-spec-search python run.py rerank
```

**Procore sandbox MCP server** (needs a Procore Developer Sandbox app, its OAuth token file, and `PROCORE_CLIENT_ID`, `PROCORE_CLIENT_SECRET` and `PROCORE_COMPANY_ID` in `.env`)

```bash
cd 4-procore-sandbox-mcp
npx @modelcontextprotocol/inspector --cli uv --directory . run server.py \
  --method tools/call --tool-name search_specs --tool-arg "query=foundation wall concrete strength"
```

**Credit model** (standard library only, no API calls; edit `inputs.csv` to change any input)

```bash
cd 5-credit-model
uv run model.py
```

**Construction MCP server**

```bash
cd 1-construction-mcp
uv run seed.py
npx @modelcontextprotocol/inspector uv --directory . run server.py
```

## What I learned

- **Reranking moved retrieval more than hybrid search did.** Hybrid fixed two questions and broke two; a cross-encoder rescoring the top 30 took paragraph recall from 17 of 20 to 20 of 20.
- **Fewer, task-shaped tools beat a bigger surface.** With two servers both exposing `search_specs`, the agent wandered for about 18 calls; scoped to one server it took about 8.
- **Credits split into a fixed indexing floor and variable use,** so what you index and when moves year 1 as much as adoption does. Indexing in waves cuts the base case by 243,000 credits.
