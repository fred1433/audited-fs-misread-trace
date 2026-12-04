"""Printed amount -> number, keeping what was printed."""
import re
from decimal import Decimal

DASHES = {"-", "\u2013", "\u2014", "\u2012"}
_NUM = re.compile(r"^\(?-?[\d,]+(\.\d+)?\)?$")


def parse_amount(text: str):
    """Return (value, kind). kind is 'number', 'nil' (printed dash), 'unpaired' (a parenthesis without its
    partner: an amount, but its sign cannot be trusted, so no value) or None (not an amount)."""
    s = (text or "").strip().replace(" ", "")
    if s in DASHES:
        return Decimal(0), "nil"
    if not s or not _NUM.match(s):
        return None, None
    if s.startswith("(") != s.endswith(")"):
        return None, "unpaired"
    neg = s.startswith("(")
    v = Decimal(s.strip("()").replace(",", ""))
    return (-v if neg else v), "number"


def is_amount(text: str) -> bool:
    return parse_amount(text)[1] is not None
