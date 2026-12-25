"""The stage as far as the hall sees it: forestage, ramp, red curtain, black drapes, a blank screen. Nothing behind the drapes."""
from ..kit.mesh import rect
from . import common as C, facts as F


SET = 0.25                                  # how far the side drapes hang behind the edge of the opening


def build(B):
    m = B.zone("hall")
    B.on("main")
    forestage(B)
    ramp(B)
    curtain(B)
    B.room("stage", "theater", rect(F.U1, F.WINGS[0], F.BACK_U, F.WINGS[1]), F.FRONT, F.OPEN_TOP + 0.1, name="Stage", level="main")
    B.prop("md_lectern", 17.45, F.AX + 3.7, F.STAGE, 180)
    for i, v in enumerate((-2.4, 0.0, 2.4)):
        B.spot("stage.%d" % i, "stand", 18.3, F.AX + v, 180, "hall", F.STAGE)
    return m


def forestage(B):
    m, h = B.m, F.STAGE
    m.flat(rect(F.APRON, F.V0, F.U1, F.APRON_N), h, C.STAGE_FLOOR, grain=(0, 1, 0))
    a = F.OPEN_W / 2
    o = a + F.FRAME_W
    m.flat([(F.U1, F.AX - o), (F.SPLAY_U, F.AX - a), (F.SPLAY_U, F.AX + a), (F.U1, F.AX + o)], h, C.STAGE_FLOOR, grain=(0, 1, 0))
    m.flat(rect(F.SPLAY_U, F.WINGS[0] - 0.4, F.BACK_U + 0.3, F.WINGS[1] + 0.4), h, C.STAGE_FLOOR, grain=(0, 1, 0))      # runs on under the drapes
    w = C.W(m, (F.APRON, F.APRON_N), (F.APRON, F.V0))
    C.panelling(w, 0, w.L, F.FRONT, h - 0.045, C.WOOD_L, small=0, cap=False, pitch=0.86, ends="L")
    w.bar(0, w.L, h - 0.045, h, -0.06, 0.0, C.WOOD_L, skip="", grain=w.dir(1, 0, 0))
    B.walk("stage.front", rect(F.APRON, F.V0, F.SPLAY_U, F.APRON_N), h, feel="wood")
    B.walk("stage", rect(F.SPLAY_U, F.WINGS[0], F.BACK_U, F.WINGS[1]), h, feel="wood")
    B.stop((F.APRON, F.V0), (F.APRON, F.APRON_N), F.FRONT - 0.3, h - 0.02)
    # Visitors stop at the curtain line: behind it the exterior's gable wall would close the view back into the hall.
    k = F.SPLAY_U - 0.03
    B.stop((k, F.WINGS[0] - 0.1), (k, F.WINGS[1] + 0.1), h - 0.1, F.OPEN_TOP, clear=True)
    for v in (-3.2, 0.0, 3.2):                              # stage lamps, hidden behind the valance
        B.light("down", (19.9, F.AX + v, F.OPEN_TOP - 0.15), 2600, 3100)


def ramp(B):
    """House left: up along a handrail to a landing, back behind a panelled parapet to the height of the stage."""
    m = B.m
    ua, ub, uc = F.RAMP_U
    v0, v1, v2 = F.RAMP_V
    f, h, s = F.FRONT, F.RAMP_H, F.STAGE
    P = lambda u, v, z: (u, v, z)
    g = dict(grain=(0, 1, 0))
    m.face([P(ua, v0, f), P(ub, v0, f), P(ub, v1, h), P(ua, v1, h)], C.CARPET, **g)
    m.flat(rect(ua, v1, uc, v2), h, C.CARPET, **g)
    m.face([P(ub, v0, s), P(uc, v0, s), P(uc, v1, h), P(ub, v1, h)], C.CARPET, **g)
    # outer side and the end of the landing
    m.face([P(ua, v1, f), P(ua, v0, f), P(ua, v1, h)], C.WOOD)
    m.upright((ua, v2), (ua, v1), f, h, C.WOOD)
    m.upright((ub, v2), (ua, v2), f, h, C.WOOD)
    C.low_wall(m, (ub, v1), (ub, v0), (f, f), F.PARAPET - f - 0.045, pitch=0.52)
    # the closed corner toward the side wall
    w = C.W(m, (ub, F.V1), (ub, v2))
    C.panelling(w, 0, w.L, f, F.PARAPET - 0.045, small=0, cap=False, pitch=0.52, ends="R")
    w.bar(0, w.L + 0.03, F.PARAPET - 0.045, F.PARAPET, -0.08, 0.0, C.WOOD, grain=w.dir(1, 0, 0))
    m.flat(rect(ub, v2, uc, F.V1), F.PARAPET, C.WOOD)
    m.upright((ub, v2), (uc, v2), h, F.PARAPET, C.WOOD)
    # steel rails
    k = ua + 0.06
    for z in (0.90, 0.58):
        C.handrail(m, [P(k, v0 - 0.35, f + z), P(k, v0, f + z), P(k, v1, h + z), P(k, v2 - 0.06, h + z), P(ub - 0.02, v2 - 0.06, h + z)], (0.03, 0.27, 0.5, 0.73, 0.985) if z > 0.8 else (), z)
    C.handrail(m, [P(ub - 0.10, v0, f + 0.9), P(ub - 0.10, v1, h + 0.9)], (), 0.9)
    B.walk("ramp.1", rect(ua, v0, ub, v1), slope=(ua, v0, f, ua, v1, h), feel="carpet")
    B.walk("ramp.landing", rect(ua, v1, uc, v2), h, feel="carpet")
    B.walk("ramp.2", rect(ub, v0, uc, v1), slope=(ub, v0, s, ub, v1, h), feel="carpet")
    B.stop((ub, v0), (ub, v1), f - 0.3, F.PARAPET, clear=True)
    B.stops([(k, v0), (k, v2), (ub, v2)], f - 0.3, h + 0.95, clear=True)
    B.block(rect(ub, v2, uc, F.V1), f - 0.3, F.PARAPET)


def curtain(B):
    m = B.m
    s, top = F.STAGE + 0.015, F.OPEN_TOP
    u0, u1 = F.SPLAY_U + 0.14, F.BACK_U
    south = C.W(m, (u1, F.WINGS[0]), (u0, F.WINGS[0]))
    north = C.W(m, (u0, F.WINGS[1]), (u1, F.WINGS[1]))
    back = C.W(m, (u1, F.WINGS[1]), (u1, F.WINGS[0]))
    for i, w in enumerate((south, north, back)):
        # set back, so that no fold shows past the plaster
        C.drape(w, 0 if w is north else -SET, w.L if w is south else w.L + SET, s, top + 0.02, SET if w is not back else 0.0, C.BLACK, fold=0.30, depth=0.10, seed=40 + i, per=3)
        B.stop(w.p(0, -0.1), w.p(w.L, -0.1), F.STAGE - 0.1, top)
    m.flat(rect(u0 + 0.14, F.WINGS[0] - SET, u1, F.WINGS[1] + SET), top, C.BLACK, up=False)
    red = C.W(m, (u0 + 0.12, F.WINGS[1]), (u0 + 0.12, F.WINGS[0]))
    C.drape(red, -SET, red.L + SET, top - 1.35, top, 0.0, C.VELVET, fold=0.24, depth=0.10, seed=50, both=True)
    legs = C.W(m, (u0 + 0.34, F.WINGS[1]), (u0 + 0.34, F.WINGS[0]))
    for i, (a, b) in enumerate(((-SET, 1.25), (legs.L - 1.25, legs.L + SET))):
        C.drape(legs, a, b, s, top - 0.6, 0.0, C.VELVET, fold=0.20, depth=0.11, seed=60 + i, both=True)
        B.stop(legs.p(a), legs.p(b), F.STAGE - 0.1, top, clear=True)
    # a blank screen
    c = back.L / 2
    back.bar(c - 3.35, c + 3.35, 2.75, 6.55, -0.30, -0.27, ("satin", "#141415"), front=("paint", "#f1f1ee"))
    for a, b, x, y in ((c - 3.43, c - 3.35, 2.67, 6.63), (c + 3.35, c + 3.43, 2.67, 6.63), (c - 3.35, c + 3.35, 2.67, 2.75), (c - 3.35, c + 3.35, 6.55, 6.63)):
        back.bar(a, b, x, y, -0.31, -0.27, ("satin", "#141415"))
    # loudspeakers in the upper corners of the opening
    front = C.W(m, (F.SPLAY_U - 0.05, F.WINGS[1]), (F.SPLAY_U - 0.05, F.WINGS[0]))
    for x in (0.12, front.L - 0.52):
        front.bar(x, x + 0.40, top - 1.15, top - 0.45, -0.30, 0.02, ("plastic", "#17181a"))
        front.quad(x + 0.03, x + 0.37, top - 1.12, top - 0.48, ("fabric", "#0c0c0d"), -0.304)
