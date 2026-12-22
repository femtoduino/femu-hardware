#!/bin/zsh
# Rebuild femu-1.1 from FEMU 1.0 (source/) and run every check.
set -e
ROOT=${0:A:h:h}; PY=/Applications/KiCad/KiCad.app/Contents/Frameworks/Python.framework/Versions/3.9/bin/python3
python3 $ROOT/scripts/build_sch.py
kicad-cli sch export netlist --format kicadsexpr -o $ROOT/reports/femu.net $ROOT/kicad/femu.kicad_sch >/dev/null 2>&1
LOG=$ROOT/reports/build_pcb.log
$PY -I $ROOT/scripts/build_pcb.py > $LOG 2>&1 || { grep -v -E "Debug:|Deprecat" $LOG | tail -20; exit 1; }
grep "^DX" $LOG
$ROOT/scripts/check.sh
$PY -I $ROOT/scripts/tracks.py 2>&1 | grep -v -E "Deprecat|^\s*$|Fontconfig|wxApp|Debug:|assert"
