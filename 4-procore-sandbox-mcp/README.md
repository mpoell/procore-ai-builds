# Procore sandbox MCP server (Build 5)

An MCP server that lets Claude Desktop read and write a Procore project through Procore's Developer Sandbox, with the spec book search from Build 3 on the same server. Sandbox only, dummy data only: the projects, RFIs and submittals are test records in a Procore sandbox company, and nothing here touches a production Procore account.

## Demo

**[3-minute recording](https://drive.google.com/file/d/1WVcJpr-IhtEqcJC9mAzqx3FlpXPeFgbw/view?usp=sharing)**

One prompt in Claude Desktop, with only `procore-sandbox` turned on:

1. `search_specs` finds sheet S-001 Note 3.1 (4000 psi) against spec 03 30 00, 2.14.A.1 (4500 psi) for the foundation walls. The conflict is planted (see below).
2. `list_rfis` finds no existing RFI on it.
3. Claude drafts the RFI, citing both sources, and I approve it.
4. `create_rfi` creates RFI 10 in the Sandbox Test Project.

RFIs 8 and 9 were earlier takes that I deleted. Procore doesn't reuse RFI numbers, so the demo's RFI is 10.

## What it does

Six tools, over stdio:

| Tool | Kind | What it returns |
|---|---|---|
| `list_projects` | read | Name and ID of each project the account can see |
| `list_rfis` | read | Number, subject, status, ball in court, due date (with days overdue); optional status filter |
| `get_rfi` | read | One RFI in full: question, every answer, spec section, drawing, reference |
| `list_submittals` | read | Number, title, spec section, status |
| `create_rfi` | write | Creates a real RFI in the sandbox project's log |
| `search_specs` | read, local | Top 5 passages from the spec book and drawing notes, with citations, imported from `2-spec-search` |

So one conversation can go from "what's open on 03 30 00?" to "what does the spec say?" to "draft and file an RFI", and each step cites where its answer came from.

### The planted conflict

The search index now also holds one dummy drawing sheet, `2-spec-search/drawings/S-001_general_notes.txt`, standing in for the structural general notes on sheet S-001. **The conflict in it is planted for the demo.** Note 3.1 says foundation walls need 4000 psi at 28 days; spec section 03 30 00, 2.14.A.1 says 4500 psi. Nothing about it is real. The first line of the file says so; that line is skipped when indexing, so Claude has to find the conflict by reading both sources.

The sheet is indexed with `discipline: structural` and `sheet: S-001`, and the sheet number fills the section slot, so it cites as `[S-001, Note 3]`. A search for "foundation wall concrete strength" returns both:

```
[S-001, Note 3]
SHEET S-001 STRUCTURAL GENERAL NOTES > 3. CAST-IN-PLACE CONCRETE
3.1 Foundation walls: normal-weight concrete, minimum compressive strength 4000 psi at 28 days.

[03 30 00, 2.14.A, p. 03 30 00-11]
... > 2.14 CONCRETE MIXTURES FOR BUILDING ELEMENTS > Paragraph A (Footings, Foundation Walls)
1. Minimum Compressive Strength: 4500 psi at 28 days.
```

In the demo, Claude finds the two sources that disagree, drafts an RFI citing both, and files it with `create_rfi` once the draft is approved.

## One `create_rfi` call, on the wire

1. **Claude decides to call the tool.** The user has approved the draft in chat. Claude Desktop's model emits a `create_rfi` tool call with `project_id`, `subject`, `question`, `due_date` and optional `drawing_number` and `reference`.
2. **Claude Desktop sends it to the server.** It writes a JSON-RPC `tools/call` message to the stdin of `server.py`, which it started with `uv --directory .../4-procore-sandbox-mcp run server.py`. stdout carries only protocol messages; all logging goes to stderr.
3. **The server checks the input before any network call.** It refuses if the base URL isn't `https://sandbox.procore.com`, if subject or question is empty, or if the due date isn't `YYYY-MM-DD` or is in the past.
4. **The client gets a valid access token.** `procore_client.token()` takes a lock, reads `~/.procore-sandbox-tokens.json`, and refreshes if the token expires within 5 minutes (see below).
5. **It checks for a duplicate.** `GET /rest/v1.0/projects/{id}/rfis`, every page, with `Authorization: Bearer ...` and `Procore-Company-Id`. If an RFI already has the same subject, the call stops and says which one. If the project 404s, the error lists the projects that do exist.
6. **It builds the body.** The four people and company IDs (RFI manager, assignee, received from, responsible contractor) come from `create_rfi_request.json`, the request that created RFI 6. Subject, question, due date, drawing and reference come from the approved draft.
7. **It posts.** `POST /rest/v1.0/projects/{id}/rfis` with `{"rfi": {...}}`, after a second sandbox check in the client. A 401 triggers one forced refresh and a retry; a 429 waits for `X-Rate-Limit-Reset` (up to 3 times); a 400, 403, 404 or 422 becomes a short message the model can act on.
8. **The result goes back to Claude.** The server turns Procore's response into text (new number, Procore ID, status, ball in court, due date) and returns it as the JSON-RPC result. Claude tells the user, and `get_rfi` on the new number confirms it landed. RFI 7 was created this way, and so was RFI 10 in the demo.

## Auth and refresh

- **One-time login.** Done once, outside this server, with the OAuth Authorization Code grant and the out-of-band redirect (`urn:ietf:wg:oauth:2.0:oob`). I opened the authorize URL in a browser, signed in to the sandbox, approved the app, copied the code Procore showed, and exchanged it with a POST to `https://login-sandbox.procore.com/oauth/token`. The token pair is saved to `~/.procore-sandbox-tokens.json` with mode 600. The client ID, client secret and company ID live in the repo-root `.env`, which is git-ignored and loaded at runtime with python-dotenv.
- **Refresh 5 minutes early.** Before each call the client compares `created_at + expires_in` with the clock. Inside 5 minutes of expiry, it posts `grant_type=refresh_token` to `https://login-sandbox.procore.com/oauth/token`.
- **Refresh tokens are single use, so the new pair is saved first.** Once Procore issues a new pair, the old refresh token is dead. The client writes the new pair to a temp file, fsyncs it and renames it over the old one (mode 0600) before using the new access token. A crash can't leave a half-written file or lose the only working refresh token.
- **A lock around refresh.** Two tool calls running at once must not both spend the same refresh token; the second would fail and the user would have to log in again.
- **A 401 gets one forced refresh and one retry,** in case the token was revoked early. If that also fails, the message says to run the OAuth login again.
- **Nothing prints or returns a secret.** Error messages carry Procore's error text and HTTP status, never a token, and the token file and `.env` are never committed.

The token from the initial login had expired by the time the server first ran. The first call refreshed it, and the token file's timestamp matches that first call.

## Task-shaped tools vs a discovery layer

The community server [TylerIlunga/procore-mcp-server](https://github.com/TylerIlunga/procore-mcp-server) registers 7 discovery tools by default: `procore_discover_categories`, `procore_discover_endpoints`, `procore_search_endpoints`, `procore_get_endpoint_details`, `procore_api_call`, `procore_get_config` and `procore_set_config`. The model finds an endpoint, reads its parameter schema and calls it through `procore_api_call`, so it covers the whole API. An opt-in mode registers one tool per operation: 2,929 tools, which its README puts at about 1.2M tokens of tool definitions, more than a context window holds.

This server is the other end: six task-shaped tools for one workflow, plain-text results, and one write behind an approval. That means fewer calls and fewer wrong turns, but it only covers what I built. In more detail:

- **Fewer wrong turns.** With five tools the model picks the right one from the name and docstring. With a discovery layer it has to search, read an endpoint schema, build a request, and often retry, which costs turns and tokens and gives more ways to go wrong.
- **Answers shaped for the job.** `list_rfis` returns ball in court and days overdue as one line per RFI, not Procore's raw JSON. `list_submittals` reads the spec section out of the title, because this sandbox leaves `specification_section` empty. A generic tool would hand the model the raw record and leave that work to it.
- **Guardrails where they matter.** `create_rfi` refuses outside the sandbox, refuses duplicate subjects and past due dates, and its description says it creates a real record and must only be called after the user approves the draft. A generic "call any endpoint" tool can't carry rules like that for each write.
- **Errors the model can act on.** A 404 on a project lists the projects that exist; an unknown RFI number lists the numbers that do.
- **The cost:** anything outside these tools (drawings, daily logs, change events) needs new code. For a demo and for the workflows that matter most, that's the right trade. A discovery layer fits better when you don't yet know what users will ask for.

## What broke and how it was fixed

- **`get_rfi` rejected `number=6`.** The tool took a string, and the Inspector sent an integer. A model can do the same, so it now accepts either and strips prefixes like "RFI #".
- **Reusing the starter request would have duplicated RFI 6.** `create_rfi_request.json` is the exact request that created RFI 6. `create_rfi` now reads only the four people and company IDs from it, and refuses any subject that already exists. The refusal was tested by sending RFI 6's subject again: nothing was created.
- **The sandbox doesn't fill in spec sections.** `specification_section` is empty on these RFIs and submittals, so the section is read from the end of the title (", 03 30 00").
- **The starter token refresh could lose the refresh token.** It wrote the file in place with no lock, so a crash mid-write, or two calls refreshing at once, could spend the single-use refresh token and leave nothing valid. Fixed with the atomic write and lock above. It also called `raise_for_status()`, which surfaces a raw HTTP error; a failed refresh now says to rerun the login.
- **Only `ToolError` reaches the model.** In MCP Python SDK v2, any other exception shows up as a bare "Error executing tool". Every Procore failure is raised as `ProcoreError` and converted to `ToolError`, so the model sees the actual reason.
- **Two servers with the same tool confused the first rehearsal.** Both Claude Desktop servers were on, and both expose `search_specs`, so Claude mixed the Build 2 dummy logs with Procore and made about 18 calls. Turning `construction-logs` off for the demo chat kept it on one server, at about 8 calls. Overlapping tools across servers make tool choice unpredictable.

## How to run

Needs [uv](https://docs.astral.sh/uv/), Python 3.11 or later, a Procore Developer Sandbox app, and the token file from its OAuth login. `.env` in the repo root holds `PROCORE_CLIENT_ID`, `PROCORE_CLIENT_SECRET` and `PROCORE_COMPANY_ID`. `search_specs` needs the index built once: `cd ../2-spec-search && uv run python parse.py`.

Claude Desktop (`~/Library/Application Support/Claude/claude_desktop_config.json`):

```json
"procore-sandbox": {
  "command": "/opt/homebrew/bin/uv",
  "args": ["--directory", "/path/to/procore-ai-builds/4-procore-sandbox-mcp", "run", "server.py"]
}
```

One tool from the Inspector CLI:

```bash
npx @modelcontextprotocol/inspector --cli uv --directory . run server.py \
  --method tools/call --tool-name search_specs --tool-arg "query=foundation wall concrete strength"
```

## Next

- **Per-user OAuth for a hosted version.** Today one token file on one laptop means every call acts as one sandbox user. A hosted server would run the authorization-code flow per user (MCP's OAuth support on a remote HTTP transport), store each user's token pair encrypted server side, and refresh per user under the same save-first, one-refresh-at-a-time rules. Procore's own permissions then apply to each person: a 403 means that user can't do that, which is the right answer.
- **Webhooks on new submittals.** Instead of waiting to be asked, subscribe to Procore's submittal create events. When a submittal lands, run the Build 3 submittal check against the spec book (and the drawing notes) and post the pass, fail and unclear table back for the reviewer, with citations. A conflict like the S-001 one would surface the day the mix design arrives, not at the pour.
- **Check drawing-note citations.** `answer.py`'s citation checker only recognizes spec book citations, so a citation like `[S-001, Note 3]` isn't checked yet.
