"""Sort Arelle's log into messages about our instance and messages about the taxonomy package itself."""
import json
import re
import sys
from collections import Counter
from pathlib import Path


def summarise(log_path):
    text = Path(log_path).read_text()
    entries = re.split(r"\n(?=\[)", text)
    ours, taxonomy = Counter(), Counter()
    calc = []
    for e in entries:
        m = re.match(r"\[([^\]]*)\]", e)
        if not m or m.group(1) in ("", "info", "debug", "info:profileActivity"):
            continue
        code = m.group(1)
        if "mbrs.ssm.com.my/taxonomy" in e and ".xbrl" not in e.split(" - ")[-1]:
            taxonomy[code] += 1
        else:
            ours[code] += 1
            if code.startswith("calc11e"):
                c = re.search(r"from (\S+) in link role \S+role-(\d+a?) reported sum \[([-\d]+), ([-\d]+)\] computed sum \[([-\d]+), ([-\d]+)\]", e)
                if c:
                    calc.append({"total": c.group(1), "role": c.group(2), "reported": [int(c.group(3)), int(c.group(4))],
                                 "computed": [int(c.group(5)), int(c.group(6))]})
    out = {"instance_messages": dict(ours), "taxonomy_messages": dict(taxonomy), "calculation_inconsistencies": calc,
           # True only means Arelle ran to its end ("validated in" in its log), not that the instance passed
           "validation_ran": bool(re.search(r"validated in", text))}
    dest = Path(log_path).with_name(Path(log_path).stem.replace("_arelle", "") + "_arelle_summary.json")
    dest.write_text(json.dumps(out, indent=1, sort_keys=True))
    print(json.dumps({k: v for k, v in out.items() if k != "calculation_inconsistencies"}),
          f"calc inconsistencies: {len(calc)}")


if __name__ == "__main__":
    summarise(sys.argv[1])
