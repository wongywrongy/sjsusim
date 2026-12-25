/** Tile file -> GPU arrays, off the main thread. */
import { type GpuTile, decodeTile, openFile, transferList } from './format';
import { inflateRaw } from './inflate';

export interface DecodeRequest {
  file: ArrayBuffer;
  /** Building ids to leave out. */
  drop: string[];
}

interface Scope {
  onmessage: ((e: MessageEvent<{ call: number; request: DecodeRequest }>) => void) | null;
  postMessage(message: unknown, transfer?: Transferable[]): void;
}
const scope = self as unknown as Scope;

scope.onmessage = async ({ data: { call, request } }) => {
  try {
    const drop = new Set(request.drop);
    const tile: GpuTile = decodeTile(await openFile(new Uint8Array(request.file), inflateRaw), (id) => !drop.has(id));
    scope.postMessage({ call, result: tile }, transferList(tile));
  } catch (e) {
    scope.postMessage({ call, error: e instanceof Error ? e.message : String(e) });
  }
};
