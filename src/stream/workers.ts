/** Ask a worker, get a promise. If the worker can't start (an old browser, a strict page), the work runs right here. */
export class WorkerClient<Request, Result> {
  private worker: Worker | null = null;
  private broken = false;
  private calls = 0;
  private readonly waiting = new Map<number, { resolve(r: Result): void; reject(e: Error): void; request: Request }>();
  private readonly make: () => Worker;
  private readonly here: (request: Request) => Promise<Result>;

  /** `here` does the same work on the main thread. */
  constructor(make: () => Worker, here: (request: Request) => Promise<Result>) {
    this.make = make;
    this.here = here;
  }

  /**
   * Don't pass transferables for the request: if the worker turns out to be broken, the request is needed again.
   * Copying a tile file (at most a few hundred KB) costs well under a millisecond.
   */
  call(request: Request): Promise<Result> {
    if (!this.worker && !this.broken) this.start();
    if (!this.worker) return this.here(request);
    const call = ++this.calls;
    return new Promise((resolve, reject) => {
      this.waiting.set(call, { resolve, reject, request });
      this.worker!.postMessage({ call, request });
    });
  }

  dispose(): void {
    this.worker?.terminate();
    this.worker = null;
    this.broken = true;
    for (const w of this.waiting.values()) w.reject(new Error('stopped'));
    this.waiting.clear();
  }

  private start(): void {
    try {
      const worker = this.make();
      worker.onmessage = ({ data }: MessageEvent<{ call: number; result?: Result; error?: string }>) => {
        const w = this.waiting.get(data.call);
        this.waiting.delete(data.call);
        if (data.error !== undefined) w?.reject(new Error(data.error));
        else w?.resolve(data.result as Result);
      };
      worker.onerror = (e) => {
        // The script itself failed (blocked, or an uncaught error): finish what was asked on the main thread.
        console.warn(`[stream] a worker failed (${e.message || 'could not start'}); decoding on the main thread instead.`);
        this.broken = true;
        this.worker = null;
        worker.terminate();
        const left = [...this.waiting.values()];
        this.waiting.clear();
        for (const w of left) this.here(w.request).then(w.resolve, w.reject);
      };
      this.worker = worker;
    } catch {
      this.broken = true;
    }
  }
}
