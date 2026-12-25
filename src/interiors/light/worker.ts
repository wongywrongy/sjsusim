/** Works out a building's light off the main thread. One job, then the worker ends. */
import type { InteriorData, KitData } from '../types';
import { lightField } from './field';

self.onmessage = (e: MessageEvent<{ data: InteriorData; kit: KitData | null; cell?: number }>) => {
  const f = lightField(e.data.data, e.data.kit, e.data.cell);
  (self as unknown as Worker).postMessage(f, [f.lamps.buffer, f.day.buffer]);
};
