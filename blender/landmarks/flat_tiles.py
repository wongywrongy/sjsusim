"""Barrel tile roofs as one flat plane whose texture and normal map carry the rolls, with the round tile ends still modeled
along the eave: that is the only place where the tiles draw an outline. 3 triangles per roll instead of 16.

    import flat_tiles; flat_tiles.install(geo.Mesh)      before the model is built

The roof material has to be texgen.barrel_tile(profile=1), the one with the round shape in its height map.
"""
import math

BED = 0.015                                                # the plane lies this high above the pans, meters


def install(Mesh):
    if getattr(Mesh, "_flat_tiles", False):
        return
    Mesh._flat_tiles = True
    roof, ridge = Mesh.roof, Mesh.ridge_tiles

    def flat(self, p0, p1, z, slope, run, mat, lo=None, hi=None, pitch=0.24, amp=0.055, thick=0.07, eave=True, corrugate=True, tex=(1.92, 1.98), flat_mat=None, sub_n=4):
        if self.lod or not corrugate:
            return roof(self, p0, p1, z, slope, run, mat, lo=lo, hi=hi, pitch=pitch, amp=amp, thick=thick, eave=eave, corrugate=corrugate, tex=tex, flat_mat=flat_mat, sub_n=sub_n)
        k = math.sqrt(1.0 + slope * slope)
        key = roof(self, p0, p1, z + BED * k, slope, run, mat, lo=lo, hi=hi, corrugate=False, tex=tex)
        if not eave:
            return key
        L = math.hypot(p1[0] - p0[0], p1[1] - p0[1])
        al = ((p1[0] - p0[0]) / L, (p1[1] - p0[1]) / L)
        up = (-al[1], al[0])
        n = (-slope * up[0] / k, -slope * up[1] / k, 1.0 / k)

        def P(a, b, w):
            return (p0[0] + al[0] * a + up[0] * b + n[0] * w, p0[1] + al[1] * a + up[1] * b + n[1] * w, z + slope * b + n[2] * w)

        out = (-up[0], -up[1], -0.2)
        edge = lo or [(0.0, 0.0), (L, 0.0)]
        for (a0, b0), (a1, b1) in zip(edge, edge[1:]):
            if a1 - a0 < 1e-4 or abs(b1 - b0) > 0.2 * (a1 - a0):
                continue                                   # a valley: the other roof covers it
            at = lambda a: b0 + (b1 - b0) * (a - a0) / (a1 - a0)                                                  # noqa: E731
            v = 0.02 / tex[1]
            self.poly([P(a0, b0, -thick), P(a1, b1, -thick), P(a1, b1, BED), P(a0, b0, BED)], mat, out,
                      uv=[(a0 / tex[0], 0.0), (a1 / tex[0], 0.0), (a1 / tex[0], v), (a0 / tex[0], v)])
            # where the rolls rise above the plane
            foot = math.asin(BED / amp) / math.pi
            c = math.floor(a0 / pitch)
            while c * pitch < a1:
                xs = [max(a0, min(a1, (c + t) * pitch)) for t in (foot, 0.27, 0.5, 0.73, 1.0 - foot)]
                if xs[-1] - xs[0] > 0.3 * pitch:
                    # a hair in front, so that it does not fight with the strip below
                    pts = [P(x, at(x) - 0.003, amp * abs(math.sin(math.pi * x / pitch))) for x in xs]
                    self.poly(pts, mat, out, uv=[(x / tex[0], v * (0.4 + 0.6 * (i % 2))) for i, x in enumerate(xs)])
                c += 1
        return key

    def round_ridge(self, p, q, mat, r=0.11, seg=0.42, n=6, tex=(1.92, 1.98), taper=0.82):
        """One roll of the texture goes once around a ridge tile."""
        if not self.lod:
            tex = (math.pi * r * round(tex[0] / 0.24), tex[1])
        return ridge(self, p, q, mat, r=r, seg=seg, n=n, tex=tex, taper=taper)

    Mesh.roof, Mesh.ridge_tiles = flat, round_ridge
