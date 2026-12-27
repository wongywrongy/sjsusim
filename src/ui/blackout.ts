/**
 * Lights out for a moment: a dark screen with birds going round, a line of text, and a flyer that stays a little longer.
 * It only shows what it is told each frame, so it can never be left on: nothing asked for is nothing shown. Takes no
 * clicks and no keys.
 */
export interface Blackout {
  /** 0 to 1. */
  dark: number;
  /** Eyelids: 1 shut, 0 open. */
  lids: number;
  birds: boolean;
  text: string | null;
  flyer: readonly [title: string, small: string] | null;
}

const CSS = `
#blackout{position:fixed;inset:0;pointer-events:none;z-index:40;font-family:Barlow,"Segoe UI",sans-serif;color:#f4f1ea;overflow:hidden}
#blackout[hidden]{display:none}
#blackout .night{position:absolute;inset:0;background:#050506}
#blackout .lid{position:absolute;left:-10%;right:-10%;height:56%;background:#050506;border-radius:0 0 50% 50%/0 0 18% 18%}
#blackout .lid.low{bottom:0;border-radius:50% 50% 0 0/18% 18% 0 0}
#blackout .birds{position:absolute;left:50%;top:42%;width:0;height:0}
#blackout .birds i{position:absolute;width:44px;height:30px;margin:-15px -22px;animation:blackout-round 2.1s linear infinite}
#blackout .birds svg{width:44px;height:30px;display:block}
#blackout p{position:absolute;left:8%;right:8%;top:58%;margin:0;text-align:center;font-size:clamp(20px,3vw,34px);font-weight:600}
#blackout .flyer{position:absolute;left:50%;bottom:9%;width:min(330px,78vw);padding:20px 22px 18px;transform:translateX(-50%) rotate(-2.5deg);background:#f3e27a;color:#1c1b17;text-align:center;box-shadow:0 14px 40px rgba(0,0,0,.45)}
#blackout .flyer b{display:block;font-size:27px;line-height:1.08;font-weight:800}
#blackout .flyer span{display:block;margin-top:8px;font-size:16px;line-height:1.3}
@keyframes blackout-round{0%{transform:translate(120px,0) scale(1)}25%{transform:translate(0,34px) scale(1.18)}50%{transform:translate(-120px,0) scale(1)}75%{transform:translate(0,-34px) scale(.8)}100%{transform:translate(120px,0) scale(1)}}
@media (prefers-reduced-motion:reduce){#blackout .birds i{animation-play-state:paused}}
`;
const BIRD = '<svg viewBox="0 0 44 30"><path d="M6 17c4-9 15-12 23-7l9 2-7 3c-2 8-14 12-21 6l-7 3z" fill="#f2c94c"/><path d="M16 15c2-9 9-11 13-13-1 7-3 12-9 15z" fill="#d9a92f"/><circle cx="29" cy="11.5" r="1.6" fill="#1c1b17"/></svg>';

export class BlackoutView {
  private el: HTMLElement | null = null;
  private night!: HTMLElement;
  private lids!: HTMLElement[];
  private birds!: HTMLElement;
  private line!: HTMLElement;
  private flyer!: HTMLElement;
  private key = '';

  private make(): HTMLElement {
    const el = document.createElement('div');
    el.id = 'blackout';
    el.innerHTML = `<style>${CSS}</style><div class="night"></div><div class="lid"></div><div class="lid low"></div><div class="birds" aria-hidden="true">${[0, 1, 2, 3].map((i) => `<i style="animation-delay:${-i * 0.525}s">${BIRD}</i>`).join('')}</div><p role="status"></p><div class="flyer" role="status"><b></b><span></span></div>`;
    document.body.append(el);
    this.night = el.querySelector('.night')!;
    this.lids = [...el.querySelectorAll<HTMLElement>('.lid')];
    this.birds = el.querySelector('.birds')!;
    this.line = el.querySelector('p')!;
    this.flyer = el.querySelector('.flyer')!;
    return el;
  }

  /** What to show now, or nothing. */
  show(b: Blackout | null): void {
    if (!b) {
      if (this.el && !this.el.hidden) this.el.hidden = true;
      this.key = '';
      return;
    }
    const el = (this.el ??= this.make());
    el.hidden = false;
    this.night.style.opacity = String(b.dark);
    this.lids[0]!.style.transform = `translateY(${-100 * (1 - b.lids)}%)`;
    this.lids[1]!.style.transform = `translateY(${100 * (1 - b.lids)}%)`;
    const key = JSON.stringify([b.birds, b.text, b.flyer]);
    if (key === this.key) return;
    this.key = key;
    this.birds.hidden = !b.birds;
    this.line.textContent = b.text ?? '';
    this.flyer.hidden = !b.flyer;
    this.flyer.querySelector('b')!.textContent = b.flyer?.[0] ?? '';
    this.flyer.querySelector('span')!.textContent = b.flyer?.[1] ?? '';
  }

  dispose(): void {
    this.el?.remove();
    this.el = null;
  }
}
