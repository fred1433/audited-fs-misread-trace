"""Facts of one run -> an XBRL instance against the SSMxT_2022v1 FS-MFRS entry point.

Usage: python -m xbrl.build <run_name> <doc_id>   -> runs/<run>/xbrl/<doc_id>.xbrl

Group facts use the default member of ConsolidatedAndSeparateFinancialStatementsAxis (no scenario);
Company facts carry SeparateMember in the scenario, as the hypercube of roles 210000 and 310000 asks.
Amounts: printed value x unit scale, decimals -3 for RM'000 (SSMxT_2022 Architecture Document, 3.3.1);
EPS printed in sen -> MYR per share (3.3.3); a line printed "Basic and diluted" is written to both concepts. Signs: printed parentheses on a debit-balance P&L
concept (an expense) give a positive fact (2.10.8.1.4: expenses are stored as positive numbers).
Unmapped lines and lines whose concept is outside the role are left out and listed.
"""
import json
import re
import sys
import zipfile
from decimal import Decimal
from pathlib import Path
from xml.sax.saxutils import escape

from xbrl.taxonomy import ENTRY_POINT, ZIP, role_concepts

ROOT = Path(__file__).resolve().parent.parent
NS = {"ifrs-full": "https://xbrl.ifrs.org/taxonomy/2022-03-24/ifrs-full",
      "ssmt": "http://xbrl.ssm.com.my/taxonomy/ssmt/2022-12-31/ssmt",
      "ssmt-mfrs": "http://xbrl.ssm.com.my/taxonomy/ssmt-mfrs/2022-12-31/ssmt-mfrs"}
ENTITY = {"ALB2025": ("196601000150", "2024-06-01", "2025-05-31"), "ALB2024": ("196601000150", "2023-06-01", "2024-05-31")}


def element_attrs():
    out = {}
    with zipfile.ZipFile(ZIP) as z:
        for name in z.namelist():
            if name.endswith(".xsd"):
                for tag in re.findall(r"<(?:xs|xsd):element\b[^>]*>", z.read(name).decode("utf-8", "ignore")):
                    i = re.search(r'\bid="([^"]+)"', tag)
                    if i:
                        out[i.group(1)] = {"balance": (re.search(r'xbrli:balance="(\w+)"', tag) or [None, None])[1],
                                           "period": (re.search(r'xbrli:periodType="(\w+)"', tag) or [None, None])[1]}
    return out


def namespaces_from_zip():
    """Read the real target namespaces of the three schemas we use, rather than trusting NS above."""
    want = {"ifrs-full": "def/ext/full_ifrs/full_ifrs-cor_2022-03-24.xsd"}
    with zipfile.ZipFile(ZIP) as z:
        ns = {}
        for name in z.namelist():
            if not name.endswith(".xsd"):
                continue
            head = z.read(name)[:4000].decode("utf-8", "ignore")
            m = re.search(r'targetNamespace="([^"]+)"', head)
            if not m:
                continue
            body = z.read(name).decode("utf-8", "ignore")
            for prefix in ("ifrs-full", "ssmt-mfrs", "ssmt"):
                if prefix not in ns and re.search(rf'id="{re.escape(prefix)}_[A-Z]', body) and \
                        not re.search(rf'id="(?!{re.escape(prefix)}_)[a-z-]+_[A-Z]', body[:20000]):
                    ns[prefix] = m.group(1)
    return ns


def build(run_name, doc_id):
    facts = json.loads((ROOT / "runs" / run_name / "facts.json").read_text())["documents"][doc_id]
    attrs = element_attrs()
    ns = namespaces_from_zip()
    reg, start, end = ENTITY[doc_id]
    fy = int(end[:4])
    prior_end = f"{fy - 1}{end[4:]}"
    prior_start = f"{fy - 2}{start[4:]}"
    allowed = set(role_concepts("sofp")) | set(role_concepts("pl"))
    contexts, units, body, left_out, seen = {}, set(), [], [], set()
    for f in facts:
        c = f["concept"]
        if f["value"] is None:
            continue
        if not c or c not in allowed:
            left_out.append({"label": f["label"], "scope": f["scope"], "year": f["year"], "printed": f["printed"],
                             "concept": c, "why": "no concept" if not c else "concept outside roles 210000/310000"})
            continue
        a = attrs[c]
        instant = a["period"] == "instant"
        if f["year"] == fy:
            period = ("i", end) if instant else ("d", start, end)
        else:
            period = ("i", prior_end) if instant else ("d", prior_start, prior_end)
        ctx = f"{'I' if instant else 'D'}{f['year']}_{f['scope']}"
        contexts[ctx] = (period, f["scope"])
        v = Decimal(f["value"])
        if f["statement"] == "pl" and a["balance"] == "debit":
            v = -v
        if f["unit"] == "sen":
            v, unit, dec = v / 100, "MYR_per_share", "4"
        else:
            v, unit, dec = v * f["scale"], "MYR", "-3" if f["scale"] == 1000 else "0"
        units.add(unit)
        key = (c, ctx)
        if key in seen:
            continue          # the same line printed twice (e.g. profit repeated under the attribution)
        seen.add(key)
        written = [c]
        if c == "ifrs-full_BasicEarningsLossPerShare" and re.search(r"\bdiluted\b", f"{f['section']} {f['label']}", re.I) \
                and "ifrs-full_DilutedEarningsLossPerShare" in allowed:
            written.append("ifrs-full_DilutedEarningsLossPerShare")   # one line printed "Basic and diluted"
        for cid in written:
            prefix, local = cid.split("_", 1)
            body.append(f'  <{prefix}:{local} contextRef="{ctx}" unitRef="{unit}" decimals="{dec}">{v.normalize():f}</{prefix}:{local}>')
    ctx_xml = []
    for cid, (period, scope) in sorted(contexts.items()):
        p = (f"<xbrli:instant>{period[1]}</xbrli:instant>" if period[0] == "i"
             else f"<xbrli:startDate>{period[1]}</xbrli:startDate><xbrli:endDate>{period[2]}</xbrli:endDate>")
        scen = ("" if scope == "Group" else
                '<xbrli:scenario><xbrldi:explicitMember dimension="ifrs-full:ConsolidatedAndSeparateFinancialStatementsAxis">'
                "ifrs-full:SeparateMember</xbrldi:explicitMember></xbrli:scenario>")
        ctx_xml.append(f'  <xbrli:context id="{cid}"><xbrli:entity><xbrli:identifier scheme="http://www.ssm.com.my">{reg}'
                       f"</xbrli:identifier></xbrli:entity><xbrli:period>{p}</xbrli:period>{scen}</xbrli:context>")
    unit_xml = []
    if "MYR" in units:
        unit_xml.append('  <xbrli:unit id="MYR"><xbrli:measure>iso4217:MYR</xbrli:measure></xbrli:unit>')
    if "MYR_per_share" in units:
        unit_xml.append('  <xbrli:unit id="MYR_per_share"><xbrli:divide><xbrli:unitNumerator><xbrli:measure>iso4217:MYR'
                        '</xbrli:measure></xbrli:unitNumerator><xbrli:unitDenominator><xbrli:measure>xbrli:shares'
                        "</xbrli:measure></xbrli:unitDenominator></xbrli:divide></xbrli:unit>")
    decl = " ".join(f'xmlns:{p}="{escape(u)}"' for p, u in sorted(ns.items()))
    xml = "\n".join([
        '<?xml version="1.0" encoding="UTF-8"?>',
        f'<xbrli:xbrl xmlns:xbrli="http://www.xbrl.org/2003/instance" xmlns:link="http://www.xbrl.org/2003/linkbase" '
        f'xmlns:xlink="http://www.w3.org/1999/xlink" xmlns:iso4217="http://www.xbrl.org/2003/iso4217" '
        f'xmlns:xbrldi="http://xbrl.org/2006/xbrldi" {decl}>',
        f'  <link:schemaRef xlink:type="simple" xlink:href="{ENTRY_POINT}"/>',
        *ctx_xml, *unit_xml, *body, "</xbrli:xbrl>", ""])
    out = ROOT / "runs" / run_name / "xbrl"
    out.mkdir(parents=True, exist_ok=True)
    (out / f"{doc_id}.xbrl").write_text(xml)
    (out / f"{doc_id}_left_out.json").write_text(json.dumps(left_out, indent=1, sort_keys=True))
    print(f"{doc_id}: {len(body)} facts written, {len(left_out)} left out, namespaces {sorted(ns)}")


if __name__ == "__main__":
    a = sys.argv[1:]
    run, doc = (a + ["corrected", "ALB2025"][len(a):])[:2] if len(a) < 2 else a[:2]
    if doc not in ENTITY:
        sys.exit(f"no entity data for {doc}; choose one of {sorted(ENTITY)}")
    if not (ROOT / "runs" / run / "facts.json").exists():
        sys.exit(f"no runs/{run}/facts.json")
    build(run, doc)
