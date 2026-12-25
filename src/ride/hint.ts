/**
 * The two things the bike puts on the screen: one line that says which key, until it has been used, and on touch screens
 * a round button. Both go away with createRideSystem({ ui: false }) once the menus show `hud.prompt` instead.
 */
const STYLE = `
  .ride-line { position: fixed; left: 50%; bottom: max(27vh, calc(64px + env(safe-area-inset-bottom))); transform: translateX(-50%); z-index: 4; pointer-events: none; padding: 7px 14px; border-radius: 999px; background: rgba(14, 18, 24, 0.72); color: #f2f0ea; font: 15px/1.4 system-ui, -apple-system, "Segoe UI", Roboto, sans-serif; white-space: nowrap; transition: opacity 0.25s; }
  .ride-line kbd { display: inline-block; min-width: 1.5em; margin: 0 5px 0 0; padding: 0 5px; border-radius: 5px; background: rgba(255, 255, 255, 0.92); color: #14181d; font: 600 13px/1.6 ui-monospace, Consolas, monospace; text-align: center; box-sizing: border-box; }
  .ride-line span + span { margin-left: 16px; }
  .ride-touch { position: fixed; right: calc(22px + env(safe-area-inset-right)); bottom: calc(92px + env(safe-area-inset-bottom)); z-index: 4; width: 64px; height: 64px; padding: 0; border: 2px solid rgba(255, 255, 255, 0.45); border-radius: 50%; background: rgba(14, 18, 24, 0.5); color: #f2f0ea; touch-action: none; -webkit-tap-highlight-color: transparent; }
  .ride-touch svg { display: block; width: 38px; height: 38px; margin: auto; fill: none; stroke: currentColor; stroke-width: 1.7; stroke-linecap: round; stroke-linejoin: round; }
  .ride-touch[aria-pressed="true"] { background: rgba(242, 240, 234, 0.88); color: #14181d; }
`;
const BIKE = '<svg viewBox="0 0 24 24" aria-hidden="true"><circle cx="5.5" cy="16" r="3.8"/><circle cx="18.5" cy="16" r="3.8"/><path d="M5.5 16l3.6-6.6h6.6L11.4 16zM9.1 9.4L11.4 16M18.5 16L15 6.4h2.4M7.6 7.4h3"/></svg>';

type Line = readonly (readonly [key: string, text: string])[];
const ON_FOOT: Line = [['R', 'Get on the bike']];
const RIDING: Line = [['W', 'Pedal where you look'], ['', 'Let go to look around'], ['S', 'Brake'], ['R', 'Get off']];
/** How long the riding line stays, s, and how near the bike has to be for the first one, m. */
const STAY = 9;
const NEAR = 14;

export interface HintState {
  /** False while a menu is open. */
  playing: boolean;
  riding: boolean;
  /** Meters to the bike. */
  distance: number;
  touch: boolean;
}

export class RideHint {
  private readonly style = document.createElement('style');
  private readonly line = document.createElement('div');
  private readonly button = document.createElement('button');
  private shown = '';
  private used = false;
  private rode = 0;
  private note = { text: '', left: 0 };

  constructor(toggle: () => void) {
    this.style.textContent = STYLE;
    this.line.className = 'ride-line';
    this.line.setAttribute('role', 'status');
    this.line.style.opacity = '0';
    this.button.className = 'ride-touch';
    this.button.type = 'button';
    this.button.innerHTML = BIKE;
    this.button.hidden = true;
    this.button.addEventListener('pointerdown', (e) => {
      e.preventDefault();
      e.stopPropagation();
      toggle();
    });
    document.body.append(this.style, this.line, this.button);
  }

  /** Say something for a moment. */
  say(text: string, seconds = 1.8): void {
    this.note = { text, left: seconds };
  }

  update(dt: number, s: HintState): void {
    if (s.riding) {
      this.used = true;
      this.rode += dt;
    }
    this.note.left -= dt;
    let line: Line = [];
    if (!s.playing) line = [];
    else if (this.note.left > 0) line = [['', this.note.text]];
    else if (s.touch) line = [];
    else if (s.riding) line = this.rode < STAY ? RIDING : [];
    else if (!this.used && s.distance < NEAR) line = ON_FOOT;
    this.write(line);

    const button = s.playing && s.touch;
    if (this.button.hidden === button) this.button.hidden = !button;
    const pressed = String(s.riding);
    if (this.button.getAttribute('aria-pressed') !== pressed) {
      this.button.setAttribute('aria-pressed', pressed);
      this.button.setAttribute('aria-label', s.riding ? 'Get off the bike' : 'Get on the bike');
    }
  }

  private write(line: Line): void {
    const key = JSON.stringify(line);
    if (key === this.shown) return;
    this.shown = key;
    this.line.style.opacity = line.length ? '1' : '0';
    if (!line.length) return; // fades out with its text
    this.line.replaceChildren(
      ...line.map(([k, text]) => {
        const span = document.createElement('span');
        if (k) span.append(Object.assign(document.createElement('kbd'), { textContent: k }));
        span.append(text);
        return span;
      }),
    );
  }

  dispose(): void {
    this.style.remove();
    this.line.remove();
    this.button.remove();
  }
}
