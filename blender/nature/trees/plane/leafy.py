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

# White mulberry, and pears: a short trunk, limbs that spread low, a broad dome of large hanging leaves.
MULBERRY = dict(
    kind="mulberry", one_sheet=True,          # twigs and boughs share one sheet: saves 1.75 MB on the graphics card at medium
    leaf=dict(
        files=["leafset023_0", "leafset023_1", "leafset023_3", "leafset023_4", "leafset014_1", "leafset014_3"],
        green=(80, 110, 46), yellow=(178, 160, 56), brown=(122, 92, 54),
        area=0.95, reach=1.3, grid=(8, 5, 2), light=6, shoot=(0.120, 0.098, 0.060),
    ),
    twig=dict(
        length=(0.46, 0.58), bow=0.05, angle=(44, 70), stalk=(0.012, 0.030), droop=(0.20, 0.95), face=0.34, width=(0.070, 0.112), taper=0.30,
        shoots=dict(count=(5, 6), angle=(40, 62), length=(0.50, 0.24), lift=0.22, gap=0.036),
        turned=[0.0, 0.03, 0.0, 0.05, 0.0, 0.0, 0.24, 0.03], stem=(0.0040, 0.0015), stalks=(0.0011, 0.0009), side=(0.0024, 0.0011),
    ),
    bough=dict(
        lengths=[1.45, 1.65, 1.30, 1.75, 1.50], sag=0.36, sides=7, angle=(38, 62), turn=(52, 112), stem=(0.013, 0.004), side=(0.006, 0.0035),
        yellow=6, others=[2, 4, 5, 7],
    ),
    tree=dict(
        size=1.02, top=(0.52, 0.10), fork=(-0.06, 0.85, 1.0), rise=(60, 18, 8), lift=(0.0, 0.0), crook=0.08, thick=(0.50, 0.68),
        outline=(0.6, 0.3), first=0.95, side=2.0, lift2=0.0,
        aim=(0.54, 0.88, 1.00, 0.62), arch=12,
    ),
    bark=dict(tile=(1.1, 2.2), mean=(0.162, 0.127, 0.093)),
    limits=(13_800, 2_700),
    shapes=[
        dict(name="mulberry_0", height=9.2, radius=3.9, base=2.4, dbh=0.38, limbs=7, spread=0.90, lean=0.03),
        dict(name="mulberry_1", height=5.8, radius=2.5, base=2.3, dbh=0.24, limbs=6, spread=0.80, lean=0.04, aim=(0.68, 0.90, 0.95, 0.60)),
        dict(name="mulberry_2", height=12.4, radius=4.8, base=3.0, dbh=0.48, limbs=9, spread=0.70, lean=0.03),
    ],
)

# Coast live oak, also olive and camphor: thick crooked limbs, a dense dark dome of small stiff leaves.
OAK = dict(
    kind="oak", one_sheet=True,
    leaf=dict(
        files=["leafset024_0", "leafset024_1", "leafset024_2", "leafset024_3", "leafset024_4", "leafset024_5"],
        green=(62, 80, 42), yellow=(150, 132, 58), brown=(112, 84, 52),
        area=0.95, reach=1.2, grid=(5, 3, 2), light=9, shoot=(0.095, 0.080, 0.060),
    ),
    twig=dict(
        length=(0.44, 0.54), bow=0.06, angle=(42, 68), stalk=(0.003, 0.008), droop=(-0.15, 0.35), face=0.45, width=(0.036, 0.052), taper=0.18,
        shoots=dict(count=(10, 12), angle=(38, 62), length=(0.48, 0.20), lift=0.30, gap=0.0165),
        turned=[0.0, 0.01, 0.0, 0.03, 0.0, 0.0, 0.10, 0.01], stem=(0.0036, 0.0014), stalks=(0.0007, 0.0006), side=(0.0018, 0.0009),
    ),
    bough=dict(
        lengths=[1.35, 1.50, 1.25, 1.60, 1.40], sag=0.18, sides=7, angle=(38, 64), turn=(45, 115), stem=(0.013, 0.004), side=(0.006, 0.0035),
        yellow=6, others=[2, 4, 5, 7],
    ),
    tree=dict(
        size=1.15, top=(0.50, 0.10), fork=(-0.08, 0.85, 1.0), rise=(60, 20, 8), lift=(0.02, 0.0), crook=0.15, thick=(0.55, 0.74),
        outline=(0.6, 0.3), first=0.95, side=2.6, lift2=0.04,
        aim=(0.34, 0.90, 1.08, 0.64), arch=4,
    ),
    bark=dict(tile=(1.0, 2.0), mean=(0.107, 0.093, 0.072)),
    limits=(14_400, 2_800),
    shapes=[
        dict(name="oak_0", height=10.4, radius=5.4, base=1.9, dbh=0.60, limbs=13, spread=0.90, lean=0.04),
        dict(name="oak_1", height=13.2, radius=6.5, base=2.2, dbh=0.78, limbs=13, spread=0.90, lean=0.06),
        dict(name="oak_2", height=17.6, radius=6.4, base=3.7, dbh=0.94, limbs=12, spread=0.55, lean=0.03),
    ],
)

# Chinese pistache, also jacaranda: a short trunk, limbs that spread into a round umbrella, feather leaves of narrow leaflets with sky between them.
PISTACHE = dict(
    kind="pistache", one_sheet=True,
    leaf=dict(
        files=["leafset013_0", "leafset013_1", "leafset013_3", "leafset013_4"],
        green=(76, 104, 48), yellow=(186, 150, 54), brown=(150, 84, 46),
        area=2.6, reach=3.8, grid=(5, 3, 2), light=9, shoot=(0.110, 0.088, 0.060),     # area and reach against the width: leaflets are narrow
    ),
    twig=dict(
        length=(0.44, 0.54), bow=0.06, angle=(48, 72), stalk=(0.001, 0.003), droop=(0.05, 0.60), face=0.35, width=(0.016, 0.022), taper=0.15,
        shoots=dict(count=(8, 10), angle=(40, 70), length=(0.52, 0.42), lift=0.45, gap=0.0165, bare=0.55),
        turned=[0.0, 0.01, 0.0, 0.03, 0.0, 0.0, 0.14, 0.02], stem=(0.0038, 0.0018), stalks=(0.0006, 0.0005), side=(0.0014, 0.0008),
    ),
    bough=dict(
        lengths=[1.35, 1.50, 1.25, 1.60, 1.40], sag=0.24, sides=7, angle=(38, 62), turn=(48, 112), stem=(0.013, 0.004), side=(0.006, 0.0035),
        yellow=6, others=[2, 4, 5, 7],
    ),
    tree=dict(
        size=1.10, top=(0.46, 0.08), fork=(0.02, 0.72, 1.0), rise=(60, 20, 8), lift=(0.0, 0.0), crook=0.09, thick=(0.52, 0.70),
        outline=(0.6, 0.3), first=0.95, side=2.2, lift2=0.0, lead=0.20,
        aim=(0.47, 0.90, 1.00, 0.28), arch=10, dome=0.86,
    ),
    bark=dict(tile=(1.0, 2.0), mean=(0.150, 0.122, 0.095)),
    limits=(13_800, 4_000),
    shapes=[
        dict(name="pistache_0", height=10.0, radius=4.6, base=2.3, dbh=0.36, root=0.55, limbs=11, spread=0.90, lean=0.03, tree=dict(size=1.22, side=1.9)),
        dict(name="pistache_1", height=6.4, radius=2.9, base=1.8, dbh=0.22, root=0.55, limbs=9, spread=0.85, lean=0.04, tree=dict(side=2.0), aim=(0.47, 0.90, 1.00, 0.22)),
        dict(name="pistache_2", height=13.0, radius=5.9, base=2.3, dbh=0.48, root=0.55, limbs=12, spread=0.85, lean=0.03, tree=dict(size=1.36, side=1.9)),
    ],
)

# Crape myrtle: several slender pale stems from the ground that open into a vase, small leaves, loose cones of pink petals on one of the two shapes.
CRAPE = dict(
    kind="crape", one_sheet=True,
    leaf=dict(
        files=["leafset018_0", "leafset018_1", "leafset018_2"],
        green=(82, 110, 50), yellow=(230, 138, 162), brown=(150, 84, 46),              # yellow: here the petals
        calm=0.0, area=1.15, reach=1.7, grid=(5, 3, 2), light=9, shoot=(0.150, 0.110, 0.075),
    ),
    twig=dict(
        length=(0.40, 0.50), bow=0.05, angle=(44, 70), stalk=(0.002, 0.005), droop=(-0.05, 0.45), face=0.40, width=(0.026, 0.038), taper=0.20,
        shoots=dict(count=(7, 9), angle=(34, 56), length=(0.50, 0.26), lift=0.35, gap=0.019),
        flowers=(3, 6), petals=dict(count=190, length=0.27, radius=0.075, width=(0.018, 0.028)),
        turned=[0.0] * 8, stem=(0.0034, 0.0014), stalks=(0.0007, 0.0006), side=(0.0017, 0.0009),
    ),
    bough=dict(
        lengths=[1.35, 1.50, 1.25, 1.60, 1.40], sag=0.10, sides=7, angle=(34, 56), turn=(45, 115), stem=(0.011, 0.004), side=(0.005, 0.003),
        yellow=(3, 6), others=[2, 4, 5, 7], most=[0] * 5, bloom=(0, 1),                       # only these two kinds of boughs carry flowers
    ),
    tree=dict(
        size=1.08, top=(0.38, 0.04), fork=(0.0, 0.8, 1.0), rise=(40, 15, 5), lift=(0.02, 0.0), crook=0.07, thick=(0.70, 0.90), stem_lean=(9, 17),
        outline=(0.6, 0.3), first=1.0, side=2.0, lift2=0.05, lead=0.45,
        aim=(0.48, 0.92, 1.00, 0.25), arch=8, dome=0.95, tidy=True,
    ),
    bark=dict(tile=(0.9, 1.8), mean=(0.49, 0.36, 0.25)),
    limits=(13_000, 4_000),
    shapes=[
        dict(name="crape_0", height=6.4, radius=2.7, base=1.9, dbh=0.13, stems=4, limbs=12, spread=0.60, lean=0.0, boughs=(2, 3, 4, 2, 3), blooms=(0, 1)),
        dict(name="crape_1", height=5.2, radius=2.2, base=1.6, dbh=0.10, stems=5, limbs=10, spread=0.60, lean=0.0, boughs=(2, 3, 4, 2, 3)),
    ],
)

LEAFY = {s["kind"]: s for s in (PLANE, ELM, MULBERRY, OAK, PISTACHE, CRAPE)}
