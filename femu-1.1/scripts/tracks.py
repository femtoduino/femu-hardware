"""Diff every FEMU 1.0 track and via against FEMU 1.1. Each item must be unchanged, moved by DX
(the antenna's via ring and ground ties), or one of the listed deliberate edits. Nets are compared
through the rename map taken from pad connectivity, so a re-netted via is reported."""
import pcbnew, os, collections
from pathlib import Path
R = Path(__file__).resolve().parent.parent
a = pcbnew.LoadBoard(str(R / 'source/femu-upgraded.kicad_pcb'))
b = pcbnew.LoadBoard(str(Path(os.environ.get('FEMU_OUT', R)) / 'kicad/femu.kicad_pcb'))
mm = lambda v: round(pcbnew.ToMM(v), 3)
DX = round(float(os.environ.get('FEMU_LEN', '31.5')) - 13.0, 3)
# rename map old net -> new net from pads
ren = {}
pa = {(f.GetReference(), p.GetNumber()): p.GetNetname() for f in a.GetFootprints() for p in f.Pads() if p.GetNumber()}
for f in b.GetFootprints():
    for p in f.Pads():
        k = (f.GetReference(), p.GetNumber())
        if k in pa and pa[k]:
            ren.setdefault(pa[k], set()).add(p.GetNetname())
ren = {k: (v.pop() if len(v) == 1 else tuple(sorted(v))) for k, v in ren.items()}
def key(t, dx=0.0):
    L = (t.TopLayer(), t.BottomLayer()) if t.GetClass() == 'PCB_VIA' else (t.GetLayer(),)
    if t.GetClass() == 'PCB_VIA':
        g = (mm(t.GetPosition().x) + dx, mm(t.GetPosition().y), mm(t.GetWidth(pcbnew.F_Cu)), mm(t.GetDrillValue()))
    else:
        g = (mm(t.GetStart().x) + dx, mm(t.GetStart().y), mm(t.GetEnd().x) + dx, mm(t.GetEnd().y), mm(t.GetWidth()))
    return (t.GetClass(),) + L + tuple(round(x, 3) for x in g)
nb = collections.defaultdict(list)
for t in b.GetTracks():
    nb[key(t)].append(t)
stats = collections.Counter(); problems = []
for t in a.GetTracks():
    want = ren.get(t.GetNetname(), t.GetNetname())
    for dx, tag in ((0.0, 'unchanged'), (DX, 'moved +DX')):
        lst = nb.get(key(t, dx))
        if lst:
            u = lst.pop(0)
            if isinstance(want, tuple):   # the split feed net
                ok = u.GetNetname() in want
            else:
                ok = u.GetNetname() == want
            stats[tag] += 1
            if not ok:
                problems.append(('NET CHANGED', key(t), t.GetNetname(), '->', u.GetNetname()))
            break
    else:
        stats['removed'] += 1; problems.append(('removed', key(t), t.GetNetname()))
added = [(k, x.GetNetname()) for k, l in nb.items() for x in l]
print('tracks/vias vs FEMU 1.0:', dict(stats), ' added:', len(added))
print('added by net:', collections.Counter(n for _, n in added))
for p in problems: print('  ', p)
