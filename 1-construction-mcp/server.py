"""construction-logs: an MCP server over a dummy RFI and submittal log.

Runs over stdio, so stdout belongs to the MCP protocol. All logging goes
to stderr. Run `uv run seed.py` first to create construction.db.
"""

import logging
import re
import sqlite3
import sys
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
READ_ONLY = ToolAnnotations(read_only_hint=True, open_world_hint=False)
SPEC_SECTION = re.compile(r"^\d{2} \d{2} \d{2}$")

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
