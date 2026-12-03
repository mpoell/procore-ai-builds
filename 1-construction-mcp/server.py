"""construction-logs: an MCP server over a dummy RFI and submittal log.

Runs over stdio, so stdout belongs to the MCP protocol. All logging goes
to stderr. Run `uv run seed.py` first to create construction.db.
"""

import contextlib
import importlib.util
import logging
import os
import re
import sqlite3
import sys
import threading
from datetime import date
from pathlib import Path

from mcp.server import MCPServer  # SDK v2. On v1: from mcp.server.fastmcp import FastMCP
from mcp.server.mcpserver.exceptions import ResourceError, ToolError
from mcp.types import ToolAnnotations

logging.basicConfig(stream=sys.stderr, level=logging.INFO,
                    format="%(asctime)s %(levelname)s %(name)s: %(message)s")
log = logging.getLogger("construction-logs")

# Absolute path: Claude Desktop does not start the server in this folder.
DB = Path(__file__).parent / "construction.db"
# The spec-book index from Build 3 (2-spec-search): chunks.json + cached embeddings.
SPEC_SEARCH_DIR = Path(__file__).resolve().parent.parent / "2-spec-search"
READ_ONLY = ToolAnnotations(read_only_hint=True, open_world_hint=False)
SPEC_SECTION = re.compile(r"^\d{2} \d{2} \d{2}$")
SPEC_SECTION_LOOSE = re.compile(r"^\d{2} ?\d{2} ?\d{2}(\.\d+)?$")  # '03 30 00', '033000', '09 90 00.10'
SPEC_TOP_K = 5

_spec_index = None
_spec_lock = threading.Lock()

mcp = MCPServer("construction-logs")


def query(sql: str, args: tuple = ()) -> list[dict]:
    """Run a read query. Raises ToolError (shown to the model) on any DB problem."""
    if not DB.exists():
        raise ToolError(f"Database not found at {DB}. Run `uv run seed.py` in the project folder.")
    try:
        con = sqlite3.connect(DB)
        con.row_factory = sqlite3.Row
        try:
            return [dict(r) for r in con.execute(sql, args)]
        finally:
            con.close()
    except sqlite3.Error as e:
        log.exception("query failed")
        raise ToolError(f"Database error: {e}") from e


def due_label(due: str) -> str:
    """'2026-11-23 (6 days overdue)', '2026-11-29 (due today)' or just the date."""
    days = (date.fromisoformat(due) - date.today()).days
    if days < 0:
        return f"{due} ({-days} day{'s' if days != -1 else ''} overdue)"
    if days == 0:
        return f"{due} (due today)"
    return due


@mcp.tool(annotations=READ_ONLY)
def list_open_rfis(overdue_only: bool = False) -> str:
    """List open RFIs (requests for information), soonest due first.

    Use this to see what RFIs are outstanding or to find overdue ones. Set
    overdue_only to true to return only open RFIs past their due date.
    Closed and draft RFIs are not included.

    Returns one line per RFI: number, due date (with days overdue), spec
    section, subject, and who has the ball in court.
    """
    sql = ("SELECT number, subject, spec_section, ball_in_court, due_date "
           "FROM rfis WHERE status = 'open'")
    if overdue_only:
        rows = query(sql + " AND due_date < ? ORDER BY due_date", (date.today().isoformat(),))
    else:
        rows = query(sql + " ORDER BY due_date")

    if not rows:
        return "No open RFIs are overdue." if overdue_only else "There are no open RFIs."
    heading = f"{len(rows)} {'overdue ' if overdue_only else ''}open RFI{'s' if len(rows) != 1 else ''}:"
    lines = [f"- {r['number']} · due {due_label(r['due_date'])} · {r['spec_section']} · "
             f"{r['subject']} · Ball in court: {r['ball_in_court']}" for r in rows]
    return "\n".join([heading, *lines])


@mcp.tool(annotations=READ_ONLY)
def get_submittal(number: str) -> str:
    """Get the full details of one submittal by its number, for example 'S-007'.

    Use this when you already know the submittal number. If you only know the
    title or spec section, call search_logs first to find the number.

    Returns the number, title, spec section, status, ball in court and due
    date (with days overdue if it is late and not yet approved).
    """
    number = number.strip().upper()
    found = query("SELECT * FROM submittals WHERE number = ?", (number,))
    if not found:
        raise ToolError(f"No submittal numbered {number!r}. Submittal numbers look like 'S-007'. "
                        "Use search_logs with a title word or spec section to find the right number.")
    s = found[0]
    due = due_label(s["due_date"]) if s["status"] != "approved" else s["due_date"]
    return (f"Submittal {s['number']}: {s['title']}\n"
            f"Spec section: {s['spec_section']}\n"
            f"Status: {s['status']}\n"
            f"Ball in court: {s['ball_in_court']}\n"
            f"Due: {due}")


@mcp.tool(annotations=READ_ONLY)
def search_logs(text: str) -> str:
    """Search both the RFI log and the submittal log by keyword or spec section.

    Use this to find items when you know a topic ('rebar', 'curtain wall')
    or a spec section number like '03 30 00', but not the item number.
    Matches against RFI subjects, submittal titles, and spec sections.
    Read the specs://index resource for the list of valid spec sections.
    This searches the logs only; for what the spec book requires, use search_specs.

    Returns one line per match: which log it came from, number, spec
    section, status and subject/title.
    """
    text = text.strip()
    if not text:
        raise ToolError("Search text is empty. Pass a word like 'concrete' or a spec section like '03 30 00'.")
    like = f"%{text}%"
    rows = (query("SELECT 'RFI' AS log, number, subject, spec_section, status FROM rfis "
                  "WHERE subject LIKE ? OR spec_section LIKE ? ORDER BY number", (like, like)) +
            query("SELECT 'Submittal' AS log, number, title AS subject, spec_section, status "
                  "FROM submittals WHERE title LIKE ? OR spec_section LIKE ? ORDER BY number",
                  (like, like)))
    if not rows:
        return (f"No RFIs or submittals match {text!r}. Try a shorter word, "
                "or read specs://index for valid spec sections.")
    lines = [f"- {r['log']} {r['number']} · {r['spec_section']} · {r['status']} · {r['subject']}"
             for r in rows]
    return "\n".join([f"{len(rows)} match{'es' if len(rows) != 1 else ''} for {text!r}:", *lines])


def spec_index_loaded():
    """Load the spec-book search index on first use (model load takes seconds; startup stays fast).

    stdout carries the MCP protocol, so anything the ML libraries print while loading is
    sent to stderr, and Hugging Face progress bars are off. If the embedding model is
    already cached, Hugging Face runs offline: no network call on a tool call.
    """
    global _spec_index
    with _spec_lock:
        if _spec_index is not None:
            return _spec_index
        search_py, chunks = SPEC_SEARCH_DIR / "search.py", SPEC_SEARCH_DIR / "chunks.json"
        if not search_py.exists() or not chunks.exists():
            raise ToolError(f"The spec book index is missing ({chunks}). Run `uv run python parse.py` "
                            f"in {SPEC_SEARCH_DIR} to build it.")
        os.environ.setdefault("HF_HUB_DISABLE_PROGRESS_BARS", "1")
        os.environ.setdefault("TRANSFORMERS_VERBOSITY", "error")
        os.environ.setdefault("TOKENIZERS_PARALLELISM", "false")
        hf_home = Path(os.environ.get("HF_HOME", Path.home() / ".cache" / "huggingface"))
        if (hf_home / "hub" / "models--BAAI--bge-small-en-v1.5").exists():
            os.environ.setdefault("HF_HUB_OFFLINE", "1")
        log.info("loading spec book index from %s", SPEC_SEARCH_DIR)
        try:
            # The MCP stdio transport holds its own handle on the real stdout, so this only
            # reroutes stray print()s from the ML libraries; protocol messages are unaffected.
            with contextlib.redirect_stdout(sys.stderr):
                spec = importlib.util.spec_from_file_location("spec_search", search_py)
                module = importlib.util.module_from_spec(spec)
                spec.loader.exec_module(module)
                _spec_index = module.SpecIndex(chunks)
        except Exception as e:
            log.exception("spec index failed to load")
            raise ToolError(f"Could not load the spec book index: {e}") from e
        log.info("spec book index ready: %d chunks", len(_spec_index.chunks))
        return _spec_index


@mcp.tool(annotations=READ_ONLY)
def search_specs(query: str, section: str | None = None) -> str:
    """Search the project spec book (the technical specifications) and the drawing sheet notes, and return the passages that answer the query.

    Use this for what the contract documents REQUIRE: materials, standards (e.g. 'ASTM C 150'),
    strengths, tolerances, test methods, curing, submittal requirements, execution rules.
    Use search_logs instead for what has HAPPENED on the project: existing RFIs and
    submittals, their status and who has the ball in court. To check a submittal or answer
    an RFI, call both: search_logs for the item, search_specs for the requirement.

    query: plain words or a standard number, e.g. 'foundation wall concrete strength'.
    section: optional spec section to search within, e.g. '03 30 00' (or '033000').

    Returns the top 5 passages from the spec book and drawing notes, best first. Each starts
    with its citation in brackets: spec book passages as (section, article.paragraph, page
    label, e.g. [03 30 00, 2.14.A, p. 03 30 00-11]), drawing notes as (sheet, note group,
    e.g. [S-001, Note 3]). Then its location path and text. Quote and cite these when
    answering. If no passage states what the user asked, say the spec book and drawing notes
    don't say; don't fill the gap.
    """
    query = query.strip()
    if not query:
        raise ToolError("Query is empty. Pass words like 'cement type' or a standard like 'ASTM C 150'.")
    if section is not None:
        section = section.strip()
        if not section:
            section = None
        elif not SPEC_SECTION_LOOSE.match(section):
            raise ToolError(f"Section {section!r} is not in the format 'NN NN NN' (for example '03 30 00'). "
                            "Leave section out to search the whole spec book.")
    index = spec_index_loaded()
    results = index.search(query, k=SPEC_TOP_K, section=section)
    if not results:
        sections = sorted({c["section"] for c in index.chunks})
        raise ToolError(f"Section {section!r} is not in this spec book. Sections in the book: "
                        f"{', '.join(sections)}. Or leave section out to search everything.")
    log.info("search_specs %r section=%s -> %s", query, section, [c["cite"] for c in results])
    blocks = [f"[{c['cite']}]\n{c['path']}\n{c['text']}" for c in results]
    scope = f" in section {results[0]['section']}" if section else ""
    return f"Top {len(results)} passages from the spec book and drawing notes for {query!r}{scope}:\n\n" + "\n\n---\n\n".join(blocks)


@mcp.tool(annotations=READ_ONLY)
def draft_rfi(subject: str, spec_section: str, question: str) -> str:
    """Draft a new RFI for a person to review before it is submitted.

    Use this when the user wants to raise a new question to the design team.
    spec_section must look like '03 30 00'. Check search_logs first so you
    don't draft a duplicate of an existing RFI.

    Returns the formatted draft only. It does NOT create, save or send
    anything. Tell the user it still needs their review.
    """
    subject, spec_section, question = subject.strip(), spec_section.strip(), question.strip()
    if not subject or not question:
        raise ToolError("Both subject and question are required to draft an RFI.")
    if not SPEC_SECTION.match(spec_section):
        raise ToolError(f"Spec section {spec_section!r} is not in the format 'NN NN NN' "
                        "(for example '03 30 00'). Read specs://index for the project's sections.")
    log.info("draft_rfi called for %s", spec_section)
    return ("DRAFT RFI (not submitted, needs review)\n"
            f"Subject: {subject}\n"
            f"Spec section: {spec_section}\n"
            f"Question: {question}")


@mcp.resource("specs://index", mime_type="text/plain")
def spec_index() -> str:
    """The project's spec sections that appear in the RFI or submittal log, one per line."""
    try:
        rows = query("SELECT DISTINCT spec_section FROM rfis UNION "
                     "SELECT spec_section FROM submittals ORDER BY spec_section")
    except ToolError as e:
        raise ResourceError(str(e)) from e
    return "\n".join(r["spec_section"] for r in rows)


if __name__ == "__main__":
    log.info("starting construction-logs over stdio (db: %s)", DB)
    mcp.run()  # stdio by default
