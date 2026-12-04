"""The local model only ever chooses an id; anything that is not an allowed id leaves the line unmapped."""
import pytest

from reader.mapping import map_line


class Fake:
    def __init__(self, answer):
        self.answer = answer

    def pick_concept(self, statement, section, label, allowed):
        return self.answer


@pytest.mark.parametrize("answer", [
    "ifrs-full_CurrentAssets",                     # a total, offered for a plain line
    "ifrs-full_MergerReserve",                     # real IFRS concept, not in role 210000
    "ifrs-full_OtherReserves: Other reserves",     # id with its label glued on
    "OtherReserves",                               # id without prefix
    "ifrs-full_Revenue",                           # profit or loss concept for a balance-sheet line
    None,
])
def test_anything_but_an_allowed_id_is_rejected(answer):
    assert map_line("sofp", "Equity attributable to owners of the parent", "Merger reserve", Fake(answer)) == (None, "none")


def test_an_allowed_id_is_kept():
    assert map_line("sofp", "Equity attributable to owners of the parent", "Merger reserve",
                    Fake("ifrs-full_OtherReserves")) == ("ifrs-full_OtherReserves", "model")


def test_a_rule_wins_before_the_model_is_asked():
    assert map_line("sofp", "Current assets", "Cash and bank balances", Fake("ifrs-full_Revenue")) == (
        "ssmt_CashAndBankBalances", "rule")
