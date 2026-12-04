"""Docling tables -> facts with provenance. Usage: python -m reader.read <run_name> [--no-model]

Writes runs/<run_name>/facts.json and runs/<run_name>/model_calls.json.
Every fact keeps: document, page, row and column in Docling's grid, cell box in PDF points,
the printed text, the parsed value in the printed unit, entity scope, year, unit, concept, and how
the concept was chosen. Nothing here edits an amount.
"""
import calendar
import json
import re
import sys
from datetime import date
from pathlib import Path

from reader.mapping import map_line
from reader.amounts import is_amount, parse_amount
from reader.scope import column_scopes, column_units, column_years
from reader.table import load_tables, page_texts

ROOT = Path(__file__).resolve().parent.parent
MONTHS = {m.lower(): i for i, m in enumerate(calendar.month_name) if m}


def statement_of(texts):
    joined = " ".join(texts).lower()
    if "financial position" in joined:
        return "sofp"
    if "profit or loss" in joined:
        return "pl"
    return None


def period_end(texts):
    m = re.search(r"(\d{1,2})\s+(" + "|".join(MONTHS) + r")\s+(\d{4})", " ".join(texts), re.I)
    if not m:
        return None
    return date(int(m.group(3)), MONTHS[m.group(2).lower()], int(m.group(1)))


def read_table(tab, statement, end, model, page_pdf):
    g = tab.grid()
    # The column header is the run of rows whose label column is empty. A heading such as
    # "Non-current assets" printed above the first amount is a body row (a section), and a year
    # printed alone in its cell ("2025") belongs to the header even though it looks like a number.
    first_body = next((r for r in range(tab.n_rows) if tab.text(r, 0)), None)
    if first_body is None:
        print(f"warning: {tab.page_id}: no label in the first column, table skipped", file=sys.stderr)
        return []
    header_rows = list(range(first_body))
    note_col = next((c for c in range(1, tab.n_cols)
                     if re.search(r"\bnote\b", " ".join(tab.text(r, c) for r in header_rows), re.I)), None)
    value_cols = [c for c in range(1, tab.n_cols) if c != note_col]
    scopes = column_scopes(tab, header_rows, value_cols, page_pdf)
    years = column_years(tab, header_rows, value_cols)
    units = column_units(tab, header_rows, value_cols)
    facts, section = [], ""
    for r in range(first_body, tab.n_rows):
        label = tab.text(r, 0)
        cells = {c: g[r][c] for c in value_cols if g[r][c] and g[r][c].text.strip()}
        amounts = {c: cell for c, cell in cells.items() if is_amount(cell.text)}
        if label and not amounts:
            section = label
            continue
        if not amounts:
            continue
        shown = label or f"[Total {section}]"
        concept, how = map_line(statement, section, shown, model)
        for c in value_cols:
            cell = g[r][c]
            printed = cell.text.strip() if cell else ""
            value, kind = parse_amount(printed)
            if kind == "unpaired":
                print(f"warning: {tab.page_id} row {r} col {c}: unpaired parenthesis in {printed!r}, no value",
                      file=sys.stderr)
            unit = units.get(c)
            if unit and re.search(r"\(sen\)|\bsen\b", f"{section} {shown}", re.I):
                unit = ("sen", 1)      # EPS heading printed "(sen)" under a column headed RM
            facts.append({
                "page": tab.page_no, "row": r, "col": c, "section": section, "label": shown,
                "note": tab.text(r, note_col) if note_col is not None else "",
                "printed": printed, "value": str(value) if value is not None else None, "kind": kind,
                "scope": scopes.get(c), "year": years.get(c),
                "unit": unit[0] if unit else None, "scale": unit[1] if unit else None,
                "period_end": end.replace(year=years[c]).isoformat() if end and years.get(c) else None,
                "concept": concept, "concept_how": how,
                "bbox": [round(v, 1) for v in cell.bbox] if cell and cell.bbox else None,
            })
    return facts


def main(run_name, use_model=True, docling_dir="runs/docling"):
    sources = json.loads((ROOT / "sources.json").read_text())
    model = None
    if use_model:
        from reader.model import LocalModel
        model = LocalModel()
    out = {"run": run_name, "documents": {}}
    for doc_id, src in sources.items():
        doc_facts = []
        for statement, pages in src["pages"].items():
            for p in pages:
                path = ROOT / docling_dir / f"{doc_id}_p{p}.json"
                texts = page_texts(path)
                end = period_end(texts)
                st = statement_of(texts) or statement
                for ti, tab in enumerate(load_tables(path)):
                    for f in read_table(tab, st, end, model, ROOT / "pages" / f"{doc_id}_p{p}.pdf"):
                        f.update({"doc": doc_id, "statement": st, "table": ti})
                        doc_facts.append(f)
        out["documents"][doc_id] = doc_facts
    dest = ROOT / "runs" / run_name
    dest.mkdir(parents=True, exist_ok=True)
    (dest / "facts.json").write_text(json.dumps(out, indent=1, sort_keys=True))
    calls = model.calls if model else []
    (dest / "model_calls.json").write_text(json.dumps(calls, indent=1, sort_keys=True))
    if model:
        (dest / "model.json").write_text(json.dumps(model.info(), indent=1, sort_keys=True))
    n = sum(len(v) for v in out["documents"].values())
    print(f"{run_name}: {n} facts, {len(calls)} model call(s)")


KEPT = {"initial", "after_fix1", "after_fix2", "corrected"}

if __name__ == "__main__":
    args = [a for a in sys.argv[1:] if not a.startswith("--")]
    if not args:
        sys.exit("usage: python -m reader.read <run_name> [docling_dir] [--no-model]   (e.g. scratch)")
    if args[0] in KEPT and (ROOT / "runs" / args[0]).exists() and "--overwrite" not in sys.argv:
        sys.exit(f"runs/{args[0]} is a kept run; choose another name (or pass --overwrite on purpose)")
    main(args[0], use_model="--no-model" not in sys.argv,
         docling_dir=args[1] if len(args) > 1 else "runs/docling")
