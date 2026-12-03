"""Parse spec.pdf into citation-ready chunks (one per lettered paragraph, or per short article).

Run:  uv run python parse.py          -> writes chunks.json, prints the first 20 chunks
      uv run python parse.py --n 40   -> print a different number
"""

import argparse
import json
import re
import sys
from pathlib import Path

import pymupdf

HERE = Path(__file__).parent
PDF = HERE / "spec.pdf"
OUT = HERE / "chunks.json"

# Drawing sheet notes indexed alongside the spec book (dummy data). Each file is chunked per
# numbered note group and tagged with its discipline and sheet; lines starting with # are skipped.
DRAWING_NOTES = [
    dict(file="drawings/S-001_general_notes.txt", discipline="structural", sheet="S-001",
         title="STRUCTURAL GENERAL NOTES"),
]
NOTE_GROUP_RE = re.compile(r"^(\d{1,2})\.\s+(\S.*)$")  # "3. CAST-IN-PLACE CONCRETE"

FIRST_CONTENT_PAGE = 5  # pp. 1-4 are cover (with signature block), blank page and table of contents

SECTION_RE = re.compile(r"^SECTION\s+(\d{2})\s?(\d{2})\s?(\d{2})(\.\d+)?\s*(.*)$")
PART_RE = re.compile(r"^PART\s+([1-3])\b\s*[-–]?\s*(.*)$")
ARTICLE_RE = re.compile(r"^(\d{1,2})\.(\d{1,2})\s*(.*)$")
PARA_RE = re.compile(r"^([A-Z])\.(?:\s+(.*))?$")
LABEL_RE = re.compile(r"^(\d{2})(\d{2})(\d{2})(\.\d+)?\s*[-/]\s*(\d+)$")
END_RE = re.compile(r"^END OF SECTION", re.I)
BLANK_RE = re.compile(r"^\(?(THIS )?PAGE (IS )?(INTENTIONALLY )?LEFT BLANK", re.I)

SHORT_ARTICLE_CHARS = 600  # articles whose whole body is under this become a single chunk
MAX_CHUNK_CHARS = 1800  # bge-small reads ~512 tokens; split longer paragraphs on sub-item lines


def fmt_section(m):
    return f"{m[0]} {m[1]} {m[2]}{m[3] or ''}"


def is_heading(text):
    letters = [c for c in text if c.isalpha()]
    return bool(letters) and sum(c.isupper() for c in letters) / len(letters) > 0.8


def table_rows(table):
    """Render a table as '- Header: value; ...' lines, merging a two-level header."""
    rows = [[re.sub(r"\s+", " ", c or "").strip() for c in r] for r in table.extract()]
    tops = [r.bbox[1] for r in table.rows]
    out, i, caption = [], 0, []
    while i < len(rows) and sum(bool(c) for c in rows[i]) == 1:  # title rows like "VALVE SCHEDULE"
        caption.append(next(c for c in rows[i] if c))
        i += 1
    if i >= len(rows):
        return [(tops[0], 0, " ".join(caption))]
    first = rows[i]
    if first[0].isdigit() and _last_header and len(_last_header) == len(first):
        header = _last_header  # continuation page of a table whose header was on an earlier page
    else:
        header, i = _header(rows, i)
        _last_header[:] = header
    if caption:
        out.append((tops[0], 0, "TABLE: " + " ".join(caption)))
    for r, top in zip(rows[i:], tops[i:]):
        cells = [f"{h}: {c}" if h else c for h, c in zip(header, r) if c]
        if cells:
            out.append((top, 0, "- " + "; ".join(cells)))
    return out


_last_header = []


def _header(rows, i):
    header, i = rows[i], i + 1
    for j in range(1, len(header)):  # forward-fill spanned header cells
        if not header[j] and header[j - 1] and i < len(rows) and rows[i][j]:
            header[j] = header[j - 1]
    if i < len(rows) and not rows[i][0] and sum(bool(c) for c in rows[i]) >= 2:  # sub-header row
        header = [f"{h} {s}".strip() for h, s in zip(header, rows[i])]
        i += 1
    return header, i


def page_lines(page):
    """Visual lines (spans sharing a baseline merged left to right) as (y, x, text)."""
    tables = page.find_tables().tables
    boxes = [pymupdf.Rect(t.bbox) for t in tables]
    raw = []
    for b in page.get_text("dict")["blocks"]:
        for ln in b.get("lines", []):
            t = "".join(s["text"] for s in ln["spans"])
            r = pymupdf.Rect(ln["bbox"])
            if t.strip() and not any(bx.contains((r.tl + r.br) / 2) for bx in boxes):
                raw.append([ln["bbox"][1], ln["bbox"][0], t])
    raw.sort(key=lambda r: r[0])
    rows = []  # group fragments whose tops are within 3.5pt, then order each row left to right
    for frag in raw:
        if rows and abs(rows[-1][0][0] - frag[0]) < 3.5:
            rows[-1].append(frag)
        else:
            rows.append([frag])
    merged = []
    for row in rows:
        row.sort(key=lambda r: r[1])
        merged.append((row[0][0], row[0][1], " ".join(r[2] for r in row)))
    merged += [r for t in tables for r in table_rows(t)]
    merged.sort(key=lambda r: r[0])
    return [(y, x, re.sub(r"\s+", " ", t).strip()) for y, x, t in merged]


def split_footer(lines):
    """Return (body_lines, page_label or None). Footer = everything on/after the label's baseline."""
    for y, x, t in lines:
        tail = re.search(r"(\d{6}(?:\.\d+)?\s*[-/]\s*\d+)$", t)
        if y > 700 and tail:
            m = LABEL_RE.match(tail[1].replace(" ", ""))
            label = f"{m[1]} {m[2]} {m[3]}{m[4] or ''} - {m[5]}"
            return [ln for ln in lines if ln[0] < y - 2], label
    return lines, None


def parse(pdf_path=PDF):
    doc = pymupdf.open(pdf_path)
    paras = []  # raw paragraphs before chunk sizing
    sec = sec_title = part = art = para = None
    sec_start_page = None
    expect_title = expect_art_title = False
    cur = None

    def flush():
        nonlocal cur
        if cur and cur["lines"]:
            paras.append(cur)
        cur = None

    def start(kind):
        nonlocal cur
        flush()
        cur = dict(kind=kind, section=sec, section_title=sec_title, part=part, article=art,
                   paragraph=para, lines=[])

    for pno in range(FIRST_CONTENT_PAGE - 1, doc.page_count):
        body, label = split_footer(page_lines(doc[pno]))
        derived = False
        for i, (y, x, t) in enumerate(body):
            m = SECTION_RE.match(t)
            if m and y < 120 and i == 0 and ")" not in t:
                flush()
                sec = fmt_section(m.groups())
                sec_title = m[5].strip() or None
                expect_title = not sec_title
                sec_start_page = pno
                part = art = para = None
                continue
            if expect_title:
                sec_title, expect_title = t, False
                continue
            if label is None and sec_start_page is not None:
                label = f"{sec} - {pno - sec_start_page + 1}"
                derived = True

            if END_RE.match(t) or BLANK_RE.match(t):
                flush()
                continue
            if m := PART_RE.match(t):
                flush()
                part = f"PART {m[1]}" + (f" - {m[2].strip(' -')}" if m[2].strip(" -") else "")
                art = para = None
                continue
            m = ARTICLE_RE.match(t)
            if m and not part and sec and int(m[1]) in (1, 2, 3) and is_heading(m[3]):
                part = f"PART {int(m[1])} (inferred)"
            elif m and part and int(m[1]) == int(part[5]) + 1 and is_heading(m[3]) and "inferred" in part:
                part = f"PART {int(m[1])} (inferred)"
            if m and part and int(m[1]) == int(part[5]) and (is_heading(m[3]) or not m[3]):
                flush()
                art = f"{m[1]}.{m[2]}"
                if m[3]:
                    art += " " + m[3]
                else:
                    expect_art_title = True
                para = None
                start("article")
                continue
            if expect_art_title:
                expect_art_title = False
                if is_heading(t):
                    art += " " + t
                    cur["article"] = art
                    continue
            m = PARA_RE.match(t)
            if m and art:
                last = para or "@"  # '@' is the char before 'A'
                if 0 < ord(m[1]) - ord(last) <= 3 and (para or m[1] == "A"):
                    para = m[1]
                    start("paragraph")
                    cur["lines"].append((m[2] or "", label, pno + 1, derived))
                    continue
            if cur is None:
                if not sec:
                    continue
                start("loose")
            cur["lines"].append((t, label, pno + 1, derived))
    flush()
    return paras


NEW_LINE_RE = re.compile(r"^((\d+|[a-z]|[A-Z])[.)]\s|- |TABLE: )")


def to_lines(lines, prefix=""):
    """Join wrapped lines; start a new line at each sub-item or table row.
    Each output line keeps the page it starts on: (text, page_label, pdf_page, label_derived)."""
    out = []
    for t, label, page, derived in lines:
        if out and t and not NEW_LINE_RE.match(t):
            out[-1][0] += " " + t
        elif t or not out:
            out.append([t, label, page, derived])
    if out and prefix:
        out[0][0] = (prefix + out[0][0]).strip()
    return [tuple(o) for o in out if o[0].strip()]


def cite(c):
    p = c["page_label"].replace(" - ", "-")
    if c["article"]:
        ref = c["article"].split(" ")[0] + (f".{c['paragraph']}" if c["paragraph"] else "")
    else:
        ref = (c["part"] or "").split(" (")[0].split(" - ")[0] or "general"
    return f"{c['section']}, {ref}, p. {p}"


def para_title(lines):
    """Words before the first colon of a lettered paragraph, e.g. 'Normal-Weight Aggregates'."""
    m = re.match(r"^([^:.;]{2,80}):", lines[0][0]) if lines else None
    return m[1].strip() if m and len(m[1].split()) <= 8 else None


def make_chunk(first, paragraph, lines, title=None):
    labels = list(dict.fromkeys(l[1] for l in lines))
    pages = list(dict.fromkeys(l[2] for l in lines))
    path = " > ".join(x for x in [f"SECTION {first['section']} {first['section_title'] or ''}".strip(),
                                  first["part"], first["article"],
                                  (f"Paragraph {paragraph}" + (f" ({title})" if title else ""))
                                  if paragraph else None] if x)
    c = dict(section=first["section"], section_title=first["section_title"], part=first["part"],
             article=first["article"], paragraph=paragraph, paragraph_title=title, page_label=labels[0], page_labels=labels,
             pdf_page=pages[0], pdf_pages=pages, label_derived=any(l[3] for l in lines),
             path=path, text="\n".join(l[0] for l in lines))
    c["cite"] = cite(c)
    return c


def chunk(paras):
    # group paragraphs by article to decide whether the article is short enough to keep whole
    groups, order = {}, []
    for p in paras:
        key = (p["section"], p["part"], p["article"])
        if key not in groups:
            groups[key] = []
            order.append(key)
        groups[key].append(p)

    chunks = []
    for key in order:
        ps = groups[key]
        total = sum(len(l[0]) for p in ps for l in p["lines"])
        if total <= SHORT_ARTICLE_CHARS or all(p["paragraph"] is None for p in ps):
            lines = [l for p in ps for l in to_lines(p["lines"], f"{p['paragraph']}. " if p["paragraph"] else "")]
            pieces = [(None, lines)]
        else:
            pieces = [(p["paragraph"], to_lines(p["lines"])) for p in ps]
        for para, lines in pieces:
            if not lines:
                continue
            title = para_title(lines) if para else None
            parts = split_long(lines)
            for i, piece in enumerate(parts):
                c = make_chunk(ps[0], para, piece, title)
                if len(parts) > 1:
                    c["path"] += f" (part {i + 1} of {len(parts)})"
                chunks.append(c)
    for i, c in enumerate(chunks):
        c["id"] = i
    return chunks


def split_long(lines):
    """Split a paragraph's lines into pieces under MAX_CHUNK_CHARS; over-long lines split at sentences."""
    if sum(len(l[0]) + 1 for l in lines) <= MAX_CHUNK_CHARS:
        return [lines]
    flat = []
    for t, *meta in lines:
        sents = re.split(r"(?<=[.;])\s+(?=[A-Z(])", t) if len(t) > MAX_CHUNK_CHARS else [t]
        flat += [(x, *meta) for x in sents]
    out, buf, size = [], [], 0
    for line in flat:
        if buf and size + len(line[0]) > MAX_CHUNK_CHARS:
            out.append(buf)
            buf, size = [], 0
        buf.append(line)
        size += len(line[0]) + 1
    if buf:
        out.append(buf)
    return out


def drawing_chunks(start_id):
    """One chunk per numbered note group on each sheet in DRAWING_NOTES.

    The sheet number fills the section slot, so search, the section filter and the citation
    format work unchanged: cite 'S-001, Note 3', path 'SHEET S-001 STRUCTURAL GENERAL NOTES > 3. ...'.
    """
    out = []
    for d in DRAWING_NOTES:
        groups, cur = [], None
        for line in (HERE / d["file"]).read_text().splitlines():
            line = line.strip()
            if not line or line.startswith("#"):
                continue
            m = NOTE_GROUP_RE.match(line)
            if m:
                cur = dict(num=m[1], heading=m[2], lines=[])
                groups.append(cur)
            elif cur:
                cur["lines"].append(line)
        for g in groups:
            out.append(dict(
                section=d["sheet"], section_title=d["title"], part=None, article=f"{g['num']}. {g['heading']}",
                paragraph=None, paragraph_title=None, page_label=d["sheet"], page_labels=[d["sheet"]],
                pdf_page=None, pdf_pages=[], label_derived=False,
                path=f"SHEET {d['sheet']} {d['title']} > {g['num']}. {g['heading']}",
                text="\n".join(g["lines"]), cite=f"{d['sheet']}, Note {g['num']}",
                source="drawing", discipline=d["discipline"], sheet=d["sheet"], id=start_id + len(out)))
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--n", type=int, default=20)
    ap.add_argument("--start", type=int, default=0)
    args = ap.parse_args()
    chunks = chunk(parse())
    for c in chunks:
        c.update(source="spec_book", discipline=None, sheet=None)
    chunks += drawing_chunks(start_id=len(chunks))  # appended, so spec book chunk ids don't move
    OUT.write_text(json.dumps(chunks, indent=1))
    print(f"{len(chunks)} chunks -> {OUT.name}", file=sys.stderr)
    for c in chunks[args.start:args.start + args.n]:
        meta = {k: c[k] for k in ("section", "section_title", "part", "article", "paragraph",
                                  "page_label", "pdf_page")}
        print(f"\n--- chunk {c['id']}  [{c['cite']}]")
        print(json.dumps(meta))
        print(c["path"])
        print(c["text"])


if __name__ == "__main__":
    main()
