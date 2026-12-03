"""Credit sizing model for a general contractor on Procore AI.

Reads inputs.csv and writes results.md. Stdlib only, no API calls.

    uv run model.py [path/to/inputs.csv]

Monthly indexing   = projects x GB per project x indexing rate x days per month
Monthly engagement = sum over workflows of projects x volume x credits per task

Low uses the low GB case and low credits per task; high uses the high of both.
The adoption ramp scales engagement only: indexing runs on the data already in
the projects whether people use the AI yet or not (assumption, labeled in output).
No dollar figure appears unless price_per_credit is filled in.
"""

import csv
import sys
from pathlib import Path

HERE = Path(__file__).parent
WORKFLOWS = [
    ("submittals", "Submittal reviews"),
    ("rfis", "RFI drafts"),
    ("daily_logs", "Daily logs"),
    ("searches", "Deep Search questions"),
    ("scheduled_analyses", "Scheduled analyses"),
]
QUARTERS = ["q1", "q2", "q3", "q4"]


def load(path):
    rows = {}
    with open(path, newline="") as f:
        for r in csv.DictReader(f):
            rows[r["name"]] = {
                k: (float(r[k]) if r[k].strip() else None) for k in ("low", "base", "high")
            }
    return rows


def indexing(inp, projects, case):
    return projects * inp["gb_per_project"][case] * inp["indexing_rate"]["base"] * inp["days_per_month"]["base"]


def engagement(inp, projects, case):
    return sum(
        projects * inp[f"volume_{k}"]["base"] * inp[f"credits_{k}"][case] for k, _ in WORKFLOWS
    )


def n(x):
    return f"{x:,.0f}"


def usd(x):
    return f"${x:,.0f}"


def pct(x):
    return f"{x:.0%}"


def table(header, rows):
    out = ["| " + " | ".join(header) + " |", "| " + " | ".join("---" for _ in header) + " |"]
    out += ["| " + " | ".join(str(c) for c in r) + " |" for r in rows]
    return "\n".join(out)


def check(inp):
    """At 30 GB per project, 3 projects index at 8,100 credits a month."""
    got = 3 * 30 * inp["indexing_rate"]["base"] * inp["days_per_month"]["base"]
    if got != 8100:
        sys.exit(f"CHECK FAILED: 3 projects x 30 GB indexes at {n(got)} credits a month, expected 8,100")
    return got


def build(inp):
    projects = inp["active_projects"]["base"]
    pilot = inp["pilot_projects"]["base"]
    price = inp["price_per_credit"]["base"] or inp["price_per_credit"]["low"]
    ramp = [inp[f"adoption_{q}"]["base"] for q in QUARTERS]
    gb = inp["gb_per_project"]
    out = []

    check_value = check(inp)
    out.append("# Procore AI credit sizing\n")
    out.append(
        f"{n(projects)} active projects. Indexing rate of {n(inp['indexing_rate']['base'])} credits "
        "per GB per day is Procore credit policy. Every other number comes from inputs.csv and is an "
        "assumption or an illustrative range, not a rate card.\n"
    )
    out.append(f"Check: 3 projects at 30 GB index at {n(check_value)} credits a month. Passed.\n")

    # Cases: (label, GB case, credits-per-task case)
    cases = [
        ("Low", "low", "low"),
        ("Base low", "base", "low"),
        ("Base high", "base", "high"),
        ("High", "high", "high"),
    ]
    waves = [inp[f"index_wave_{q}"]["base"] for q in QUARTERS]
    idx = {lbl: indexing(inp, projects, g) for lbl, g, _ in cases}
    eng = {lbl: engagement(inp, projects, c) for lbl, _, c in cases}
    tot = {lbl: idx[lbl] + eng[lbl] for lbl in idx}

    # Year 1 by strategy: indexing on day one, or indexing in waves; engagement ramps either way
    yr1_eng = {lbl: sum(eng[lbl] * a * 3 for a in ramp) for lbl in eng}
    yr1_day1 = {lbl: idx[lbl] * 12 + yr1_eng[lbl] for lbl in idx}
    yr1_waves = {lbl: sum(idx[lbl] * w * 3 for w in waves) + yr1_eng[lbl] for lbl in idx}
    run = {lbl: tot[lbl] * 12 for lbl in tot}

    # 1. Monthly
    out.append("## Monthly credits at full adoption\n")
    out.append(
        f"Low: {n(gb['low'])} GB per project, low credits per task. "
        f"Base low and Base high: {n(gb['base'])} GB per project, low or high credits per task. "
        f"High: {n(gb['high'])} GB per project, high credits per task.\n"
    )
    header = ["Case", "Indexing", "Engagement", "Total", "Indexing share"]
    rows = [[lbl, n(idx[lbl]), n(eng[lbl]), n(tot[lbl]), pct(idx[lbl] / tot[lbl])] for lbl, _, _ in cases]
    if price:
        header.append("Total, USD")
        for r, (lbl, _, _) in zip(rows, cases):
            r.append(usd(tot[lbl] * price))
    out.append(table(header, rows) + "\n")

    out.append("### Engagement by workflow\n")
    wrows = []
    for k, label in WORKFLOWS:
        vol = inp[f"volume_{k}"]["base"]
        lo, hi = inp[f"credits_{k}"]["low"], inp[f"credits_{k}"]["high"]
        wrows.append([label, n(vol), f"{n(lo)} to {n(hi)}", n(projects * vol * lo), n(projects * vol * hi)])
    wrows.append(["**Total**", "", "", f"**{n(eng['Low'])}**", f"**{n(eng['High'])}**"])
    out.append(
        table(
            ["Workflow", "Per project per month", "Credits each", f"{n(projects)} projects, low", f"{n(projects)} projects, high"],
            wrows,
        )
        + "\n"
    )

    # 2. Quarterly with ramp
    out.append("## Credits per quarter (3 months), with the adoption ramp\n")
    out.append("Each figure is three months of credits.\n")
    out.append(
        "The ramp scales engagement only. Indexing is flat from day one because it runs on the "
        "project data, not on usage (assumption). This is the index-all-on-day-one strategy.\n"
    )
    qrows = []
    for lbl, _, _ in cases:
        for q, a in zip(QUARTERS, ramp):
            qi, qe = idx[lbl] * 3, eng[lbl] * a * 3
            qrows.append([lbl, q.upper(), pct(a), n(qi), n(qe), n(qi + qe), "Indexing" if qi >= qe else "Engagement"])
    out.append(
        table(["Case", "Quarter", "Adoption", "Indexing", "Engagement", "Total", "Larger side"], qrows) + "\n"
    )

    # 3. Indexing strategy, year 1
    out.append("## Indexing strategy, year 1\n")
    out.append(
        "Index all on day one: all projects indexed from Q1 (current model). "
        "Index in waves: the share of projects indexed follows "
        + "/".join(pct(w) for w in waves)
        + " by quarter (assumption). Engagement follows the adoption ramp in both. "
        "Difference is waves minus day one.\n"
    )
    srows = []
    for lbl, _, _ in cases:
        srows.append([lbl, n(yr1_day1[lbl]), n(yr1_waves[lbl]), n(yr1_waves[lbl] - yr1_day1[lbl]),
                      pct((yr1_waves[lbl] - yr1_day1[lbl]) / yr1_day1[lbl])])
    out.append(
        table(["Case", "Index all on day one", "Index in waves", "Difference", "Difference, %"], srows) + "\n"
    )

    # 4. Starter pilot
    out.append(f"## Starter pilot, {n(pilot)} projects\n")
    out.append("Monthly credits at full adoption on the pilot projects.\n")
    prows = []
    for lbl, g, c in cases:
        pi, pe = indexing(inp, pilot, g), engagement(inp, pilot, c)
        prows.append([f"{lbl} ({n(gb[g])} GB)", n(pi), n(pe), n(pi + pe), pct(pi / (pi + pe))])
    out.append(table(["Case", "Indexing", "Engagement", "Total", "Indexing share"], prows) + "\n")

    # 5. Annual pool
    out.append(f"## Annual pool recommendation, Pro, {n(projects)} projects\n")
    out.append("Year 1 assumes indexing all projects on day one.\n")
    header = ["Basis"] + [lbl for lbl, _, _ in cases]
    arows = [
        ["Year 1 with adoption ramp"] + [n(yr1_day1[lbl]) for lbl, _, _ in cases],
        ["Run rate at full adoption (12 x monthly)"] + [n(run[lbl]) for lbl, _, _ in cases],
    ]
    if price:
        arows.append(["Year 1, USD"] + [usd(yr1_day1[lbl] * price) for lbl, _, _ in cases])
        arows.append(["Run rate, USD"] + [usd(run[lbl] * price) for lbl, _, _ in cases])
    out.append(table(header, arows) + "\n")
    out.append(
        f"Recommend a year 1 pool centered on the base case: {n(yr1_day1['Base low'])} to "
        f"{n(yr1_day1['Base high'])} credits ({n(gb['base'])} GB per project). The full range around it "
        f"runs from {n(yr1_day1['Low'])} (low) to {n(yr1_day1['High'])} (high). Plan to size up toward "
        f"{n(run['Base low'])} to {n(run['Base high'])} at renewal once adoption is full. Indexing in waves "
        f"would bring the base year 1 down to {n(yr1_waves['Base low'])} to {n(yr1_waves['Base high'])}. "
        "Narrow the range with the customer's GB per project from their admin view and task volumes "
        "from the pilot.\n"
    )
    if price:
        out.append(f"Dollar figures use {usd(price) if price >= 1 else f'${price}'} per credit from inputs.csv.\n")
    else:
        out.append(
            "Pricing comes from the customer's order. No price per credit is set in inputs.csv, so "
            "this model shows credits only.\n"
        )
    return "\n".join(out)


def main():
    path = Path(sys.argv[1]) if len(sys.argv) > 1 else HERE / "inputs.csv"
    text = build(load(path))
    (HERE / "results.md").write_text(text)
    print(text)


if __name__ == "__main__":
    main()
