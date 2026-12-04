"""Accounting checks that need no reference: they look only at one set of facts.

Each check returns {"name", "doc", "scope", "year", "ok", "detail", "facts": [keys of the facts involved]}.
Comparisons are made in the printed unit, with a tolerance of 1 printed unit per added line.
"""
from collections import defaultdict
from decimal import Decimal

from xbrl.taxonomy import role_concepts

SUMS_SOFP = [
    ("ifrs-full_NoncurrentAssets", "ifrs-full_NoncurrentAssetsAbstract"),
    ("ifrs-full_CurrentAssets", "ifrs-full_NoncurrentAssets"),
    ("ifrs-full_NoncurrentLiabilities", "ifrs-full_Equity"),
    ("ifrs-full_CurrentLiabilities", "ifrs-full_NoncurrentLiabilities"),
]


def key(f):
    """One fact's place on the page. The table index is part of it: two tables on one page (profit or loss,
    then earnings per share) both have a row 3."""
    return f"{f['doc']}|{f['page']}|{f.get('table', 0)}|{f.get('row', f.get('line'))}|{f.get('col', f['scope'])}|{f['year']}"


def _members(total, after):
    """Concepts the SSMxT presentation lists between `after` and `total` (role 210000)."""
    order = role_concepts("sofp")
    start = order.index(after) + 1 if after in order else 0
    return [c for c in order[start:order.index(total)] if c not in ("ifrs-full_CurrentAssetsOtherThanAssetsOrDisposalGroupsClassifiedAsHeldForSaleOrAsHeldForDistributionToOwners",
                                                                 "ifrs-full_CurrentLiabilitiesOtherThanLiabilitiesIncludedInDisposalGroupsClassifiedAsHeldForSale",
                                                                 "ifrs-full_EquityAbstract", "ifrs-full_Equity")]


def run_checks(facts):
    out = []
    groups = defaultdict(list)
    for f in facts:
        groups[(f["doc"], f["scope"], f["year"])].append(f)
    # a printed amount with a parenthesis but not its partner: the sign is unknown, so the reader gives no value
    for f in facts:
        if f.get("kind") == "unpaired":
            out.append({"name": "parentheses paired", "doc": f["doc"], "scope": f["scope"], "year": f["year"],
                        "ok": False, "detail": f"{f['label']} {f['printed']}", "facts": [key(f)]})
    # every value has an entity and a year
    for f in facts:
        if f.get("value") is not None and (f["scope"] is None or f["year"] is None):
            out.append({"name": "column has entity and year", "doc": f["doc"], "scope": f["scope"], "year": f["year"],
                        "ok": False, "detail": f"{f['label']} {f['printed']}", "facts": [key(f)]})
    for (doc, scope, year), fs in groups.items():
        if scope is None or year is None:
            continue
        by = defaultdict(list)
        for f in fs:
            if f.get("concept") and f.get("value") is not None and f["unit"] == "MYR":
                by[(f["statement"], f["concept"])].append(f)
        # one value per concept and context
        for (st, c), lst in by.items():
            vals = {Decimal(f["value"]) for f in lst}
            if len(vals) > 1:
                out.append({"name": "one value per concept", "doc": doc, "scope": scope, "year": year, "ok": False,
                            "detail": f"{c}: {sorted(str(v) for v in vals)}", "facts": [key(f) for f in lst]})

        def val(st, c):
            lst = by.get((st, c))
            return (Decimal(lst[0]["value"]), lst) if lst else (None, [])

        def tie(name, total_c, parts, st, signs=None):
            tv, tf = val(st, total_c)
            if tv is None:
                return
            if not any(val(st, c)[0] is not None for c in parts):
                return
            got, involved = Decimal(0), list(tf)
            for i, c in enumerate(parts):
                v, fl = val(st, c)
                if v is not None:
                    got += v * (signs[i] if signs else 1)
                    involved += fl
            ok = abs(got - tv) <= max(1, len(parts))
            if not ok or involved:
                out.append({"name": name, "doc": doc, "scope": scope, "year": year, "ok": ok,
                            "detail": f"printed {tv}, lines add to {got}", "facts": [key(f) for f in involved]})

        for total, after in SUMS_SOFP:
            tie(f"{total.split('_')[1]} = sum of its lines", total, _members(total, after), "sofp")
        tie("Equity attributable = sum of its lines", "ifrs-full_EquityAttributableToOwnersOfParent",
            ["ifrs-full_IssuedCapital", "ifrs-full_RetainedEarnings", "ifrs-full_TreasuryShares", "ifrs-full_OtherReserves",
             "ssmt-mfrs_OtherComponentsOfEquity"], "sofp")
        tie("Equity = owners + non-controlling", "ifrs-full_Equity",
            ["ifrs-full_EquityAttributableToOwnersOfParent", "ifrs-full_NoncontrollingInterests"], "sofp")
        if val("sofp", "ifrs-full_EquityAttributableToOwnersOfParent")[0] is None:
            tie("Equity = sum of its lines", "ifrs-full_Equity",
                ["ifrs-full_IssuedCapital", "ifrs-full_RetainedEarnings", "ifrs-full_TreasuryShares", "ifrs-full_OtherReserves",
                 "ssmt-mfrs_OtherComponentsOfEquity", "ifrs-full_NoncontrollingInterests"], "sofp")
        tie("Assets = non-current + current", "ifrs-full_Assets", ["ifrs-full_NoncurrentAssets", "ifrs-full_CurrentAssets"], "sofp")
        tie("Liabilities = non-current + current", "ifrs-full_Liabilities",
            ["ifrs-full_NoncurrentLiabilities", "ifrs-full_CurrentLiabilities"], "sofp")
        tie("Equity and liabilities = equity + liabilities", "ifrs-full_EquityAndLiabilities",
            ["ifrs-full_Equity", "ifrs-full_Liabilities"], "sofp")
        tie("Assets = equity and liabilities", "ifrs-full_Assets", ["ifrs-full_EquityAndLiabilities"], "sofp")
        tie("Gross profit = revenue + cost of sales (as printed)", "ifrs-full_GrossProfit",
            ["ifrs-full_Revenue", "ifrs-full_CostOfSales"], "pl")
        tie("Profit = profit before tax + tax (as printed)", "ifrs-full_ProfitLoss",
            ["ifrs-full_ProfitLossBeforeTax", "ifrs-full_IncomeTaxExpenseContinuingOperations"], "pl")
        tie("Profit = owners + non-controlling", "ifrs-full_ProfitLoss",
            ["ifrs-full_ProfitLossAttributableToOwnersOfParent", "ifrs-full_ProfitLossAttributableToNoncontrollingInterests"], "pl")
        # profit before tax = every printed line between gross profit and profit before tax, in page order
        pl = sorted([f for f in fs if f["statement"] == "pl" and f.get("value") is not None and f["unit"] == "MYR"],
                    key=lambda f: (f["page"], f.get("table", 0), f.get("row", f.get("line"))))
        gp = next((i for i, f in enumerate(pl) if f.get("concept") == "ifrs-full_GrossProfit"), None)
        pbt = next((i for i, f in enumerate(pl) if f.get("concept") == "ifrs-full_ProfitLossBeforeTax"), None)
        if gp is not None and pbt is not None and gp < pbt:
            got = sum(Decimal(f["value"]) for f in pl[gp:pbt])
            tv = Decimal(pl[pbt]["value"])
            out.append({"name": "Profit before tax = gross profit + lines below it", "doc": doc, "scope": scope, "year": year,
                        "ok": abs(got - tv) <= (pbt - gp), "detail": f"printed {tv}, lines add to {got}",
                        "facts": [key(f) for f in pl[gp:pbt + 1]]})
    return out


def prior_year(current, prior):
    """Year N-1 of this year's report against year N of last year's report, same entity and concept."""
    out = []
    cur_fy = max(f["year"] for f in current if f["year"])
    old = {(f["scope"], f["concept"]): f for f in prior if f["year"] == cur_fy - 1 and f.get("concept")}
    for f in current:
        if f["year"] != cur_fy - 1 or not f.get("concept") or f.get("value") is None:
            continue
        o = old.get((f["scope"], f["concept"]))
        if o is None or o.get("value") is None:
            continue
        same = Decimal(o["value"]) == Decimal(f["value"])
        out.append({"name": "prior-year column = last year's report", "doc": f["doc"], "scope": f["scope"], "year": f["year"],
                    "ok": same, "detail": f"{f['concept']}: this report {f['printed']}, last year's report {o['printed']}",
                    "facts": [key(f)]})
    return out
