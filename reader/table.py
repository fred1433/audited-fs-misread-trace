"""Docling table export -> a plain grid of cells with page coordinates (top-left origin, PDF points)."""
import json
from dataclasses import dataclass, field
from pathlib import Path


@dataclass
class Cell:
    row: int
    col: int
    text: str
    bbox: tuple  # (x0, y0, x1, y1), top-left origin, PDF points
    header: bool = False


@dataclass
class Table:
    page_id: str       # e.g. CRG2025_p90
    page_no: int       # page in the original report (1-based)
    page_size: tuple   # (width, height) in points
    n_rows: int
    n_cols: int
    cells: list = field(default_factory=list)

    def grid(self):
        g = [[None] * self.n_cols for _ in range(self.n_rows)]
        for c in self.cells:
            g[c.row][c.col] = c
        return g

    def text(self, r, c):
        cell = self.grid()[r][c]
        return cell.text.strip() if cell else ""


def _to_topleft(bb: dict, height: float) -> tuple:
    if bb.get("coord_origin", "TOPLEFT") == "BOTTOMLEFT":
        return (bb["l"], height - bb["t"], bb["r"], height - bb["b"])
    return (bb["l"], bb["t"], bb["r"], bb["b"])


def load_tables(path: Path) -> list:
    doc = json.loads(Path(path).read_text())
    page_id = Path(path).stem
    page_no = int(page_id.rsplit("_p", 1)[1])
    size = next(iter(doc["pages"].values()))["size"]
    width, height = size["width"], size["height"]
    tables = []
    for t in doc["tables"]:
        data = t["data"]
        tab = Table(page_id, page_no, (width, height), data["num_rows"], data["num_cols"])
        for c in data["table_cells"]:
            bbox = _to_topleft(c["bbox"], height) if c.get("bbox") else None
            for r in range(c["start_row_offset_idx"], c["end_row_offset_idx"]):
                for k in range(c["start_col_offset_idx"], c["end_col_offset_idx"]):
                    tab.cells.append(Cell(r, k, c["text"], bbox, bool(c.get("column_header"))))
        tables.append(tab)
    return tables


def page_texts(path: Path) -> list:
    doc = json.loads(Path(path).read_text())
    return [t["text"] for t in doc["texts"]]
