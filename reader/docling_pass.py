"""Run Docling (layout + TableFormer, no OCR, no remote services) on every cropped page.

Writes runs/docling/<page>.json: Docling's own document export, untouched.
Everything after this step is deterministic Python and reads only these files.
"""
import json
import sys
import time
from pathlib import Path

from docling.datamodel.base_models import InputFormat
from docling.datamodel.pipeline_options import PdfPipelineOptions, TableFormerMode
from docling.document_converter import DocumentConverter, PdfFormatOption

ROOT = Path(__file__).resolve().parent.parent


def converter() -> DocumentConverter:
    opts = PdfPipelineOptions()
    opts.do_ocr = False
    opts.do_table_structure = True
    opts.table_structure_options.mode = TableFormerMode.ACCURATE
    opts.table_structure_options.do_cell_matching = True
    opts.enable_remote_services = False
    return DocumentConverter(format_options={InputFormat.PDF: PdfFormatOption(pipeline_options=opts)})


def main(out_dir: str = "runs/docling") -> None:
    out = ROOT / out_dir
    out.mkdir(parents=True, exist_ok=True)
    conv = converter()
    timings = {}
    for pdf in sorted((ROOT / "pages").glob("*.pdf")):
        t0 = time.time()
        res = conv.convert(pdf)
        timings[pdf.stem] = round(time.time() - t0, 2)
        (out / f"{pdf.stem}.json").write_text(json.dumps(res.document.export_to_dict(), indent=1, sort_keys=True))
        print(f"{pdf.stem}: {len(res.document.tables)} table(s), {timings[pdf.stem]} s", flush=True)
    (out / "_timings.json").write_text(json.dumps(timings, indent=1, sort_keys=True))


if __name__ == "__main__":
    main(*sys.argv[1:])
