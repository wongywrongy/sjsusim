"""The shape of every species and variant. Natural size in meters; the game then fits each model to the real tree.

H height, R crown radius, base height where the crown starts, fork height of the first limb, dbh trunk diameter at
breast height. profile: crown outline as (share of the crown's height, share of R).
"""

BARK_TILE = {  # meters covered by one bark layer (512 x 1024, see bark.py): around, along
    "sycamore": (1.1, 2.2), "fissured": (1.1, 2.2), "zelkova": (1.2, 2.4), "oak": (1.0, 2.0), "smooth": (0.9, 1.8),
    "redwood": (1.5, 3.0), "cypress": (1.2, 2.4), "pine": (1.3, 2.6), "palm": (1.3, 2.6), "date": (1.4, 2.8),
}

ROUND = [(0, 0.42), (0.18, 0.80), (0.42, 1.0), (0.68, 0.88), (0.88, 0.55), (1, 0.12)]
DOME = [(0, 0.72), (0.2, 0.98), (0.42, 1.0), (0.68, 0.80), (0.88, 0.48), (1, 0.10)]
VASE = [(0, 0.22), (0.25, 0.52), (0.5, 0.82), (0.72, 1.0), (0.9, 0.72), (1, 0.22)]
OVAL = [(0, 0.45), (0.15, 0.82), (0.36, 1.0), (0.62, 0.84), (0.84, 0.50), (1, 0.08)]
PARASOL = [(0, 0.60), (0.25, 0.92), (0.5, 1.0), (0.78, 0.82), (0.92, 0.50), (1, 0.14)]
UMBRELLA = [(0, 0.35), (0.25, 0.80), (0.5, 1.0), (0.75, 0.90), (0.92, 0.55), (1, 0.12)]

BROADLEAF = {
    # London plane: tall trunk, strong rising limbs, open airy crown of big leaves
    "plane": dict(sheet="plane", bark="sycamore", variants=[
        dict(H=13.0, R=4.3, base=3.4, fork=3.2, dbh=0.36, profile=ROUND, lobes=17, limbs=6, limb_angle=42, leader=0.62, cards=2150),
        dict(H=16.5, R=5.0, base=4.2, fork=3.8, dbh=0.46, profile=OVAL, lobes=21, limbs=7, limb_angle=40, leader=0.70, cards=2500),
        dict(H=9.5, R=2.7, base=2.8, fork=2.6, dbh=0.22, profile=OVAL, lobes=12, limbs=5, limb_angle=36, leader=0.72, cards=1500),
        dict(H=21.5, R=6.4, base=5.6, fork=4.8, dbh=0.62, profile=OVAL, lobes=25, limbs=9, limb_angle=42, leader=0.72, cards=2900),
    ], lobe_size=0.40, crook=0.05, wobble=0.012, tip_up=0.35, flare=0.35, leaf_rad=0.017, splay=0.95, weep=0.08, card_scale=1.05),
    # Elm, ash, zelkova: arching limbs that spread like a vase. Also the "species unknown" tree
    "elm": dict(sheet="elm", bark="fissured", variants=[
        dict(H=10.8, R=3.8, base=2.7, fork=2.3, dbh=0.32, profile=UMBRELLA, lobes=17, limbs=6, limb_angle=40, leader=0.42, cards=2300),
        dict(H=14.5, R=5.2, base=3.4, fork=2.7, dbh=0.46, profile=VASE, lobes=21, limbs=6, limb_angle=36, leader=0.34, cards=2700),
        dict(H=6.6, R=2.4, base=1.9, fork=1.7, dbh=0.18, profile=ROUND, lobes=11, limbs=5, limb_angle=42, leader=0.55, cards=1500),
        dict(H=20.0, R=6.6, base=5.0, fork=3.8, dbh=0.66, profile=VASE, lobes=25, limbs=7, limb_angle=35, leader=0.36, cards=2900),
    ], lobe_size=0.40, crook=0.06, tip_up=0.15, flare=0.40, leaf_rad=0.014, splay=0.9, weep=0.16, card_scale=1.12),
    # White mulberry: short trunk, wide low umbrella
    "mulberry": dict(sheet="mulberry", bark="fissured", variants=[
        dict(H=8.2, R=4.0, base=2.3, fork=1.9, dbh=0.38, profile=UMBRELLA, lobes=17, limbs=6, limb_angle=52, leader=0.25, cards=2000),
        dict(H=6.4, R=3.0, base=2.1, fork=1.8, dbh=0.28, profile=DOME, lobes=13, limbs=5, limb_angle=50, leader=0.25, cards=1500),
    ], lobe_size=0.38, crook=0.08, tip_up=0.10, flare=0.45, leaf_rad=0.016, splay=0.9, weep=0.22, card_scale=1.05),
    # Coast live oak: heavy crooked limbs from a short trunk, dense dark dome wider than high
    "oak": dict(sheet="oak", bark="oak", variants=[
        dict(H=9.6, R=5.0, base=1.9, fork=1.7, dbh=0.62, profile=DOME, lobes=22, limbs=6, limb_angle=56, leader=0.30, cards=3000),
        dict(H=12.5, R=5.0, base=2.6, fork=2.2, dbh=0.70, profile=ROUND, lobes=22, limbs=6, limb_angle=48, leader=0.42, cards=3000),
    ], lobe_size=0.36, crook=0.15, wobble=0.05, tip_up=0.10, sag=0.03, flare=0.55, leaf_rad=0.013, splay=1.0, card_scale=1.35, squash=0.72),
    # Southern magnolia: dark, dense, leaves almost to the ground, broad cone
    "magnolia": dict(sheet="magnolia", bark="pine", variants=[
        dict(H=9.6, R=3.1, base=1.5, fork=1.2, dbh=0.34, profile=OVAL, lobes=19, limbs=9, limb_angle=58, leader=0.86, cards=2300),
        dict(H=12.5, R=4.2, base=1.9, fork=1.5, dbh=0.46, profile=OVAL, lobes=22, limbs=10, limb_angle=58, leader=0.84, cards=2700),
    ], lobe_size=0.40, crook=0.05, tip_up=0.45, flare=0.30, leaf_rad=0.017, splay=0.9, card_up=0.35, card_scale=1.05),
    # Crape myrtle: several smooth, pale trunks and a small light crown
    "crape": dict(sheet="crape", bark="smooth", variants=[
        dict(H=5.6, R=2.1, base=2.5, fork=1.4, dbh=0.13, stems=4, profile=PARASOL, lobes=11, limbs=7, limb_angle=26, leader=0.45, cards=1400),
        dict(H=7.6, R=2.9, base=3.2, fork=2.0, dbh=0.17, stems=3, profile=PARASOL, lobes=13, limbs=7, limb_angle=28, leader=0.45, cards=1800),
    ], lobe_size=0.42, crook=0.05, tip_up=0.35, flare=0.15, leaf_rad=0.012, splay=0.8, card_scale=1.15, stem_lean=0.22),
    # Chinese pistache: round umbrella, feathery leaves
    "pistache": dict(sheet="pistache", bark="fissured", variants=[
        dict(H=8.6, R=3.5, base=2.5, fork=2.2, dbh=0.28, profile=UMBRELLA, lobes=16, limbs=6, limb_angle=48, leader=0.32, cards=2000),
        dict(H=5.6, R=2.1, base=2.0, fork=1.8, dbh=0.15, profile=ROUND, lobes=10, limbs=5, limb_angle=45, leader=0.45, cards=1200),
    ], lobe_size=0.40, crook=0.07, tip_up=0.20, flare=0.35, leaf_rad=0.015, splay=0.95, weep=0.10, card_scale=1.12),
}

CONE = [(0, 0.72), (0.08, 0.95), (0.2, 1.0), (0.45, 0.78), (0.7, 0.47), (0.88, 0.22), (1, 0.05)]
TIERED = [(0, 0.80), (0.12, 1.0), (0.35, 0.92), (0.6, 0.68), (0.82, 0.38), (1, 0.08)]
FLAME = [(0, 0.55), (0.10, 0.85), (0.35, 1.0), (0.65, 0.88), (0.85, 0.55), (1, 0.08)]

CONIFER = {
    # Coast redwood: tall cone on a straight red trunk, thin drooping branches with flat sprays
    "redwood": dict(sheet="redwood", bark="redwood", variants=[
        dict(H=20.0, R=3.5, base=1.6, dbh=0.72, branches=118, cards=3300),
        dict(H=27.0, R=4.3, base=3.0, dbh=1.05, branches=140, cards=3700),
        dict(H=12.5, R=2.7, base=0.8, dbh=0.42, branches=88, cards=2500),
    ], profile=CONE, rise=(-0.18, 0.05, 0.75), sag=0.52, lift=0.26, tilt=-0.42, tilt_vary=0.24, fan=50, flare=0.45, roots=7, card_scale=1.22, mid_cut=0.8, mid_area=1.15, vary=(0.62, 1.15)),
    # Deodar and Atlas cedar: long level branches in layers, grey-green, drooping tips, nodding top
    "cedar": dict(sheet="cedar", bark="pine", variants=[
        dict(H=17.0, R=5.4, base=1.8, dbh=0.75, branches=82, tiers=12, cards=3500, nod=0.9),
        dict(H=11.5, R=3.9, base=1.0, dbh=0.42, branches=66, tiers=10, cards=2800, nod=0.7),
    ], profile=TIERED, rise=(-0.02, 0.18, 0.70), sag=0.30, lift=-0.10, tilt=-0.24, tilt_vary=0.30, fan=50, layered=0.50, vary=(0.60, 1.14), flare=0.35, card_scale=1.25, branch=0.020, ruffle=0.45, mid_area=1.1),
    # Italian cypress: a dark column
    "cypress": dict(sheet="cypress", bark="cypress", column=True, variants=[
        dict(H=15.5, R=1.15, base=0.25, dbh=0.36, cards=1900),
        dict(H=9.0, R=0.85, base=0.2, dbh=0.22, cards=1200),
    ], profile=FLAME, flare=0.2, card_scale=1.15, mid_area=1.05),
}

PALM = {
    # Mexican fan palm (thin, tall, clean trunk) and California fan palm (stout, shaggy)
    "fan_palm": dict(sheet="fan", bark="palm", make="fan", variants=[
        dict(H=25.0, R=2.0, trunk=23.6, girth=[(0, 0.27), (0.08, 0.21), (0.5, 0.16), (1, 0.145)], bow=0.020, fronds=44, stalk=1.05, fan=1.18, dead=30, skirt=0.8, dead_length=1.05),
        dict(H=15.0, R=2.1, trunk=13.5, girth=[(0, 0.30), (0.1, 0.23), (0.6, 0.18), (1, 0.17)], bow=0.012, fronds=46, stalk=1.10, fan=1.26, dead=64, skirt=1.9, skirt_wide=(0.75, 0.55, 0.25), dead_length=1.2, boots=40, rough=0.035),
        # the old rows on Paseo de Cesar Chavez: slim brown trunks, rough with the stubs of old leaves, a long skirt
        dict(H=12.0, R=2.4, trunk=10.5, girth=[(0, 0.33), (0.12, 0.26), (0.6, 0.22), (1, 0.21)], bow=0.010, fronds=48, stalk=1.25, fan=1.48, dead=100, skirt=3.0, skirt_wide=(0.95, 0.72, 0.32), dead_length=1.4, boots=64, rough=0.045),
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
