"""Everything the demo page shows, computed from runs/ and reference/ (no number is typed into the page).

Usage: python -m bench.report  -> runs/report.json
"""
import json
import subprocess
from collections import Counter
from pathlib import Path

from bench.checks import key

ROOT = Path(__file__).resolve().parent.parent
RUNS = ["initial", "after_fix1", "after_fix2", "corrected"]


def load(run, name):
    return json.loads((ROOT / "runs" / run / name).read_text())


def commit(grep):
    return subprocess.run(["git", "log", "--format=%h", f"--grep={grep}"], capture_output=True, text=True,
                          cwd=ROOT).stdout.split()[0]


def vkey(v):
    return (v["doc"], v["page"], v["label"], v["scope"], v["year"])


def main():
    scores = {r: load(r, "score.json") for r in RUNS}
    verdict = {r: {vkey(v): v for v in scores[r]["verdicts"]} for r in RUNS}
    keys = list(verdict["initial"])

    def moved(before, after, pred=lambda v: True):
        return [k for k in keys if verdict[before][k]["result"] != "exact" and verdict[after][k]["result"] == "exact"
                and pred(verdict[before][k])]

    def where(ks):
        c = Counter((k[0], k[1]) for k in ks)
        return [{"doc": d, "page": p, "facts": n} for (d, p), n in sorted(c.items())]

    def how_found(run, ks):
        vs = [verdict[run][k] for k in ks]
        return {"flagged_by_checks": sum(v["flagged_by_checks"] for v in vs), "of": len(vs),
                "results_before": dict(Counter(v["result"] for v in vs))}

    c1 = moved("initial", "after_fix1")
    c2 = moved("after_fix1", "after_fix2")
    last = moved("after_fix2", "corrected")
    c4 = [k for k in last if verdict["after_fix2"][k]["concept"] == "ifrs-full_EquityAttributableToOwnersOfParent"]
    c5 = [k for k in last if verdict["after_fix2"][k]["concept"] == "ifrs-full_BasicEarningsLossPerShare"]
    c3 = [k for k in last if k not in c4 and k not in c5]
    merger = [k for k in keys if verdict["corrected"][k]["result"] == "abstained"]
    t1, f1 = commit("Regression test: section heading"), commit("Fix: the column header ends")
    t2, f2 = commit("Regression test: entity of each column"), commit("Fix: entity of each column")
    t3, f3 = commit("Regression tests: equity subtotal"), commit("Fixes: printed-total rules")
    causes = [
        {"id": 1, "cause": "The column header was taken to end at the first amount, so the headings above it "
                           "(\"Non-current assets\") were swallowed into the header; on a page whose years sit alone "
                           "in their cells, the year row became a data row and the note column was read as amounts.",
         "status": "confirmed", "test": "test_heading_above_first_amount_stays_a_section", "test_commit": t1,
         "fix_commit": f1, "where": where(c1), "facts": len(c1), "found": how_found("initial", c1),
         "fix": "The header ends at the first row with a label in the label column."},
        {"id": 2, "cause": "Docling's grid placed \"Group\" in one cell only (p86-87) or spread it over all five "
                           "columns (p88); reading the entity from each column's grid text left a column without "
                           "an entity, or put the Company 2025 column under Group.",
         "status": "confirmed", "test": "test_entity_comes_from_where_the_word_is_printed", "test_commit": t2,
         "fix_commit": f2, "where": where(c2), "facts": len(c2), "found": how_found("after_fix1", c2),
         "fix": "Each column takes the nearest \"Group\" or \"Company\" printed above it (PDF text layer)."},
        {"id": 3, "cause": "The local model was offered statement totals as candidates for single lines: "
                           "\"Reserves\" went to Equity attributable to owners, \"Short term funds\" to Current assets.",
         "status": "confirmed", "test": "test_model_is_never_offered_a_total_for_a_plain_line", "test_commit": t3,
         "fix_commit": f3, "where": where(c3), "facts": len(c3), "found": how_found("after_fix2", c3),
         "fix": "For a line that is not a total, the totals of the SSMxT calculation linkbase are removed from the list."},
        {"id": 4, "cause": "The rule for a printed \"TOTAL EQUITY\" also matched the unlabelled subtotal under "
                           "\"Equity attributable to owners of the parent\".",
         "status": "confirmed", "test": "test_unlabelled_equity_subtotal_is_not_total_equity", "test_commit": t3,
         "fix_commit": f3, "where": where(c4), "facts": len(c4), "found": how_found("after_fix2", c4),
         "fix": "Printed-total rules match the whole label."},
        {"id": 5, "cause": "Earnings per share printed in sen under a column headed RM was read as ringgit.",
         "status": "confirmed", "test": "test_eps_printed_in_sen_under_an_rm_header", "test_commit": t3,
         "fix_commit": f3, "where": where(c5), "facts": len(c5), "found": how_found("after_fix2", c5),
         "fix": "A heading or label printed \"(sen)\" sets the unit of its row."},
    ]
    open_items = [
        {"what": "Merger reserve (ALB2025 p68, note 12)", "status": "unresolved",
         "detail": "The model proposed ifrs-full_MergerReserve, outside role 210000, so our reader rejected it. "
                   "The reference puts the line in Other reserves; our reader does not reach that mapping yet.",
         "facts": len(merger)},
        {"what": "Impairment line on both profit or loss pages", "status": "unresolved",
         "detail": "No dedicated impairment concept in the selected role; ifrs-full_OtherIncome or "
                   "ifrs-full_OtherExpenseByFunction by sign is a preparer's call, left to a person; "
                   "scored for reading and context only."},
        {"what": "Label printed on two lines (CRG2025 p88)", "status": "unresolved",
         "detail": "Docling returns it as two rows; the first half is taken as a heading. Amounts read right."},
        {"what": "Comprehensive income lines (CRG2025 p88)", "status": "unresolved",
         "detail": "Outside the scored scope. One of them gives a second owners figure; the one-value-per-concept check flags it."},
        {"what": "A title inside a table", "status": "unresolved",
         "detail": "The column header ends at the first row with a label. A table whose first row carries a title "
                   "in the label column would lose its header. Not met on these pages; not handled."},
    ]
    detect = {r: {k: scores[r]["summary"]["all"][k] for k in ("errors", "errors_flagged_by_checks", "exact_flagged_by_checks",
                                                              "abstentions", "omissions", "exact", "expected")}
              for r in RUNS}
    missed = {r: [{"doc": v["doc"], "label": v["label"], "scope": v["scope"], "year": v["year"], "printed": v["printed"],
                   "read_as": v.get("context_as")} for v in scores[r]["verdicts"]
                  if v["result"] == "error" and not v["flagged_by_checks"]] for r in RUNS}
    prior = [c for c in load("corrected", "score.json")["checks_failing"] if c["name"].startswith("prior-year")]
    from bench.checks import prior_year
    facts = load("corrected", "facts.json")["documents"]
    py = prior_year(facts["ALB2025"], facts["ALB2024"])
    # the focal fact
    focal_key = ("ALB2025", 70, "Trade and other receivables (non-current)", "Group", 2025)
    init_f = {key(f): f for f in load("initial", "facts.json")["documents"]["ALB2025"]}
    corr_f = {key(f): f for f in load("corrected", "facts.json")["documents"]["ALB2025"]}
    fi = init_f[verdict["initial"][focal_key]["run_key"]]
    fc = corr_f[verdict["corrected"][focal_key]["run_key"]]
    init_checks = [c for c in scores["initial"]["checks_failing"] if verdict["initial"][focal_key]["run_key"] in c["facts"]]
    corr_checks = [c for c in load("corrected", "score.json")["checks_failing"] if verdict["corrected"][focal_key]["run_key"] in c["facts"]]
    page_cells = {}
    for f in load("corrected", "facts.json")["documents"]["ALB2025"]:
        if f["page"] == 70:
            page_cells.setdefault(f["row"], {"label": f["label"], "section": f["section"], "cells": {}})["cells"][f["col"]] = {
                "bbox": f["bbox"], "printed": f["printed"], "scope": f["scope"], "year": f["year"], "concept": f["concept"]}
    table_rows = []
    for v in scores["corrected"]["verdicts"]:
        if v["doc"] == "ALB2025":
            table_rows.append({k: v.get(k) for k in ("page", "label", "scope", "year", "printed", "read_as", "concept",
                                                     "concept_as", "mapping_status", "result", "reading", "context", "mapping")})
    report = {
        "summaries": {r: scores[r]["summary"] for r in RUNS},
        "causes": causes, "open": open_items, "detection": detect, "missed_by_checks": missed,
        "prior_year": {"compared": len(py), "agree": sum(c["ok"] for c in py), "differ": [c["detail"] for c in py if not c["ok"]]},
        "focal": {"initial": fi, "corrected": fc, "initial_checks": init_checks, "corrected_checks": corr_checks,
                  "reference": {k: verdict["corrected"][focal_key][k] for k in ("printed", "concept", "scope", "year")}},
        "alb_p70_rows": page_cells,
        "alb_facts": table_rows,
        "xbrl": json.loads((ROOT / "runs" / "corrected" / "xbrl" / "ALB2025_arelle_summary.json").read_text())
                | {"left_out": json.loads((ROOT / "runs" / "corrected" / "xbrl" / "ALB2025_left_out.json").read_text()),
                   "facts_written": (ROOT / "runs" / "corrected" / "xbrl" / "ALB2025.xbrl").read_text().count("contextRef=")},
        "model_calls": {r: load(r, "model_calls.json") for r in ("initial", "corrected")},
        "commits": {"v1": commit("Reader v1"), "initial_run": commit("Initial run of reader v1"),
                    "test1": t1, "fix1": f1, "test2": t2, "fix2": f2, "test3": t3, "fix3": f3},
    }
    if (ROOT / "runs" / "env.json").exists():
        report["env"] = json.loads((ROOT / "runs" / "env.json").read_text())
    (ROOT / "runs" / "report.json").write_text(json.dumps(report, indent=1, sort_keys=True, default=str))
    print(json.dumps({"causes": [(c["id"], c["facts"], c["where"]) for c in causes], "detect": detect,
                      "prior_year": report["prior_year"], "missed": {r: len(m) for r, m in missed.items()}}, indent=1))


if __name__ == "__main__":
    main()
