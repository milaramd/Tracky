#!/bin/bash
# run_river.sh <script> [args]: quiet run, shows only errors and time
python3 /home/claude/e46/tools/places/"$@" 2>&1 | grep -v -E "INFO|^Fra|^Saved|^$|^ *$" | tail -15; echo "exit ${PIPESTATUS[0]}"
