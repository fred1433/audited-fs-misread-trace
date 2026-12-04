"""Is a reproduction identical to the committed run? Compares Docling output and reader facts."""
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent


def main(ref="corrected", new="repro"):
    for r in (ref, new):
        if not (ROOT / "runs" / r / "facts.json").exists():
            sys.exit(f"no runs/{r}/facts.json (run ./reproduce.sh {new} first)")
    same = True
    for f in sorted((ROOT / "runs" / "docling").glob("*.json")):
        if f.name.startswith("_"):
            continue
        g = ROOT / "runs" / new / "docling" / f.name
        if not g.exists() or json.loads(f.read_text()) != json.loads(g.read_text()):
            print(f"docling output differs: {f.name}")
            same = False
    a = json.loads((ROOT / "runs" / ref / "facts.json").read_text())["documents"]
    b = json.loads((ROOT / "runs" / new / "facts.json").read_text())["documents"]
    if a != b:
        print("reader facts differ")
        same = False
    for name in ("score.json",):
        x = json.loads((ROOT / "runs" / ref / name).read_text())
        y = json.loads((ROOT / "runs" / new / name).read_text())
        x.pop("run"), y.pop("run")
        if x != y:
            print(f"{name} differs")
            same = False
    print("identical to runs/" + ref if same else "NOT identical")
    sys.exit(0 if same else 1)


if __name__ == "__main__":
    main(*sys.argv[1:])
