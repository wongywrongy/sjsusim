import { type Mesh } from 'three';
import type { AppContext } from '../../src/app/context';
import type { Motions } from '../../src/people/motion';
import { Person } from '../../src/people/look/person';
import { STUDENT } from '../../src/people/look/recipe';
import { Wardrobe } from '../../src/people/look/wardrobe';
import type { Actor } from './stage';

const DEG = Math.PI / 180;
export async function newActor(ctx: AppContext, motions: Motions): Promise<Actor | null> {
  const wardrobe = await Wardrobe.load(ctx, { anisotropy: 4 });
  const person = new Person(wardrobe, STUDENT, motions);
  return {
    group: person.group,
    rig: person.rig,
    pose(clip, round, seconds, head, blink) {
      person.act(clip, round, seconds, head[0] * DEG, head[1] * DEG);
      person.eyelids = blink;
    },
    detail(lod, dist) {
      person.version = lod >= 0 ? lod : dist < 6 ? 0 : dist < 16 ? 1 : dist < 40 ? 2 : 3;
    },
    meshes: () => [person.body, person.caster] as Mesh[],
    numbers: () => ({
      triangles: person.dressed.lods.map((g) => g.index!.count / 3), casters: person.dressed.casters.map((g) => g.index!.count / 3),
      vertices: person.body.geometry.getAttribute('position').count, textureMB: wardrobe.textureBytes / 2 ** 20,
    }),
  };
}
