import sys, pcbnew
b=pcbnew.LoadBoard(sys.argv[1]); mm=pcbnew.ToMM
for z in b.Zones():
    o=z.Outline()
    print(z.GetNetname(), b.GetLayerName(z.GetLayer()), [(round(mm(o.CVertex(i).x),3),round(mm(o.CVertex(i).y),3)) for i in range(o.TotalVertices())])
    f=z.GetFilledPolysList(z.GetLayer()) if z.IsFilled() else None
