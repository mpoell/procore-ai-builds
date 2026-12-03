# Procore AI builds

Three builds promised on 11/25, shipped 12/2.

## The three promised builds

**1. Procore sandbox MCP server** ([4-procore-sandbox-mcp](4-procore-sandbox-mcp/), built on [2-spec-search](2-spec-search/))
From one prompt in Claude Desktop, it finds a conflict between the spec book and sheet S-001, checks the RFI log for a duplicate, drafts the RFI, and creates it in the Procore sandbox only after approval. The conflict is planted for the demo. **[Watch the 3-minute recording](https://drive.google.com/file/d/1WVcJpr-IhtEqcJC9mAzqx3FlpXPeFgbw/view?usp=sharing)**

**2. Spec search scorecard** ([2-spec-search](2-spec-search/) and [3-evals](3-evals/))
Paragraph-level recall at 5 went from 17 of 20 with embeddings alone to 20 of 20 with hybrid search plus reranking, with 24 of 24 answers correct, zero wrong-and-confident answers, and 5 of 6 correct on the held-out set. The spec book is a public bid set, the [technical specifications for the Timberland wastewater project](https://psc.ky.gov/pscecf/2022-00432/rateintervention%40ky.gov/08172023021845/KY0083755_Technical_Specifications_-_digitally_signed.pdf) filed with the Kentucky Public Service Commission. The S-001 sheet note is the only planted document.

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

I came into this with some coding background and a lot of hands-on AI use in my sales work, where I'd built my own tools with Claude. I hadn't built an MCP server, a retrieval pipeline, an eval or an OAuth integration. All of it was new to me as of 11/25. These are the mechanics I can now explain and build:

- **How models and agents work.** Tokens and context windows, embeddings, next-token prediction, and the agent loop, where the model asks for a tool and the app runs it.
- **MCP on the wire.** JSON-RPC over stdio, what initialize, tools/list and tools/call actually send, watched in the MCP Inspector and then run in Claude Desktop.
- **Retrieval over construction documents.** Parsing a spec book by section, article and paragraph, chunking along that structure, embeddings vs BM25, rank fusion, reranking, and answers that cite their source or say "not in the spec book."
- **Evals.** A frozen golden set with held-out questions, recall at 5 at the section and paragraph level, a grader I spot-checked by hand, and a wrong-and-confident count. Hybrid search alone fixed two questions and broke two. Reranking took paragraph recall from 17 of 20 to 20 of 20.
- **Procore's platform.** The Developer Sandbox, the OAuth authorization code flow done by hand, single-use refresh tokens, pagination and rate limits, how RFIs and submittals move, and where webhooks and per-user permissions come in for a hosted version.
- **Tool design.** Six task-shaped tools with one gated write beat a big surface. With two servers exposing the same search tool, the agent wandered for about 18 calls. Scoped to one server, it took about 8.
- **Consumption pricing.** Credits split into a fixed indexing floor and variable use, so what you index and when moves year 1 as much as adoption does. Indexing in waves cuts the base case by 243,000 credits.
