# construction-logs (Build 2)

## Captured on the wire

Captured Mon 11/30/26 in the MCP Inspector (mcp-inspector 2.13.0) over stdio. Server on MCP Python SDK 2.3.0.

- The session opened with `initialize`. Both sides agreed on MCP specification version 2025-11-25.
- Every response carries the `id` of the request it answers (initialize 0, tools/list 2, tools/call 9).
- `tools/list` returns each tool's docstring as its `description`, an `inputSchema` built from the Python type hints, an `outputSchema` because each tool returns a string, and `readOnlyHint: true`.
- A failed call comes back as a normal result with `isError: true` and a message the model can act on, not a protocol error.

### initialize (client to server)

Params:

```json
{
  "protocolVersion": "2025-11-25",
  "capabilities": {
    "sampling": {},
    "elicitation": {
      "form": {},
      "url": {}
    },
    "roots": {
      "listChanged": true
    },
    "tasks": {
      "list": {},
      "cancel": {},
      "requests": {
        "sampling": {
          "createMessage": {}
        },
        "elicitation": {
          "create": {}
        }
      }
    },
    "extensions": {
      "io.modelcontextprotocol/tasks": {},
      "io.modelcontextprotocol/ui": {
        "mimeTypes": [
          "text/html;profile=mcp-app"
        ],
        "elicitation": {}
      },
      "io.modelcontextprotocol/skills": {}
    }
  },
  "clientInfo": {
    "name": "mcp-inspector",
    "version": "2.13.0"
  }
}
```

Response:

```json
{
  "jsonrpc": "2.0",
  "id": 0,
  "result": {
    "capabilities": {
      "prompts": {
        "listChanged": false
      },
      "resources": {
        "listChanged": false,
        "subscribe": false
      },
      "tools": {
        "listChanged": false
      }
    },
    "protocolVersion": "2025-11-25",
    "serverInfo": {
      "name": "construction-logs",
      "version": ""
    }
  }
}
```

### tools/list

Params:

```json
{
  "_meta": {
    "progressToken": 2
  }
}
```

Response:

```json
{
  "jsonrpc": "2.0",
  "id": 2,
  "result": {
    "tools": [
      {
        "annotations": {
          "openWorldHint": false,
          "readOnlyHint": true
        },
        "description": "List open RFIs (requests for information), soonest due first.\n\n    Use this to see what RFIs are outstanding or to find overdue ones. Set\n    overdue_only to true to return only open RFIs past their due date.\n    Closed and draft RFIs are not included.\n\n    Returns one line per RFI: number, due date (with days overdue), spec\n    section, subject, and who has the ball in court.\n    ",
        "inputSchema": {
          "properties": {
            "overdue_only": {
              "default": false,
              "title": "Overdue Only",
              "type": "boolean"
            }
          },
          "type": "object",
          "title": "list_open_rfisArguments"
        },
        "name": "list_open_rfis",
        "outputSchema": {
          "properties": {
            "result": {
              "title": "Result",
              "type": "string"
            }
          },
          "required": [
            "result"
          ],
          "type": "object",
          "title": "list_open_rfisOutput"
        }
      },
      {
        "annotations": {
          "openWorldHint": false,
          "readOnlyHint": true
        },
        "description": "Get the full details of one submittal by its number, for example 'S-007'.\n\n    Use this when you already know the submittal number. If you only know the\n    title or spec section, call search_logs first to find the number.\n\n    Returns the number, title, spec section, status, ball in court and due\n    date (with days overdue if it is late and not yet approved).\n    ",
        "inputSchema": {
          "properties": {
            "number": {
              "title": "Number",
              "type": "string"
            }
          },
          "required": [
            "number"
          ],
          "type": "object",
          "title": "get_submittalArguments"
        },
        "name": "get_submittal",
        "outputSchema": {
          "properties": {
            "result": {
              "title": "Result",
              "type": "string"
            }
          },
          "required": [
            "result"
          ],
          "type": "object",
          "title": "get_submittalOutput"
        }
      },
      {
        "annotations": {
          "openWorldHint": false,
          "readOnlyHint": true
        },
        "description": "Search both the RFI log and the submittal log by keyword or spec section.\n\n    Use this to find items when you know a topic ('rebar', 'curtain wall')\n    or a spec section number like '03 30 00', but not the item number.\n    Matches against RFI subjects, submittal titles, and spec sections.\n    Read the specs://index resource for the list of valid spec sections.\n\n    Returns one line per match: which log it came from, number, spec\n    section, status and subject/title.\n    ",
        "inputSchema": {
          "properties": {
            "text": {
              "title": "Text",
              "type": "string"
            }
          },
          "required": [
            "text"
          ],
          "type": "object",
          "title": "search_logsArguments"
        },
        "name": "search_logs",
        "outputSchema": {
          "properties": {
            "result": {
              "title": "Result",
              "type": "string"
            }
          },
          "required": [
            "result"
          ],
          "type": "object",
          "title": "search_logsOutput"
        }
      },
      {
        "annotations": {
          "openWorldHint": false,
          "readOnlyHint": true
        },
        "description": "Draft a new RFI for a person to review before it is submitted.\n\n    Use this when the user wants to raise a new question to the design team.\n    spec_section must look like '03 30 00'. Check search_logs first so you\n    don't draft a duplicate of an existing RFI.\n\n    Returns the formatted draft only. It does NOT create, save or send\n    anything. Tell the user it still needs their review.\n    ",
        "inputSchema": {
          "properties": {
            "subject": {
              "title": "Subject",
              "type": "string"
            },
            "spec_section": {
              "title": "Spec Section",
              "type": "string"
            },
            "question": {
              "title": "Question",
              "type": "string"
            }
          },
          "required": [
            "subject",
            "spec_section",
            "question"
          ],
          "type": "object",
          "title": "draft_rfiArguments"
        },
        "name": "draft_rfi",
        "outputSchema": {
          "properties": {
            "result": {
              "title": "Result",
              "type": "string"
            }
          },
          "required": [
            "result"
          ],
          "type": "object",
          "title": "draft_rfiOutput"
        }
      }
    ]
  }
}
```

### tools/call: get_submittal with a number that doesn't exist

Params:

```json
{
  "name": "get_submittal",
  "arguments": {
    "number": "S-999"
  },
  "_meta": {
    "progressToken": 9
  }
}
```

Response:

```json
{
  "jsonrpc": "2.0",
  "id": 9,
  "result": {
    "content": [
      {
        "text": "Error executing tool get_submittal: No submittal numbered 'S-999'. Submittal numbers look like 'S-007'. Use search_logs with a title word or spec section to find the right number.",
        "type": "text"
      }
    ],
    "isError": true
  }
}
```

## How to run

Needs [uv](https://docs.astral.sh/uv/) and Python 3.11 or later. `seed.py` creates `construction.db` with dummy RFI and submittal logs; run it again any time to reset the data. Then open the server in the MCP Inspector:

```bash
cd 1-construction-mcp
uv run seed.py
npx @modelcontextprotocol/inspector uv --directory . run server.py
```

`search_specs` also needs the spec index built once: `cd ../2-spec-search && uv run python parse.py`.

## search_specs (added in Build 3)

`search_specs(query, section=None)` searches the project spec book and returns the top 5 passages, each with its citation, for example `[03 30 00, 2.14.A, p. 03 30 00-11]`, then its path and text. It reuses the hybrid index from `../2-spec-search` (embeddings plus BM25). See that folder's README for how the index is built.

- **When the model uses it:** the docstring says to use `search_specs` for what the spec book requires and `search_logs` for what has happened (RFIs, submittals, status). To check a submittal, call both.
- **Fast startup:** the index loads on the first call, not at startup. `initialize` takes about 0.5 s. The first `search_specs` call takes about 3 s; later calls take about 0.02 s.
- **Clean stdout:** stdout carries the MCP protocol, so the ML libraries' output goes to stderr and progress bars are off. If the embedding model is already cached, Hugging Face runs offline.
- **Expected failures return `isError: true`** with a message the model can act on: empty query, a section not in `NN NN NN` form, a section not in the book (the message lists the book's sections), or a missing index (the message says to run `parse.py`).
- **Setup:** run `uv run python parse.py` in `2-spec-search` once to build `chunks.json`. The server finds it by absolute path, so moving `2-spec-search` breaks this tool.

Tested end to end with the MCP Python SDK client over stdio, launched from `/`: every stdout line was valid JSON-RPC.

## Tested in Claude Desktop

Question asked:

> Our concrete sub submitted a foundation wall mix at 4,000 psi. Does that meet the spec book, and is there already an RFI or submittal about it?

Tool calls, in order:

1. `search_specs("foundation wall concrete compressive strength")`: ranked 03 30 00 2.14.A first (4,500 psi minimum).
2. `search_logs("foundation wall")`: no matches.
3. `search_logs("03 30 00")`
4. `get_submittal("S-001")`
5. `search_logs("mix")`
6. `list_open_rfis`

Result:

- It answered no and cited 03 30 00 2.14.A.
- It found no RFI on foundation wall strength.
- It flagged that the approved submittal S-001 would conflict with the spec book if it included this mix.
- It cited 1.6.H (removal and replacement at the contractor's cost) and 3.9.Q (no backfill until the concrete reaches its 28-day strength).
- It offered to draft an RFI and did not create one.
