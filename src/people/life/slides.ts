/**
 * What is on the wall of a class: one slide at a time in the room nearest to the camera, drawn on a small canvas. One
 * draw, and none without a class near. Which slide it is depends on the time only.
 */
import { CanvasTexture, LinearFilter, Mesh, MeshBasicMaterial, PlaneGeometry, SRGBColorSpace } from 'three';
import type { ClassFile, Lessons } from './lesson';

const WIDE = 640, HIGH = 360;
/** Metres on the wall, seconds a slide stays, metres it can be seen from. */
const SIZE = [1.98, 1.114] as const;
const EACH = 420;
const FAR = 24;
const PAPER = ['#f7f4ec', '#eef3f6', '#f4eef0', '#eef4ea'];
const INK = ['#7a2f2a', '#234a6b', '#5a3a6e', '#2f5a3c'];

export class Slides {
  readonly mesh: Mesh<PlaneGeometry, MeshBasicMaterial>;
  private readonly canvas = document.createElement('canvas');
  private shown = '';

  constructor(private readonly file: ClassFile) {
    this.canvas.width = WIDE;
    this.canvas.height = HIGH;
    const map = new CanvasTexture(this.canvas);
    map.colorSpace = SRGBColorSpace;
    map.minFilter = LinearFilter;
    map.generateMipmaps = false;
    this.mesh = new Mesh(new PlaneGeometry(...SIZE), new MeshBasicMaterial({ map, toneMapped: true }));
    this.mesh.name = 'people:slide';
    this.mesh.visible = false;
  }

  /** `building`: the one whose rooms can be seen. */
  update(plays: readonly { play: Lessons; now: number }[], building: string | null, eye: { x: number; y: number; z: number }): void {
    let near = FAR, at: { play: Lessons; room: number; no: number; subject: number } | null = null;
    for (const { play, now } of plays) {
      if (play.stage.building !== building) continue;
      play.rooms.forEach((r, room) => {
        const l = play.now(room, now);
        if (!l) return;
        const [x, z] = play.space.frame.point(r.screen.u, r.screen.v);
        const d = Math.hypot(x - eye.x, z - eye.z);
        if (d < near) [near, at] = [d, { play, room, no: Math.floor((now - l.start) / EACH) % this.file.subjects[l.subject]!.slides.length, subject: l.subject }];
      });
    }
    this.mesh.visible = at !== null;
    if (!at) return;
    const { play, room, no, subject } = at as { play: Lessons; room: number; no: number; subject: number };
    const key = `${play.entry.building} ${room} ${subject} ${no}`;
    if (key === this.shown) return;
    this.shown = key;
    const s = play.rooms[room]!.screen, { frame } = play.space;
    const [x, z] = frame.point(s.u, s.v);
    this.mesh.position.set(x, s.h, z);
    this.mesh.rotation.y = Math.PI - (frame.bearing(s.yaw) * Math.PI) / 180;
    this.draw(subject, no);
  }

  private draw(subject: number, no: number): void {
    const c = this.canvas.getContext('2d')!, { name, slides } = this.file.subjects[subject]!;
    const [title, ...lines] = slides[no]!;
    const ink = INK[subject % INK.length]!;
    c.fillStyle = PAPER[subject % PAPER.length]!;
    c.fillRect(0, 0, WIDE, HIGH);
    c.fillStyle = ink;
    c.fillRect(0, 0, 16, HIGH);
    c.textBaseline = 'alphabetic';
    const fit = (text: string, weight: number, size: number) => {
      do c.font = `${weight} ${size}px Barlow, "Segoe UI", sans-serif`;
      while (c.measureText(text).width > WIDE - 100 && (size -= 2) > 12);
    };
    fit(title!, 700, 50);
    c.fillText(title!, 48, 82);
    c.fillRect(48, 100, 120, 4);
    c.fillStyle = '#24272b';
    lines.forEach((l, i) => {
      fit(l, 500, 34);
      c.fillText(l, 66, 158 + i * 50);
      c.fillRect(48, 146 + i * 50, 7, 7);
    });
    c.fillStyle = '#7b7f84';
    c.font = '500 17px Barlow, "Segoe UI", sans-serif';
    c.fillText(name, 48, HIGH - 22);
    c.fillText(`${no + 1} / 84`, WIDE - 82, HIGH - 22);
    this.mesh.material.map!.needsUpdate = true;
  }

  dispose(): void {
    this.mesh.removeFromParent();
    this.mesh.geometry.dispose();
    this.mesh.material.map!.dispose();
    this.mesh.material.dispose();
  }
}
