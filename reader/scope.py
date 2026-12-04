"""Which entity (Group or Company) and which year each value column belongs to.

Version 1: read each column's own header text, top to bottom.
"""
import re

YEAR = re.compile(r"\b(19|20)\d{2}\b")


def column_scopes(table, header_rows, value_cols, page_pdf=None):
    """Return {col: 'Group' | 'Company' | None}. None means the reader abstains."""
    out, last = {}, None
    for c in value_cols:
        text = " ".join(table.text(r, c) for r in header_rows)
        found = [s for s in ("Group", "Company") if s in text]
        if len(found) == 1:
            out[c] = last = found[0]
        elif not found and last:
            out[c] = last          # spanning header printed once, over the columns to its right
        else:
            out[c] = None          # both words or nothing to inherit: abstain
    return out


def column_years(table, header_rows, value_cols):
    out = {}
    for c in value_cols:
        text = " ".join(table.text(r, c) for r in header_rows)
        years = {m.group(0) for m in YEAR.finditer(text)}
        out[c] = int(years.pop()) if len(years) == 1 else None
    return out


def column_units(table, header_rows, value_cols):
    out = {}
    for c in value_cols:
        text = " ".join(table.text(r, c) for r in header_rows).replace("’", "'")
        if "RM'000" in text:
            out[c] = ("MYR", 1000)
        elif re.search(r"\bsen\b", text, re.I):
            out[c] = ("sen", 1)
        elif re.search(r"\bRM\b", text):
            out[c] = ("MYR", 1)
        else:
            out[c] = None
    return out
