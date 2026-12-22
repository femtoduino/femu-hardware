import sys, pcbnew
b=pcbnew.LoadBoard(sys.argv[1]); mm=pcbnew.ToMM
for z in b.Zones():
    bb=z.GetBoundingBox()
    print('ZONE', z.GetNetname() or '-', 'rule' if z.GetIsRuleArea() else 'pour', [b.GetLayerName(l) for l in z.GetLayerSet().Seq()], 'prio',z.GetAssignedPriority(),
      'x %.2f-%.2f y %.2f-%.2f'%(mm(bb.GetLeft()),mm(bb.GetRight()),mm(bb.GetTop()),mm(bb.GetBottom())), 'pts',z.Outline().TotalVertices(), 'clr',mm(z.GetLocalClearance() or 0))
for t in b.GetTracks():
    n=t.GetNetname()
    if any(k in n for k in ['ANT1','C3-Pad1','LNA']):
        if t.GetClass()=='PCB_VIA': print('VIA',n,mm(t.GetPosition().x),mm(t.GetPosition().y))
        else: print('TRK',n,b.GetLayerName(t.GetLayer()),'w=%.3f'%mm(t.GetWidth()),'(%.3f,%.3f)-(%.3f,%.3f)'%(mm(t.GetStart().x),mm(t.GetStart().y),mm(t.GetEnd().x),mm(t.GetEnd().y)))
# items right of x=135
print('right-side items:')
for fp in b.GetFootprints():
    p=fp.GetPosition()
    if mm(p.x)>134.5: print(' FP',fp.GetReference(),round(mm(p.x),2),round(mm(p.y),2),fp.GetLayerName())
ds=b.GetDesignSettings()
print('thickness',mm(ds.GetBoardThickness()))
st=ds.GetStackupDescriptor()
for i in range(st.GetCount()):
    it=st.GetStackupLayer(i)
    print(' ST',it.GetTypeName(),it.GetLayerName(),'t=%.4f'%mm(it.GetThickness()),'er',it.GetEpsilonR())
