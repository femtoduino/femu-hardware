#!/bin/zsh
# Run ERC, DRC (+parity, refill) on a copy, connectivity parity, and "unchanged" checks.
set -u
ROOT=${0:A:h:h}; PY=/Applications/KiCad/KiCad.app/Contents/Frameworks/Python.framework/Versions/3.9/bin/python3
O=${FEMU_OUT:-$ROOT}   # project dir with kicad/ and reports/ (a variant sets FEMU_OUT)
W=$O/reports/work; rm -rf $W; mkdir -p $W
cp $O/kicad/femu.kicad_{pcb,sch,pro} $O/kicad/femu-rescue.* $W/
# The library tables point at FEMU 1.0's libraries (../femu/kicad/3rd-party); make that absolute for the copy.
LIBS=${ROOT:h}/femu/kicad/3rd-party; [[ -d $LIBS ]] || { echo "missing $LIBS"; exit 1; }
for t in fp sym; do sed -E "s#\\\$\{KIPRJMOD\}/(\.\./)+femu/kicad/3rd-party#$LIBS#g" $O/kicad/$t-lib-table > $W/$t-lib-table; done
cd $W
kicad-cli sch erc --format json --severity-all -o $O/reports/erc.json femu.kicad_sch 2>&1 | grep -E "Found|violations"
kicad-cli sch export netlist --format kicadsexpr -o $O/reports/femu.net femu.kicad_sch >/dev/null 2>&1
# keep this machine's absolute paths out of the committed netlist (library uris, source path)
sed -i '' "s#${ROOT:h}/##g" $O/reports/femu.net
kicad-cli pcb drc --format json --units mm --severity-all --schematic-parity --refill-zones -o $O/reports/drc.json femu.kicad_pcb 2>&1 | grep -E "Found"
$PY -I $ROOT/scripts/parity.py $O/kicad/femu.kicad_pcb $O/reports/femu.net 2>&1 | grep -v -E "Deprecat|^\s*$|Fontconfig|wxApp|Debug:|assert"
$PY -I $ROOT/scripts/unchanged.py 2>&1 | grep -v -E "Deprecat|^\s*$|Fontconfig|wxApp|Debug:|assert"
python3 $ROOT/scripts/compare_reports.py
