"""Write runs/env.json: machine, versions, model, timings and the measured memory peak of a full run."""
import importlib.metadata as md
import json
import platform
import re
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent


def sh(*cmd):
    return subprocess.run(cmd, capture_output=True, text=True).stdout.strip()


def main(run, wall_s, peak_gb):
    log = (ROOT / "work" / "ollama.log").read_text() if (ROOT / "work" / "ollama.log").exists() else ""
    m = re.search(r"\(version ([\d.]+)\)", log)
    env = {
        "machine": {"chip": sh("sysctl", "-n", "machdep.cpu.brand_string"),
                    "memory_gb": int(sh("sysctl", "-n", "hw.memsize")) // 2**30,
                    "os": f"macOS {platform.mac_ver()[0]}", "python": platform.python_version()},
        "packages": {p: md.version(p) for p in ("docling", "docling-core", "docling-ibm-models", "docling-parse",
                                                 "pymupdf", "arelle-release")},
        "docling_options": {"ocr": False, "table_structure": "TableFormer ACCURATE", "cell_matching": True,
                            "remote_services": False},
        "ollama_server": m.group(1) if m else None,
        "model": json.loads((ROOT / "runs" / run / "model.json").read_text()) | {"temperature": 0, "seed": 7,
                                                                               "used_for": "lines no rule maps"},
        "model_calls": len(json.loads((ROOT / "runs" / run / "model_calls.json").read_text())),
        "docling_seconds_per_page": json.loads((ROOT / "runs" / run / "docling" / "_timings.json").read_text()),
        "full_chain_wall_seconds": float(wall_s),
        "full_chain_peak_memory_gb": float(peak_gb),
        "peak_memory_method": "sum of resident memory of the whole process tree (Docling, reader, Ollama server "
                              "and runner), sampled every 2 s",
        "network": "reproduction run with outbound network denied except 127.0.0.1 (macOS sandbox-exec)",
        "paid_api_calls": 0,
    }
    (ROOT / "runs" / "env.json").write_text(json.dumps(env, indent=1, sort_keys=True))
    print(json.dumps(env, indent=1))


if __name__ == "__main__":
    main(*sys.argv[1:])
