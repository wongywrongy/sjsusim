"""Who is on campus: one entry per body. Everybody is invented. Colours of tops, bottoms, shoes and hair are tints that
are chosen per person at run time (public/data/people/looks.json), so one body serves many people; `show` is only what
the preview pictures use.

gender 0 woman, 1 man. tall is in meters. age 0.5 is about 25 years, 0.7 about 50, 0.85 about 70. The rest is 0 to 1, 0.5 = average.
clothes: MakeHuman pieces; "name:bottom" or "name:top" takes only that part of an outfit. cut: trousers end at this height, meters.
extras: made in extras.py.
"""

TOP, BOTTOM, SHOES, HAIR, PLAIN, UNDER = 1, 2, 3, 4, 5, 7


def mix(**k):
    t = sum(k.values())
    return {r: k.get(r, 0.0) / t for r in ("african", "asian", "caucasian")}


AFR, ASI, CAU = mix(african=1), mix(asian=1), mix(caucasian=1)
JEANS_M, JEANS_F = "male_casualsuit04:bottom", "female_casualsuit01:bottom"

LOOKS = {
    # The player's own body comes first: average height, neutral clothes.
    "alex": dict(
        gender=1.0, age=0.48, muscle=0.55, weight=0.48, tall=1.77, proportions=0.6, race=mix(caucasian=2, asian=1),
        skin="young_caucasian_male", hair="short04", brows="eyebrow001", eyes="brown",
        clothes=["male_casualsuit02", "shoes05"], extras=["hoodie", "backpack"], show={TOP: 0x6C7480, HAIR: 0x3A2A20},
    ),
    "maya": dict(
        gender=0.0, age=0.47, muscle=0.5, weight=0.45, tall=1.63, proportions=0.6, race=ASI,
        skin="young_asian_female", hair="long01", brows="eyebrow010", eyes="brown",
        clothes=["female_casualsuit01", "shoes06"], extras=["backpack"], show={TOP: 0xC9C2B4, HAIR: 0x1E1816, PLAIN: 0x7A5B46},
    ),
    "jordan": dict(
        gender=1.0, age=0.5, muscle=0.62, weight=0.52, tall=1.85, proportions=0.6, race=AFR,
        skin="young_african_male", hair="short01", brows="eyebrow001", eyes="brown",
        clothes=["male_casualsuit04", "shoes05"], extras=["headphones"], show={TOP: 0x9A3B32, HAIR: 0x17120F, UNDER: 0x55585E},
    ),
    "priya": dict(
        gender=0.0, age=0.48, muscle=0.45, weight=0.5, tall=1.60, proportions=0.55, race=mix(caucasian=2, african=1, asian=1),
        skin="callharvey3d_midtoned_female", hair="braid01", brows="eyebrow010", eyes="brown",
        clothes=["toigo_basic_tucked_t-shirt", "toigo_long_full_skirt", "toigo_ballet_flats"], tucked=True, show={TOP: 0xD9D2C2, HAIR: 0x1C1512},
    ),
    "omar": dict(
        gender=1.0, age=0.52, muscle=0.5, weight=0.5, tall=1.80, proportions=0.55, race=mix(caucasian=3, african=1, asian=1),
        skin="toigo_light_skin_male_bronze", hair=None, brows="eyebrow001", eyes="brown",
        clothes=["namuhekam_male_polo_shirt", "cortu_cargo_pants", "shoes04"], extras=["beard", "turban", "backpack"], show={TOP: 0x8FA0AE, BOTTOM: 0x6F6450, UNDER: 0x24476B, HAIR: 0x1A1411},
    ),
    "leila": dict(
        gender=0.0, age=0.47, muscle=0.45, weight=0.47, tall=1.66, proportions=0.6, race=mix(caucasian=3, african=1),
        skin="toigo_light_skin_female_bronze", hair=None, brows="eyebrow010", eyes="brown",
        clothes=["toigo_fisherman_sweater", "toigo_wool_pants", "toigo_ballet_flats"], extras=["headscarf"], show={TOP: 0xA08C78, BOTTOM: 0x33363D, UNDER: 0x6E7F78},
    ),
    "diego": dict(
        gender=1.0, age=0.49, muscle=0.6, weight=0.68, tall=1.71, proportions=0.45, race=mix(caucasian=2, asian=1),
        skin="toigo_light_skin_male_bronze", hair="short02", brows="eyebrow001", eyes="brown",
        clothes=["male_casualsuit06:top", "cortu_cargo_pants", "shoes05"], cut=0.47, extras=["cap", "backpack"], show={TOP: 0xE2DED4, BOTTOM: 0x8B7B5E, UNDER: 0x2C3440, HAIR: 0x1A1411},
    ),
    "grace": dict(
        gender=0.0, age=0.76, muscle=0.42, weight=0.55, tall=1.62, proportions=0.45, race=CAU,
        skin="old_caucasian_female", hair="toigo_curled_under_bob", brows="eyebrow010", eyes="blue",
        clothes=["female_elegantsuit01", "toigo_mj_cloth_shoes", "kwnet_at_optical_glasses"], show={HAIR: 0xB9B4AC},
    ),
    "robert": dict(
        gender=1.0, age=0.74, muscle=0.5, weight=0.62, tall=1.79, proportions=0.5, race=AFR,
        skin="middleage_african_male", hair="short01", brows="eyebrow001", eyes="brown",
        clothes=["male_casualsuit05:top", "toigo_wool_pants", "shoes01", "frankyaye_glasses_library_male"], show={TOP: 0x6B6455, BOTTOM: 0x3A3C42, HAIR: 0x8D8A86},
    ),
    "chloe": dict(
        gender=0.0, age=0.46, muscle=0.55, weight=0.45, tall=1.70, proportions=0.65, race=CAU,
        skin="toigo_light_skin_female_freckles", hair="ponytail01", brows="eyebrow010", eyes="green",
        clothes=["female_casualsuit02", "shoes05"], extras=["backpack"], show={TOP: 0x5E7F6B, HAIR: 0xB07A48, PLAIN: 0x30343B},
    ),
    "wei": dict(
        gender=1.0, age=0.47, muscle=0.42, weight=0.4, tall=1.73, proportions=0.55, race=ASI,
        skin="young_asian_male", hair="short03", brows="eyebrow001", eyes="brown",
        clothes=["male_casualsuit02:top", "toigo_wool_pants", "shoes05", "frankyaye_glasses_library_male"], extras=["hoodie"], show={TOP: 0x2E3238, BOTTOM: 0x4A4D52, HAIR: 0x181412},
    ),
    "nia": dict(
        gender=0.0, age=0.48, muscle=0.5, weight=0.66, tall=1.68, proportions=0.5, race=AFR,
        skin="young_african_female", hair="afro01", brows="eyebrow010", eyes="brown",
        clothes=["elvs_crude_t-shirt_male", JEANS_F, "shoes06"], extras=["backpack"], show={TOP: 0xD8A23A, HAIR: 0x1A1210, PLAIN: 0x2F4F4A},
    ),
    "sam": dict(
        gender=1.0, age=0.68, muscle=0.5, weight=0.72, tall=1.75, proportions=0.4, race=CAU,
        skin="middleage_caucasian_male", hair="short02", brows="eyebrow001", eyes="blue",
        clothes=["namuhekam_male_polo_shirt", "cortu_cargo_pants", "shoes01"], show={TOP: 0x41566B, BOTTOM: 0x7C705A, HAIR: 0x7A7068},
    ),
}
