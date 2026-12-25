/**
 * The registry entry for src/app/systems.ts:
 *
 *   () => import('../nature/system'),     in place of createPlaceholderTerrain()
 *
 * Ground, street furniture and grass as one system. To run them apart, use the factories in index.ts.
 */
import { createNatureSystem } from './index';

export const system = createNatureSystem();
export default system;
