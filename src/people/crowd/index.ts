/**
 * The people on campus: loads what they need behind the running game, a piece at a time, and joins the simulation to the
 * walkways, the signals, the players and the picture.
 */
import type { RoadGraph } from '../../../shared/types';
import type { AppContext } from '../../app/context';
import { currentSignals } from '../../streets/signals';
import { loadPerson } from '../assets';
import type { Motions } from '../motion';
import { type WalkFile, WalkGraph } from './graph';
import { type Door, goalsOf, phasesOf } from './goals';
import { Crowd, type CrowdPlan, type Someone } from './sim';
import { CrowdView, type LookPlan, type Shown } from './view';

interface CrowdFile extends CrowdPlan {
  shown: Record<'low' | 'medium' | 'high', Shown>;
  looks: LookPlan[];
}
const rest = () => new Promise<void>((r) => setTimeout(r, 0));

export class CampusPeople {
  crowd: Crowd | null = null;
  view: CrowdView | null = null;
  private gone = false;
  private readonly players: { x: number; y: number; z: number }[] = [{ x: 0, y: 0, z: 0 }];

  constructor(private readonly ctx: AppContext) {}

  async load(motions: Motions): Promise<void> {
    const { ctx } = this;
    const [plan, walk, doors, roads] = await Promise.all([
      ctx.assets.json<CrowdFile>('data/people/crowd.json'),
      ctx.assets.json<WalkFile>('data/nav/walk.json'),
      ctx.assets.json<Door[]>('data/nav/doors.json'),
      ctx.assets.json<RoadGraph>('data/nav/roads.json'),
    ]);
    const graph = new WalkGraph(walk);
    phasesOf(graph, roads);
    // Work in small bites, so that nobody notices while playing.
    let from = performance.now();
    const breathe = async () => {
      if (performance.now() - from < 4) return;
      await rest();
      from = performance.now();
    };
    for (const e of graph.edges) {
      graph.measure(e, ctx.query, ctx.groundAt);
      await breathe();
      if (this.gone) return;
    }
    const goals = goalsOf(graph, doors, ctx.manifest);
    const ways: Int16Array[] = [];
    for (const g of goals) {
      ways.push(graph.routes(g));
      await breathe();
    }
    if (this.gone || goals.length < 2) return;
    const models = [];
    for (const l of plan.looks) {
      models.push(await loadPerson(ctx, l.id));
      await rest();
    }
    if (this.gone) return;
    const { level, anisotropy } = ctx.settings;
    const crowd = new Crowd(graph, goals, ways, plan, 1857);
    this.view = new CrowdView(crowd, motions, models, plan.looks, plan.shown[level], ctx.query, ctx.groundAt, { skip: level === 'high' ? 0 : level === 'medium' ? 1 : 2, anisotropy });
    this.crowd = crowd;
    ctx.scene.add(this.view.group);
    if (window.__stats) window.__stats.people = this.view.drawn;
  }

  private who(): Someone[] {
    const me = this.ctx.controller?.state;
    const p = this.players[0]!;
    if (me) [p.x, p.y, p.z] = [me.x, me.y, me.z];
    return this.players;
  }

  private readonly mayCross = (junction: string, phase: number): boolean => {
    const say = currentSignals()?.walkFor(junction, phase);
    return say === undefined || say === null || say === 'walk';
  };

  step(dt: number): void {
    this.crowd?.step(dt, this.ctx.time.hours, this.who(), this.mayCross);
  }

  update(dt: number): void {
    if (!this.view) return;
    this.who();
    this.view.update(dt, this.ctx.clock.alpha, this.ctx.camera.position, this.players);
  }

  dispose(): void {
    this.gone = true;
    this.view?.dispose();
    this.view = null;
    this.crowd = null;
  }
}
