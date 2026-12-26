/**
 * People: the player's own body, first and third person, and the people on campus.
 *
 *   createPeopleSystem({ ride, interiors })     in src/app/systems.ts, right after the ride, `background: true`
 *
 * It has to run after the ride (it reads the drawn bike, and places the camera in the view from behind) and before
 * everything that looks at the camera.
 */
import type { GameSystem } from '../../shared/types';
import type { AppContext } from '../app/context';
import type { InteriorSystem } from '../interiors';
import type { RideSystem } from '../ride';
import { loadMotions, loadPerson } from './assets';
import { CampusPeople } from './crowd';
import type { Tints } from './material';
import { type Around, PlayerBody } from './player';

export interface PeopleOptions {
  /** The running ride and the running interiors, or whatever stands in for them. Asked every frame. */
  ride?: () => GameSystem | null;
  interiors?: () => GameSystem | null;
}

export interface PeopleSystem extends GameSystem {
  /** True once the player's body is drawn and casts its own shadow. */
  readonly ownsPlayerBody: boolean;
  /** The player's body, for labs and tests. */
  readonly player: PlayerBody | null;
  /** Everybody else, once they are there. */
  readonly campus: CampusPeople | null;
}

/** The player of this screen, until there is a way to choose. */
const ME = { look: 'alex', tints: { top: 0x3f5a6b, bottom: 0x3b4f6b, shoes: 0xffffff, hair: 0x4a3323, plain: 0x33363c, under: 0xd8d5cc, skin: 1 } satisfies Tints };

export function createPeopleSystem(options: PeopleOptions = {}): PeopleSystem {
  let ctx: AppContext;
  let player: PlayerBody | null = null;
  let campus: CampusPeople | null = null;
  let gone = false;
  const around: Around = {
    ride: () => {
      const s = options.ride?.() as Partial<RideSystem> | null | undefined;
      return s && typeof s.setRiderShadow === 'function' && 'firstPerson' in s ? (s as RideSystem) : null;
    },
    interiors: () => {
      const s = options.interiors?.() as Partial<InteriorSystem> | null | undefined;
      return s && 'indoors' in s ? (s as InteriorSystem) : null;
    },
  };
  let shadowOff: RideSystem | null = null;

  return {
    id: 'people',
    get ownsPlayerBody() {
      return player !== null;
    },
    get player() {
      return player;
    },
    get campus() {
      return campus;
    },
    async init(c) {
      ctx = c as AppContext;
      const [motions, model] = await ctx.track(Promise.all([loadMotions(ctx), loadPerson(ctx, ME.look)]));
      if (gone) return;
      player = new PlayerBody(ctx, motions, model, ME.tints, around);
      campus = new CampusPeople(ctx, around.interiors);
      void ctx.track(campus.load(motions)).catch((e: unknown) => console.error('[people] nobody else is on campus:', e));
    },
    step(dt) {
      player?.step(dt);
      campus?.step(dt);
    },
    update(dt) {
      if (!player) return;
      const ride = around.ride();
      if (ride && ride !== shadowOff) {
        ride.setRiderShadow(false);
        shadowOff = ride;
      }
      player.update(dt);
      campus?.update(dt);
    },
    dispose() {
      gone = true;
      player?.dispose();
      campus?.dispose();
      player = null;
      shadowOff?.setRiderShadow(true);
    },
  };
}
export default createPeopleSystem;
