"""Read the official SSMxT_2022v1 package (zip from ssm.com.my) without unpacking it."""
import re
import zipfile
from functools import lru_cache
from pathlib import Path
from xml.etree import ElementTree as ET

ROOT = Path(__file__).resolve().parent.parent
ZIP = ROOT / "work" / "SSMxT_2022v1.zip"
BASE = "SSMxT_2022v1.0/rep/ssm/ca-2016/fs/mfrs/"
ENTRY_POINT = "https://mbrs.ssm.com.my/taxonomy/SSMxT2022v1.0/rep/ssm/ca-2016/fs/mfrs/ssmt-fs-mfrs_2022-12-31_entry_point.xsd"
ROLES = {"sofp": "210000", "pl": "310000"}   # current/non-current SOFP; P&L by function of expense
X = "{http://www.w3.org/1999/xlink}"
LINK = "{http://www.xbrl.org/2003/linkbase}"


def _zip():
    return zipfile.ZipFile(ZIP)


@lru_cache
def role_concepts(statement: str) -> list:
    """Concept ids in the presentation linkbase of the role, in order, without abstracts/tables/axes."""
    name = f"{BASE}pre_ssmt-fs-mfrs_2022-12-31_role-{ROLES[statement]}.xml"
    xml = _zip().read(name).decode()
    ids = [m.split("#")[1] for m in re.findall(r'xlink:href="([^"]+#[^"]+)"', xml)]
    seen, out = set(), []
    for i in ids:
        if i in seen or not re.match(r"(ifrs-full|ssmt|ssmt-mfrs)_", i) or re.search(r"(Abstract|Table|LineItems|Axis|Member)$", i):
            continue
        seen.add(i)
        out.append(i)
    return out


@lru_cache
def labels() -> dict:
    """Standard English labels for every concept, from the label linkbases in the package."""
    out = {}
    with _zip() as z:
        for name in z.namelist():
            if not re.search(r"lab[^/]*en[^/]*\.xml$", name):
                continue
            try:
                root = ET.fromstring(z.read(name))
            except ET.ParseError:
                continue
            for link in root.iter(f"{LINK}labelLink"):
                loc, lab, arcs = {}, {}, []
                for e in link:
                    tag = e.tag.split("}")[1]
                    if tag == "loc":
                        loc[e.get(X + "label")] = e.get(X + "href").split("#")[1]
                    elif tag == "label" and e.get(X + "role", "").endswith("/label"):
                        lab.setdefault(e.get(X + "label"), e.text)
                    elif tag == "labelArc":
                        arcs.append((e.get(X + "from"), e.get(X + "to")))
                for a, b in arcs:
                    if a in loc and b in lab:
                        out.setdefault(loc[a], lab[b])
    return out


@lru_cache
def all_element_ids() -> frozenset:
    """Every element id declared in any schema of the package (used by the test that greps our ids)."""
    ids = set()
    with _zip() as z:
        for name in z.namelist():
            if name.endswith(".xsd"):
                ids.update(re.findall(r'<(?:xsd?:)?element[^>]*\bid="([^"]+)"', z.read(name).decode("utf-8", "ignore")))
    return frozenset(ids)


@lru_cache
def calc_totals() -> frozenset:
    """Concepts that are the total of a summation in the face-statement calculation linkbases
    (role 200100 statement of financial position, 300100 profit or loss by function)."""
    out = set()
    with _zip() as z:
        for name in z.namelist():
            if name.startswith(BASE + "cal_") and ("role-200100" in name or "role-300100" in name):
                xml = z.read(name).decode()
                locs = dict(re.findall(r'xlink:href="[^"]+#([^"]+)" xlink:label="([^"]+)"', xml))
                locs = {lab: cid for cid, lab in locs.items()}
                out.update(locs[f] for f in re.findall(r'<link:calculationArc[^>]*xlink:from="([^"]+)"', xml) if f in locs)
    return frozenset(out)
