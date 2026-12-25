/** The map of the lab: buildings, streets, what makes a sound, and the listener. North is up. */
import type { Manifest } from '../../shared/types';
import type { MoverList } from '../../src/audio/mover-list';
import type { Places } from '../../src/audio/places';
import type { Pose, Scenario } from './scenarios';

const VIEW = { x: 105, z: 5, width: 980 };
const FIXTURE = { fountain: '#1d7fbf', pool: '#1d7fbf', air: '#b98a2f', plant: '#b3471d' } as const;

export class CampusMap {
  private readonly ground: HTMLCanvasElement = document.createElement('canvas');
  private scale = 1;

  constructor(
    readonly canvas: HTMLCanvasElement,
    private readonly manifest: Manifest,
    private readonly places: Places,
  ) {
    new ResizeObserver(() => this.resize()).observe(canvas);
    this.resize();
  }

  private resize(): void {
    const ratio = Math.min(2, devicePixelRatio || 1);
    const { clientWidth, clientHeight } = this.canvas;
    for (const c of [this.canvas, this.ground]) {
      c.width = Math.max(1, Math.round(clientWidth * ratio));
      c.height = Math.max(1, Math.round(clientHeight * ratio));
    }
    this.scale = this.canvas.width / VIEW.width;
    this.paintGround();
  }

  private at(x: number, z: number): [number, number] {
    return [(x - VIEW.x) * this.scale + this.canvas.width / 2, (z - VIEW.z) * this.scale + this.canvas.height / 2];
  }

  /** World position of a pointer event. */
  pick(e: MouseEvent): [number, number] {
    const box = this.canvas.getBoundingClientRect();
    const k = this.canvas.width / box.width;
    return [((e.clientX - box.left) * k - this.canvas.width / 2) / this.scale + VIEW.x, ((e.clientY - box.top) * k - this.canvas.height / 2) / this.scale + VIEW.z];
  }

  private paintGround(): void {
    const c = this.ground.getContext('2d')!;
    const px = this.scale;
    c.clearRect(0, 0, this.ground.width, this.ground.height);
    c.fillStyle = 'rgba(92, 130, 84, 0.28)';
    const t = this.places.trees;
    for (let i = 0; i < t.length; i += 4) {
      const [x, y] = this.at(t[i]!, t[i + 2]!);
      c.beginPath();
      c.arc(x, y, 3 * px, 0, 7);
      c.fill();
    }
    c.lineCap = 'round';
    for (const s of this.places.streets) {
      if (s.flow < 20) continue;
      c.strokeStyle = s.flow > 200 ? '#c3c8cd' : '#d8dcdf';
      c.lineWidth = (s.flow > 200 ? 9 : 6) * px;
      c.beginPath();
      for (let i = 0; i < s.segments.length; i += 4) {
        c.moveTo(...this.at(s.segments[i]!, s.segments[i + 1]!));
        c.lineTo(...this.at(s.segments[i + 2]!, s.segments[i + 3]!));
      }
      c.stroke();
    }
    c.fillStyle = '#dcd6cc';
    c.strokeStyle = '#bdb5a8';
    c.lineWidth = Math.max(1, 0.6 * px);
    for (const b of this.manifest.buildings) {
      if (!b.campus) continue;
      for (const f of Array.isArray(b.footprint) ? b.footprint : [b.footprint]) {
        c.beginPath();
        for (const ring of [f.outer, ...(f.holes ?? [])]) {
          ring.forEach(([x, z], i) => (i ? c.lineTo(...this.at(x, z)) : c.moveTo(...this.at(x, z))));
          c.closePath();
        }
        c.fill('evenodd');
        c.stroke();
      }
    }
    for (const f of this.places.fixtures) {
      c.fillStyle = FIXTURE[f.kind];
      c.beginPath();
      c.arc(...this.at(f.x, f.z), (f.kind === 'air' ? 3 : 5) * Math.max(px, 0.9), 0, 7);
      c.fill();
    }
    c.fillStyle = '#5a646e';
    c.font = `${Math.round(13 * Math.max(1, px * 0.8))}px system-ui, sans-serif`;
    for (const [name, x, z] of [['4th St', -262, 30], ['San Fernando St', -110, -165], ['10th St', 480, -170], ['Tower Hall', -20, -6], ['Paseo', 118, -130], ['Library', -232, 4]] as const) c.fillText(name, ...this.at(x, z));
  }

  draw(pose: Pose | null, scenario: Scenario | null, movers: MoverList): void {
    const c = this.canvas.getContext('2d')!;
    const px = Math.max(this.scale, 0.9);
    c.clearRect(0, 0, this.canvas.width, this.canvas.height);
    c.drawImage(this.ground, 0, 0);
    if (scenario?.legs) {
      c.strokeStyle = '#1d5fa8';
      c.lineWidth = 2 * px;
      c.setLineDash([5 * px, 5 * px]);
      c.beginPath();
      c.moveTo(...this.at(...scenario.start));
      for (const leg of scenario.legs) if ('to' in leg) c.lineTo(...this.at(...leg.to));
      c.stroke();
      c.setLineDash([]);
    }
    c.fillStyle = '#7a2e8c';
    for (const m of movers.items.values()) {
      c.beginPath();
      c.arc(...this.at(m.x, m.z), (m.kind === 'footsteps' ? 3 : 5) * px, 0, 7);
      c.fill();
    }
    if (!pose) return;
    const [x, y] = this.at(pose.x, pose.z);
    c.save();
    c.translate(x, y);
    c.rotate(pose.yaw);
    c.fillStyle = 'rgba(29, 95, 168, 0.18)';
    c.beginPath();
    c.moveTo(0, 0);
    c.arc(0, 0, 34 * px, -Math.PI / 2 - 0.5, -Math.PI / 2 + 0.5);
    c.fill();
    c.fillStyle = '#1d5fa8';
    c.strokeStyle = '#fff';
    c.lineWidth = 2 * px;
    c.beginPath();
    c.arc(0, 0, 7 * px, 0, 7);
    c.fill();
    c.stroke();
    c.restore();
  }
}
