#!/usr/bin/env python3
"""Build femu-1.1's schematic from the KiCad-10-upgraded FEMU 1.0 schematic.

Source: source/femu-upgraded.kicad_sch (femu-hardware 443a76b, kicad-cli sch upgrade, KiCad 10.0.7).
Output: kicad/femu.kicad_sch

Changes (and nothing else):
1. Antenna-side pi tuning network on the feed between C2/C3 and ANT1, per Espressif's
   ESP32 hardware design guidelines ("Adding a CLC matching circuit near the antenna is
   recommended to adjust the antenna"). The existing L1/C3/C2 network stays as the chip
   matching circuit near the chip.
     C28 shunt (antenna side)  0201, DNP
     R9  series                0201, 0R fitted
     C27 shunt (line side)     0201, DNP
   As fitted (0R, both shunts DNP) the circuit is electrically the same as FEMU 1.0.
2. Local labels RF_50R (chip side of R9) and ANT_FEED (antenna side) name the two nets.
3. ANT1, U1 and Y1 Footprint fields get their library nicknames so they match the board.
4. Title block revision.
"""
import re, sys, uuid
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
src = (ROOT / 'source/femu-upgraded.kicad_sch').read_text()
s = src

_uid_n = [0]
def uid():
    # Deterministic (uuid5 over a call counter) so re-running the build doesn't churn the schematic.
    _uid_n[0] += 1
    return str(uuid.uuid5(uuid.NAMESPACE_URL, 'femu-1.1/build_sch/%d' % _uid_n[0]))

def sym_block(ref):
    i = s.find('(property "Reference" "%s"' % ref)
    j = s.rfind('\n\t(symbol\n', 0, i)
    k = s.find('\n\t)\n', i)
    return j, k + 4, s[j:k + 4]

# --- 1. template symbols from the existing file --------------------------------
_, _, c2 = sym_block('C2')
assert '(lib_id "femu-rescue:C_Small-Device")' in c2 and '(at 52.07 88.9 0)' in c2

# a resistor template: any R_Small_US instance
m = re.search(r'\n\t\(symbol\n\t\t\(lib_id "femu-rescue:R_Small_US-Device"\).*?\n\t\)\n', s, re.S)
rtpl = m.group(0)
# a GND template: the one under C2
i = s.find('(lib_id "femu-rescue:GND-power")\n\t\t(at 52.07 92.71 0)')
assert i > 0
j = s.rfind('\n\t(symbol\n', 0, i); k = s.find('\n\t)\n', i)
gtpl = s[j:k + 4]

def place(tpl, x, y, rot, ref=None, value=None, footprint=None, dnp=False):
    b = tpl
    # instance position (first (at ...) after lib_id)
    ox, oy = map(float, re.search(r'\(lib_id "[^"]+"\)\s*\(at ([-\d.]+) ([-\d.]+) [-\d.]+\)', b).groups())
    dx, dy = x - ox, y - oy
    def mv(mt):
        return '(at %s %s %s)' % (fmt(float(mt.group(1)) + dx), fmt(float(mt.group(2)) + dy), mt.group(3))
    b = re.sub(r'\(at ([-\d.]+) ([-\d.]+) ([-\d.]+)\)', mv, b)
    b = re.sub(r'(\(lib_id "[^"]+"\)\s*\(at [-\d.]+ [-\d.]+ )[-\d.]+\)', lambda mt: mt.group(1) + str(rot) + ')', b, count=1)
    b = re.sub(r'\(uuid "[^"]+"\)', lambda _: '(uuid "%s")' % uid(), b)
    if ref:
        b = re.sub(r'\(property "Reference" "[^"]*"', '(property "Reference" "%s"' % ref, b)
    if value:
        b = re.sub(r'\(property "Value" "[^"]*"', '(property "Value" "%s"' % value, b)
    if footprint:
        b = re.sub(r'\(property "Footprint" "[^"]*"', '(property "Footprint" "%s"' % footprint, b)
    if dnp:
        b = b.replace('(dnp no)', '(dnp yes)', 1).replace('(in_bom yes)', '(in_bom no)', 1)
    return b

def fmt(v):
    return ('%.4f' % v).rstrip('0').rstrip('.')

def wire(x1, y1, x2, y2):
    return ('\n\t(wire\n\t\t(pts\n\t\t\t(xy %s %s) (xy %s %s)\n\t\t)\n\t\t(stroke\n\t\t\t(width 0)\n\t\t\t(type default)\n\t\t)\n\t\t(uuid "%s")\n\t)\n'
            % (fmt(x1), fmt(y1), fmt(x2), fmt(y2), uid()))

def junction(x, y):
    return ('\n\t(junction\n\t\t(at %s %s)\n\t\t(diameter 0)\n\t\t(color 0 0 0 0)\n\t\t(uuid "%s")\n\t)\n' % (fmt(x), fmt(y), uid()))

def label(text, x, y):
    return ('\n\t(label "%s"\n\t\t(at %s %s 0)\n\t\t(effects\n\t\t\t(font\n\t\t\t\t(size 1.27 1.27)\n\t\t\t)\n\t\t\t(justify left bottom)\n\t\t)\n\t\t(uuid "%s")\n\t)\n'
            % (text, fmt(x), fmt(y), uid()))

# --- 2. split the ANT1 feed wire (31.75,83.82)-(52.07,83.82) ---------------------
Y = 83.82
wm = re.search(r'\n\t\(wire\s*\(pts\s*\(xy 31\.75 83\.82\) \(xy 52\.07 83\.82\)\s*\).*?\n\t\)\n', s, re.S)
assert wm, 'feed wire not found'
s = s[:wm.start()] + '\n' + s[wm.end():]

XC28, XR9, XC27 = 36.83, 41.91, 46.99   # R9 pins at XR9 -/+ 2.54 when rotated 90
new = []
new.append(wire(31.75, Y, XC28, Y))
new.append(wire(XC28, Y, XR9 - 2.54, Y))
new.append(wire(XR9 + 2.54, Y, XC27, Y))
new.append(wire(XC27, Y, 52.07, Y))
new.append(junction(XC28, Y)); new.append(junction(XC27, Y))
for x, pref in ((XC28, '#PWR0901'), (XC27, '#PWR0902')):
    new.append(wire(x, Y, x, 86.36))      # to shunt pin 1
    new.append(wire(x, 91.44, x, 92.71))  # shunt pin 2 to GND
    new.append(place(gtpl, x, 92.71, 0, ref=pref))
new.append(place(c2, XC28, 88.9, 0, ref='C28', value='DNP', footprint='Capacitor_SMD:C_0201_0603Metric', dnp=True))
new.append(place(c2, XC27, 88.9, 0, ref='C27', value='DNP', footprint='Capacitor_SMD:C_0201_0603Metric', dnp=True))
new.append(place(rtpl, XR9, Y, 90, ref='R9', value='0R', footprint='Resistor_SMD:R_0201_0603Metric'))
new.append(label('ANT_FEED', 32.385, Y))
new.append(label('RF_50R', 47.625, Y))

# insert before the first top-level symbol instance (after lib_symbols)
anchor = s.find('\n\t(symbol\n', s.find('(lib_symbols'))
# lib_symbols itself contains "\n\t\t(symbol" (two tabs), so this finds the first instance
s = s[:anchor] + ''.join(new) + s[anchor:]

# --- 3. ANT1 footprint field with library nickname -------------------------------
for ref, bare, full in (('ANT1', 'ANTENNA_W3008', 'W3008:ANTENNA_W3008'),
                        ('U1', 'QFN35P500X500X90-49N', 'ESP32-D2WD:QFN35P500X500X90-49N'),
                        ('Y1', 'OSC_ECS-TXO-2016-33-400-TR', 'ECS-TXO-2016-33-400-TR:OSC_ECS-TXO-2016-33-400-TR')):
    j, k, blk = sym_block(ref)
    blk2 = blk.replace('(property "Footprint" "%s"' % bare, '(property "Footprint" "%s"' % full)
    assert blk2 != blk, ref
    s = s[:j] + blk2 + s[k:]

# --- 4. title block ----------------------------------------------------------------
if '(title_block' in s:
    s = re.sub(r'\(rev "[^"]*"\)', '(rev "1.1")', s, count=1)
    if '(rev "1.1")' not in s:
        s = s.replace('(title_block', '(title_block\n\t\t(rev "1.1")', 1)
else:
    s = s.replace('\n\t(lib_symbols', '\n\t(title_block\n\t\t(title "FEMU")\n\t\t(rev "1.1")\n\t\t(comment 1 "Longer ground for the W3008; antenna-side pi tuning footprints")\n\t)\n\t(lib_symbols', 1)

out = ROOT / 'kicad/femu.kicad_sch'
out.write_text(s)
print('wrote', out)
