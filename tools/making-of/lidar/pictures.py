"""The lidar picture set. All on the processor, at idle priority, so it never competes for the shared graphics card.

    making-of/.venv/Scripts/python.exe tools/making-of/lidar/pictures.py stills   wide and top views, three colorings, 4K
    making-of/.venv/Scripts/python.exe tools/making-of/lidar/pictures.py orbit    36 s around Tower Hall, 1080p video
    making-of/.venv/Scripts/python.exe tools/making-of/lidar/pictures.py web      a light 720p copy of that video and a poster for the page
    making-of/.venv/Scripts/python.exe tools/making-of/lidar/pictures.py spots    the "same spot" cameras of views.json
    add --preview for small, fast versions in .tmp/making-of/preview/

Run cloud.py first. Output goes to making-of/lidar/ and making-of/same-spot/.
"""
import ctypes
import json
import subprocess
import sys
import time
from pathlib import Path

import numpy as np

sys.dont_write_bytecode = True
sys.path.insert(0, str(Path(__file__).resolve().parent))
from looks import BACKGROUND, PICS, ROOT, Y0, caption, colors, load  # noqa: E402
from splat import Camera, hexlin, shade, splat  # noqa: E402

if sys.platform == "win32":  # let every building agent go first
    ctypes.windll.kernel32.SetPriorityClass(ctypes.windll.kernel32.GetCurrentProcess(), 0x40)

PREVIEW = "--preview" in sys.argv
BG = hexlin(BACKGROUND)
MODES = {"height": "colored by height above the ground", "class": "colored by what the laser hit", "strength": "colored by how strongly the light came back"}


def out(folder, name):
    d = ROOT / ".tmp" / "making-of" / "preview" if PREVIEW else PICS / folder
    d.mkdir(parents=True, exist_ok=True)
    return d / name


def aim(eye, target, fov, size):
    return Camera.look_at((eye[0], eye[1] + Y0, eye[2]), (target[0], target[1] + Y0, target[2]), fov=fov, size=size)


def stills():
    size = (1280, 720) if PREVIEW else (3840, 2160)
    sets = load()
    n = sum(len(s[0]) for s in sets)
    views = {
        # From the south-west corner, over 4th Street. The campus fills the frame, the city falls away.
        "wide": (aim((-330, 400, 655), (182, 0, -2), 33, size), f"Main campus, {n / 1e6:.0f} million laser points, flown in 2020"),
        # Straight down through a long lens, turned so the street grid sits square in the frame.
        "top": (Camera(178, 1650 + Y0, 12, -30.8, -90, fov=30, size=size), "Main campus from straight above. The black patches near the right are swimming pools: water swallows the laser"),
    }
    for name, (cam, title) in views.items():
        t = time.time()
        val, depth = splat(sets, cam, ss=2, radius_m=0.18)
        for mode, how in MODES.items():
            img = shade(val, depth, lambda v: colors(v, mode), BG)
            p = out("lidar", f"{name}_{mode}.png")
            caption(img, title, mode=mode, note=how).save(p, optimize=False)
            print(f"{p.relative_to(ROOT)}  {size[0]}x{size[1]}  ({time.time() - t:.0f} s)", flush=True)


TOWER = (-22.0, -4.0)  # the tower itself, from its highest lidar returns; the building's centroid is at 0, 0


def orbit():
    from PIL import Image
    W, H = (960, 540) if PREVIEW else (1920, 1080)
    fps, seconds = 30, 36
    sets = load(near=TOWER, radius=620)
    print(f"{sum(len(s[0]) for s in sets):,} points within reach of the camera", flush=True)
    names = list(MODES)
    part = seconds / len(names)
    overlays = {}
    for m in names:  # caption and legend, drawn once per coloring on transparent
        im = Image.new("RGBA", (W, H), (0, 0, 0, 0))
        overlays[m] = np.asarray(caption(im, "Tower Hall", mode=m, note=MODES[m])).astype(np.float32) / 255
    frames = range(0, fps * seconds, fps * 6) if PREVIEW else range(fps * seconds)
    p = out("lidar", "orbit_tower_hall.mp4")
    ff = None if PREVIEW else subprocess.Popen(
        ["ffmpeg", "-y", "-loglevel", "error", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{W}x{H}", "-r", str(fps), "-i", "-",
         "-c:v", "libx264", "-preset", "slow", "-crf", "19", "-pix_fmt", "yuv420p", "-movflags", "+faststart", str(p)], stdin=subprocess.PIPE)
    t0 = time.time()
    for i in frames:
        t = i / fps
        a = np.radians(200 + 360 * t / seconds)
        cam = aim((TOWER[0] + 125 * np.sin(a), 62, TOWER[1] - 125 * np.cos(a)), (TOWER[0] + 6, 9, TOWER[1] + 2), 46, (W, H))
        val, depth = splat(sets, cam, ss=2, radius_m=0.15, rmax=7.0)
        # Which coloring: one after the other, 1.6 s of cross-fade at each change, back to the first at the end.
        k = int(t // part)
        into = (t - k * part) / 1.6
        mix = 1.0 if into >= 1 else 0.5 - 0.5 * np.cos(np.pi * into)
        now, before = names[k], names[k - 1]

        def color(v):
            c = colors(v, now, surroundings=0.45)
            return c if mix >= 1 else c * mix + colors(v, before, surroundings=0.45) * (1 - mix)

        img = shade(val, depth, color, BG, fog=(320, 760)).astype(np.float32) / 255
        lay = overlays[now] if mix >= 1 else overlays[now] * mix + overlays[before] * (1 - mix)
        img = img * (1 - lay[..., 3:]) + lay[..., :3] * lay[..., 3:]
        img = (img * 255 + 0.5).astype(np.uint8)
        if ff:
            ff.stdin.write(img.tobytes())
            if i % 90 == 89:
                print(f"frame {i + 1}/{fps * seconds}  {(time.time() - t0) / (i + 1):.2f} s each", flush=True)
        else:
            Image.fromarray(img).save(out("lidar", f"orbit_{i:04d}.png"))
    if ff:
        ff.stdin.close()
        ff.wait()
        print(f"{p.relative_to(ROOT)}  {p.stat().st_size / 1e6:.0f} MB")


def web():
    """720p, a few percent of the size, with the caption drawn again on a darker foot so it reads over bright points."""
    from PIL import Image
    src, part = PICS / "lidar" / "orbit_tower_hall.mp4", 12
    tmp = ROOT / ".tmp" / "making-of" / "captions"
    tmp.mkdir(parents=True, exist_ok=True)
    args, graph, last = ["ffmpeg", "-y", "-loglevel", "error", "-i", str(src)], "[0:v]null[v0];", "[v0]"
    # height 0 to 12 s, class 12 to 24 s, strength 24 to 36 s and again for the first moment, because the video loops.
    shows = [("strength", 0, 0), ("height", 0, part), ("class", part, 2 * part), ("strength", 2 * part, None)]
    for i, (m, a, b) in enumerate(shows, 1):
        f = tmp / f"{m}.png"
        caption(Image.new("RGBA", (1920, 1080), (0, 0, 0, 0)), "Tower Hall", mode=m, note=MODES[m]).save(f)
        args += ["-loop", "1", "-framerate", "30", "-t", "36", "-i", str(f)]
        fades = ([f"fade=t=in:st={a}:d=1.6:alpha=1"] if i > 1 else []) + ([f"fade=t=out:st={b}:d=1.6:alpha=1"] if b is not None else [])
        graph += f"[{i}:v]format=rgba,{','.join(fades)}[c{i}];{last}[c{i}]overlay=shortest=1[v{i}];"
        last = f"[v{i}]"
    out_file = PICS / "web" / "orbit_tower_hall.mp4"
    out_file.parent.mkdir(parents=True, exist_ok=True)
    subprocess.run([*args, "-filter_complex", f"{graph}{last}scale=1280:-2:flags=area,format=yuv420p[out]", "-map", "[out]",
                    "-c:v", "libx264", "-preset", "slow", "-crf", "29", "-movflags", "+faststart", str(out_file)], check=True)
    # What the page shows until the video runs.
    subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-ss", "5", "-i", str(out_file), "-frames:v", "1", str(PICS / "lidar" / "orbit_poster.png")], check=True)
    print(f"{out_file.relative_to(ROOT)}  {out_file.stat().st_size / 1e6:.0f} MB")


def world_is_flat():
    p = ROOT / "public" / "data" / "terrain.json"
    return json.loads(p.read_text(encoding="utf-8")).get("source") != "lidar" if p.exists() else True


def spots():
    """The lidar slot of the "same spot" strips, from exactly the camera the game uses for the other slots."""
    views = json.loads((ROOT / "tools" / "making-of" / "views.json").read_text(encoding="utf-8"))
    flat = world_is_flat()
    size = (1280, 720) if PREVIEW else (1920, 1080)
    ground = np.load(ROOT / ".tmp" / "making-of" / "lidar" / "ground.npz")
    gx0, gz0 = ground["box"][:2]
    for s in views["sameSpot"]:
        cam = Camera(s["x"], s["height"], s["z"], s["yaw"], s["pitch"], fov=views["fov"], size=size)
        sets = load(near=(s["x"], s["z"]), radius=900)
        if flat:
            # The game still stands on a flat plane at height 0, so lay the points on that plane too.
            for xyz, _, _ in sets:
                ix, iz = (xyz[:, 0] - gx0).astype(np.int32), (xyz[:, 2] - gz0).astype(np.int32)
                xyz[:, 1] -= ground["ground"][iz, ix]
            sets = [(x, v, np.column_stack([c[:, :2], recount(x, c)])) for x, v, c in sets]
        else:
            cam.pos[1] += float(ground["ground"][int(s["z"] - gz0), int(s["x"] - gx0)])
        val, depth = splat(sets, cam, ss=2, radius_m=0.15, rmax=6.0)
        img = shade(val, depth, lambda v: colors(v, "height", surroundings=0.45), BG, fog=(450, 1100))
        p = out(f"same-spot/{s['id']}", "1_lidar.png")
        caption(img, None, mode="height").save(p)
        print(p.relative_to(ROOT), "flat ground" if flat else "real ground", flush=True)


def recount(xyz, cells):
    a, n = cells[:, 0].astype(int), cells[:, 1].astype(int)
    return np.array([[*xyz[i:i + k].min(0), *xyz[i:i + k].max(0)] for i, k in zip(a, n)])


if __name__ == "__main__":
    jobs = {"stills": stills, "orbit": orbit, "web": web, "spots": spots}
    asked = [a for a in sys.argv[1:] if a in jobs]
    if not asked:
        raise SystemExit(__doc__)
    for a in asked:
        jobs[a]()
