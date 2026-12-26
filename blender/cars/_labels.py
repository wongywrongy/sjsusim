import os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import numpy as np
import coupe, coupe_lines as K
from mesh import Dense, components
from surface import even
g = even(coupe.SKIN, 430, 90, 190)
d = Dense(coupe.SKIN, g, K.cuts(), K.lines())
d.spread(K.PANELS)
for k in sorted(set(d.label)):
    f = np.flatnonzero(d.label == k)
    c = components(d.F[f], len(d.P))
    for q in np.unique(c):
        m = f[c == q]; x = d.center[m]
        print("[x] %-12s %6d  u %.3f-%.3f y %.3f-%.3f z %.3f-%.3f" % (k, len(m), *np.stack([x.min(0), x.max(0)], 1).ravel()))
# side stripes at the door: how the normal turns along u at some heights
for z in (0.55, 0.62, 0.66, 0.70, 0.75):
    u = np.arange(1.2, 2.3, 0.05); p = np.stack([u, coupe.side(u, z), u*0+z], -1); p = coupe.SKIN.snap(p); n = coupe.SKIN.normal(p)
    print("[n]", z, " ".join("%.0f" % (1000*v) for v in n[:, 2]))
    print("[u]", z, " ".join("%.0f" % (1000*v) for v in n[:, 0]))
