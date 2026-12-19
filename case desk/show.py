"""Print any table of case-desk.db as a neat text table.

  py show.py            list the tables
  py show.py facts      print the facts table
  py show.py facts 30   same, cutting cells at 30 characters (default 40)
"""
import sqlite3
import sys
from pathlib import Path

DB = Path(__file__).parent / "case-desk.db"


def render(headers, rows, width):
    cut = lambda v: (s if len(s := str(v).replace("\n", " ")) <= width else s[:width - 3] + "...")
    cells = [[cut(c) for c in r] for r in rows]
    w = [max(len(h), *(len(r[i]) for r in cells)) if cells else len(h) for i, h in enumerate(headers)]
    line = "+" + "+".join("-" * (n + 2) for n in w) + "+"
    row = lambda r: "| " + " | ".join(c.ljust(n) for c, n in zip(r, w)) + " |"
    return "\n".join([line, row(headers), line, *map(row, cells), line])


def main(argv):
    if not DB.exists():
        return f"{DB.name} not found. Run make_db.py first."
    con = sqlite3.connect(DB)
    tables = [r[0] for r in con.execute("SELECT name FROM sqlite_master WHERE type='table' ORDER BY name")]
    if len(argv) < 2:
        counts = [(t, con.execute(f'SELECT COUNT(*) FROM "{t}"').fetchone()[0]) for t in tables]
        return render(["table", "rows"], counts, 40)
    name = argv[1]
    if name not in tables:  # only real table names reach the SQL below
        return f"No table '{name}'. Tables: {', '.join(tables)}"
    cur = con.execute(f'SELECT * FROM "{name}"')
    width = int(argv[2]) if len(argv) > 2 else 40
    return f"{name} ({len(rows := cur.fetchall())} rows)\n" + render([d[0] for d in cur.description], rows, width)


if __name__ == "__main__":
    print(main(sys.argv))
