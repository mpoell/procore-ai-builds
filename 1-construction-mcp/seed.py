"""Create construction.db with dummy RFI and submittal logs.

Due dates are relative to today, so the overdue items stay overdue
whenever you run the demo. Re-run any time to reset the data.
"""

import sqlite3
from datetime import date, timedelta
from pathlib import Path

DB = Path(__file__).parent / "construction.db"


def d(days: int) -> str:
    """Date `days` from today as YYYY-MM-DD (negative = in the past)."""
    return (date.today() + timedelta(days=days)).isoformat()


# number, subject, spec_section, status, ball_in_court, due_date
RFIS = [
    ("RFI-001", "Rebar clearance at grade beam GB-4", "03 30 00", "open", "Ridgeline Architects", d(-6)),
    ("RFI-002", "Concrete mix design for elevated slab", "03 30 00", "open", "Apex Concrete", d(5)),
    ("RFI-003", "Anchor bolt layout conflict at column C7", "05 12 00", "open", "Steelworks Fabrication", d(-3)),
    ("RFI-004", "Roof drain locations vs. structural framing", "22 14 00", "closed", "Ridgeline Architects", d(-20)),
    ("RFI-005", "Curtain wall embed spacing at level 3", "08 44 13", "open", "Clearview Glazing", d(9)),
    ("RFI-006", "Fire-rated assembly at corridor wall", "09 21 16", "open", "Ridgeline Architects", d(-10)),
    ("RFI-007", "Elevator pit depth confirmation", "14 21 00", "closed", "Vertex Elevator", d(-15)),
    ("RFI-008", "Waterproofing termination at foundation", "07 13 00", "open", "Ridgeline Architects", d(2)),
    ("RFI-009", "Duct routing above conference room ceiling", "23 31 00", "open", "Northside Mechanical", d(12)),
    ("RFI-010", "Electrical room door swing", "08 11 13", "draft", "Summit Builders", d(14)),
    ("RFI-011", "Light fixture substitution in lobby", "26 51 00", "open", "Brightline Electric", d(-1)),
    ("RFI-012", "Masonry control joint spacing", "04 22 00", "closed", "Ridgeline Architects", d(-30)),
    ("RFI-013", "Sprinkler head height in open ceiling", "21 13 13", "open", "Firepoint Protection", d(7)),
    ("RFI-014", "Stair nosing finish selection", "09 65 00", "open", "Ridgeline Architects", d(18)),
    ("RFI-015", "Metal deck gauge at mechanical penthouse", "05 31 00", "closed", "Steelworks Fabrication", d(-12)),
    ("RFI-016", "Plumbing riser clash with beam B-12", "22 11 16", "open", "Northside Mechanical", d(4)),
    ("RFI-017", "Exterior sealant color", "07 92 00", "draft", "Summit Builders", d(21)),
    ("RFI-018", "Site paving thickness at loading dock", "32 12 16", "open", "Ridgeline Architects", d(10)),
    ("RFI-019", "Toilet partition mounting height", "10 21 13", "closed", "Ridgeline Architects", d(-8)),
    ("RFI-020", "Gypsum board type in wet areas", "09 29 00", "open", "Ridgeline Architects", d(15)),
]

# number, title, spec_section, status, ball_in_court, due_date
SUBMITTALS = [
    ("S-001", "Concrete mix designs", "03 30 00", "approved", "Apex Concrete", d(-25)),
    ("S-002", "Reinforcing steel shop drawings", "03 21 00", "open", "Ridgeline Architects", d(-4)),
    ("S-003", "Structural steel shop drawings", "05 12 00", "open", "Ridgeline Architects", d(6)),
    ("S-004", "Metal deck product data", "05 31 00", "approved", "Steelworks Fabrication", d(-18)),
    ("S-005", "Below-grade waterproofing product data", "07 13 00", "revise and resubmit", "Dryline Waterproofing", d(3)),
    ("S-006", "Curtain wall shop drawings", "08 44 13", "open", "Ridgeline Architects", d(-7)),
    ("S-007", "Hollow metal doors and frames", "08 11 13", "open", "Ridgeline Architects", d(8)),
    ("S-008", "Masonry unit samples", "04 22 00", "approved", "Ridgeline Architects", d(-22)),
    ("S-009", "Roofing system product data", "07 54 23", "open", "Ridgeline Architects", d(11)),
    ("S-010", "Elevator shop drawings", "14 21 00", "open", "Vertex Elevator", d(16)),
    ("S-011", "Fire sprinkler shop drawings", "21 13 13", "revise and resubmit", "Firepoint Protection", d(-2)),
    ("S-012", "Plumbing fixtures product data", "22 40 00", "open", "Ridgeline Architects", d(9)),
    ("S-013", "HVAC equipment schedules", "23 05 00", "open", "Ridgeline Architects", d(13)),
    ("S-014", "Ductwork shop drawings", "23 31 00", "approved", "Northside Mechanical", d(-14)),
    ("S-015", "Lighting fixture cut sheets", "26 51 00", "open", "Ridgeline Architects", d(5)),
    ("S-016", "Switchgear product data", "26 24 13", "open", "Brightline Electric", d(20)),
    ("S-017", "Gypsum board assemblies", "09 21 16", "approved", "Ridgeline Architects", d(-10)),
    ("S-018", "Resilient flooring samples", "09 65 00", "open", "Ridgeline Architects", d(17)),
    ("S-019", "Toilet partitions product data", "10 21 13", "open", "Ridgeline Architects", d(24)),
    ("S-020", "Asphalt paving mix design", "32 12 16", "open", "Ridgeline Architects", d(19)),
]

SCHEMA = """
CREATE TABLE rfis (
    number        TEXT PRIMARY KEY,
    subject       TEXT NOT NULL,
    spec_section  TEXT NOT NULL,
    status        TEXT NOT NULL,
    ball_in_court TEXT NOT NULL,
    due_date      TEXT NOT NULL   -- ISO date, YYYY-MM-DD
);
CREATE TABLE submittals (
    number        TEXT PRIMARY KEY,
    title         TEXT NOT NULL,
    spec_section  TEXT NOT NULL,
    status        TEXT NOT NULL,
    ball_in_court TEXT NOT NULL,
    due_date      TEXT NOT NULL
);
"""


def main() -> None:
    DB.unlink(missing_ok=True)
    con = sqlite3.connect(DB)
    con.executescript(SCHEMA)
    con.executemany("INSERT INTO rfis VALUES (?, ?, ?, ?, ?, ?)", RFIS)
    con.executemany("INSERT INTO submittals VALUES (?, ?, ?, ?, ?, ?)", SUBMITTALS)
    con.commit()
    con.close()
    print(f"Seeded {DB} with {len(RFIS)} RFIs and {len(SUBMITTALS)} submittals.")


if __name__ == "__main__":
    main()
