"""Track the status of each customer's case.

  py case.py open "Rohan Mehta"        start a case for a customer (gets the next case number)
  py case.py move 1 needs_human        change case 1's status
  py case.py show                      print all cases

Statuses: open, waiting_for_evidence, needs_human, closed. Any other status is refused.
Kept in its own file (case-status.db), so rebuilding case-desk.db with make_db.py never wipes it.
"""
import sqlite3
import sys
from datetime import date
from pathlib import Path

from show import render

DB = Path(__file__).parent / "case-status.db"
STATUSES = ("open", "waiting_for_evidence", "needs_human", "closed")


def connect():
    con = sqlite3.connect(DB)
    con.execute("CREATE TABLE IF NOT EXISTS cases (case_no INTEGER PRIMARY KEY, customer TEXT NOT NULL, "
                "status TEXT NOT NULL CHECK (status IN ('open','waiting_for_evidence','needs_human','closed')), "
                "opened_on TEXT, updated_on TEXT)")
    return con


def open_case(customer):
    if not customer.strip():
        return "Give the customer's name: py case.py open \"Rohan Mehta\""
    with connect() as con:
        today = str(date.today())
        n = con.execute("INSERT INTO cases (customer, status, opened_on, updated_on) VALUES (?, 'open', ?, ?)",
                        (customer.strip(), today, today)).lastrowid
    return f"Opened case {n} for {customer.strip()} (status: open)."


def move(number, status):
    if status not in STATUSES:
        return f"Refused: '{status}' is not a status. Allowed: {', '.join(STATUSES)}."
    with connect() as con:
        done = con.execute("UPDATE cases SET status=?, updated_on=? WHERE case_no=?",
                           (status, str(date.today()), number)).rowcount
    return f"Case {number} moved to {status}." if done else f"Refused: there is no case {number}."


def show():
    with connect() as con:
        cur = con.execute("SELECT case_no, customer, status, opened_on, updated_on FROM cases ORDER BY case_no")
        rows = cur.fetchall()
        return f"cases ({len(rows)})\n" + render([d[0] for d in cur.description], rows, 40)


def main(argv):
    cmd = argv[1] if len(argv) > 1 else ""
    if cmd == "open" and len(argv) == 3:
        return open_case(argv[2])
    if cmd == "move" and len(argv) == 4 and argv[2].isdigit():
        return move(int(argv[2]), argv[3])
    if cmd == "show" and len(argv) == 2:
        return show()
    return __doc__


if __name__ == "__main__":
    out = main(sys.argv)
    print(out)
    sys.exit(1 if out.startswith("Refused") else 0)
