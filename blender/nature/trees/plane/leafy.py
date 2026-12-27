"""Broadleaf trees as numbers. grow.py grows them, high.py and pictures.py draw them, cards.py writes the game models.

A new species is an entry here, leaf pictures in ../sources/leaves, and a line in ../pack_new.mjs.
Lengths in meters, angles in degrees, colors sRGB 0..255. Pairs are ranges a seeded draw picks from.
"""

PLANE = dict(
    kind="plane",
    leaf=dict(
        files=["leafset010_0", "leafset010_1", "leafset010_2", "leafset010_3"],
        green=(76, 111, 47), yellow=(178, 156, 54), brown=(124, 88, 52),
        area=0.62, reach=0.6,                 # leaf area over width squared; how far a leaf reaches past its foot, in widths
        grid=(10, 6, 3), light=4,             # squares along a leaf in the twig, bough and distant pictures; corners that share one light value
        shoot=(0.11, 0.115, 0.055),           # young wood, linear
    ),
    twig=dict(
        length=(0.44, 0.56), leaves=(16, 20), bow=0.05, angle=(42, 78), stalk=(0.040, 0.100), droop=(0.10, 0.75), face=0.34, width=(0.150, 0.232), taper=0.36,
        turned=[0.0, 0.04, 0.0, 0.07, 0.0, 0.0, 0.34, 0.04],      # share of yellow leaves on each of the 8 twigs
        stem=(0.0042, 0.0016), stalks=(0.0013, 0.0011),
    ),
    bough=dict(
        lengths=[1.45, 1.65, 1.30, 1.75, 1.50], sag=0.16, sides=7, angle=(38, 62), turn=(52, 112), stem=(0.013, 0.004), side=(0.006, 0.0035),
        yellow=6, others=[2, 4, 5, 7],        # the twig with the yellow leaves, and what stands in for it on most boughs
    ),
    tree=dict(
        size=1.10, top=(0.78, 0.20),          # size of the boughs; where the trunk ends, as a share of the height, less this much if spreading
        fork=(0.02, 0.86, 0.9), rise=(62, 22, 14), lift=(0.10, 0.04), crook=0.055, thick=(0.44, 0.58),   # limbs: heights, angle from upright, bend to the light
        outline=(0.35, 0.42), first=0.86,     # crown: narrower above this share of the limbs, by this much; the lowest limb
        side=2.35, lift2=0.12,
    ),
    bark=dict(paint="bark_plane", tile=(1.1, 2.2)),
    limits=(14_400, 2_950),
    # height, crown radius, bare trunk, breast-height diameter, limbs, how round (0 = tall, 1 = spreading), lean
    shapes=[
        dict(name="plane_0", height=13.2, radius=4.3, base=3.3, dbh=0.36, limbs=8, spread=0.55, lean=0.02),
        dict(name="plane_1", height=17.0, radius=5.2, base=4.4, dbh=0.48, limbs=10, spread=0.40, lean=0.05),
        dict(name="plane_2", height=8.6, radius=2.7, base=2.6, dbh=0.19, limbs=7, spread=0.45, lean=0.03),
        dict(name="plane_3", height=21.0, radius=6.6, base=5.6, dbh=0.64, limbs=11, spread=0.45, lean=0.03),
        dict(name="plane_4", height=12.0, radius=5.0, base=3.0, dbh=0.42, limbs=7, spread=0.95, lean=0.07),
    ],
)

# Elm, ash and zelkova: small leaves in flat sprays; limbs that fork low and arch outwards like a vase.
ELM = dict(
    kind="elm",
    leaf=dict(
        files=["leafset001_0", "leafset001_1", "leafset001_2", "leafset001_3", "leafset001_4", "leafset001_5"],
        green=(80, 104, 50), yellow=(170, 150, 58), brown=(120, 88, 54),
        area=1.40, reach=1.6, grid=(6, 4, 2), light=9, shoot=(0.085, 0.066, 0.040),   # these leaves are about twice as long as wide
    ),
    twig=dict(
        length=(0.46, 0.58), bow=0.05, angle=(42, 66), stalk=(0.004, 0.010), droop=(0.02, 0.45), face=0.30, width=(0.029, 0.041), taper=0.22,
        # side shoots: how many, angle, length at the foot and at the tip of the twig as a share of it, how far out of the flat; meters between leaves
        shoots=dict(count=(9, 12), angle=(36, 58), length=(0.50, 0.20), lift=0.16, gap=0.020),
        turned=[0.0, 0.02, 0.0, 0.04, 0.0, 0.0, 0.16, 0.02], stem=(0.0032, 0.0012), stalks=(0.0007, 0.0006), side=(0.0016, 0.0008),
    ),
    bough=dict(
        lengths=[1.50, 1.70, 1.35, 1.80, 1.55], sag=0.30, sides=7, angle=(34, 56), turn=(56, 112), stem=(0.012, 0.0035), side=(0.005, 0.003),
        yellow=6, others=[2, 4, 5, 7],
    ),
    tree=dict(
        size=1.05, top=(0.56, 0.12), fork=(-0.10, 0.85, 1.1), rise=(48, 20, 8), lift=(-0.05, -0.04), crook=0.06, thick=(0.50, 0.66),
        outline=(0.75, 0.35), first=0.90, side=1.90, lift2=0.02,
        aim=(0.52, 0.93, 1.02, 0.42), arch=13,      # where the limbs end: lowest and highest as shares of the height, then of the radius; degrees they start more upright
    ),
    bark=dict(tile=(1.1, 2.2), mean=(0.162, 0.127, 0.093)),
    limits=(14_400, 2_950),
    shapes=[
        dict(name="elm_0", height=10.9, radius=3.7, base=2.8, dbh=0.32, limbs=7, spread=0.60, lean=0.03),
        dict(name="elm_1", height=14.5, radius=4.8, base=3.6, dbh=0.46, limbs=9, spread=0.55, lean=0.02),
        dict(name="elm_2", height=6.5, radius=2.4, base=2.1, dbh=0.17, limbs=6, spread=0.50, lean=0.03),
        dict(name="elm_3", height=19.0, radius=5.7, base=5.4, dbh=0.66, limbs=10, spread=0.40, lean=0.02),
        dict(name="elm_4", height=9.2, radius=3.9, base=2.5, dbh=0.30, limbs=7, spread=0.95, lean=0.08),
    ],
)

LEAFY = {s["kind"]: s for s in (PLANE, ELM)}
