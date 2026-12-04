"""Cut the statement pages out of each annual report (PyMuPDF only).

Each crop is a one-page PDF named <doc>_p<page>.pdf, where <page> is the page index
in the original PDF (1-based), so provenance always points back to the source report.
"""
import hashlib
import json
import sys
from pathlib import Path

import pymupdf

ROOT = Path(__file__).resolve().parent.parent


def main(work_dir: str = "work") -> None:
    sources = json.loads((ROOT / "sources.json").read_text())
    out = ROOT / "pages"
    out.mkdir(exist_ok=True)
    for doc_id, src in sources.items():
        pdf = ROOT / work_dir / Path(src["url"]).name
        digest = hashlib.sha256(pdf.read_bytes()).hexdigest()
        if digest != src["sha256"]:
            sys.exit(f"{pdf.name}: sha256 {digest} does not match sources.json")
        doc = pymupdf.open(pdf)
        for page in sorted({p for ps in src["pages"].values() for p in ps}):
            one = pymupdf.open()
            one.insert_pdf(doc, from_page=page - 1, to_page=page - 1)
            one.save(out / f"{doc_id}_p{page}.pdf", garbage=4, deflate=True)
            print(f"{doc_id} page {page} -> pages/{doc_id}_p{page}.pdf")


if __name__ == "__main__":
    main(*sys.argv[1:])
