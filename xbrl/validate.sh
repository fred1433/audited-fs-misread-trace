#!/bin/bash
# Validate one instance with Arelle (open source), offline, against the official SSMxT_2022v1 package.
# Checks run: XBRL 2.1 schema and linkbase validity, XBRL Dimensions, Calculation 1.1 (round-to-nearest).
# Not run: SSM business rules (formula linkbase), mTool, lodgement.
set -euo pipefail
cd "$(dirname "$0")/.."
export LANG=en_US.UTF-8 LC_ALL=en_US.UTF-8
inst="${1:-}"
if [ -z "$inst" ] || [ ! -f "$inst" ]; then echo "usage: xbrl/validate.sh runs/<run>/xbrl/<doc>.xbrl" >&2; exit 2; fi
log="${inst%.xbrl}_arelle.txt"
rm -f -- "$log"
.venv/bin/arelleCmdLine --file "$inst" --packages work/SSMxT_2022v1.zip --internetConnectivity offline \
  --validate --calc c11r --formula none --uiLang en --logFile "$log" > /dev/null 2>&1
# Arelle exits 0 when it runs to the end, whatever it finds: a non-zero code (a crash) stops here.
# What it found is read from its log by xbrl/summary.py.
.venv/bin/python -m xbrl.summary "$log"
