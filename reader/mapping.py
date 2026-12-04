"""Printed line -> SSMxT concept.

Deterministic rules first (label words + the section the line sits in). A line no rule
covers goes to the local model, which may only pick an id from the role's own concept list;
anything else it answers is discarded and the line stays unmapped.
"""
import re

from xbrl.taxonomy import calc_totals, labels, role_concepts

# (statement, pattern on "section | label", section must say non-current?, concept)
# None in the third field means the section does not matter.
RULES = [
    ("sofp", r"^total equity and liabilities$", None, "ifrs-full_EquityAndLiabilities"),
    ("sofp", r"^total assets$", None, "ifrs-full_Assets"),
    ("sofp", r"^total liabilities$", None, "ifrs-full_Liabilities"),
    ("sofp", r"^total equity$", None, "ifrs-full_Equity"),
    ("sofp", r"\[total non-current assets\]", None, "ifrs-full_NoncurrentAssets"),
    ("sofp", r"\[total current assets\]", None, "ifrs-full_CurrentAssets"),
    ("sofp", r"\[total non-current liabilities\]", None, "ifrs-full_NoncurrentLiabilities"),
    ("sofp", r"\[total current liabilities\]", None, "ifrs-full_CurrentLiabilities"),
    ("sofp", r"\[total equity attributable to owners", None, "ifrs-full_EquityAttributableToOwnersOfParent"),
    ("sofp", r"property, plant and equipment", None, "ifrs-full_PropertyPlantAndEquipment"),
    ("sofp", r"right-of-use assets", None, "ifrs-full_RightofuseAssets"),
    ("sofp", r"investment propert", None, "ifrs-full_InvestmentProperty"),
    ("sofp", r"investments? in subsidiar", None, "ifrs-full_InvestmentsInSubsidiaries"),
    ("sofp", r"investments? in (an )?associate", None, "ifrs-full_InvestmentsInAssociates"),
    ("sofp", r"deferred tax assets", None, "ifrs-full_DeferredTaxAssets"),
    ("sofp", r"deferred tax liabilit", None, "ifrs-full_DeferredTaxLiabilities"),
    ("sofp", r"trade and other receivables", True, "ifrs-full_NoncurrentReceivables"),
    ("sofp", r"trade and other receivables", False, "ifrs-full_TradeAndOtherCurrentReceivables"),
    ("sofp", r"trade and other payables", True, "ifrs-full_NoncurrentPayables"),
    ("sofp", r"trade and other payables", False, "ifrs-full_TradeAndOtherCurrentPayables"),
    ("sofp", r"inventor", None, "ifrs-full_InventoriesTotal"),
    ("sofp", r"contract assets", False, "ifrs-full_CurrentContractAssets"),
    ("sofp", r"contract liabilit", False, "ifrs-full_CurrentContractLiabilities"),
    ("sofp", r"current tax assets", None, "ifrs-full_CurrentTaxAssetsCurrent"),
    ("sofp", r"current tax liabilit", None, "ifrs-full_CurrentTaxLiabilitiesCurrent"),
    ("sofp", r"cash and bank balances", None, "ssmt_CashAndBankBalances"),
    ("sofp", r"share capital", None, "ifrs-full_IssuedCapital"),
    ("sofp", r"accumulated losses|retained (earnings|profits)", None, "ifrs-full_RetainedEarnings"),
    ("sofp", r"non-controlling interests", None, "ifrs-full_NoncontrollingInterests"),
    ("sofp", r"lease liabilit", True, "ssmt-mfrs_NoncurrentFinanceLeaseLiabilities"),
    ("sofp", r"lease liabilit", False, "ssmt-mfrs_CurrentFinanceLeaseLiabilities"),
    ("sofp", r"borrowings?\b", True, "ifrs-full_LongtermBorrowings"),
    ("sofp", r"borrowings?\b", False, "ifrs-full_CurrentPortionOfLongtermBorrowings"),
    ("sofp", r"provision", True, "ifrs-full_NoncurrentProvisions"),
    ("sofp", r"provision", False, "ifrs-full_CurrentProvisions"),
    ("sofp", r"other investments", True, "ifrs-full_NoncurrentInvestmentsOtherThanInvestmentsAccountedForUsingEquityMethod"),
    ("sofp", r"other investments", False, "ifrs-full_CurrentInvestments"),
    ("pl", r"gross profit", None, "ifrs-full_GrossProfit"),
    ("pl", r"cost of sales", None, "ifrs-full_CostOfSales"),
    ("pl", r"revenue", None, "ifrs-full_Revenue"),
    ("pl", r"other (operating )?income", None, "ifrs-full_OtherIncome"),
    ("pl", r"selling and distribution", None, "ssmt-mfrs_SellingAndDistributionExpenses"),
    ("pl", r"administrative", None, "ifrs-full_AdministrativeExpense"),
    ("pl", r"finance costs", None, "ifrs-full_FinanceCosts"),
    ("pl", r"before tax", None, "ifrs-full_ProfitLossBeforeTax"),
    ("pl", r"\btax expense\b|^[^|]*\| ?taxation$", None, "ifrs-full_IncomeTaxExpenseContinuingOperations"),
    ("pl", r"(profit|loss)\)?(/\(?(profit|loss)\)?)? for the financial year", None, "ifrs-full_ProfitLoss"),
    ("pl", r"owners of the parent|attributable to owners", None, "ifrs-full_ProfitLossAttributableToOwnersOfParent"),
    ("pl", r"attributable.*\| non-controlling interests", None, "ifrs-full_ProfitLossAttributableToNoncontrollingInterests"),
    ("pl", r"\[total .*attributable", None, "ifrs-full_ProfitLoss"),
    ("pl", r"(earnings|loss) per (ordinary )?share", None, "ifrs-full_BasicEarningsLossPerShare"),
]


def by_rule(statement: str, section: str, label: str):
    key = f"{section} | {label}".lower()
    noncurrent = "non-current" in section.lower() or "non-current" in label.lower()
    for st, pat, nc, concept in RULES:
        if st != statement or (nc is not None and nc != noncurrent):
            continue
        target = key if "|" in pat else label.lower()
        if re.search(pat, target):
            return concept
    return None


def is_total(label: str) -> bool:
    return label.startswith("[") or label.lower().startswith("total")


def candidates(statement: str, total: bool = True) -> list:
    """Concepts of the role. For a line that is not a total, the taxonomy's calculation totals are left out."""
    lab = labels()
    totals = set() if total else calc_totals()
    return [(c, lab.get(c, c)) for c in role_concepts(statement) if c not in totals]


def map_line(statement, section, label, model=None):
    """Return (concept or None, how) with how in {'rule', 'model', 'none'}."""
    c = by_rule(statement, section, label)
    if c:
        return c, "rule"
    if model is None:
        return None, "none"
    allowed = candidates(statement, total=is_total(label))
    pick = model.pick_concept(statement, section, label, allowed)
    if pick in {a for a, _ in allowed}:
        return pick, "model"
    return None, "none"
