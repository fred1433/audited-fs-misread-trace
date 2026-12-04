"""One test per misread found in runs/initial. Each reads Docling's saved output for the page, no model."""
from pathlib import Path

from reader.read import read_table
from reader.table import load_tables, page_texts
from reader.read import period_end

ROOT = Path(__file__).resolve().parent.parent


def facts(page_id, table=0):
    path = ROOT / "runs" / "docling" / f"{page_id}.json"
    tab = load_tables(path)[table]
    texts = page_texts(path)
    st = "sofp" if "financial position" in " ".join(texts).lower() else "pl"
    return read_table(tab, st, period_end(texts), None, ROOT / "pages" / f"{page_id}.pdf")


def find(fs, label, scope, year):
    hits = [f for f in fs if f["label"] == label and f["scope"] == scope and f["year"] == year]
    assert len(hits) == 1, f"{label} {scope} {year}: {len(hits)} facts"
    return hits[0]


def test_heading_above_first_amount_stays_a_section():
    """ALB2025 p70: "Non-current assets" sits above the first amount; v1 took it for column header,
    so non-current trade receivables (note 8, RM'000 1,305) were tagged as current receivables."""
    fs = facts("ALB2025_p70")
    rows = [f for f in fs if f["label"] == "Trade and other receivables" and f["scope"] == "Group" and f["year"] == 2025]
    assert [f["printed"] for f in rows] == ["1,305", "9,092"]
    assert rows[0]["section"] == "Non-current assets"
    assert rows[0]["concept"] == "ifrs-full_NoncurrentReceivables"
    assert rows[1]["concept"] == "ifrs-full_TradeAndOtherCurrentReceivables"
