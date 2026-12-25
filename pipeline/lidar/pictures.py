"""Check pictures of the lidar products, written to .tmp/geodata/ (never shipped).

    python pipeline/run.py --lidar --pictures

Everything here is drawn from lidar and OpenStreetMap only.
"""
import math

import numpy as np
from PIL import Image, ImageDraw

from . import common
from .common import geom

ROOF_COLOURS = {"flat": (80, 160, 255), "gabled": (255, 80, 80), "hipped": (255, 170, 0), "complex": (200, 80, 255),
                "pyramidal": (255, 255, 0), "shed": (0, 220, 120), None: (255, 255, 255)}
TREE_COLOURS = {"palm_fan": (255, 0, 255), "palm_date": (255, 140, 0), "redwood": (0, 255, 255),
                "broadleaf_small": (150, 255, 150), "broadleaf_medium": (60, 230, 60), "broadleaf_large": (0, 170, 0)}
TREE_OTHER = (255, 255, 0)          # species from the city inventory


def hillshade(h, cell, az=315.0, alt=45.0, z_factor=1.0):
    gz, gx = np.gradient(h * z_factor, cell)
    slope = np.pi / 2 - np.arctan(np.hypot(gx, gz))
    aspect = np.arctan2(-gx, gz)
    a, al = math.radians(az), math.radians(alt)
    return np.clip(np.sin(al) * np.sin(slope) + np.cos(al) * np.cos(slope) * np.cos(a - aspect), 0, 1)


class Canvas:
    def __init__(self, grid, box, scale):
        self.grid, self.scale = grid, scale
        self.x0, self.z0, self.x1, self.z1 = box
        c = grid.cell
        self.ix0 = max(0, int((self.x0 - grid.min_x) / c)); self.ix1 = min(grid.width, int((self.x1 - grid.min_x) / c))
        self.iz0 = max(0, int((self.z0 - grid.min_z) / c)); self.iz1 = min(grid.depth, int((self.z1 - grid.min_z) / c))
        self.x0 = grid.min_x + self.ix0 * c
        self.z0 = grid.min_z + self.iz0 * c

    def crop(self, a):
        return a[self.iz0:self.iz1, self.ix0:self.ix1]

    def start(self, rgb):
        self.img = Image.fromarray(rgb.astype(np.uint8)).resize((rgb.shape[1] * self.scale, rgb.shape[0] * self.scale), Image.NEAREST)
        self.d = ImageDraw.Draw(self.img)
        return self

    def P(self, x, z):
        k = self.scale / self.grid.cell
        return ((x - self.x0) * k + self.scale / 2.0, (z - self.z0) * k + self.scale / 2.0)

    def visible(self, pts):
        return any(0 <= p[0] < self.img.width and 0 <= p[1] < self.img.height for p in pts)

    def ring(self, ring, colour, width=1):
        pts = [self.P(x, z) for x, z in ring]
        if self.visible(pts):
            self.d.line(pts + [pts[0]], fill=colour, width=width)

    def line(self, line, colour, width=1):
        pts = [self.P(x, z) for x, z in line]
        if self.visible(pts):
            self.d.line(pts, fill=colour, width=width)

    def fill(self, ring, colour):
        pts = [self.P(x, z) for x, z in ring]
        if self.visible(pts):
            self.d.polygon(pts, fill=colour)

    def circle(self, x, z, r_m, colour, width=1):
        px, pz = self.P(x, z)
        rr = max(1.5, r_m / self.grid.cell * self.scale)
        if -rr <= px < self.img.width + rr and -rr <= pz < self.img.height + rr:
            self.d.ellipse([px - rr, pz - rr, px + rr, pz + rr], outline=colour, width=width)

    def dot(self, x, z, colour, r=1):
        px, pz = self.P(x, z)
        if 0 <= px < self.img.width and 0 <= pz < self.img.height:
            self.d.ellipse([px - r, pz - r, px + r, pz + r], fill=colour)

    def save(self, name):
        common.SCRATCH.mkdir(parents=True, exist_ok=True)
        p = common.SCRATCH / name
        self.img.save(str(p))
        return p


def surface_rgb(sub, cell):
    hs = hillshade(sub, cell)
    hgt = np.clip(sub / 30.0, 0, 1)
    v = (0.25 + 0.75 * hs) * (0.55 + 0.45 * hgt) * 255
    return np.stack([v, v, v], axis=-1)


def roofs(name, grid, dsm, buildings, lidar_buildings, box, scale=2):
    """Lidar surface with footprints coloured by roof shape, ridge lines, roof levels and rooftop boxes."""
    cv = Canvas(grid, box, scale)
    cv.start(surface_rgb(cv.crop(dsm), grid.cell))
    for b in buildings:
        r = lidar_buildings.get(b["id"], {})
        shape = (r.get("roof") or {}).get("shape") if r.get("use") else None
        for p in b["polygons"]:
            cv.ring(p["outer"], ROOF_COLOURS[shape], 2)
        rf = r.get("roof") or {}
        if r.get("use") and "ridgeAzimuthDeg" in rf:
            cx, cz = geom.polygons_centroid(b["polygons"])
            a = math.radians(rf["ridgeAzimuthDeg"])
            cv.line([(cx - math.sin(a) * 4, cz + math.cos(a) * 4), (cx + math.sin(a) * 4, cz - math.cos(a) * 4)], (255, 255, 255), 2)
        for pt in (r.get("parts") or []) if r.get("use") else []:
            col = (0, 255, 255) if pt.get("equipment") else ((0, 255, 0) if "osmId" not in pt else (255, 0, 255))
            cv.ring(pt["polygon"]["outer"], col, 1)
    return cv.save(name)


def trees(name, grid, chm_s, buildings, tree_list, box, scale=2, campus=None, city=None):
    """Canopy height (green) with the detected trees as crown circles coloured by species."""
    cv = Canvas(grid, box, scale)
    sub = cv.crop(chm_s)
    g = np.clip(sub / 25.0, 0, 1)
    rgb = np.stack([20 + 40 * g, 30 + 150 * g, 20 + 40 * g], axis=-1)
    cv.start(rgb)
    for b in buildings:
        for p in b["polygons"]:
            cv.fill(p["outer"], (70, 70, 80))
    if campus is not None:
        cv.ring(campus["outer"], (255, 255, 255), 2)
    for t in tree_list:
        col = TREE_COLOURS.get(t["species"], TREE_OTHER)
        cv.circle(t["x"], t["z"], t["crownRadius"], col, 1)
        cv.dot(t["x"], t["z"], (255, 255, 255) if t["source"] == "lidar" else (255, 60, 60), 1)
    for c in city or []:
        if c["alive"]:
            cv.dot(c["x"], c["z"], (255, 60, 60), 1)
    return cv.save(name)


def density(name, grid, tree_list, areas, paths, buildings, campus, cell_m=10.0, scale=6):
    """Trees per 10 m cell over lawns (pale green), paths (grey), buildings (dark) and the campus outline."""
    W = int(math.ceil((grid.max_x - grid.min_x) / cell_m))
    H = int(math.ceil((grid.max_z - grid.min_z) / cell_m))
    cnt = np.zeros((H, W))
    for t in tree_list:
        ix = int((t["x"] - grid.min_x) / cell_m)
        iz = int((t["z"] - grid.min_z) / cell_m)
        if 0 <= ix < W and 0 <= iz < H:
            cnt[iz, ix] += 1
    img = Image.new("RGB", (W * scale, H * scale), (245, 245, 240))
    d = ImageDraw.Draw(img, "RGBA")

    def P(x, z):
        return ((x - grid.min_x) / cell_m * scale, (z - grid.min_z) / cell_m * scale)

    for a in areas:
        if a.get("line"):
            continue
        col = {"grass": (190, 230, 170, 255), "garden": (170, 220, 160, 255), "park": (190, 230, 170, 255),
               "pitch": (160, 210, 150, 255), "parking": (215, 215, 215, 255), "pedestrian": (235, 225, 205, 255)}.get(a["kind"])
        if col:
            d.polygon([P(x, z) for x, z in a["polygon"]["outer"]], fill=col)
    for p in paths:
        d.line([P(x, z) for x, z in p["points"]], fill=(150, 150, 150, 255), width=1)
    for b in buildings:
        for p in b["polygons"]:
            d.polygon([P(x, z) for x, z in p["outer"]], fill=(90, 90, 100, 255))
    for iz in range(H):
        for ix in range(W):
            n = cnt[iz, ix]
            if n:
                a = int(min(1.0, n / 4.0) * 170) + 50
                d.rectangle([ix * scale, iz * scale, (ix + 1) * scale - 1, (iz + 1) * scale - 1], fill=(0, 110, 0, a))
    d.line([P(x, z) for x, z in campus["outer"]] + [P(*campus["outer"][0])], fill=(220, 0, 0, 255), width=2)
    common.SCRATCH.mkdir(parents=True, exist_ok=True)
    p = common.SCRATCH / name
    img.save(str(p))
    return p


def terrain(name, grid, ground, buildings, scale=1):
    """Hillshaded ground (vertical scale x8) with elevation tint and footprints."""
    g = ground[::2, ::2].astype(np.float64)
    hs = hillshade(g, grid.cell * 2, z_factor=8.0)
    t = (g - g.min()) / max(float(g.max() - g.min()), 1e-6)
    rgb = np.stack([(60 + 170 * t) * (0.4 + 0.6 * hs), (120 + 90 * t) * (0.4 + 0.6 * hs), (90 + 40 * (1 - t)) * (0.4 + 0.6 * hs)], axis=-1)
    img = Image.fromarray(rgb.astype(np.uint8))
    d = ImageDraw.Draw(img)
    for b in buildings:
        for p in b["polygons"]:
            pts = [((x - grid.min_x) / (grid.cell * 2), (z - grid.min_z) / (grid.cell * 2)) for x, z in p["outer"]]
            d.line(pts + [pts[0]], fill=(30, 30, 30), width=1)
    common.SCRATCH.mkdir(parents=True, exist_ok=True)
    p = common.SCRATCH / name
    img.save(str(p))
    return p


def statue(name, grid, dsm, st, box_half=25.0, scale=12):
    """Close-up of the lidar surface around the Victory Salute position."""
    if not st.get("found"):
        return None
    cv = Canvas(grid, (st["x"] - box_half, st["z"] - box_half, st["x"] + box_half, st["z"] + box_half), scale)
    sub = cv.crop(dsm)
    v = np.clip(sub / 8.0, 0, 1) * 255
    cv.start(np.stack([v, v, v], axis=-1))
    cv.circle(st["x"], st["z"], 2.5, (255, 0, 0), 2)
    cv.circle(st["published"]["x"], st["published"]["z"], 1.0, (0, 160, 255), 2)
    return cv.save(name)


def render_all(grid, dsm, ground, buildings, lidar_buildings, tree_list, chm_s, st, campus, log=print):
    from .common import build, osm
    out = []
    out.append(roofs("lidar_roof_shapes_campus_core.png", grid, dsm, buildings, lidar_buildings, (-140, -220, 260, 120)))
    out.append(roofs("lidar_roof_shapes_houses_east.png", grid, dsm, buildings, lidar_buildings, (480, -330, 800, -80)))
    out.append(roofs("lidar_roof_shapes_campus_east.png", grid, dsm, buildings, lidar_buildings, (200, -150, 600, 200)))
    out.append(trees("lidar_trees_campus_core.png", grid, chm_s, buildings, tree_list, (-160, -240, 300, 140), campus=campus))
    out.append(trees("lidar_trees_whole_box.png", grid, chm_s, buildings, tree_list, (grid.min_x, grid.min_z, grid.max_x, grid.max_z), scale=1, campus=campus))
    areas = osm.load_areas()
    ways = osm.load_ways()
    msgs = []
    area_feats, _ = build.build_areas(areas, ways, {b["id"] for b in buildings}, msgs)
    out.append(density("lidar_tree_density_map.png", grid, tree_list, area_feats, build.build_paths(ways), buildings, campus))
    out.append(terrain("lidar_terrain_hillshade.png", grid, ground, buildings))
    out.append(statue("lidar_statue_closeup.png", grid, dsm, st))
    for p in out:
        if p:
            log("  picture: %s" % p)
