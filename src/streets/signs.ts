/** One picture for everything with letters or symbols on it: street names, STOP, a bus, the hand and the walking person. */
import { CanvasTexture, LinearFilter, LinearMipmapLinearFilter, SRGBColorSpace } from 'three';

const SIZE = 1024;
const ROW = 64;
/** Rows of names come first; the symbols take the last 192 pixels. */
const SYMBOLS = SIZE - 192;

export interface Cell {
  u0: number;
  v0: number;
  u1: number;
  v1: number;
  /** Width over height. */
  aspect: number;
}

export interface SignAtlas {
  texture: CanvasTexture;
  names: Map<string, Cell>;
  stop: Cell;
  bus: Cell;
  closed: Cell;
  /** Plain metal, for backs. */
  blank: Cell;
  /** The person is one cell to the right of the hand. */
  hand: Cell;
}

const cell = (x: number, y: number, w: number, h: number): Cell => ({ u0: x / SIZE, v0: 1 - (y + h) / SIZE, u1: (x + w) / SIZE, v1: 1 - y / SIZE, aspect: w / h });

export function createSignAtlas(texts: string[]): SignAtlas {
  const canvas = document.createElement('canvas');
  canvas.width = canvas.height = SIZE;
  const g = canvas.getContext('2d')!;
  const face = 'Arial, "Helvetica Neue", Helvetica, sans-serif';
  g.textAlign = 'center';
  g.textBaseline = 'middle';

  const names = new Map<string, Cell>();
  const places = Math.floor(SYMBOLS / ROW) * 2;
  [...new Set(texts)].sort().slice(0, places).forEach((t, i) => {
    const x = (i % 2) * (SIZE / 2);
    const y = Math.floor(i / 2) * ROW;
    g.font = `600 42px ${face}`;
    const w = Math.min(SIZE / 2 - 4, Math.ceil(g.measureText(t).width) + 36);
    g.fillStyle = '#0b5a3c';
    g.fillRect(x, y, w + 4, ROW);
    g.strokeStyle = '#e8ece6';
    g.lineWidth = 2.5;
    g.strokeRect(x + 4, y + 4, w - 8, ROW - 8);
    g.fillStyle = '#f2f4ee';
    g.fillText(t, x + w / 2, y + ROW / 2 + 2, w - 24);
    names.set(t, cell(x, y, w, ROW));
  });

  // stop sign: the octagon is cut by the geometry, so the cell may be plain red to its corners
  g.fillStyle = '#a3161c';
  g.fillRect(0, SYMBOLS, 192, 192);
  g.strokeStyle = g.fillStyle = '#f0efea';
  g.lineWidth = 5;
  g.beginPath();
  for (let k = 0; k < 8; k++) {
    const a = Math.PI / 8 + (k * Math.PI) / 4;
    const r = 89 / Math.cos(Math.PI / 8);
    g.lineTo(96 + Math.cos(a) * r, SYMBOLS + 96 + Math.sin(a) * r);
  }
  g.closePath();
  g.stroke();
  g.font = `700 68px ${face}`;
  g.fillText('STOP', 96, SYMBOLS + 100, 158);

  // bus stop: a white bus seen from the front, on blue
  const bx = 192;
  g.fillStyle = '#1d4f8c';
  g.fillRect(bx, SYMBOLS, 134, 192);
  g.fillStyle = '#eef0ec';
  g.fillRect(bx + 34, SYMBOLS + 34, 66, 78);
  g.fillRect(bx + 40, SYMBOLS + 110, 12, 14);
  g.fillRect(bx + 82, SYMBOLS + 110, 12, 14);
  g.fillStyle = '#1d4f8c';
  g.fillRect(bx + 41, SYMBOLS + 48, 52, 32);
  g.fillRect(bx + 41, SYMBOLS + 94, 10, 7);
  g.fillRect(bx + 83, SYMBOLS + 94, 10, 7);
  g.fillStyle = '#eef0ec';
  g.font = `700 34px ${face}`;
  g.fillText('BUS', bx + 67, SYMBOLS + 156);

  // walk signal: white shapes on black, tinted and lit by the material
  const hand = 384;
  g.fillStyle = '#000';
  g.fillRect(hand, SYMBOLS, 256, 128);
  g.fillStyle = g.strokeStyle = '#fff';
  g.lineCap = 'round';
  g.lineWidth = 11;
  const line = (x: number, points: number[][]): void => {
    g.beginPath();
    for (const [px, py] of points) g.lineTo(x + px!, SYMBOLS + py!);
    g.stroke();
  };
  for (const [x, top] of [[46, 34], [60, 24], [74, 26], [88, 38]] as const) line(hand, [[x, top], [x, 72]]);
  line(hand, [[30, 66], [46, 88]]);
  g.beginPath();
  g.roundRect(hand + 40, SYMBOLS + 62, 54, 44, 14);
  g.fill();
  const walk = hand + 128;
  g.beginPath();
  g.arc(walk + 68, SYMBOLS + 24, 10, 0, Math.PI * 2);
  g.fill();
  line(walk, [[64, 44], [58, 74]]);
  line(walk, [[58, 74], [76, 90], [82, 112]]);
  line(walk, [[58, 74], [48, 94], [34, 110]]);
  line(walk, [[64, 46], [82, 60], [94, 62]]);
  line(walk, [[62, 46], [44, 56], [38, 72]]);

  // roadworks: black on white, two lines
  const rx = 644;
  g.fillStyle = '#9b9e9f';
  g.fillRect(rx - 4, SYMBOLS, 384, 192);
  g.fillStyle = '#e9e9e4';
  g.fillRect(rx, SYMBOLS + 2, 340, 170);
  g.strokeStyle = g.fillStyle = '#121212';
  g.lineWidth = 5;
  g.strokeRect(rx + 8, SYMBOLS + 10, 324, 154);
  g.font = `700 62px ${face}`;
  g.fillText('ROAD', rx + 170, SYMBOLS + 53, 290);
  g.fillText('CLOSED', rx + 170, SYMBOLS + 121, 290);

  const texture = new CanvasTexture(canvas);
  texture.colorSpace = SRGBColorSpace;
  texture.minFilter = LinearMipmapLinearFilter;
  texture.magFilter = LinearFilter;
  texture.anisotropy = 4;
  return { texture, names, stop: cell(2, SYMBOLS + 2, 188, 188), bus: cell(bx + 2, SYMBOLS + 2, 130, 188), hand: cell(hand, SYMBOLS, 128, 128), closed: cell(rx, SYMBOLS + 2, 340, 170), blank: cell(rx + 346, SYMBOLS + 10, 20, 10) };
}
