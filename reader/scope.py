"""Which entity (Group or Company) and which year each value column belongs to.

The entity comes from where "Group" and "Company" are printed above the columns (PDF text layer
of the cropped page, inside the header band of the table): each value column takes the nearest
entity word, measured between horizontal centres. Docling's grid is only used when the page has
no such words. (Version 1 read each column's own header text: Docling's grid sometimes spreads
"Group" over every column, or drops it into a single cell.)
"""
import re
import statistics

YEAR = re.compile(r"\b(19|20)\d{2}\b")
ENTITIES = ("Group", "Company")


def _from_grid(table, header_rows, value_cols):
    out, last = {}, None
    for c in value_cols:
        text = " ".join(table.text(r, c) for r in header_rows)
        found = [s for s in ENTITIES if s in text]
        if len(found) == 1:
            out[c] = last = found[0]
        elif not found and last:
            out[c] = last
        else:
            out[c] = None
    return out


def _column_centres(table, header_rows, value_cols):
    body = [cell for cell in table.cells if cell.row not in header_rows and cell.bbox and cell.text.strip()]
    out = {}
    for c in value_cols:
        xs = [(cell.bbox[0] + cell.bbox[2]) / 2 for cell in body if cell.col == c]
        if xs:
            out[c] = statistics.median(xs)
    return out


def _entity_words(table, header_rows, page_pdf):
    import pymupdf
    head = [cell.bbox for cell in table.cells if cell.row in header_rows and cell.bbox]
    body = [cell.bbox for cell in table.cells if cell.row == (max(header_rows) + 1 if header_rows else 0) and cell.bbox]
    if not head or not body:
        return []
    top, bottom = min(b[1] for b in head) - 2, min(b[1] for b in body)
    left, right = min(b[0] for b in head + body), max(b[2] for b in head + body)
    with pymupdf.open(page_pdf) as doc:
        words = doc[0].get_text("words")
    return [((w[0] + w[2]) / 2, w[4]) for w in words
            if w[4] in ENTITIES and top <= (w[1] + w[3]) / 2 <= bottom and left <= w[0] <= right]


def column_scopes(table, header_rows, value_cols, page_pdf=None):
    """Return {col: 'Group' | 'Company' | None}. None means the reader abstains."""
    words = _entity_words(table, header_rows, page_pdf) if page_pdf else []
    centres = _column_centres(table, header_rows, value_cols)
    if not words or len(centres) < len(value_cols):
        return _from_grid(table, header_rows, value_cols)
    return {c: min(words, key=lambda w: abs(w[0] - centres[c]))[1] for c in value_cols}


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
