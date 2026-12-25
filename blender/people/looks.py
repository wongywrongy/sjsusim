"""Who is on campus: one entry per body. Everybody is invented. Colours of tops, bottoms, shoes and hair are not here:
they are tints chosen per person in public/data/people/looks.json, so one body serves many people.

gender 0 woman, 1 man. tall is in meters. age 0.5 is about 25 years, 0.7 about 50, 0.85 about 70. The rest is 0 to 1, 0.5 = average.
"""

AFR = dict(african=1.0, asian=0.0, caucasian=0.0)
ASI = dict(african=0.0, asian=1.0, caucasian=0.0)
CAU = dict(african=0.0, asian=0.0, caucasian=1.0)


def mix(**k):
    t = sum(k.values())
    return {r: k.get(r, 0.0) / t for r in ("african", "asian", "caucasian")}


LOOKS = {
    # The player's own body comes first: average height, neutral clothes.
    "alex": dict(
        gender=1.0, age=0.48, muscle=0.55, weight=0.48, tall=1.77, proportions=0.6, race=mix(caucasian=2, asian=1),
        skin="young_caucasian_male", hair="short02", brows="eyebrow001", eyes="brown",
        clothes=["male_casualsuit06", "shoes05"], extras=["hoodie", "backpack"],
    ),
    "maya": dict(
        gender=0.0, age=0.47, muscle=0.5, weight=0.45, tall=1.63, proportions=0.6, race=mix(asian=1),
        skin="young_asian_female", hair="long01", brows="eyebrow010", eyes="brown",
        clothes=["female_casualsuit01", "shoes06"], extras=["backpack"],
    ),
    "jordan": dict(
        gender=1.0, age=0.5, muscle=0.62, weight=0.52, tall=1.85, proportions=0.6, race=AFR,
        skin="young_african_male", hair="short01", brows="eyebrow001", eyes="brown",
        clothes=["male_casualsuit04", "shoes05"], extras=["headphones"],
    ),
}
