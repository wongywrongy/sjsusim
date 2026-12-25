"""Colours and the register of doors and glazed fronts, shared by all building parts.

The colours are linear vertex colours. Sand is set to a luminance of 0.37, usual for tan masonry paint; the others keep the
ratio to it that was measured on sunlit patches of four photographs (red base 0.70 0.25 0.20, steps 0.70 0.43 0.45, roof
tiles 0.62 0.30 0.22, court 0.68 0.58 0.66 of the sand's red, green and blue)."""
from kit import lin, on, tone

# plaster and paving: tints of neutral textures
SAND = on("#bca085")
SAND_D = on("#ad947b")                  # soffits and sheltered faces, which keep their dirt
RED = on("#9b513d")                     # painted base, up to 2.64 m
RED_D = on("#854634")
INFILL = on("#95806d")                  # behind the truss
GREY = on("#a39a8b")
SHADOW = on("#4a4238")                  # reveals nobody sees into
MEMBRANE = on("#bdbab1")                # roof
MEMBRANE_D = on("#a9a59b")
TERRA = on("#966352")                   # stairs and terraces
NOSE = on("#b99c88")
COURT = on("#967a6d")                   # paving of the court
BRICK = on("#6b443b")                   # its dark bands
CONCRETE = on("#a39d92")
SOIL = on("#5b4a38")
GRASS = on("#56642f")

# fittings: plain colours
WHITE = lin("#dcdad2")                  # door and window frames
GLASS = lin("#2b353b")
TAN = lin("#b09a79")                    # steel exit doors
STEEL = lin("#a9adad")                  # galvanised railings
RAIL = lin("#b3b8b9")                   # terrace railings
BRONZE = lin("#3b332b")
BLACK = lin("#191a1c")
DARK = lin("#24211e")
YELLOW = lin("#d9a916")
LETTER = lin("#26282b")
UNIT = lin("#b9b8b1")                   # roof equipment
CAMERA = lin("#e6e6e2")


class Register:
    """Doors and glazed openings in the model frame, for dims.json."""

    def __init__(self, v0):
        self.v0, self.doors, self.glass = v0, [], []

    def _place(self, m, wf, s0, s1, z):
        f = (lambda v: 2 * self.v0 - v) if m.mirror else (lambda v: v)
        a, b = wf.P(s0, z), wf.P(s1, z)
        g = -1.0 if m.mirror else 1.0
        a, b = (a[0], f(a[1])), (b[0], f(b[1]))
        return (b, a) if m.mirror else (a, b), (wf.n[0], wf.n[1] * g)

    def door(self, m, wf, s0, s1, z0, z1, **kw):
        if m.lod:
            return None
        ends, out = self._place(m, wf, s0, s1, z0)
        rec = dict(a=ends[0], b=ends[1], out=out, sill=z0, head=z1, **kw)
        self.doors.append(rec)
        return rec

    def pane(self, m, wf, s0, s1, z0, z1, **kw):
        if m.lod:
            return
        ends, out = self._place(m, wf, s0, s1, z0)
        self.glass.append(dict(a=ends[0], b=ends[1], out=out, sill=z0, head=z1, **kw))


SPLIT_LEAVES = False        # True: every door leaf becomes its own object, with its origin on the hinge


def doorway(m, reg, group, name, wf, s0, s1, z0, z1, depth, leads, source, jamb_col, back=0.16, **kw):
    """The reveals of an opening that is already cut in wall frame wf, and the door in it."""
    if not m.lod:
        m.reveal(wf, s0, s1, z0, z1, depth + back, jamb_col, "LRTB")
    return door_pair(m, reg, group, name, wf, s0, s1, z0, z1, depth, leads, source, **kw)


def door_pair(m, reg, group, name, wf, s0, s1, z0, z1, depth, leads, source, frame=WHITE, glass=GLASS, panes=(1, 3), solid=False,
              jamb=0.05, leaves=2, kick=0.26, opens="out"):
    """Frame (part of the building) and leaves (object `group`) in an opening that is already cut: s0..s1, z0..z1 on the
    wall frame wf, leaf faces `depth` behind the wall face. Registers the door."""
    side = "N" if m.mirror else "S"
    a0, a1, top = s0 + jamb, s1 - jamb, z1 - jamb
    if not m.lod:
        for x0, x1, q0, q1 in ((s0, a0, z0, z1), (a1, s1, z0, z1), (a0, a1, top, z1)):
            m.bar(wf, x0, x1, q0, q1, -depth - 0.09, -depth + 0.03, "paint", frame, "K")
        # stops behind the leaves, so no light shows round their edges
        for x0, x1, q0, q1 in ((a0, a0 + .022, z0, top), (a1 - .022, a1, z0, top), (a0 + .022, a1 - .022, top - .022, top), (a0 + .022, a1 - .022, z0, z0 + .022)):
            m.bar(wf, x0, x1, q0, q1, -depth - 0.085, -depth - 0.049, "paint", tone(frame, .9))
    w = (a1 - a0) / leaves
    rec = reg.door(m, wf, a0, a1, z0, top, id=name, group=group, leadsTo=leads, source=source, leaves=[])
    for i in range(leaves):
        x0, x1 = a0 + i * w + 0.004, a0 + (i + 1) * w - 0.004
        hinge = "L" if i == 0 else "R"
        hs = x0 if hinge == "L" else x1
        hp = wf.P(hs, z0 + 0.01, -depth - 0.0225)
        obj = group if not SPLIT_LEAVES else "%s_%s_%d" % (group, name, i + 1)
        with m.obj(obj, hp if SPLIT_LEAVES else (0.0, 0.0, 0.0)):
            m.leaf(wf, x0, x1, z0 + 0.01, top - 0.004, depth, hinge, frame, glass, panes=panes, solid=solid, kick=kick)
            if i < leaves - 1 and not m.lod:                    # a strip behind the gap between two leaves
                m.bar(wf, x1 - .016, x1 + .024, z0 + 0.022, top - 0.022, -depth - 0.056, -depth - 0.047, "paint", tone(frame, .9))
        if rec is not None:
            v = 2 * reg.v0 - hp[1] if m.mirror else hp[1]
            rec["leaves"].append(dict(hinge=(hp[0], v, z0 + 0.01), width=w - 0.008, height=top - z0 - 0.014, thickness=0.045,
                                      hingeSide=hinge if not m.mirror else {"L": "R", "R": "L"}[hinge], opens=opens, object=obj))
    del side
    return rec
