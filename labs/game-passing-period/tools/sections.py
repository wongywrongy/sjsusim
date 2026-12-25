"""Real class sections for the game's schedules, from the public class schedule page.

    python -I labs/game-passing-period/tools/sections.py <saved page.html> labs/game-passing-period/sections.json

Page: https://www.sjsu.edu/classes/schedules/fall-2026.php (save it anywhere outside the repo's shipped folders).
Only four facts per class are kept: course, building code, room, and when it meets. The page also lists instructors:
that column is never read into anything.

Kept: in-person classes on the 75-minute grid (MW or TR; 9:00, 10:30, 12:00, 1:30, 3:00) in a room whose number is
three digits plus an optional letter, up to the fifth floor. At most six rooms per building and time, so the file
stays small. The same page gives the same bytes.
"""
import collections
import html
import json
import re
import sys

SOURCE = "https://www.sjsu.edu/classes/schedules/fall-2026.php"
CODES = set("ART BBC CCB CL DBH DH DMH ENG FO HB HGH IS ISB MD MH MUS SCI SH SPXC WSQ YUH".split())
TIMES = {"09:00AM-10:15AM": 540, "10:30AM-11:45AM": 630, "12:00PM-01:15PM": 720, "01:30PM-02:45PM": 810, "03:00PM-04:15PM": 900}
KEEP = 6

page, out = sys.argv[1:3]
text = open(page, encoding="utf-8", errors="replace").read()
found = {d: {t: collections.defaultdict(dict) for t in TIMES.values()} for d in ("MW", "TR")}
for row in re.findall(r"<tr[^>]*>(.*?)</tr>", text, re.S):
    cells = re.findall(r"<td[^>]*>(.*?)</td>", row, re.S)
    if len(cells) != 14:
        continue
    clean = lambda i: re.sub(r"\s+", " ", html.unescape(re.sub(r"<[^>]+>", " ", cells[i]))).strip()
    if clean(2) != "In Person" or clean(7) not in found:
        continue
    start = TIMES.get(clean(8).replace(" ", ""))
    place = re.fullmatch(r"([A-Z]+)(\d{3}[A-Z]?)", clean(10).replace(" ", ""))
    course = re.match(r"([A-Z][A-Z ]*? ?\d+[A-Z]*)(?= \(|$)", clean(0))
    if start is None or not place or not course:
        continue
    code, room = place.groups()
    if code not in CODES or room[0] > "5":
        continue
    # One course per room, so a building's six entries are six different doors to look for.
    rooms = found[clean(7)][start][code]
    rooms[room] = min(course.group(1), rooms.get(room, "~"))

result = {"source": SOURCE}
total = 0
for days, slots in found.items():
    result[days] = {}
    for start, codes in slots.items():
        picked = {}
        for code in sorted(codes):
            rooms = sorted(codes[code].items())
            # Spread over the building instead of taking the lowest six numbers.
            step = max(1, len(rooms) / KEEP)
            picked[code] = [f"{c}|{r}" for r, c in (rooms[int(i * step)] for i in range(min(KEEP, len(rooms))))]
            total += len(picked[code])
        result[days][str(start)] = picked
with open(out, "w", encoding="utf-8", newline="\n") as f:
    # One line per building and time: readable, and a change shows up as a small diff.
    f.write("{\n" + f'  "source": {json.dumps(SOURCE)}')
    for days in ("MW", "TR"):
        f.write(f',\n  "{days}": {{')
        for i, (start, codes) in enumerate(result[days].items()):
            f.write(("," if i else "") + f'\n    "{start}": {{')
            f.write(",".join(f'\n      {json.dumps(c)}: {json.dumps(v)}' for c, v in codes.items()) + "\n    }")
        f.write("\n  }")
    f.write("\n}\n")
print(total, "classes;", ", ".join(f"{d} {int(t) // 60}:{int(t) % 60:02d} {len(result[d][t])} buildings" for d in ("MW", "TR") for t in result[d]))
