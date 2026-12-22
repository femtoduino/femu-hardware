"""Compare schematic connectivity with board pad connectivity, ignoring net names.
usage: kicad-python parity.py board.kicad_pcb netlist.net"""
import sys, re, pcbnew
bpath, npath = sys.argv[1], sys.argv[2]
s = open(npath).read()
nets = s[s.find('(nets'):]
sch = {}
for blk in re.split(r'\n\t\t\(net\b', nets)[1:]:
    name = re.search(r'\(name "([^"]*)"', blk).group(1)
    for r, p in re.findall(r'\(ref "([^"]+)"\)\s*\(pin "([^"]+)"', blk):
        sch[(r, p)] = name
comps = set(re.findall(r'\(comp\s*\(ref "([^"]+)"', s))
b = pcbnew.LoadBoard(bpath)
brd = {}
fps = set()
for fp in b.GetFootprints():
    fps.add(fp.GetReference())
    for pad in fp.Pads():
        n = pad.GetNetname()
        if pad.GetNumber() == '' : continue
        brd[(fp.GetReference(), pad.GetNumber())] = n
def groups(m):
    g = {}
    for k, n in m.items():
        if n == '' or n.startswith('unconnected-') : continue
        g.setdefault(n, set()).add(k)
    return {k: frozenset(g[m[k]]) for k in m if m[k] and not m[k].startswith('unconnected-') and m[k] in g}
gs, gb = groups(sch), groups(brd)
probs = []
print('only in schematic:', sorted(comps - fps)); print('only on board:', sorted(fps - comps))
for k in sorted(set(gs) | set(gb)):
    a, c = gs.get(k), gb.get(k)
    if a is None or c is None:
        # single-pin schematic nets are fine if board pad is unconnected
        if (a and len(a) > 1) or (c and len(c) > 1): probs.append((k, 'missing', sch.get(k), brd.get(k)))
        continue
    if a != c: probs.append((k, 'differs', sch.get(k), brd.get(k), sorted(a ^ c)[:6]))
print('connectivity differences:', len(probs))
for p in probs[:40]: print('  ', p)
