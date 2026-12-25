"""The shape of every species and variant. Natural size in meters; the game then fits each model to the real tree.

H height, R crown radius, base height where the crown starts, fork height of the first limb, dbh trunk diameter at
breast height. profile: crown outline as (share of the crown's height, share of R).
"""

BARK_TILE = {  # meters covered by one bark layer (512 x 1024, see bark.py): around, along
    "sycamore": (1.1, 2.2), "fissured": (1.1, 2.2), "zelkova": (1.2, 2.4), "oak": (1.0, 2.0), "smooth": (0.9, 1.8),
    "redwood": (1.5, 3.0), "cypress": (1.2, 2.4), "pine": (1.3, 2.6), "palm": (1.3, 2.6), "date": (1.4, 2.8), "foot": (1.0, 2.0), "boots": (1.3, 2.6),
}

ROUND = [(0, 0.42), (0.18, 0.80), (0.42, 1.0), (0.68, 0.88), (0.88, 0.55), (1, 0.12)]
DOME = [(0, 0.72), (0.2, 0.98), (0.42, 1.0), (0.68, 0.80), (0.88, 0.48), (1, 0.10)]
VASE = [(0, 0.22), (0.25, 0.52), (0.5, 0.82), (0.72, 1.0), (0.9, 0.72), (1, 0.22)]
OVAL = [(0, 0.45), (0.15, 0.82), (0.36, 1.0), (0.62, 0.84), (0.84, 0.50), (1, 0.08)]
PARASOL = [(0, 0.60), (0.25, 0.92), (0.5, 1.0), (0.78, 0.82), (0.92, 0.50), (1, 0.14)]
UMBRELLA = [(0, 0.35), (0.25, 0.80), (0.5, 1.0), (0.75, 0.90), (0.92, 0.55), (1, 0.12)]

def sizes(*rows):
    """Variants as rows of (H, R, base, fork, dbh, profile, lobes, limbs, limb_angle, leader, extra)."""
    keys = ("H", "R", "base", "fork", "dbh", "profile", "lobes", "limbs", "limb_angle", "leader")
    return [{**dict(zip(keys, r[:10])), **(r[10] if len(r) > 10 else {})} for r in rows]


# lai: leaf area over each square meter of ground under the crown. It decides how many twigs a tree gets.
BROADLEAF = {
    # London plane: tall trunk, strong rising limbs, crown of mid-size leaves
    "plane": dict(sheet="plane", bark="sycamore", variants=sizes(
        (13.0, 3.9, 3.4, 3.2, 0.36, ROUND, 24, 6, 42, 0.62),
        (16.5, 4.7, 4.2, 3.8, 0.46, OVAL, 30, 7, 40, 0.70, dict(lean=0.06)),
        (9.5, 2.6, 2.8, 2.6, 0.22, OVAL, 17, 5, 36, 0.72),
        (21.0, 6.2, 5.6, 4.8, 0.62, OVAL, 38, 9, 42, 0.72),
        (12.0, 4.6, 3.1, 2.9, 0.40, DOME, 26, 6, 48, 0.50, dict(lean=0.08, lopsided=0.22)),
        (17.5, 3.6, 4.4, 4.0, 0.40, OVAL, 28, 8, 34, 0.80, dict(lean=0.02)),
        (7.0, 1.9, 2.4, 2.2, 0.15, OVAL, 13, 5, 36, 0.72),
    ), lai=7.5, lobe_size=0.34, crook=0.05, wobble=0.012, tip_up=0.35, flare=0.50, leaf_rad=0.017, splay=0.95, weep=0.12),
    # Elm, ash, zelkova: arching limbs that spread like a vase. Also the "species unknown" tree
    "elm": dict(sheet="elm", bark="fissured", variants=sizes(
        (10.8, 3.6, 2.7, 2.3, 0.32, UMBRELLA, 24, 6, 40, 0.42),
        (14.5, 4.9, 3.4, 2.7, 0.46, VASE, 30, 6, 36, 0.34),
        (6.4, 2.3, 2.1, 1.8, 0.18, ROUND, 15, 5, 42, 0.55),
        (19.0, 6.0, 5.0, 3.8, 0.66, VASE, 36, 7, 35, 0.36),
        (9.0, 3.6, 2.6, 2.1, 0.30, DOME, 24, 5, 48, 0.36, dict(lean=0.10, lopsided=0.24)),
        (12.5, 3.2, 3.0, 2.7, 0.32, OVAL, 24, 7, 34, 0.62, dict(lean=0.05)),
        (4.8, 1.6, 1.9, 1.6, 0.11, ROUND, 11, 5, 42, 0.55),
    ), lai=7.0, lobe_size=0.34, crook=0.06, tip_up=0.12, flare=0.60, leaf_rad=0.014, splay=0.9, weep=0.24),
    # White mulberry: short trunk, wide low umbrella
    "mulberry": dict(sheet="mulberry", bark="fissured", variants=sizes(
        (8.4, 3.9, 2.5, 2.0, 0.38, UMBRELLA, 24, 6, 52, 0.25),
        (6.0, 2.8, 2.2, 1.9, 0.26, DOME, 18, 5, 50, 0.25, dict(lean=0.08)),
        (11.0, 4.6, 3.0, 2.4, 0.46, ROUND, 28, 7, 46, 0.36),
        (4.6, 1.9, 1.9, 1.7, 0.15, UMBRELLA, 13, 5, 46, 0.30),
    ), lai=6.5, lobe_size=0.34, crook=0.08, tip_up=0.06, flare=0.60, leaf_rad=0.016, splay=0.9, weep=0.32),
    # Coast live oak: heavy crooked limbs from a short trunk, dense dark dome wider than high
    "oak": dict(sheet="oak", bark="oak", variants=sizes(
        (10.0, 5.0, 2.2, 1.8, 0.62, DOME, 30, 6, 56, 0.30),
        (12.5, 4.9, 2.7, 2.2, 0.66, ROUND, 30, 6, 48, 0.42, dict(lean=0.08)),
        (16.0, 6.3, 3.4, 2.7, 0.86, ROUND, 36, 7, 48, 0.42),
        (9.0, 3.4, 2.4, 2.0, 0.40, ROUND, 22, 5, 46, 0.42, dict(lopsided=0.24)),
    ), lai=7.5, lobe_size=0.32, crook=0.15, wobble=0.05, tip_up=0.10, sag=0.03, flare=0.75, leaf_rad=0.013, splay=1.0, card_scale=1.05, squash=0.76),
    # Southern magnolia: dark, dense, broad cone
    "magnolia": dict(sheet="magnolia", bark="pine", variants=sizes(
        (9.6, 3.1, 1.9, 1.6, 0.34, OVAL, 26, 9, 58, 0.86),
        (12.5, 4.2, 2.3, 1.9, 0.46, OVAL, 30, 10, 58, 0.84),
        (6.0, 2.1, 1.6, 1.4, 0.19, OVAL, 16, 7, 54, 0.84),
        (8.6, 3.7, 1.9, 1.6, 0.34, ROUND, 26, 8, 60, 0.74, dict(lopsided=0.2)),
    ), lai=7.5, lobe_size=0.34, crook=0.05, tip_up=0.45, flare=0.40, leaf_rad=0.017, splay=0.9, card_up=0.35),
    # Crape myrtle: several smooth, pale trunks and a small light crown
    "crape": dict(sheet="crape", bark="smooth", variants=sizes(
        (5.6, 2.1, 2.5, 1.4, 0.13, PARASOL, 15, 7, 26, 0.45, dict(stems=4)),
        (7.6, 2.8, 3.0, 2.0, 0.17, PARASOL, 19, 7, 28, 0.45, dict(stems=3)),
        (4.2, 1.6, 2.0, 1.2, 0.09, PARASOL, 11, 6, 26, 0.45, dict(stems=5)),
        (6.6, 3.0, 2.5, 1.7, 0.16, UMBRELLA, 19, 7, 34, 0.38, dict(stems=3)),
    ), lai=6.0, lobe_size=0.36, crook=0.05, tip_up=0.35, flare=0.20, leaf_rad=0.012, splay=0.8, stem_lean=0.22),
    # Chinese pistache: round umbrella, feathery leaves
    "pistache": dict(sheet="pistache", bark="fissured", variants=sizes(
        (8.6, 3.5, 2.6, 2.3, 0.28, UMBRELLA, 23, 6, 48, 0.32),
        (5.6, 2.1, 2.1, 1.8, 0.15, ROUND, 14, 5, 45, 0.45),
        (11.5, 4.5, 3.1, 2.6, 0.40, UMBRELLA, 27, 7, 46, 0.36),
        (7.2, 2.7, 2.4, 2.1, 0.22, DOME, 18, 6, 46, 0.38, dict(lean=0.08, lopsided=0.2)),
    ), lai=6.5, lobe_size=0.35, crook=0.07, tip_up=0.20, flare=0.45, leaf_rad=0.015, splay=0.95, weep=0.14),
}

CONE = [(0, 0.72), (0.08, 0.95), (0.2, 1.0), (0.45, 0.78), (0.7, 0.47), (0.88, 0.22), (1, 0.05)]
TIERED = [(0, 0.80), (0.12, 1.0), (0.35, 0.92), (0.6, 0.68), (0.82, 0.38), (1, 0.08)]
FLAME = [(0, 0.55), (0.10, 0.85), (0.35, 1.0), (0.65, 0.88), (0.85, 0.55), (1, 0.08)]

CONIFER = {
    # Coast redwood: tall cone on a straight red trunk, thin drooping branches with flat sprays
    "redwood": dict(sheet="redwood", bark="redwood", variants=[
        dict(H=20.0, R=3.5, base=1.6, dbh=0.72, branches=150, cards=6400),
        dict(H=27.0, R=4.3, base=3.0, dbh=1.05, branches=176, cards=7600),
        dict(H=12.5, R=2.7, base=0.8, dbh=0.42, branches=112, cards=4600),
    ], profile=CONE, rise=(-0.18, 0.05, 0.75), sag=0.52, lift=0.26, tilt=-0.42, tilt_vary=0.24, fan=50, flare=0.45, roots=7, card_scale=1.22, mid_cut=0.8, mid_area=1.15, vary=(0.62, 1.15)),
    # Deodar and Atlas cedar: long level branches in layers, grey-green, drooping tips, nodding top
    "cedar": dict(sheet="cedar", bark="pine", variants=[
        dict(H=17.0, R=5.4, base=1.8, dbh=0.75, branches=104, tiers=12, cards=6600, nod=0.9),
        dict(H=11.5, R=3.9, base=1.0, dbh=0.42, branches=84, tiers=10, cards=5000, nod=0.7),
    ], profile=TIERED, rise=(-0.02, 0.18, 0.70), sag=0.30, lift=-0.10, tilt=-0.24, tilt_vary=0.30, fan=50, layered=0.50, vary=(0.60, 1.14), flare=0.35, card_scale=1.25, branch=0.020, ruffle=0.45, mid_area=1.1),
    # Italian cypress: a dark column
    "cypress": dict(sheet="cypress", bark="cypress", column=True, variants=[
        dict(H=15.5, R=1.15, base=0.25, dbh=0.36, cards=3000),
        dict(H=9.0, R=0.85, base=0.2, dbh=0.22, cards=2000),
    ], profile=FLAME, flare=0.2, card_scale=1.15, mid_area=1.05),
}

PALM = {
    # Mexican fan palm (thin, tall, clean trunk, a small high crown) and the stout, shaggy California fan palm of the old
    # rows on Paseo de Cesar Chavez: a smooth dark trunk up to where the last trim stopped, a ragged collar there, then
    # the criss-cross of old leaf bases up to a brown skirt.
    # booted: height of the collar. girth: (share of the height, trunk radius)
    "fan_palm": dict(sheet="fan", bark="palm", make="fan", variants=[
        dict(H=25.0, trunk=23.8, girth=[(0, 0.27), (0.08, 0.20), (0.5, 0.155), (1, 0.14)], bow=0.020, fronds=36, stalk=0.92, fan=1.18, dead=44, skirt=0.9, skirt_wide=(0.80, 0.50, 0.22), dead_length=1.05),
        dict(H=18.5, trunk=17.2, girth=[(0, 0.29), (0.1, 0.22), (0.6, 0.17), (1, 0.16)], bow=0.014, fronds=38, stalk=1.0, fan=1.24, dead=70, skirt=1.7, skirt_wide=(0.85, 0.60, 0.25), dead_length=1.15),
        dict(H=30.0, trunk=29.0, girth=[(0, 0.30), (0.06, 0.21), (0.5, 0.15), (1, 0.13)], bow=0.026, fronds=32, stalk=0.82, fan=1.08, dead=26, skirt=0.6, skirt_wide=(0.70, 0.45, 0.20), dead_length=0.95),
        dict(H=12.0, trunk=10.6, second="boots", bark="foot", booted=3.1, girth=[(0, 0.33), (0.10, 0.28), (0.30, 0.255), (1, 0.25)], bow=0.008, fronds=44, stalk=1.25, fan=1.55, dead=74, skirt=1.3, skirt_wide=(1.05, 0.80, 0.42), dead_length=1.35),
        dict(H=9.8, trunk=8.4, second="boots", bark="foot", booted=2.6, girth=[(0, 0.35), (0.12, 0.30), (0.33, 0.27), (1, 0.265)], bow=0.012, fronds=46, stalk=1.30, fan=1.60, dead=92, skirt=1.9, skirt_wide=(1.10, 0.85, 0.42), dead_length=1.45),
        dict(H=9.0, trunk=7.7, second="boots", bark="foot", booted=2.9, girth=[(0, 0.34), (0.12, 0.28), (0.38, 0.25), (1, 0.25)], bow=0.018, fronds=40, stalk=1.15, fan=1.45, dead=56, skirt=0.9, skirt_wide=(1.0, 0.75, 0.40), dead_length=1.25),
        dict(H=14.5, trunk=13.2, second="boots", bark="foot", booted=8.2, girth=[(0, 0.33), (0.10, 0.26), (0.50, 0.225), (1, 0.225)], bow=0.012, fronds=44, stalk=1.10, fan=1.40, dead=80, skirt=1.6, skirt_wide=(0.95, 0.70, 0.35), dead_length=1.3),
    ]),
    "date_palm": dict(sheet="feather", bark="date", make="date", variants=[
        dict(H=11.5, R=4.2, trunk=8.4, girth=[(0, 0.46), (0.15, 0.39), (0.8, 0.38), (1, 0.42)], bulb=0.20, fronds=128, frond=4.7, dead=5, rough=0.02),
        dict(H=7.0, R=3.9, trunk=4.0, girth=[(0, 0.50), (0.2, 0.42), (0.8, 0.41), (1, 0.45)], bulb=0.22, fronds=118, frond=4.4, dead=4, rough=0.02),
    ]),
    # Mediterranean fan palm (a clump) and windmill palm (one thin furry trunk)
    "clump_palm": dict(sheet="fan", bark="date", make="clump", variants=[
        dict(H=3.9, R=1.9, stems=7, heights=[2.7, 1.5, 2.1, 0.8, 1.2, 0.5, 1.8], gap=0.24, lean=0.24, girth=[(0, 0.085), (1, 0.095)], fronds=17, stalk=0.52, fan=0.72, dead=5, foot_flare=0.2, rough=0.06),
        dict(H=5.6, R=1.35, make="fan", trunk=4.6, girth=[(0, 0.13), (0.3, 0.12), (1, 0.13)], fronds=34, stalk=0.62, fan=0.84, dead=24, skirt=0.7, dead_length=0.7, skirt_wide=(0.45, 0.3, 0.15), foot_flare=0.15, rough=0.05),
    ]),
}
