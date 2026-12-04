#!/usr/bin/env bash
# Stages 1 and 2 end to end, after src/fetch_inputs.py and src/city_sample.py.
#
# Every step resumes: rows already computed under the current method and
# config are kept, anything else (an older method, a failed square, a city
# cut off half-way) is recomputed. So the script can simply be rerun after an
# interruption, or after a config change, and only redoes what changed.
# Downloads are retried: up to three extraction rounds over a flaky link.
# Validation runs after the measurement steps and again at the end, with N
# random neighbourhoods and one city recomputed from scratch (RECOMPUTE=N,
# default 5); the run stops if a check fails.
set -u
cd "$(dirname "$0")/src"
PY=../.venv/bin/python
LOG=../data/processed/run_stage1.log
RECOMPUTE=${RECOMPUTE:-5}
echo "start $(date '+%F %T')" >> "$LOG"

step() {   # step <script> [args...]: run, log, stop on failure
    echo "== $* $(date +%T)" >> "$LOG"
    $PY "$@" >> "$LOG" 2>&1 || { echo "FAILED $*" >> "$LOG"; echo "FAILED $* (see $LOG)"; exit 1; }
}

for round in 1 2 3; do
    echo "== osm_extract round $round $(date +%T)" >> "$LOG"
    if $PY osm_extract.py --workers 1 --downloads 2 >> "$LOG" 2>&1; then ok=1; break; else ok=0; fi
done
if [ "$ok" != 1 ]; then echo "STOPPED: states still missing after 3 rounds" >> "$LOG"; exit 1; fi

$PY gtfs_fetch.py >> "$LOG" 2>&1 || echo "WARNING: some transit feeds failed" >> "$LOG"
step connectivity.py --workers 8
step transit.py
step logistics.py
step metro.py
step validate.py --sections inputs sample streets transit logistics metro
step index.py
step stage1_scaling.py
step stage2_carbon.py
step location.py
step validate.py --recompute "$RECOMPUTE"
step profiles.py
step render.py --workers 6
step report.py
echo "finished $(date '+%F %T')" >> "$LOG"
echo "done: outputs/report/REPORT.md, outputs/report/cities/, outputs/report/atlas/, outputs/validation.md"
