#!/usr/bin/env python3
"""Build femu-1.1's board from the KiCad-10-upgraded FEMU 1.0 board.

Run with KiCad's bundled Python:  python3 -I scripts/build_pcb.py
Inputs : source/femu-upgraded.kicad_pcb (femu-hardware 443a76b, kicad-cli pcb upgrade, 10.0.7)
         kicad/femu.kicad_sch (from build_sch.py) and its exported netlist reports/femu.net
Output : kicad/femu.kicad_pcb

What changes (nothing else moves):
- The board gets longer at the antenna end (away from the USB-A plug) so the ground's
  longest dimension reaches about a quarter wavelength at 2.45 GHz (30.6 mm). BOARD_LEN_MM
  is the one knob. This is a chosen target, not a datasheet value: published small-ground
  data (Ignion NN02-101 CST simulations) shows ~14 % efficiency at 15 x 10 mm and ~78 % on a
  30 mm disk, with no data between. Confirm with a VNA and a range test on the real board.
- ANT1, its ground clearance (zone notches), the slot inside it, and the curved board end all
  move by the same dx; the antenna keeps FEMU 1.0's orientation and position relative to the end.
- The 50-ohm feed (0.212 mm on F.Cu over In1 GND, FEMU 1.0's width) runs from C2 to the new ANT1
  position, with GND through vias on both sides.
- Antenna-side pi footprints C27 (shunt, DNP), R9 (series 0R), C28 (shunt, DNP) sit just before
  the clearance, in the same pattern as FEMU 1.0's L1/C3/C2.
- A rule area on every copper layer keeps vias and pours out of the antenna clearance.
- Board nets are renamed to the schematic's own names (connectivity unchanged), so DRC's
  schematic parity can be used.
- GND through vias stitch the new ground area.
"""
import re, sys, math, os
from pathlib import Path
import pcbnew
from pcbnew import FromMM as MM, ToMM, VECTOR2I

BOARD_LEN_MM = float(os.environ.get('FEMU_LEN', '31.5'))   # FEMU 1.0: 13.0 mm. Default 31.5: Copper ground then spans ~31.0 mm (0.25 mm edge clearance each end).
ROOT = Path(__file__).resolve().parent.parent
O = Path(os.environ.get('FEMU_OUT', ROOT))   # holds kicad/ and reports/ (variants/L*/ for other lengths)
SRC = ROOT / 'source/femu-upgraded.kicad_pcb'
OUT = O / 'kicad/femu.kicad_pcb'
NET = O / 'reports/femu.net'
SCH = O / 'kicad/femu.kicad_sch'
STOCK = Path('/Applications/KiCad/KiCad.app/Contents/SharedSupport/footprints')

X_LEFT, X_RIGHT0 = 127.058, 140.058
DX = BOARD_LEN_MM - (X_RIGHT0 - X_LEFT)
RF_W = 0.212                  # FEMU 1.0 post-match trace width (commit 443a76b: "tiny RF trace ... 50ohm")
Y_RF = 94.130
VIA_PAD, VIA_DRILL = 0.5, 0.2 # PCBWay standard: drill >= 0.15, annular >= 0.15

# Load from a copy next to kicad/femu.kicad_pro: without the real project file KiCad falls back to
# default rules (0.5 mm copper-to-edge) and the zone fill below would use them.
# pcbnew.SaveBoard also rewrites the .kicad_pro next to the board, so write it fresh from FEMU 1.0's
# project every run: FEMU 1.0's rules, with copper-to-edge 0.025 -> 0.25 mm (PCBWay).
import shutil, json
shutil.copyfile(SRC, OUT)
_pro = json.loads((ROOT / 'source/femu-original.kicad_pro').read_text())
_pro['board']['design_settings']['rules']['min_copper_edge_clearance'] = 0.25
# PCBWay silkscreen minimum (help centre, 2019): text 0.8 mm high, 0.15 mm stroke. KiCad's default is 0.08 mm.
_pro['board']['design_settings']['rules']['min_text_height'] = 0.8
_pro['board']['design_settings']['rules']['min_text_thickness'] = 0.15
_pro['meta']['filename'] = 'femu.kicad_pro'
(OUT.with_suffix('.kicad_pro')).write_text(json.dumps(_pro, indent=2))
b = pcbnew.LoadBoard(str(OUT))
_edge = ToMM(b.GetDesignSettings().m_CopperEdgeClearance)
assert abs(_edge - 0.25) < 1e-6, 'project rules not loaded (copper-to-edge %.3f)' % _edge
assert abs(ToMM(b.GetDesignSettings().m_MinSilkTextThickness) - 0.15) < 1e-6, 'silk text rule not loaded'
mmv = lambda x, y: VECTOR2I(MM(x), MM(y))
keep = []                     # keep removed objects referenced (SWIG lifetime trap)

# ---------------------------------------------------------------- 1. outline
for d in list(b.GetDrawings()):
    if d.GetLayer() != pcbnew.Edge_Cuts:
        continue
    if abs(ToMM(d.GetWidth()) - 0.01) < 1e-6:          # the slot (4 shapes) inside the antenna clearance
        d.Move(mmv(DX, 0))
        continue
    if d.GetShape() == pcbnew.SHAPE_T_SEGMENT:
        for get, put in ((d.GetStart, d.SetStart), (d.GetEnd, d.SetEnd)):
            p = get()
            if ToMM(p.x) > 139.0:
                put(VECTOR2I(p.x + MM(DX), p.y))

# ---------------------------------------------------------------- 2. pours
# GND pours (F.Cu, In1, B.Cu) stretch with the board; the notch moves with ANT1.
# The +3V3 plane on In4 keeps FEMU 1.0's extent (without the old notch, which no longer has an
# antenna over it): an unloaded 31 mm power plane would approach a half wave in FR4 at 2.4 GHz.
# The extension on In4 is poured GND instead (zone added below).
for z in b.Zones():
    o = z.Outline()
    if z.GetNetname() == '+3V3' or z.GetLayer() == pcbnew.In4_Cu:
        o.RemoveAllContours(); o.NewOutline()
        for x, y in ((127.0, 92.126), (140.157, 92.126), (140.157, 101.676), (127.0, 101.676)):
            o.Append(MM(x), MM(y))
        continue
    for i in range(o.TotalVertices()):
        p = o.CVertex(i)
        if ToMM(p.x) > 135.0:
            o.SetVertex(i, VECTOR2I(p.x + MM(DX), p.y))

# ---------------------------------------------------------------- 3. antenna
fps = {fp.GetReference(): fp for fp in b.GetFootprints()}
ant = fps['ANT1']
ant.Move(mmv(DX, 0))
# FEMU 1.0 surrounds the clearance with GND vias (x 135.128 column, y 97.028 row, x 139.19/139.57
# columns) and ties G1/G2 to them with short GND tracks. They belong to the antenna and move with it.
# The x 135.128 column is also copied back in place: those vias flank the feed line and anchor the
# GND track that runs left to x 134.02.
FENCE = (135.1, 92.0, 140.2, 97.3)
def inside(x, y):
    return FENCE[0] <= x <= FENCE[2] and FENCE[1] <= y <= FENCE[3]
n_fence = n_copy = 0
for t in list(b.GetTracks()):
    if t.GetNetname() != 'GND':
        continue
    pts = [t.GetPosition()] if t.GetClass() == 'PCB_VIA' else [t.GetStart(), t.GetEnd()]
    if all(inside(ToMM(p.x), ToMM(p.y)) for p in pts):
        if t.GetClass() == 'PCB_VIA' and abs(ToMM(t.GetPosition().x) - 135.128) < 0.01:
            c = t.Duplicate(); b.Add(c); n_copy += 1
        t.Move(mmv(DX, 0)); n_fence += 1

# ---------------------------------------------------------------- 4. nets from the schematic
net_txt = NET.read_text()
sch_net = {}
for blk in re.split(r'\n\t\t\(net\b', net_txt[net_txt.find('(nets'):])[1:]:
    name = re.search(r'\(name "([^"]*)"', blk).group(1)
    for r, p in re.findall(r'\(ref "([^"]+)"\)\s*\(pin "([^"]+)"', blk):
        sch_net[(r, p)] = name

def net(name):
    n = b.FindNet(name)
    if n is None:
        n = pcbnew.NETINFO_ITEM(b, name)
        b.Add(n)
    return n

# rename existing board nets by connectivity (one schematic name per board net)
rename = {}
for fp in b.GetFootprints():
    for pad in fp.Pads():
        bn = pad.GetNetname()
        sn = sch_net.get((fp.GetReference(), pad.GetNumber()))
        if not bn or sn is None or sn.startswith('unconnected-'):
            continue
        rename.setdefault(bn, set()).add(sn)
# the feed net splits in two (RF_50R stays with C2/C3); handled below
rename.pop('Net-(ANT1-PadFEED)', None)
for bn, sns in rename.items():
    assert len(sns) == 1, (bn, sns)
    sn = sns.pop()
    if sn != bn:
        b.FindNet(bn).SetNetname(sn)
b.BuildListOfNets() if hasattr(b, 'BuildListOfNets') else None

feed_old = b.FindNet('Net-(ANT1-PadFEED)')
rf50 = feed_old; rf50.SetNetname('/RF_50R')
antf = net('/ANT_FEED')
gnd = b.FindNet('GND')

# unconnected pins get KiCad's "unconnected-(...)" nets, as Update PCB from Schematic would
pads_on = {}
for fp in b.GetFootprints():
    for pad in fp.Pads():
        if pad.GetNetname():
            pads_on.setdefault(pad.GetNetname(), []).append(pad)
for fp in b.GetFootprints():
    for pad in fp.Pads():
        sn = sch_net.get((fp.GetReference(), pad.GetNumber()))
        if not (sn and sn.startswith('unconnected-')):
            continue
        bn = pad.GetNetname()
        if not bn or len(pads_on.get(bn, [])) == 1:
            pad.SetNet(net(sn))

# ---------------------------------------------------------------- 5. new footprints
sch = SCH.read_text()
def sym_uuid(ref):
    i = sch.find('(property "Reference" "%s"' % ref)
    j = sch.rfind('\n\t(symbol\n', 0, i)
    return re.search(r'\(uuid "([^"]+)"\)', sch[j:i]).group(1)

def add_fp(lib, name, ref, value, x, y, rot, dnp):
    fp = pcbnew.FootprintLoad(str(STOCK / (lib + '.pretty')), name)
    fp.SetFPID(pcbnew.LIB_ID(lib, name))
    fp.SetReference(ref); fp.SetValue(value)
    fp.SetPath(pcbnew.KIID_PATH('/' + sym_uuid(ref)))
    b.Add(fp)
    fp.SetPosition(mmv(x, y)); fp.SetOrientationDegrees(rot)
    if dnp:
        fp.SetDNP(True); fp.SetExcludedFromBOM(True)
    fp.Reference().SetVisible(False)    # as FEMU 1.0's C2, C3, L1
    return fp

c27 = add_fp('Capacitor_SMD', 'C_0201_0603Metric', 'C27', 'DNP', 133.3119 + DX, 94.4499, -90, True)
r9  = add_fp('Resistor_SMD',  'R_0201_0603Metric', 'R9',  '0R',  134.0256 + DX, 94.1324, 180, False)
c28 = add_fp('Capacitor_SMD', 'C_0201_0603Metric', 'C28', 'DNP', 134.7724 + DX, 94.4499, -90, True)

def pad(fp, num):
    for p in fp.Pads():
        if p.GetNumber() == num:
            return p
    raise KeyError((fp.GetReference(), num))

def setnet(fp, num, n):
    pad(fp, num).SetNet(n)
setnet(c27, '1', rf50); setnet(c27, '2', gnd)
setnet(r9, '2', rf50);  setnet(r9, '1', antf)
setnet(c28, '1', antf); setnet(c28, '2', gnd)
setnet(ant, 'FEED', antf)
for fp in (c27, r9, c28):
    for p in fp.Pads():
        if not p.GetNumber():
            continue   # paste-only apertures in the stock 0201 footprints
        assert sch_net[(fp.GetReference(), p.GetNumber())].lstrip('/') in (p.GetNetname().lstrip('/'),), (fp.GetReference(), p.GetNumber(), p.GetNetname())

def at(p):
    q = p.GetPosition(); return (round(ToMM(q.x), 3), round(ToMM(q.y), 3))
# rotation flips pads: check the on-line pads sit on the feed line
for fp, num, x in ((c27, '1', 133.312 + DX), (r9, '2', 133.706 + DX), (r9, '1', 134.346 + DX), (c28, '1', 134.772 + DX)):
    px, py = at(pad(fp, num))
    assert abs(px - x) < 0.03 and abs(py - Y_RF) < 0.03, (fp.GetReference(), num, px, py)
feed_pad = at(pad(ant, 'FEED'))
assert abs(feed_pad[0] - (135.56 + DX)) < 0.03 and abs(feed_pad[1] - 94.15) < 0.03, feed_pad

# ---------------------------------------------------------------- 6. feed tracks
for t in list(b.GetTracks()):
    if t.GetClass() == 'PCB_TRACK' and t.GetNetname() == '/RF_50R':
        if max(ToMM(t.GetStart().x), ToMM(t.GetEnd().x)) > 134.8:
            keep.append(t); b.Remove(t)

def track(x1, y1, x2, y2, n, w=RF_W):
    t = pcbnew.PCB_TRACK(b)
    t.SetStart(mmv(x1, y1)); t.SetEnd(mmv(x2, y2)); t.SetWidth(MM(w))
    t.SetLayer(pcbnew.F_Cu); t.SetNet(n); b.Add(t)
    return t

track(134.772, Y_RF, 133.312 + DX, Y_RF, rf50)
track(133.312 + DX, Y_RF, 133.706 + DX, Y_RF, rf50)
track(134.346 + DX, Y_RF, 134.772 + DX, Y_RF, antf)
track(134.772 + DX, Y_RF, 135.540 + DX, Y_RF, antf)
track(135.540 + DX, Y_RF, feed_pad[0], feed_pad[1], antf)

# ---------------------------------------------------------------- 7. antenna keep-out rule area
NOTCH = (135.204 + DX, 92.0, 139.148 + DX, 96.952)   # FEMU 1.0's pour notch, moved with ANT1
ka = pcbnew.ZONE(b)
ka.SetIsRuleArea(True)
ka.SetLayerSet(pcbnew.LSET.AllCuMask())
ka.SetDoNotAllowVias(True); ka.SetDoNotAllowTracks(False); ka.SetDoNotAllowPads(False)
ka.SetDoNotAllowFootprints(False)
(getattr(ka, 'SetDoNotAllowZoneFills', None) or getattr(ka, 'SetDoNotAllowCopperPour'))(True)
ka.SetZoneName('ANT1 keep-out')
o = ka.Outline(); o.NewOutline()
for x, y in ((NOTCH[0], NOTCH[1]), (NOTCH[2], NOTCH[1]), (NOTCH[2], NOTCH[3]), (NOTCH[0], NOTCH[3])):
    o.Append(MM(x), MM(y))
b.Add(ka)

# In4 GND pour over the extension (FEMU 1.0's In4 pour settings, GND net)
_tmpl = [z for z in b.Zones() if z.GetLayer() == pcbnew.In4_Cu and not z.GetIsRuleArea()][0]
g4 = _tmpl.Duplicate(False).Cast()
g4.SetNet(gnd); g4.SetZoneName('In4 GND extension')
o = g4.Outline(); o.RemoveAllContours(); o.NewOutline()
for x, y in ((140.157, 92.126), (X_LEFT + BOARD_LEN_MM + 0.1, 92.126), (X_LEFT + BOARD_LEN_MM + 0.1, 101.676), (140.157, 101.676)):
    o.Append(MM(x), MM(y))
b.Add(g4)

# ---------------------------------------------------------------- 8. GND stitching
CLR = 0.2
def seg_dist(px, py, ax, ay, bx, by):
    vx, vy = bx - ax, by - ay; L2 = vx * vx + vy * vy
    t = 0 if L2 == 0 else max(0, min(1, ((px - ax) * vx + (py - ay) * vy) / L2))
    return math.hypot(px - (ax + t * vx), py - (ay + t * vy))

obst = []   # (kind, geometry, half-width) for everything not on GND, any layer
for t in b.GetTracks():
    if t.GetNetname() == 'GND':
        continue
    if t.GetClass() == 'PCB_VIA':
        p = t.GetPosition(); obst.append(('pt', (ToMM(p.x), ToMM(p.y)), ToMM(t.GetWidth(pcbnew.F_Cu)) / 2))
    else:
        obst.append(('seg', (ToMM(t.GetStart().x), ToMM(t.GetStart().y), ToMM(t.GetEnd().x), ToMM(t.GetEnd().y)), ToMM(t.GetWidth()) / 2))
for fp in b.GetFootprints():
    for p in fp.Pads():
        bb = p.GetBoundingBox()
        obst.append(('box', (ToMM(bb.GetLeft()), ToMM(bb.GetTop()), ToMM(bb.GetRight()), ToMM(bb.GetBottom())), 0))
    bb = fp.GetCourtyard(pcbnew.F_CrtYd if not fp.IsFlipped() else pcbnew.B_CrtYd).BBox()
placed = [(ToMM(t.GetPosition().x), ToMM(t.GetPosition().y)) for t in b.GetTracks() if t.GetClass() == 'PCB_VIA']
# GND vias: keep stitching vias off them (hole-to-hole) and check the feed line clears them
for (vx, vy) in placed:
    d = seg_dist(vx, vy, 134.772, Y_RF, 135.540 + DX, Y_RF)
    assert d > 0.25, ('via under the feed line', vx, vy, d)

def free(x, y):
    r = VIA_PAD / 2
    if not (X_LEFT + 0.25 + r < x < X_LEFT + BOARD_LEN_MM - 1.2 and 92.212 + 0.25 + r < y < 101.612 - 0.25 - r):
        return False
    if NOTCH[0] - r - 0.05 < x < NOTCH[2] + r + 0.05 and y < NOTCH[3] + r + 0.05:
        return False
    for kind, g, hw in obst:
        if kind == 'pt' and math.hypot(x - g[0], y - g[1]) < r + hw + CLR: return False
        if kind == 'seg' and seg_dist(x, y, *g) < r + hw + CLR: return False
        if kind == 'box':
            dx_ = max(g[0] - x, 0, x - g[2]); dy_ = max(g[1] - y, 0, y - g[3])
            if math.hypot(dx_, dy_) < r + CLR: return False
    for (qx, qy) in placed:
        if math.hypot(x - qx, y - qy) < 0.28 + VIA_DRILL:   # PCBWay hole-to-hole 0.28 mm
            return False
    return True

def via(x, y):
    if not free(x, y):
        return False
    v = pcbnew.PCB_VIA(b)
    v.SetPosition(mmv(x, y)); v.SetViaType(pcbnew.VIATYPE_THROUGH)
    v.SetLayerPair(pcbnew.F_Cu, pcbnew.B_Cu)
    v.SetWidth(MM(VIA_PAD)); v.SetDrill(MM(VIA_DRILL)); v.SetNet(gnd)
    b.Add(v); placed.append((x, y))
    obst.append(('pt', (x, y), -10))    # dummy so later tracks see it; GND, skipped by distance rule above
    return True

# ---------------------------------------------------------------- 7b. length label, bottom silk
# Tells the length variants apart once ordered together. Sized to PCBWay's minimum (0.8 mm high,
# 0.15 mm stroke); KiCad's 1.0 mm default is too large here, and FEMU 1.0's references are all hidden.
# Placed in the free lower half of the extension (x > LED1/C9, below the antenna notch), between via rows.
LABEL_H, LABEL_T = 0.8, 0.15
LX0, LX1, LY0, LY1 = 140.3, X_LEFT + BOARD_LEN_MM - 0.45, 97.4, 101.2
lab = pcbnew.PCB_TEXT(b)
lab.SetText('L%g' % BOARD_LEN_MM)
lab.SetLayer(pcbnew.B_SilkS); lab.SetMirrored(True)
lab.SetTextSize(VECTOR2I(MM(LABEL_H), MM(LABEL_H))); lab.SetTextThickness(MM(LABEL_T))
lab.SetHorizJustify(pcbnew.GR_TEXT_H_ALIGN_CENTER); lab.SetVertJustify(pcbnew.GR_TEXT_V_ALIGN_CENTER)
lab.SetPosition(mmv((LX0 + LX1) / 2, 98.8))
def _lbox():
    bb = lab.GetBoundingBox(); return ToMM(bb.GetLeft()), ToMM(bb.GetTop()), ToMM(bb.GetRight()), ToMM(bb.GetBottom())
if _lbox()[2] - _lbox()[0] > LX1 - LX0:      # too short for horizontal text: run it along the board's width
    lab.SetTextAngleDegrees(90); lab.SetPosition(mmv((LX0 + LX1) / 2, (LY0 + LY1) / 2))
lb = _lbox()
if LX0 <= lb[0] and lb[2] <= LX1 and LY0 <= lb[1] and lb[3] <= LY1:
    b.Add(lab)
    obst.append(('box', lb, 0))              # keep stitching vias out from under the label
else:                                        # e.g. 15 mm: ~1.3 mm free past LED1, too short even vertically
    print('LABEL: no room for %r (box %s); board left unlabelled' % (lab.GetText(), tuple(round(v, 2) for v in lb)))

PITCH = 1.2
x_new0, x_new1 = 135.4, 133.0 + DX               # new feed-line stretch
n_line = 0
x = x_new0
while x < x_new1:
    for yy in (Y_RF - 0.65, Y_RF + 0.65):
        n_line += via(round(x, 3), yy)
    x += PITCH
n_ring = 0   # FEMU 1.0's fence moved with ANT1 replaces a new ring
# grid over the new ground area
n_grid = 0
x = 140.6
# Runs to the board end: below the antenna notch (y > NOTCH[3]) is ordinary ground, and free() keeps
# vias out of the notch and off the edge. Stopping at the notch left In4's extension unstitched at 18 mm.
while x < X_LEFT + BOARD_LEN_MM - 1.2:
    for yy in (96.4, 98.0, 99.6, 101.0):
        n_grid += via(round(x, 3), yy)
    x += 2.0
# remove the dummy GND entries so they don't block later checks (none follow)

# ---------------------------------------------------------------- 9. title block, fill, save
tb = b.GetTitleBlock(); tb.SetTitle('FEMU'); tb.SetRevision('1.1')
tb.SetComment(0, 'Longer ground for the W3008 (board %.1f mm); antenna-side pi tuning footprints' % BOARD_LEN_MM)
try:
    import wx
    _app = wx.App(False)
except Exception:
    _app = None
filler = pcbnew.ZONE_FILLER(b)
filler.Fill(b.Zones())
pcbnew.SaveBoard(str(OUT), b)
print('DX %.3f  board %.1f mm  fence items moved %d (vias copied %d); new stitch vias: line %d, grid %d' % (DX, BOARD_LEN_MM, n_fence, n_copy, n_line, n_grid))
