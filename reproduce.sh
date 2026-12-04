#!/bin/bash
# Re-run the whole chain from the cropped pages and compare with the committed corrected run.
# Needs, once: scripts/fetch_sources.py (network) and `ollama pull qwen2.5:3b`. Then runs offline.
set -euo pipefail
cd "$(dirname "$0")"
OUT="${1:-repro}"
export HF_HUB_OFFLINE=1 TRANSFORMERS_OFFLINE=1
.venv/bin/python -m reader.docling_pass "runs/$OUT/docling"
scripts/with_ollama.sh .venv/bin/python -m reader.read "$OUT" "runs/$OUT/docling"
.venv/bin/python -m bench.reference
.venv/bin/python -m bench.score "$OUT"
.venv/bin/python -m xbrl.build "$OUT" ALB2025
xbrl/validate.sh "runs/$OUT/xbrl/ALB2025.xbrl"
.venv/bin/python -m pytest -q tests
.venv/bin/python scripts/compare_runs.py corrected "$OUT"
