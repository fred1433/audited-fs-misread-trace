"""Download, once, the three annual reports and the SSMxT_2022v1 package into work/, and check their sha256.

The reports come from each issuer's own website; nothing is fetched from bursamalaysia.com.
After this step every other command runs without the network.
"""
import hashlib
import json
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent


def fetch(url, dest, sha):
    if not dest.exists():
        req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0 (research reproduction)"})
        with urllib.request.urlopen(req, timeout=120) as r:
            dest.write_bytes(r.read())
    got = hashlib.sha256(dest.read_bytes()).hexdigest()
    status = "ok" if sha is None or got == sha else f"MISMATCH (expected {sha})"
    print(f"{dest.name}: sha256 {got} {status}")


def main():
    work = ROOT / "work"
    work.mkdir(exist_ok=True)
    for src in json.loads((ROOT / "sources.json").read_text()).values():
        fetch(src["url"], work / Path(src["url"]).name, src["sha256"])
    meta = json.loads((ROOT / "sources_taxonomy.json").read_text())
    fetch(meta["url"], work / "SSMxT_2022v1.zip", meta["sha256"])


if __name__ == "__main__":
    main()
