"""The palms as numbers. girth: (share of the height, trunk radius). booted: height where the trimming stopped, from there
up the trunk shows its criss-cross of old leaf bases. Order counts: trees.json numbers the shapes."""

FAN_TILE, BOOTS_TILE, DATE_TILE = (1.1, 2.2), (1.3, 2.6), (1.4, 2.8)
BOOTED = dict(second="boots", second_tile=BOOTS_TILE)

PALMS = {
    "fan_palm": dict(sheet="palmfan", bark="palmbark", bark_tile=FAN_TILE, make="fan", variants=[
        dict(trunk=24.6, girth=[(0, 0.27), (0.08, 0.20), (0.5, 0.155), (1, 0.14)], bow=0.018, fronds=40, stalk=1.00, fan=1.34, dead=46, skirt=1.0, skirt_wide=(0.80, 0.50, 0.22), dead_length=1.15),
        dict(trunk=17.2, girth=[(0, 0.29), (0.1, 0.22), (0.6, 0.17), (1, 0.16)], bow=0.012, fronds=42, stalk=1.08, fan=1.40, dead=74, skirt=1.8, skirt_wide=(0.85, 0.60, 0.25), dead_length=1.25),
        dict(trunk=10.6, booted=3.1, **BOOTED, girth=[(0, 0.33), (0.10, 0.28), (0.30, 0.255), (1, 0.25)], bow=0.008, fronds=46, stalk=1.32, fan=1.66, dead=78, skirt=1.4, skirt_wide=(1.05, 0.80, 0.42), dead_length=1.45),
        dict(trunk=8.4, booted=2.6, **BOOTED, girth=[(0, 0.35), (0.12, 0.30), (0.33, 0.27), (1, 0.265)], bow=0.012, fronds=48, stalk=1.36, fan=1.72, dead=94, skirt=2.0, skirt_wide=(1.10, 0.85, 0.42), dead_length=1.55),
        dict(trunk=7.7, booted=2.9, **BOOTED, girth=[(0, 0.34), (0.12, 0.28), (0.38, 0.25), (1, 0.25)], bow=0.018, fronds=42, stalk=1.22, fan=1.58, dead=58, skirt=1.0, skirt_wide=(1.0, 0.75, 0.40), dead_length=1.35),
        dict(trunk=13.2, booted=8.2, **BOOTED, girth=[(0, 0.33), (0.10, 0.26), (0.50, 0.225), (1, 0.225)], bow=0.012, fronds=44, stalk=1.18, fan=1.52, dead=84, skirt=1.7, skirt_wide=(0.95, 0.70, 0.35), dead_length=1.4),
    ]),
    "date_palm": dict(sheet="palmfeather", bark="date", bark_tile=DATE_TILE, make="date", variants=[
        dict(trunk=8.4, girth=[(0, 0.46), (0.15, 0.39), (0.8, 0.38), (1, 0.42)], bulb=0.20, fronds=128, frond=4.7, dead=5, rough=0.02),
        dict(trunk=4.0, girth=[(0, 0.50), (0.2, 0.42), (0.8, 0.41), (1, 0.45)], bulb=0.22, fronds=118, frond=4.4, dead=4, rough=0.02),
    ]),
    "clump_palm": dict(sheet="palmfan", bark="date", bark_tile=DATE_TILE, make="clump", variants=[
        dict(stems=7, heights=[2.7, 1.5, 2.1, 0.8, 1.2, 0.5, 1.8], gap=0.24, lean=0.24, girth=[(0, 0.085), (1, 0.095)], fronds=17, stalk=0.52, fan=0.76, dead=5, foot_flare=0.2, rough=0.06),
        dict(make="fan", trunk=4.6, girth=[(0, 0.13), (0.3, 0.12), (1, 0.13)], fronds=36, stalk=0.66, fan=0.92, dead=24, skirt=0.7, dead_length=0.7, skirt_wide=(0.45, 0.3, 0.15), foot_flare=0.15, rough=0.05),
    ]),
}


def fans(f):
    """(leaf, window in meters, cell of the sheet, reach of the shade between folds) for each picture."""
    w = (-0.70, -0.58, 0.70, 0.82)
    b = lambda half: (-half, -0.06, half, 1.06)
    return [
        (f.fan("a"), w, (0, 0, 0.5, 0.5), 0.06),
        (f.fan("b", wander=0.30, broken=0.16), w, (0.5, 0, 0.5, 0.5), 0.06),
        (f.fan("old", color=0.45 * f.LIVE + 0.55 * f.TIRED, tip=f.STRAW, wander=0.42, broken=0.34, brown=0.8, joined=0.40), w, (0, 0.5, 0.5, 0.5), 0.06),
        (f.broom("a"), b(0.33), (1144 / 2048, 0.5, 440 / 2048, 0.5), 0.10),
        (f.broom("b", wide=20), b(0.33), (1600 / 2048, 0.5, 440 / 2048, 0.5), 0.10),
    ]


def feathers(f):
    w = lambda half: (-half, -0.03, half, 4.86)
    return [
        (f.feather("a"), w(0.60), (0, 0, 768 / 2048, 1), 0.05),
        (f.feather("b"), w(0.60), (768 / 2048, 0, 768 / 2048, 1), 0.05),
        (f.feather("dead", dead=True), w(0.50), (1536 / 2048, 0, 512 / 2048, 1), 0.05),
    ]


SHEET = {"palmfan": fans, "palmfeather": feathers}
