/** Eyelids at an age in seconds: shut for a moment every three to six seconds, now and then twice. Same for everybody who asks. */
export function blinkAt(age: number, who = 0): number {
  const k = Math.floor((age + who * 1.7) / 4.3);
  const h = Math.abs(Math.sin((k + who * 13.1) * 127.1) * 43758.5453) % 1;
  const t = age + who * 1.7 - k * 4.3 - 0.4 - h * 3;
  const one = (x: number) => (x < 0 || x > 0.2 ? 0 : x < 0.07 ? x / 0.07 : x < 0.1 ? 1 : (0.2 - x) / 0.1);
  return Math.max(one(t), h > 0.75 ? one(t - 0.32) : 0);
}
