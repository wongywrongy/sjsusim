"""The people of the new look as data. One so far: the student. Looks only, nothing here says how somebody behaves.

`shape`: MakeHuman targets with their weights (l- stands for both sides). `sides`: (left, right), because no face is even.
"""

STUDENT = dict(
    macro=dict(gender=1.0, age=0.44, muscle=0.5, weight=0.44, proportions=0.62),
    tall=1.77,
    race=dict(asian=0.42, caucasian=0.40, african=0.18),
    shape={
        "nose/nose-point-width-incr": 0.22, "nose/nose-hump-incr": 0.18, "nose/nose-width2-incr": 0.18, "nose/nose-scale-vert-decr": 0.12, "nose/nose-base-up": 0.12,
        "chin/chin-width-incr": 0.18, "chin/chin-prominent-incr": 0.15, "chin/chin-jaw-drop-decr": 0.12, "chin/chin-bones-incr": 0.2,
        "cheek/l-cheek-bones-incr": 0.3, "cheek/l-cheek-inner-decr": 0.15,
        "mouth/mouth-lowerlip-volume-incr": 0.2, "mouth/mouth-scale-horiz-incr": 0.16, "mouth/mouth-cupidsbow-incr": 0.15,
        "eyes/l-eye-scale-decr": 0.12, "eyes/l-eye-corner2-up": 0.1, "eyes/l-eye-eyefold-down": 0.15,
        "head/head-oval": 0.22, "forehead/forehead-temple-decr": 0.15, "ears/l-ear-scale-decr": 0.1, "ears/l-ear-wing-incr": 0.12,
        "eyebrows/eyebrows-trans-forward": 0.25, "neck/neck-scale-horiz-incr": 0.12,
    },
    sides={"eyes/eye-height2-incr": (0.10, 0.0), "ears/ear-trans-up": (0.12, 0.0), "cheek/cheek-volume-incr": (0.0, 0.12), "ears/ear-wing-incr": (0.0, 0.1)},
    face={"eyebrows-{}-inner-up": 0.10, "eyebrows-{}-up": 0.12, "mouth-corner-puller": 0.12, "eye-{}-opened-up": 0.0, "eye-{}-slit": 0.10},
    skin="young_asian_male",
    # colors as seen (sRGB). The sheets carry folds, seams and dirt; these are laid over them
    outfit=dict(top=(.47, .53, .47), bottom=(.25, .31, .41), bag=(.25, .255, .27), hair=(.155, .115, .095)),
)
PEOPLE = {"student": STUDENT}
