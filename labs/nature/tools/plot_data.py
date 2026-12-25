"""Debug plot of public/data around a point. Look-only helper for the nature track.

    python labs/nature/tools/plot_data.py <out.png> [cx cz radius] [--ids]
"""
import json, sys
from pathlib import Path
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.patches import Polygon as MP

ROOT = Path(__file__).resolve().parents[3]
D = ROOT / "public" / "data"
args = [a for a in sys.argv[1:] if not a.startswith("--")]
ids = "--ids" in sys.argv
out = args[0]
cx, cz, R = (float(args[1]), float(args[2]), float(args[3])) if len(args) >= 4 else (0.0, 0.0, 130.0)

def load(n):
    return json.loads((D / n).read_text(encoding="utf-8"))

def near(pts):
    return any(abs(x - cx) < R and abs(z - cz) < R for x, z in pts)

fig, ax = plt.subplots(figsize=(15, 15), dpi=100)
for b in load("manifest.json")["buildings"]:
    for poly in b["footprint"]:
        if near(poly["outer"]):
            ax.add_patch(MP(poly["outer"], closed=True, fc="#cdbfa8", ec="#554", lw=0.6))
col = {"grass": "#8fc98a", "park": "#8fc98a", "garden": "#c9e08a", "parking": "#bbbbbb", "pedestrian": "#f1d0e2",
       "outdoor_seating": "#e8d8b0", "fountain": "#7ab8e8", "pool": "#7ab8e8", "pitch": "#9ad0c0", "playground": "#e0c090"}
for a in load("areas.json"):
    pts = a["polygon"]["outer"]
    if not near(pts):
        continue
    if a.get("line"):
        ax.plot([p[0] for p in pts], [p[1] for p in pts], color="#070" if a["kind"] == "hedge" else "#a00", lw=1.2)
    elif a["kind"] in col:
        ax.add_patch(MP(pts, closed=True, fc=col[a["kind"]], ec="#363", lw=0.5, alpha=0.75))
        if ids:
            ax.text(sum(p[0] for p in pts) / len(pts), sum(p[1] for p in pts) / len(pts), a["id"][-4:] + " " + a["kind"], fontsize=6, color="#030")
wc = {"footway": "#c66", "cycleway": "#36c", "steps": "#f0f", "pedestrian": "#d4a", "service": "#777", "path": "#a63"}
for p in load("paths.json"):
    pts = p["points"]
    if not near(pts):
        continue
    t = p["tags"]
    ls = "--" if (t.get("tunnel") or t.get("indoor") or t.get("level") or p["kind"] in ("corridor", "elevator")) else "-"
    ax.plot([q[0] for q in pts], [q[1] for q in pts], color=wc.get(p["kind"], "#222"), lw=max(0.6, p["width"] * 0.35), ls=ls, alpha=0.55, solid_capstyle="butt")
    if ids:
        m = pts[len(pts) // 2]
        ax.text(m[0], m[1], "%s %s %.1f %s" % (p["id"][-4:], p["kind"][:4], p["width"], (p.get("surface") or "-")[:8]), fontsize=5, color="#600")
mk = {"bench": ("s", "#630"), "waste_basket": ("v", "#222"), "street_lamp": ("*", "#fa0"), "bike_rack": ("D", "#06c"),
      "table": ("P", "#940"), "fountain": ("o", "#0af")}
for q in load("points.json"):
    if q["kind"] in mk and abs(q["x"] - cx) < R and abs(q["z"] - cz) < R and q["tags"].get("indoor") != "yes" and "level" not in q["tags"]:
        ax.plot([q["x"]], [q["z"]], marker=mk[q["kind"]][0], color=mk[q["kind"]][1], ms=6)
for t in load("trees.json"):
    if abs(t["x"] - cx) < R and abs(t["z"] - cz) < R:
        ax.add_patch(plt.Circle((t["x"], t["z"]), t["crownRadius"], fc="none", ec="#083", lw=0.8))
ax.plot([0], [0], marker="+", color="r", ms=20)
ax.set_xlim(cx - R, cx + R); ax.set_ylim(cz + R, cz - R); ax.set_aspect("equal"); ax.grid(True, alpha=0.3)
ax.tick_params(labelsize=7)
fig.tight_layout(); fig.savefig(out)
print("wrote", out)
