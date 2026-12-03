"""procore-sandbox: an MCP server over the Procore Developer Sandbox (dummy data only).

Five Procore tools (projects, RFIs, submittals, create RFI) plus search_specs from
2-spec-search, so one server runs the whole demo.

Runs over stdio, so stdout belongs to the MCP protocol. All logging goes to stderr.
"""

import contextlib
import importlib.util
import json
import logging
import os
import re
import sys
import threading
from datetime import date
from pathlib import Path

from mcp.server import MCPServer
from mcp.server.mcpserver.exceptions import ToolError
from mcp.types import ToolAnnotations

import procore_client as pc

logging.basicConfig(stream=sys.stderr, level=logging.INFO,
                    format="%(asctime)s %(levelname)s %(name)s: %(message)s")
log = logging.getLogger("procore-sandbox")

HERE = Path(__file__).resolve().parent
SPEC_SEARCH_DIR = HERE.parent / "2-spec-search"
# People and company IDs from the request that created RFI 6 in the sandbox.
RFI_TEMPLATE = HERE / "create_rfi_request.json"

READ = ToolAnnotations(read_only_hint=True, open_world_hint=True)
WRITE = ToolAnnotations(read_only_hint=False, destructive_hint=False, idempotent_hint=False,
                        open_world_hint=True)
RFI_STATUSES = ("draft", "open", "closed")
SPEC_AT_END = re.compile(r"(\d{2} \d{2} \d{2})\s*$")
SPEC_SECTION_LOOSE = re.compile(r"^\d{2} ?\d{2} ?\d{2}(\.\d+)?$")
SPEC_TOP_K = 5

mcp = MCPServer("procore-sandbox")


@contextlib.contextmanager
def procore_errors():
    """Turn client errors into ToolErrors, which reach the model as isError results."""
    try:
        yield
    except pc.ProcoreError as e:
        raise ToolError(str(e)) from None


def due_label(due: str | None) -> str:
    if not due:
        return "no due date"
    days = (date.fromisoformat(due[:10]) - date.today()).days
    if days < 0:
        return f"{due} ({-days} day{'s' if days != -1 else ''} overdue)"
    return f"{due} (due today)" if days == 0 else due


def names(people) -> str:
    people = people if isinstance(people, list) else [people] if people else []
    return ", ".join(p.get("name", "?") for p in people) or "nobody"


def spec_section(item: dict) -> str:
    """The linked spec section, or the 'NN NN NN' at the end of the title (how this sandbox records it)."""
    s = item.get("specification_section")
    if isinstance(s, dict) and (s.get("number") or s.get("label")):
        return s.get("number") or s.get("label")
    m = SPEC_AT_END.search(item.get("title") or item.get("subject") or "")
    return m.group(1) if m else "none"


def project_rfis(project_id: int) -> list[dict]:
    return pc.get_all(f"/rest/v1.0/projects/{project_id}/rfis", tool="list_rfis", project_id=project_id)


def check_project(project_id: int, tool: str) -> None:
    """Called after a 404 on a project path: is it the project or the record that's missing?"""
    projects = pc.get_all("/rest/v1.0/projects", tool=tool, company_id=pc.company_id())
    if not any(p["id"] == project_id for p in projects):
        listing = "; ".join(f"{p['name']} (ID {p['id']})" for p in projects)
        raise ToolError(f"Project {project_id} doesn't exist in this company. Projects: {listing}.")


@mcp.tool(annotations=READ)
def list_projects() -> str:
    """List the Procore sandbox projects this account can see.

    Use this first, to get the project ID that every other Procore tool needs.

    Returns one line per project: name and ID.
    """
    with procore_errors():
        projects = pc.get_all("/rest/v1.0/projects", tool="list_projects", company_id=pc.company_id())
    if not projects:
        return "This account can see no projects in the sandbox company."
    return "\n".join([f"{len(projects)} project{'s' if len(projects) != 1 else ''}:",
                      *(f"- {p['name']} (ID {p['id']})" for p in projects)])


@mcp.tool(annotations=READ)
def list_rfis(project_id: int, status: str | None = None) -> str:
    """List the RFIs (requests for information) on one Procore project.

    Use this to see what questions are out to the design team, who owes the next answer,
    and what is overdue. status filters to 'draft', 'open' or 'closed'; leave it out for all.
    Call get_rfi with a number for the full question and answer.

    Returns one line per RFI, newest number first: number, subject, status, ball in court
    and due date (with days overdue).
    """
    if status is not None:
        status = status.strip().lower() or None
        if status and status not in RFI_STATUSES:
            raise ToolError(f"Status {status!r} isn't an RFI status. Use one of: {', '.join(RFI_STATUSES)}, "
                            "or leave status out for all RFIs.")
    with procore_errors():
        try:
            rfis = project_rfis(project_id)
        except pc.ProcoreNotFound:
            check_project(project_id, "list_rfis")
            raise
    if status:
        rfis = [r for r in rfis if (r.get("status") or "").lower() == status]
    if not rfis:
        return f"No {status + ' ' if status else ''}RFIs on project {project_id}."
    rfis.sort(key=lambda r: float(r["number"]) if str(r["number"]).replace(".", "", 1).isdigit() else 0,
              reverse=True)
    lines = [f"- RFI {r.get('full_number') or r['number']} · {r['subject'].strip()} · {r.get('status')} · "
             f"Ball in court: {names(r.get('ball_in_courts') or r.get('ball_in_court'))} · "
             f"Due {due_label(r.get('due_date'))}" for r in rfis]
    return "\n".join([f"{len(rfis)} {status + ' ' if status else ''}RFI{'s' if len(rfis) != 1 else ''} "
                      f"on project {project_id}:", *lines])


@mcp.tool(annotations=READ)
def get_rfi(project_id: int, number: int | str) -> str:
    """Get one RFI in full: the question as asked and every answer so far.

    Use this when you know the RFI number (as list_rfis shows it, e.g. '3') and need the
    actual question text, the answers, or the drawing and spec references.

    Returns the number, subject, status, ball in court, due date, spec section, drawing and
    reference, then the full question and each answer with who wrote it and when.
    """
    number = str(number).strip().upper().removeprefix("RFI").strip(" #-")
    with procore_errors():
        try:
            rfis = project_rfis(project_id)
        except pc.ProcoreNotFound:
            check_project(project_id, "get_rfi")
            raise
        match = [r for r in rfis if str(r["number"]) == number or str(r.get("full_number")) == number]
        if not match:
            have = ", ".join(sorted((str(r["number"]) for r in rfis), key=lambda n: (len(n), n))) or "none"
            raise ToolError(f"RFI {number!r} doesn't exist on project {project_id}. RFI numbers there: {have}.")
        r = pc.get_one(f"/rest/v1.0/projects/{project_id}/rfis/{match[0]['id']}",
                       tool="get_rfi", project_id=project_id)

    out = [f"RFI {r.get('full_number') or r['number']}: {r['subject'].strip()}",
           f"Status: {r.get('status')}",
           f"Ball in court: {names(r.get('ball_in_courts') or r.get('ball_in_court'))}",
           f"Due: {due_label(r.get('due_date'))}",
           f"Spec section: {spec_section(r)}",
           f"Drawing: {r.get('drawing_number') or 'none'}",
           f"Reference: {r.get('reference') or 'none'}"]
    for i, q in enumerate(r.get("questions") or [], 1):
        out += ["", f"Question {i} ({q.get('created_by', '?')}, {(q.get('question_date') or '')[:10]}):",
                (q.get("plain_text_body") or q.get("body") or "").strip()]
        answers = q.get("answers") or []
        if not answers:
            out.append("No answers yet.")
        for a in answers:
            out += [f"Answer ({a.get('created_by', '?')}, {(a.get('created_at') or '')[:10]}"
                    f"{', official' if a.get('official') else ''}):",
                    (a.get("plain_text_body") or a.get("body") or "").strip()]
    return "\n".join(out)


@mcp.tool(annotations=READ)
def list_submittals(project_id: int) -> str:
    """List the submittals on one Procore project.

    Use this to see what product data, shop drawings and mix designs are in the log and
    where each one stands. To check a submittal against the spec book, pair it with
    search_specs on its spec section.

    Returns one line per submittal: number, title, spec section and status.
    """
    with procore_errors():
        try:
            subs = pc.get_all(f"/rest/v1.0/projects/{project_id}/submittals", tool="list_submittals",
                              project_id=project_id)
        except pc.ProcoreNotFound:
            check_project(project_id, "list_submittals")
            raise
    if not subs:
        return f"No submittals on project {project_id}."
    lines = []
    for s in subs:
        status = s.get("status")
        status = status.get("name") if isinstance(status, dict) else status
        lines.append(f"- Submittal {s.get('formatted_number') or s['number']} · {(s.get('title') or '').strip()} · "
                     f"Spec section {spec_section(s)} · {status or 'no status'}")
    return "\n".join([f"{len(subs)} submittal{'s' if len(subs) != 1 else ''} on project {project_id}:", *lines])


@mcp.tool(annotations=WRITE)
def create_rfi(project_id: int, subject: str, question: str, due_date: str,
               drawing_number: str | None = None, reference: str | None = None) -> str:
    """Create a new RFI in Procore. This creates a REAL record in the project's RFI log.

    Only call this after you have shown the user the complete draft (subject, question, due
    date, drawing, reference) and the user has explicitly approved it. Never call it to
    test, preview or draft. Call list_rfis first so you don't create a duplicate.

    due_date is YYYY-MM-DD. The RFI manager, assignee, received-from and responsible
    contractor are the sandbox project's standard set. Works only against the Procore sandbox.

    Returns the new RFI's number, Procore ID, status, ball in court and due date.
    """
    if not pc.is_sandbox():
        raise ToolError(f"create_rfi refused: the base URL is {pc.BASE}, not the Procore sandbox.")
    subject, question = subject.strip(), question.strip()
    if not subject or not question:
        raise ToolError("Both subject and question are required.")
    try:
        if date.fromisoformat(due_date) < date.today():
            raise ToolError(f"Due date {due_date} is in the past. Pick a date from today on.")
    except ValueError:
        raise ToolError(f"Due date {due_date!r} isn't YYYY-MM-DD, e.g. '2026-12-18'.") from None

    with procore_errors():
        try:
            existing = project_rfis(project_id)
        except pc.ProcoreNotFound:
            check_project(project_id, "create_rfi")
            raise
        dupes = [r for r in existing if r["subject"].strip().lower() == subject.lower()]
        if dupes:
            raise ToolError(f"RFI {dupes[0]['number']} on project {project_id} already has this subject. "
                            "Nothing was created. Use get_rfi to read it, or change the subject.")
        fields = json.loads(RFI_TEMPLATE.read_text())["rfi"]
        rfi = {k: fields[k] for k in ("rfi_manager_id", "assignee_ids", "received_from_login_information_id",
                                      "responsible_contractor_id")}
        rfi.update(subject=subject, question={"body": question}, due_date=due_date)
        if drawing_number:
            rfi["drawing_number"] = drawing_number.strip()
        if reference:
            rfi["reference"] = reference.strip()
        log.info("create_rfi on project %s: %r", project_id, subject)
        r = pc.post(f"/rest/v1.0/projects/{project_id}/rfis", {"rfi": rfi}, tool="create_rfi",
                    project_id=project_id)
    return (f"Created RFI {r.get('full_number') or r.get('number')} on project {project_id} "
            f"(Procore ID {r.get('id')}).\n"
            f"Subject: {r.get('subject', subject).strip()}\n"
            f"Status: {r.get('status')}\n"
            f"Ball in court: {names(r.get('ball_in_courts') or r.get('ball_in_court'))}\n"
            f"Due: {r.get('due_date', due_date)}")


# ---- search_specs, from 2-spec-search (Build 3) ----

_spec_index = None
_spec_lock = threading.Lock()


def spec_index_loaded():
    """Load SpecIndex from 2-spec-search/search.py on first use; ML library output goes to stderr."""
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
            with contextlib.redirect_stdout(sys.stderr):
                spec = importlib.util.spec_from_file_location("spec_search", search_py)
                module = importlib.util.module_from_spec(spec)
                spec.loader.exec_module(module)
                _spec_index = module.SpecIndex(chunks)
        except Exception as e:
            log.exception("spec index failed to load")
            raise ToolError(f"Could not load the spec book index: {e}") from e
        return _spec_index


@mcp.tool(annotations=ToolAnnotations(read_only_hint=True, open_world_hint=False))
def search_specs(query: str, section: str | None = None) -> str:
    """Search the project spec book (the technical specifications) and the drawing sheet notes for the passages that answer the query.

    Use this for what the contract documents REQUIRE: materials, standards (e.g. 'ASTM C 150'),
    strengths, tolerances, curing, execution rules. Use list_rfis, get_rfi and list_submittals
    for what has HAPPENED in Procore. To answer an RFI or check a submittal, call both.

    query: plain words or a standard number, e.g. 'anchor bolt projection'.
    section: optional spec section to search within, e.g. '05 12 00' (or '051200').

    Returns the top 5 passages from the spec book and drawing notes, best first. Each starts
    with its citation in brackets: spec book passages as (section, article.paragraph, page
    label), drawing notes as (sheet, note group), e.g. [S-001, Note 3]. Then its location path
    and text. Quote and cite these. If no passage states what was asked, say the spec book
    and drawing notes don't say.
    """
    query = query.strip()
    if not query:
        raise ToolError("Query is empty. Pass words like 'cement type' or a standard like 'ASTM C 150'.")
    if section is not None:
        section = section.strip() or None
        if section and not SPEC_SECTION_LOOSE.match(section):
            raise ToolError(f"Section {section!r} is not in the format 'NN NN NN' (for example '03 30 00'). "
                            "Leave section out to search the whole spec book.")
    index = spec_index_loaded()
    results = index.search(query, k=SPEC_TOP_K, section=section)
    if not results:
        sections = sorted({c["section"] for c in index.chunks})
        raise ToolError(f"Section {section!r} is not in this spec book. Sections in the book: "
                        f"{', '.join(sections)}. Or leave section out to search everything.")
    blocks = [f"[{c['cite']}]\n{c['path']}\n{c['text']}" for c in results]
    scope = f" in section {results[0]['section']}" if section else ""
    return f"Top {len(results)} passages from the spec book and drawing notes for {query!r}{scope}:\n\n" + "\n\n---\n\n".join(blocks)


if __name__ == "__main__":
    log.info("starting procore-sandbox over stdio (base %s)", pc.BASE)
    mcp.run()
