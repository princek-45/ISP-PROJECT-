"""Score a fact_sheet.json against an answer key.

Usage: py score.py <fact_sheet.json> <answer_key.json>
Sheet and key share one shape: {"facts": [{field, value, document, page, quote, status?}]}.
A field the documents do not state has value null; a missing Critical field also carries status "UNKNOWN".
"""
import json
import sys

from fields import CRITICAL


def _by_field(doc):
    out = {}
    for f in doc["facts"]:
        out.setdefault(f["field"], []).append(f)
    return out


def _values(facts):
    return sorted({str(f["value"]) for f in facts if f.get("value") is not None})


def score(sheet, key):
    s, k = _by_field(sheet), _by_field(key)
    fields_ok, critical_ok, quotes_ok, quotes_total, wrongly_filled, problems = 0, 0, 0, 0, 0, []
    for field, kf in k.items():
        sf = s.get(field, [])
        same = _values(sf) == _values(kf)
        fields_ok += same
        if not same:
            problems.append(f"{field}: expected {_values(kf)}, got {_values(sf)}")
        if field in CRITICAL:
            unknown_expected = not _values(kf)
            marked = any(f.get("status") == "UNKNOWN" for f in sf)
            critical_ok += same and (marked == unknown_expected)
            wrongly_filled += unknown_expected and bool(_values(sf))
        for want in (f for f in kf if f.get("value") is not None):
            quotes_total += 1
            hit = any(
                str(g.get("value")) == str(want["value"])
                and (g.get("document"), g.get("page"), g.get("quote"))
                == (want["document"], want["page"], want["quote"])
                for g in sf
            )
            quotes_ok += hit
            if not hit:
                problems.append(f"{field}: source or quote does not match the key")
    return {
        "Fields correct": (fields_ok, len(k)),
        "Quotes verified": (quotes_ok, quotes_total),
        "Critical fields handled correctly": (critical_ok, len(set(CRITICAL) & set(k))),
    }, problems, wrongly_filled


def main(sheet_path, key_path):
    def load(path):
        with open(path, encoding="utf-8") as fh:
            return json.load(fh)

    results, problems, wrongly_filled = score(load(sheet_path), load(key_path))
    print("Results: synthetic test set, not real bank files")
    for label, (n, d) in results.items():
        print(f"{label}: {n}/{d} ({100 * n // d if d else 100}%)")
    print(f"Missing Critical fields wrongly filled: {wrongly_filled}")
    for p in problems:
        print("  -", p)


if __name__ == "__main__":
    if len(sys.argv) != 3:
        sys.exit("Usage: py score.py <fact_sheet.json> <answer_key.json>")
    main(*sys.argv[1:])
