"""Every FEMU 1.0 footprint keeps its position, side, rotation and pad connectivity, except ANT1
(moved by DX). Pad connectivity is compared as groups (net names differ)."""
import pcbnew, os
from pathlib import Path
R = Path(__file__).resolve().parent.parent
a = pcbnew.LoadBoard(str(R / 'source/femu-upgraded.kicad_pcb'))
b = pcbnew.LoadBoard(str(Path(os.environ.get('FEMU_OUT', R)) / 'kicad/femu.kicad_pcb'))
mm = pcbnew.ToMM
fa = {f.GetReference(): f for f in a.GetFootprints()}
fb = {f.GetReference(): f for f in b.GetFootprints()}
print('added:', sorted(set(fb) - set(fa)), ' removed:', sorted(set(fa) - set(fb)))
moved = []
for r in fa:
    pa, pb = fa[r].GetPosition(), fb[r].GetPosition()
    d = (round(mm(pb.x - pa.x), 4), round(mm(pb.y - pa.y), 4))
    if d != (0, 0) or fa[r].GetOrientationDegrees() != fb[r].GetOrientationDegrees() or fa[r].IsFlipped() != fb[r].IsFlipped():
        moved.append((r, d))
print('moved/rotated/flipped:', moved)
def groups(board):
    m = {}
    for f in board.GetFootprints():
        for p in f.Pads():
            if p.GetNumber() and p.GetNetCode() > 0 and not p.GetNetname().startswith('unconnected-'):
                m.setdefault(p.GetNetname(), set()).add((f.GetReference(), p.GetNumber()))
    return {k: frozenset(v) for v in m.values() if len(v) > 1 for k in v}   # single-pad nets carry no connectivity
ga, gb = groups(a), groups(b)
new = {'C27', 'R9', 'C28'}
diff = []
for k in ga:
    sb = frozenset(x for x in gb.get(k, ()) if x[0] not in new)
    if ga[k] != sb:
        diff.append((k, sorted(ga[k] ^ sb)))
print('pad-group differences vs FEMU 1.0 (ignoring C27/R9/C28):', diff)
