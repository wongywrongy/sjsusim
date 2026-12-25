/**
 * The sounds made in code (synth.ts), each worked out once. A worker does them all right after the first click, because
 * the longer ones would be felt as a hitch. One that is wanted sooner is worked out on the spot.
 */
import { CUE_IDS, type CueId, SYNTH_RATE, type SynthId, renderCue, renderSynth } from './synth';

export interface Made {
  key: string;
  data: Float32Array<ArrayBuffer>;
}

const done = new Map<string, Float32Array<ArrayBuffer>>();
const once = (key: string, make: () => Float32Array<ArrayBuffer>): Float32Array<ArrayBuffer> => {
  let data = done.get(key);
  if (!data) done.set(key, (data = make()));
  return data;
};

export const cueData = (id: CueId, sampleRate: number): Float32Array<ArrayBuffer> => once(`${id} ${sampleRate}`, () => renderCue(id, sampleRate));
/** At SYNTH_RATE[id]. */
export const synthData = (id: SynthId): Float32Array<ArrayBuffer> => once(id, () => renderSynth(id, SYNTH_RATE[id]));

/** Everything, one after the other. What the worker runs. */
export function* makeAll(sampleRate: number): Generator<Made> {
  for (const id of Object.keys(SYNTH_RATE) as SynthId[]) yield { key: id, data: synthData(id) };
  for (const id of CUE_IDS) yield { key: `${id} ${sampleRate}`, data: cueData(id, sampleRate) };
}

let asked = false;
export function makeAhead(sampleRate: number): void {
  if (asked || typeof Worker === 'undefined') return;
  asked = true;
  try {
    const worker = new Worker(new URL('./synth.worker.ts', import.meta.url), { type: 'module' });
    worker.onmessage = (e: MessageEvent<Made | null>) => {
      if (!e.data) worker.terminate();
      else if (!done.has(e.data.key)) done.set(e.data.key, e.data.data);
    };
    // No worker, no harm: see above.
    worker.onerror = () => worker.terminate();
    worker.postMessage(sampleRate);
  } catch {
    // the same
  }
}
