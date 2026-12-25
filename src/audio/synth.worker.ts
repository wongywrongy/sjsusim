/** Works out every synthesized sound away from the frame. Started and stopped by made.ts. */
import { type Made, makeAll } from './made';

const send = self.postMessage as (message: Made | null, transfer?: Transferable[]) => void;
self.onmessage = (e: MessageEvent<number>) => {
  for (const made of makeAll(e.data)) send(made, [made.data.buffer]);
  send(null);
};
