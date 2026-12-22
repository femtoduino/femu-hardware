#!/bin/zsh
# Build FEMU 1.1 at other board lengths for the ground-length sweep, check each one, and export fab files.
#   scripts/build_variants.sh 18 24        -> variants/L18/, variants/L24/  (kicad/, reports/, fab/)
#   scripts/build_variants.sh main         -> fab/ for the default 31.5 mm board in kicad/ (run build.sh first)
# Every variant uses the same schematic (kicad/femu.kicad_sch, from build_sch.py via build.sh) and
# build_pcb.py with FEMU_LEN / FEMU_OUT; only the board length (and the bottom-silk length label) differs.
set -e
ROOT=${0:A:h:h}; PY=/Applications/KiCad/KiCad.app/Contents/Frameworks/Python.framework/Versions/3.9/bin/python3
FILTER='Deprecat|^\s*$|Fontconfig|wxApp|Debug:|assert'

fab() {   # $1: project dir holding kicad/femu.kicad_pcb; writes $1/fab/ and $1/fab.zip
  local P=$1/kicad/femu.kicad_pcb F=$1/fab
  rm -rf $F $1/fab.zip; mkdir -p $F
  kicad-cli pcb export gerbers -o $F/ --subtract-soldermask \
    -l F.Cu,In1.Cu,In2.Cu,In3.Cu,In4.Cu,B.Cu,F.Mask,B.Mask,F.Paste,B.Paste,F.Silkscreen,B.Silkscreen,Edge.Cuts $P >/dev/null
  # blind/buried spans get their own drill files automatically (as FEMU 1.0's PCBWay set)
  kicad-cli pcb export drill -o $F/ --excellon-separate-th --generate-map --map-format pdf $P >/dev/null
  kicad-cli pcb export pos -o $F/femu-all.pos --side both --format ascii --units mm --exclude-dnp $P >/dev/null
  (cd $F && zip -q -X ../fab.zip *)
  echo "fab: $(ls $F | wc -l | tr -d ' ') files -> ${1#$ROOT/}/fab.zip"
}

for L in "$@"; do
  if [[ $L == main ]]; then fab $ROOT; continue; fi
  V=$ROOT/variants/L$L
  echo "=== L$L"
  rm -rf $V; mkdir -p $V/kicad $V/reports
  cp $ROOT/kicad/femu.kicad_sch $ROOT/kicad/femu-rescue.* $ROOT/kicad/femu-cache.lib $V/kicad/
  # variants/L*/kicad is two levels deeper than kicad/: re-point the shared FEMU 1.0 libraries
  for t in fp sym; do
    sed 's#${KIPRJMOD}/../../femu/#${KIPRJMOD}/../../../../femu/#g' $ROOT/kicad/$t-lib-table > $V/kicad/$t-lib-table
  done
  kicad-cli sch export netlist --format kicadsexpr -o $V/reports/femu.net $V/kicad/femu.kicad_sch >/dev/null 2>&1
  FEMU_LEN=$L FEMU_OUT=$V $PY -I $ROOT/scripts/build_pcb.py > $V/reports/build_pcb.log 2>&1 \
    || { grep -v -E "Debug:|Deprecat" $V/reports/build_pcb.log | tail -20; exit 1; }
  grep "^DX" $V/reports/build_pcb.log
  FEMU_OUT=$V $ROOT/scripts/check.sh
  FEMU_LEN=$L FEMU_OUT=$V $PY -I $ROOT/scripts/tracks.py 2>&1 | grep -v -E $FILTER
  fab $V
done
