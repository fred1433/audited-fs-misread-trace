"""reference/typed/*.txt -> reference/<doc>.json, then the accounting checks on the reference itself.

The script stops with an error if a reference total does not tie and the line is not marked
"printed discrepancy" in the typed file. Nothing in this file reads a reader output.
"""
import json
import sys
from decimal import Decimal
from pathlib import Path

from bench.checks import run_checks
from reader.numbers import parse_amount

ROOT = Path(__file__).resolve().parent.parent
COLS = [("Group", 0), ("Group", -1), ("Company", 0), ("Company", -1)]


def parse_typed(path: Path, doc_id: str, fy: int) -> list:
    facts, unit, order = [], None, 0
    for line in path.read_text().splitlines():
        if not line.strip() or line.startswith("#"):
            continue
        if line.startswith("unit="):
            unit = line.split("=", 1)[1]
            continue
        statement, page, label, note, *vals, concept, status = line.split("|")
        for (scope, shift), printed in zip(COLS, vals):
            if printed == "":
                continue
            value, kind = parse_amount(printed)
            if kind is None:
                sys.exit(f"{path.name}: cannot read {printed!r} on line {label!r}")
            facts.append({
                "doc": doc_id, "statement": statement, "page": int(page), "line": order, "label": label,
                "note": note, "scope": scope, "year": fy + shift, "printed": printed, "value": str(value),
                "kind": kind, "unit": {"RM'000": "MYR", "RM": "MYR", "sen": "sen"}[unit],
                "scale": {"RM'000": 1000, "RM": 1, "sen": 1}[unit], "concept": concept, "mapping": status,
            })
        order += 1
    return facts


def main():
    sources = json.loads((ROOT / "sources.json").read_text())
    failed = False
    for typed in sorted((ROOT / "reference" / "typed").glob("*.txt")):
        doc_id = typed.stem
        fy = int(doc_id[-4:])
        facts = parse_typed(typed, doc_id, fy)
        discrepancies = "printed discrepancy" in typed.read_text()
        problems = [c for c in run_checks(facts) if not c["ok"]]
        for p in problems:
            print(f"{doc_id}: reference does not tie: {p['name']} {p['scope']} {p['year']} ({p['detail']})")
        if problems and not discrepancies:
            failed = True
        out = {"doc": doc_id, "source": sources[doc_id]["url"], "facts": facts,
               "method": "Typed by our agent from the rendered page images before any reader output existed; "
                         "every total and subtotal then re-added from the typed lines (bench/checks.py)."}
        (ROOT / "reference" / f"{doc_id}.json").write_text(json.dumps(out, indent=1, sort_keys=True))
        print(f"{doc_id}: {len(facts)} reference facts, {len(run_checks(facts))} checks, {len(problems)} failing")
    if failed:
        sys.exit("reference does not tie and no printed discrepancy is recorded: no score computed")


if __name__ == "__main__":
    main()
