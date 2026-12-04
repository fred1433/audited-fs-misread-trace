"""Score one run against the reference. Usage: python -m bench.score <run_name>

Three scores per fact, kept apart:
  reading  - the printed amount was transcribed right (digits and sign), in the right row and column
  context  - entity (Group/Company), year and unit are right
  mapping  - the SSMxT concept is the one in the reference (lines marked "ambiguous" are not scored)
A fact is exact when all three agree. A fact on a line whose mapping is not scored is never exact.
A reference fact with no reader fact is an omission and stays in every denominator.
A reader fact whose entity, year or concept is empty is an abstention, counted apart from errors.
Writes runs/<run>/score.json.
"""
import json
import re
import sys
from collections import Counter, defaultdict
from decimal import Decimal
from pathlib import Path

from bench.checks import key, prior_year, run_checks

ROOT = Path(__file__).resolve().parent.parent


def norm(label: str) -> set:
    s = label.lower()
    s = re.sub(r"\((non-)?current\)", "", s)
    s = "[total]" if s.startswith("[") else s   # unlabelled subtotal, however it was named
    return set(re.findall(r"[a-z\[\]]+", s)) - {"and", "of", "the", "for", "on"}


def sim(ref_label, run_row):
    """Reader rows are (section, label): a short label such as "Basic and Diluted" is read with its heading."""
    section, label = run_row
    a = norm(ref_label)
    best = 0.0
    for b in (norm(label), norm(f"{section} {label}") if not label.startswith("[") else norm(label)):
        best = max(best, len(a & b) / max(1, len(a | b)))
    return best


def align(ref_lines, run_rows):
    """Order-preserving alignment of reference lines to reader rows (DP on label similarity)."""
    n, m = len(ref_lines), len(run_rows)
    best = [[0.0] * (m + 1) for _ in range(n + 1)]
    for i in range(n - 1, -1, -1):
        for j in range(m - 1, -1, -1):
            s = sim(ref_lines[i], run_rows[j])
            take = best[i + 1][j + 1] + s if s >= 0.34 else -1
            best[i][j] = max(take, best[i + 1][j], best[i][j + 1])
    i = j = 0
    pairs = {}
    while i < n and j < m:
        s = sim(ref_lines[i], run_rows[j])
        if s >= 0.34 and best[i][j] == best[i + 1][j + 1] + s:
            pairs[i] = j
            i, j = i + 1, j + 1
        elif best[i][j] == best[i + 1][j]:
            i += 1
        else:
            j += 1
    return pairs


def score(run_name):
    run = json.loads((ROOT / "runs" / run_name / "facts.json").read_text())
    rows_out, verdicts = [], []
    for ref_path in sorted((ROOT / "reference").glob("*.json")):
        ref = json.loads(ref_path.read_text())
        doc = ref["doc"]
        got = run["documents"].get(doc, [])
        for page in sorted({f["page"] for f in ref["facts"]}):
            rf = [f for f in ref["facts"] if f["page"] == page]
            lines = sorted({(f["line"], f["label"]) for f in rf})
            rows = defaultdict(list)
            for f in got:
                if f["page"] == page:
                    rows[(f["table"], f["row"])].append(f)
            row_keys = sorted(rows)
            pairs = align([l for _, l in lines], [(rows[k][0]["section"], rows[k][0]["label"]) for k in row_keys])
            for li, (line_no, label) in enumerate(lines):
                cells = sorted(rows[row_keys[pairs[li]]], key=lambda f: f["col"]) if li in pairs else []
                expected = [f for f in rf if f["line"] == line_no]
                for k, e in enumerate(expected):
                    g = cells[k] if k < len(cells) else None
                    v = {"doc": doc, "page": page, "label": label, "scope": e["scope"], "year": e["year"],
                         "printed": e["printed"], "concept": e["concept"], "mapping_status": e["mapping"]}
                    if g is None or g.get("value") is None:
                        v.update(result="omission", reading="omitted", context="omitted", mapping="omitted", run_key=None)
                    else:
                        v["run_key"] = key(g)
                        v["read_as"] = g["printed"]
                        v["reading"] = "ok" if Decimal(g["value"]) == Decimal(e["value"]) else "wrong"
                        if g["scope"] is None or g["year"] is None or g["unit"] is None:
                            v["context"] = "abstained"
                        else:
                            v["context"] = "ok" if (g["scope"], g["year"], g["unit"], g["scale"]) == (e["scope"], e["year"], e["unit"], e["scale"]) else "wrong"
                        v["context_as"] = f"{g['scope']} {g['year']} {g['unit']}x{g['scale']}"
                        if e["mapping"] == "ambiguous":
                            v["mapping"] = "not scored"
                        elif g["concept"] is None:
                            v["mapping"] = "abstained"
                        else:
                            v["mapping"] = "ok" if g["concept"] == e["concept"] else "wrong"
                        v["concept_as"] = g["concept"]
                        v["concept_how"] = g["concept_how"]
                        parts = [v["reading"], v["context"], v["mapping"]]
                        # exact = reading, context and mapping all agree with the reference; a fact whose
                        # mapping is not scored can agree on amount and context, but is never counted exact
                        v["result"] = ("error" if "wrong" in parts else "abstained" if "abstained" in parts
                                       else "mapping not scored" if v["mapping"] == "not scored" else "exact")
                    verdicts.append(v)
    # accounting checks on the reader output alone (no reference)
    checks = []
    for doc, fs in run["documents"].items():
        checks += run_checks(fs)
    docs = run["documents"]
    if "ALB2025" in docs and "ALB2024" in docs:
        checks += prior_year(docs["ALB2025"], docs["ALB2024"])
    flagged = {k for c in checks if not c["ok"] for k in c["facts"]}
    for v in verdicts:
        v["flagged_by_checks"] = bool(v["run_key"] and v["run_key"] in flagged)
    summary = {}
    for doc in sorted({v["doc"] for v in verdicts}) + ["all"]:
        vs = [v for v in verdicts if doc in ("all", v["doc"])]
        scored_map = [v for v in vs if v["mapping"] != "not scored"]
        errors = [v for v in vs if v["result"] == "error"]
        summary[doc] = {
            "expected": len(vs),
            "exact": sum(v["result"] == "exact" for v in vs),
            "amount_and_context_ok": sum(v["reading"] == "ok" and v["context"] == "ok" for v in vs),
            "mapping_abstained": sum(v["mapping"] == "abstained" for v in scored_map),
            "reading_ok": sum(v["reading"] == "ok" for v in vs),
            "context_ok": sum(v["context"] == "ok" for v in vs),
            "mapping_ok": sum(v["mapping"] == "ok" for v in scored_map), "mapping_scored": len(scored_map),
            "mapping_not_scored": len(vs) - len(scored_map),
            "omissions": sum(v["result"] == "omission" for v in vs),
            "abstentions": sum(v["result"] == "abstained" for v in vs),
            "errors": len(errors),
            "errors_flagged_by_checks": sum(v["flagged_by_checks"] for v in errors),
            "exact_flagged_by_checks": sum(v["flagged_by_checks"] for v in vs if v["result"] == "exact"),
            "errors_by_part": dict(Counter(p for v in errors for p in ("reading", "context", "mapping") if v[p] == "wrong")),
        }
    out = {"run": run_name, "summary": summary, "verdicts": verdicts,
           "checks_failing": [c for c in checks if not c["ok"]], "checks_total": len(checks)}
    (ROOT / "runs" / run_name / "score.json").write_text(json.dumps(out, indent=1, sort_keys=True))
    return out


def main(run_name="initial"):
    if not (ROOT / "runs" / run_name / "facts.json").exists():
        sys.exit(f"no runs/{run_name}/facts.json; runs available: "
                 + ", ".join(sorted(d.name for d in (ROOT / "runs").iterdir() if (d / "facts.json").exists())))
    out = score(run_name)
    for doc, s in out["summary"].items():
        print(f"{run_name} {doc:8} exact {s['exact']}/{s['expected']}  reading {s['reading_ok']}/{s['expected']}  "
              f"context {s['context_ok']}/{s['expected']}  mapping {s['mapping_ok']}/{s['mapping_scored']} "
              f"(+{s['mapping_not_scored']} not scored)  omissions {s['omissions']}  abstentions {s['abstentions']}  "
              f"errors {s['errors']} (flagged by checks {s['errors_flagged_by_checks']}, exact facts flagged {s['exact_flagged_by_checks']})")
    print(f"checks: {len(out['checks_failing'])} failing of {out['checks_total']}")


if __name__ == "__main__":
    main(*sys.argv[1:])
