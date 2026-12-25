/** The facade kit off the main thread. Only started when the tiles are missing or out of date (see generate.ts). */
import { transferList } from './format';
import { type GenerateRequest, generateTile } from './generate';

interface Scope {
  onmessage: ((e: MessageEvent<{ call: number; request: GenerateRequest }>) => void) | null;
  postMessage(message: unknown, transfer?: Transferable[]): void;
}
const scope = self as unknown as Scope;

scope.onmessage = ({ data: { call, request } }) => {
  try {
    const tile = generateTile(request);
    scope.postMessage({ call, result: tile }, transferList(tile));
  } catch (e) {
    scope.postMessage({ call, error: e instanceof Error ? e.message : String(e) });
  }
};
