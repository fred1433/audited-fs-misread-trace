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


def test_entity_comes_from_where_the_word_is_printed():
    """CRG2025 p90: Docling's grid spreads "Group" over all five columns and puts "Company" in the
    last cell only; v1 then read the Company 2025 column (revenue RM 11,113,800) as Group 2025.
    CRG2025 p88: "Group" lands in the 2024 cell only; v1 left the Group 2025 column without an entity."""
    pl = facts("CRG2025_p90")
    rev = [f for f in pl if f["label"] == "Revenue"]
    assert [(f["printed"], f["scope"], f["year"]) for f in rev] == [
        ("98,868,707", "Group", 2025), ("104,844,799", "Group", 2024),
        ("11,113,800", "Company", 2025), ("12,313,800", "Company", 2024)]
    sofp = facts("CRG2025_p88")
    ppe = find(sofp, "Property, plant and equipment", "Group", 2025)
    assert ppe["printed"] == "42,343,659"


def test_unlabelled_equity_subtotal_is_not_total_equity():
    """ALB2025 p70: the unlabelled subtotal under "Equity attributable to owners of the parent"
    (RM'000 16,627) matched the "total equity" rule first and became a second Total Equity."""
    fs = facts("ALB2025_p70")
    f = find(fs, "[Total Equity attributable to owners of the parent]", "Group", 2025)
    assert f["printed"] == "16,627"
    assert f["concept"] == "ifrs-full_EquityAttributableToOwnersOfParent"


def test_model_is_never_offered_a_total_for_a_plain_line():
    """Initial run: the local model put "Merger reserve" and "Reserves" on Equity attributable to owners,
    and "Short term funds" on Current assets: totals offered as candidates for single lines.
    Written on map_line, which already existed before the fix, so it fails on the behaviour there."""
    from reader.mapping import map_line

    class Recorder:
        offered = []

        def pick_concept(self, statement, section, label, allowed):
            self.offered = [c for c, _ in allowed]
            return None

    for section, label in (("Equity attributable to owners of the parent", "Reserves"),
                           ("Current assets", "Short term funds")):
        model = Recorder()
        map_line("sofp", section, label, model)
        assert "ifrs-full_OtherReserves" in model.offered
        for total in ("ifrs-full_EquityAttributableToOwnersOfParent", "ifrs-full_CurrentAssets", "ifrs-full_Assets"):
            assert total not in model.offered, f"{label}: {total} offered"


def test_eps_printed_in_sen_under_an_rm_header():
    """CRG2025 p90: the column header says RM, the EPS heading says (sen); 1.75 is sen, not ringgit."""
    fs = facts("CRG2025_p90")
    eps = [f for f in fs if f["label"] == "Basic and Diluted" and f["value"] is not None]
    assert [(f["printed"], f["unit"]) for f in eps] == [("1.75", "sen"), ("2.40", "sen")]
