"""Cases met by no page of the corpus, found by reading the code: they must not change a sign or crash."""
import json
from pathlib import Path

from bench.checks import key, run_checks
from reader.amounts import parse_amount
from reader.read import read_table
from reader.table import Cell, Table

ROOT = Path(__file__).resolve().parent.parent


def test_unpaired_parenthesis_gives_no_value_and_an_alert():
    assert parse_amount("(1,305)")[0] == -1305
    for text in ("(1,305", "1,305)"):
        value, kind = parse_amount(text)
        assert value is None and kind == "unpaired", text
    fact = {"doc": "X", "page": 1, "table": 0, "row": 3, "col": 1, "scope": "Group", "year": 2025, "label": "Revenue",
            "printed": "(1,305", "value": None, "kind": "unpaired", "unit": "MYR", "concept": None, "statement": "pl"}
    failing = [c for c in run_checks([fact]) if not c["ok"]]
    assert [c["name"] for c in failing] == ["parentheses paired"]


def test_table_with_an_empty_label_column_is_skipped_not_a_crash():
    tab = Table("X_p1", 1, (595, 842), 2, 2)
    tab.cells = [Cell(0, 1, "2025", (300, 100, 340, 110)), Cell(1, 1, "1,305", (300, 120, 340, 130))]
    assert read_table(tab, "sofp", None, None, None) == []


def test_two_tables_on_one_page_do_not_share_a_key():
    """ALB2025 p69: cost of sales (table 0, row 3) and loss per share (table 1, row 3). Without the table
    in the key, the per-share line overwrote cost of sales in the page's table of facts."""
    facts = json.loads((ROOT / "runs" / "corrected" / "facts.json").read_text())["documents"]
    for doc, fs in facts.items():
        assert len({key(f) for f in fs}) == len(fs), doc
    by_key = {key(f): f for f in facts["ALB2025"]}
    verdicts = json.loads((ROOT / "runs" / "corrected" / "score.json").read_text())["verdicts"]
    cos = [v for v in verdicts if v["doc"] == "ALB2025" and v["label"] == "Cost of sales" and v["scope"] == "Group"]
    assert sorted(by_key[v["run_key"]]["printed"] for v in cos) == ["(22,993)", "(25,292)"]
