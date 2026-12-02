"""Grade spec-search runs against golden.jsonl.

Run:  python grade.py runs/emb_only.jsonl runs/hybrid.jsonl ...   (scorecard table)
      python grade.py runs/hybrid.jsonl --show 10                  (graded answers, for checking by hand)

Each line of a run log: {"id", "question", "retrieved_ids": [chunk ids, best first], "answer", "tokens": {"in", "out"}}
"""

import argparse
import json
import re
from pathlib import Path

HERE = Path(__file__).parent
CHUNKS = HERE.parent / "2-spec-search" / "chunks.json"  # built by 2-spec-search/parse.py

cases = [json.loads(line) for line in open(HERE / "golden.jsonl")]
CASES = {c["id"]: c for c in cases}

# What 2-spec-search/answer.py's prompt tells Claude to say when the excerpts don't answer.
REFUSAL = "not in the spec book"
# What answer.py returns when the API itself declines (stop_reason "refusal"). Not a correct
# "not in the spec book" refusal, but not a confident answer either.
DECLINED = "(the model declined to answer this question.)"


def norm(s):
    """Lowercase; drop thousands commas (4,500 -> 4500). Other punctuation stays, so word and
    number boundaries survive (the starter's norm() deleted spaces, so "33 31 00" became "333100")."""
    return re.sub(r"(?<=\d),(?=\d{3}\b)", "", (s or "").lower())


def _pattern(expected):
    """Match an accepted answer as whole words/numbers, ignoring spacing and punctuation between
    its parts: "A 615" matches "A615" and "A-615"; "10 ft" can't match inside "110 ft" or "3.10";
    "54" can't match inside "543" or "5.4"."""
    parts = re.findall(r"[a-z]+|\d+(?:\.\d+)?", norm(expected))
    body = r"[^a-z0-9]*".join(re.escape(p) for p in parts)
    return re.compile(r"(?<![a-z0-9])(?<!\d\.)" + body + r"(?![a-z0-9])(?!\.\d)")


def has_value(case, answer):
    """Any accepted answer appears; with "match": "all" (Q07's conflicting pH ranges), every one must."""
    hits = [bool(_pattern(e).search(norm(answer))) for e in case["expected"]]
    return all(hits) if case.get("match") == "all" else any(hits)


def retrieved_right(case, chunks, k=5):
    return case["section"] is None or any(c["section"] == case["section"] for c in chunks[:k])


def chunk_ref(chunk):
    """Article/paragraph part of a chunk's cite: "03 30 00, 2.14.A, p. 03 30 00-11" -> "2.14.A"."""
    return chunk["cite"].split(", ")[1]


def covers(chunk, case):
    """Chunk is in the expected section and is the expected paragraph or the article that contains it:
    expected 2.14.A matches chunk 2.14.A; expected 3.4.A matches chunk 3.4 (an article-level chunk
    holding 3.4.A, 3.4.B, ...); expected 2.14.A does not match chunk 2.14.B or 2.14. No chunk in
    chunks.json is finer than a lettered paragraph (e.g. 2.14.A.1), so that case never arises."""
    ref = chunk_ref(chunk)
    return chunk["section"] == case["section"] and (
        ref == case["paragraph"] or case["paragraph"].startswith(ref + ".")
    )


def retrieved_paragraph(case, chunks, k=5):
    return any(covers(c, case) for c in chunks[:k])


def answered_right(case, answer):
    if case["type"] == "not_in_spec":
        return REFUSAL in answer.lower()
    return has_value(case, answer) and case["section"] in answer


def grade(case, chunks, answer):
    refused = REFUSAL in answer.lower()
    declined = answer.strip().lower() == DECLINED
    g = {
        # recall@5 is only scored for questions that have a section; None = not counted
        "retrieved": retrieved_right(case, chunks) if case["section"] else None,
        "retrieved_paragraph": retrieved_paragraph(case, chunks) if case["section"] else None,
        "correct": answered_right(case, answer),
        "refused": refused,
        "declined": declined,
    }
    if case["type"] == "not_in_spec":
        g["value"] = g["cited"] = None
        g["refused_correctly"] = refused
        g["wrong_confident"] = not refused and not declined
    else:
        g["value"] = has_value(case, answer)
        g["cited"] = case["section"] in answer
        g["refused_correctly"] = None
        g["wrong_confident"] = not g["value"] and not refused and not declined
    return g


def load_run(path):
    chunks = json.loads(CHUNKS.read_text())
    by_id = {c["id"]: c for c in chunks}
    out = []
    for line in open(path):
        r = json.loads(line)
        case = CASES[r["id"]]
        retrieved = [by_id[i] for i in r["retrieved_ids"]]
        out.append((case, r, grade(case, retrieved, r["answer"])))
    return out


def score(rows):
    have_sec = [g for c, _, g in rows if g["retrieved"] is not None]
    nis = [g for c, _, g in rows if c["type"] == "not_in_spec"]
    tokens = [r["tokens"]["in"] + r["tokens"]["out"] for _, r, _ in rows]
    return {
        "n": len(rows),
        "recall": f"{sum(g['retrieved'] for g in have_sec)}/{len(have_sec)}",
        "recall_para": f"{sum(g['retrieved_paragraph'] for g in have_sec)}/{len(have_sec)}",
        "correct": f"{sum(g['correct'] for _, _, g in rows)}/{len(rows)}",
        "refused": f"{sum(g['refused_correctly'] for g in nis)} (of {len(nis)})",
        "wrong": sum(g["wrong_confident"] for _, _, g in rows),
        "tokens": round(sum(tokens) / len(tokens)) if tokens else 0,
    }


def scorecard(paths):
    lines = [
        "| Version | Questions | Recall at 5 (section) | Recall at 5 (paragraph) | Correct answers | Refused correctly | Wrong and confident | Tokens per question |",
        "|---|---|---|---|---|---|---|---|",
    ]
    for p in paths:
        s = score(load_run(p))
        lines.append(
            f"| {Path(p).stem} | {s['n']} | {s['recall']} | {s['recall_para']} | {s['correct']} | {s['refused']} | {s['wrong']} | {s['tokens']:,} |"
        )
    return "\n".join(lines)


def show(path, n):
    for case, r, g in load_run(path)[:n]:
        verdict = "CORRECT" if g["correct"] else "WRONG+CONFIDENT" if g["wrong_confident"] else "NOT CORRECT"
        print(f"=== {case['id']} [{case['type']}] {verdict}")
        print(f"Q: {case['question']}")
        print(f"Expected: {case['expected']} in {case['section']} {case.get('paragraph') or ''}".rstrip())
        print(f"Grades: {json.dumps({k: v for k, v in g.items() if v is not None})}")
        print(f"Answer:\n{r['answer']}\n")


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("runs", nargs="+")
    ap.add_argument("--show", type=int, help="print the first N graded answers of the first run")
    a = ap.parse_args()
    if a.show:
        show(a.runs[0], a.show)
    else:
        print(scorecard(a.runs))
