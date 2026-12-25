# Nav: where cars drive and people walk

Three data files in `public/data/nav/`, in the format of `shared/types.ts` (`RoadGraph`, `WalkGraph`, `DoorLink`).
Meters, +X east, -Z north, bearings 0 = north and 90 = east. No cars or people here, only the network they will use.

## Rebuild

```
python tools/nav/build.py            # offline, about 15 s, same input -> same bytes   (--notes lists everything left out)
python tools/nav/check.py            # about 5 s, fails on problems                    (--all prints every note)
npx vitest run labs/nav              # the loader
```

Set `PYTHONUTF8=1`. **Rerun both after a building model, a building spec, an interior or the manifest changes**: doors
come from there too. Also after `points.json` or `trees.json` changes: walking lines go around lamps, racks, meters,
benches, bins and trunks (0.6 m from their side, less where it is tight). `fetch.py --force` gets fresh map data (one Overpass query); read the check afterwards.

Never delete `door-ids.json`. It keeps each door's number the same from build to build, and interiors use those numbers.

## Read

`labs/nav/nav.ts` is a small loader without three.js: `nearestLane`, `nearestWalkway`, `walk(doorA, doorB)`. Import it
or copy from it. `/labs/nav/` draws everything: `?at=x,z&half=36`, `?phase=1`, `?hide=parking`, `?from=<door>&to=<door>`.

- **Lane**: `points` run down its middle in the direction of travel and end at the stop line. `left` and `right` are the
  neighbours going the same way. No `from` or `to` means the street goes on past the edge of the data, or into a garage.
- **Turn**: joins the end of one lane to the start of another. `phase` is when it has green, `crosses` the crosswalks it
  drives over. A left turn with the same phase as oncoming traffic has to give way.
- **Junction**: `signal` has `phases`, run in order and then again. `stops` are the lanes that stop (`stop`) or give way (`yield`).
- **Walkway piece**: both ways. Crossings name the `junction` and `phase` in which people walk; no phase means they just look.
- **Door**: on the outline, facing out. Its walk node has `door` set. Ids are `<building>:<n>`, from 1.
- **`guessed`** lists the fields the map does not say. Don't treat those as facts.

## Files

| File | Job |
|---|---|
| `fetch.py`, `fetch_ortho.py` | Raw map data; aerial photo for the comparison only |
| `osm.py`, `geo.py` | Reads the map; plain geometry |
| `section.py`, `roads.py` | Tags to a cross-section; streets to lanes, junctions and turns |
| `control.py`, `tracks.py`, `parking.py` | Signals, stop and yield; separate bike tracks; parked cars |
| `walk.py`, `doors.py` | Walkways, missing sidewalks, plazas; doors from map, models and photos |
| `around.py` | Bends the walking lines around what stands on them |
| `overrides.json` | Corrections checked by eye: `section` (shift, width, median, lanes), `closed`, `control`, `doors` |
| `compare.py`, `lidar_paint.py`, `junctions.json` | Lanes over the aerial photo and the lidar's road paint, for ten junctions |

To correct a street: `python tools/nav/compare.py <x> <z> <half> out.png lidar ltjwdp`, then add its way to
`overrides.json`, rebuild and look again. `lidar_paint.py` needs `.venv` and the lidar tiles.

## Known limits

- The map has no signal timing, few speeds and almost no lane widths, so those are typical San José values.
- Garages are walls with a way in; their ramps and levels are not here.
- `paths.json`, which the ground is painted from, is 2 to 6 m narrower than several real streets. Parked cars and a few
  lanes stand past the painted edge there. `check.py --all` lists them.
- Bus stops, bus lanes, no-turn-on-red signs and the height of a raised door have no place in the types yet.
