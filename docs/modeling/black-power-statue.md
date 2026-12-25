# Victory Salute (the Olympic Black Power Statue): modeling note

Rigo 23, unveiled 17 October 2005, commissioned by the Associated Students. It honours SJSU alumni Tommie Smith and John Carlos and their protest on the medal stand at the 1968 Mexico City Olympics. Treat it as a monument: accurate, calm, never a prop. Not in OSM: it needs a manifest entry of its own.
Marks: **[seen]** in a photo, **[text]** from a source that was opened, **[est]** my estimate, **[lidar]** measured on the 2020 lidar grid (`data/derived/dsm_height.npy`; the geodata track's record of the statue is `data/derived/statue.json`).
**Changed after the lidar arrived:** position, facing (about 12° true, not 330°), a smaller podium, and the heights. If you built from the first version of this note, re-read "Place and facing", "The podium" and the height line.

## Recognizable at a glance
1. Two figures more than twice life size, heads bowed, one black-gloved fist each raised straight to the sky.
2. A pale concrete Olympic podium numbered 2, 1, 3. The 2 step is empty.
3. Their track suits are a mosaic of deep blue glazed tile with red and white stripes; faces, hands and feet are dark bronze-coloured.

## Place and facing
- On the lawn bounded by Tower Hall (west), Clark Hall (north), Central Classroom Building (east) and Dwight Bentel Hall (south): OSM lawn `w299587962`.
- Position: **centre of the podium at east 61.7, north 27.5** [lidar; Wikipedia's coordinates land 1 m away].
- **The podium's long axis bears about 12° true** (north, a little east) [lidar: the two figures stand 2.2 m apart on a line bearing 14°, the centres of the three steps give 11°; good to about 8°]. From south to north along it: step 3 (its south edge at north 25.2), step 1, step 2 (its north edge at north 31.2).
- **The figures face along that axis toward the empty step 2: true bearing about 12°, toward Clark Hall's south front** (its doors are 47 m away at bearing 359°). [seen: in the side view `MTU0MjE1...-5eecb0.jpg` both men face the 2 end; both rear views have the "Robert D. Clark Hall" entrance beyond the figures; front views have Dwight Bentel Hall behind them.] An earlier version of this note said 330°: that was wrong by about 40°.
- Figure positions [lidar, highest return]: Smith at east 62.0, north 28.7; Carlos at east 61.5, north 26.5.
- Flat mown lawn. A flush ring of rust-red edging about 8 m across circles the podium [seen in `X28uanBn-6a2296.jpg`; size est from the lidar heights of the figures in the same photo]. Large trees stand behind and to the sides, none inside the ring.

## The podium [overall size and step heights from lidar, good to about 0.3 m in plan and 0.1 m in height; proportions from the side view]
- Thin base slab about 6.6 x 2.4 m, 0.13 m thick, lying on the grass.
- Three cast concrete blocks in a row, 6.0 m long together and about 2.0 m deep. Seen from the long west side with the figures facing left: **2** on the left (1.8 m long, top 0.55 m above the lawn), **1** in the middle (2.45 m long, top 1.2 m above the lawn, sides leaning out slightly toward the top), **3** on the right (same as 2). [lidar step tops: 0.4 to 0.6 m and 1.1 to 1.2 m]
- The first version of this note gave a 7.9 m podium with steps 0.76 and 1.48 m high. That was scaled from the published 6.7 m height and is about a quarter too big.
- Black numerals on both long faces of each block. Under the 1, on both long faces, the five Olympic rings in inlaid colour: blue, black, red above, yellow, green below.
- Concrete is weathered: pale grey with dark rain streaks and patches. Use `#a9a7a1`, darker in the streaks.

## The figures [seen]
- **Tommie Smith, gold, on step 1**, about 0.4 m forward of its centre (toward step 2). Stands straight, feet together, head bowed. Right arm straight up, fist in a black glove. Left arm at his side holding a flat box whose face shows an olive branch on white tile. Jacket zipped; bib **307** on chest and back; medal on a green ribbon; trousers rolled above black socks, no shoes. One running shoe stands on the step behind his heels.
- **John Carlos, bronze, on step 3, directly behind Smith** (both face the same way, along the podium). Head bowed. Left arm raised, slightly bent, fist in a black glove. Right hand behind his back. Jacket open; a necklace of beads (red, yellow, green) over his chest with the medal; bib **259** on chest and back; black socks, no shoes. His shoes lie on the step by his feet.
- Both wear the round white "Olympic Project for Human Rights" badge on the chest, and "USA" in red block letters edged white.
- **Heights above the lawn:** top of Smith's bowed head 5.0 m, top of Carlos's 4.4 m [lidar]. Each figure is therefore about 3.85 m from the soles to the top of the bowed head, about 2.1 times life size. The raised fists are too thin for the lidar; from photo proportions (fist top is 1.24 times the head height above the step for Smith, 1.16 for Carlos, measured on the distant view `X28uanBn-6a2296.jpg`) **Smith's fist tops out at about 6.0 m and Carlos's at about 5.0 m** [est].
- Published heights are 22 ft (6.7 m, Wikipedia) and 23 ft (KQED). Lidar plus photos give 6.0 to 6.2 m. Build to the lidar head heights; do not stretch the figures to reach 6.7 m.
- The bodies came from 3D scans of both men [text], so keep real athletic proportions, not stylised ones.

## Materials and colours
| Part | Finish | Seen | Use |
|---|---|---|---|
| Track suits | glazed ceramic tile cut in irregular five- and six-sided pieces, pale grout lines, glossy | `#162a4a`-`#5155ac` | `#22346a`, vary per tile |
| Stripes at cuffs, waist, trouser seam | white tile with a red centre band | `#efe1c6`, `#ca2305` | same |
| Faces, hands, feet, socks, gloves, shoes | dark, matte, hand-modelled surface that reads as bronze | `#43464f`-`#503a3a` | `#3f3b3a`, gloves and socks near black |
| Bibs, badge, box | white tile, black numerals | [seen] | `#ece6d6` |
| Medals | dull gold disc | `#bca277` | same |
| Podium | cast concrete | `#8e8e8e`-`#969590` overcast, near white in sun | `#a9a7a1` |

Stated material: fiberglass over steel, covered in ceramic tile, on a concrete base [text: Wikipedia; SJSU says "fiberglass and mosaic"].

## The empty step and the plaques
- **Why step 2 is empty [text]:** silver medallist Peter Norman of Australia stood there in 1968 wearing the same human-rights badge. SJSU's page says the place is left open so a visitor can stand beside the two men and commit to act. Wikipedia adds that Norman asked to be left out for that reason.
- On top of step 2: a panel of white tiles with dark blue capitals, **"FELLOW ATHLETE AUSTRALIAN PETER NORMAN STOOD HERE IN SOLIDARITY / TAKE A STAND"** [seen `PeterNormanPlaque-6889b4.jpg`].
- In the lawn about 7 m north of the podium centre, in front of the figures and outside the ring [est from `X28uanBn-6a2296.jpg`; too small to find in the lidar]: a round bronze plaque about 0.7 m across, tilted, on a short concrete drum and square pad [seen, sizes est]. Laurel border. Text: **"At the México City 1968 Olympic Games, San José State University Student-Athletes Tommie Smith and John Carlos Stood for Justice, Dignity, Equality and Peace. Hereby the University and Associated Students Commemorate Their Legacy. October 16, 2005"** [seen `VictorySalutePlaque-192d7c.jpg`].

## For the lead
The real monument invites people onto the empty step. The brief says not climbable. Suggested: solid collision on everything, no interaction on the figures, and let the lead decide whether the player may stand on step 2. Model the plaque texts as plain lettering; there is no logo on the monument except the Olympic rings.

## Unknown or contradictory
- Height: 22 ft, 23 ft and "seven metres" in different sources; lidar and photos give about 6.0 to 6.2 m to the top of Smith's fist.
- Facing is good to about 8° and the plaque position to about 3 m. One photo from the owner along the podium axis fixes both.
- Podium depth (2.0 m) is the weakest size: the lidar cells are 0.5 m.
- The back of the figures above the waist is only seen small.

## Sources (`refs/black-power-statue/`)
`hr-olympic-black-power-0821e3.jpg` (front left, 2022, sharp), `MTU0MjE1LmpwZw-5eecb0.jpg` (square front), `N19rLmpwZw-2855f3.jpg` and `X2IuanBn-e88f24.jpg` (rear, Clark Hall beyond), `X28uanBn-6a2296.jpg` (front, ring and plaque), `X24uanBn-61116d.jpg` (tile, badge, bib, box, shoe close-ups), `MTU0MTIyLmpwZw-4299e0.jpg` (rings, feet), `NDcyNzc2MC5qcGc-97ff0a.jpg` (faces), plaque photos.
- [read] https://www.sjsu.edu/ha-public-art-tour/public-art/black-power.php
- [read] https://en.wikipedia.org/wiki/Victory_Salute_(statue)
- [read] https://www.kqed.org/news/11699649/50-years-on-the-olympic-power-salute-of-1968-gets-its-due-respect
- [found] https://www.atlasobscura.com/places/olympic-black-power-statue (photos fetched; text page refused)
