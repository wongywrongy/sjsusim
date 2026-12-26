/**
 * GPU time of whole frames, where the browser has a timer for it. One question per frame, answered a few frames later.
 * Without a timer every frame stays unanswered and the result says "not available".
 */
interface TimerExt {
  TIME_ELAPSED_EXT: number;
  GPU_DISJOINT_EXT: number;
  QUERY_COUNTER_BITS_EXT: number;
}
interface Asked {
  query: WebGLQuery;
  into: Float32Array;
  at: number;
}

export class GpuTimer {
  private readonly ext: TimerExt | null;
  private readonly waiting: Asked[] = [];
  private readonly spare: WebGLQuery[] = [];
  private open = false;

  constructor(private readonly gl: WebGL2RenderingContext) {
    let ext = gl.getExtension('EXT_disjoint_timer_query_webgl2') as TimerExt | null;
    // Some browsers have the extension and a clock without a single bit.
    if (ext && !gl.getQuery(ext.TIME_ELAPSED_EXT, ext.QUERY_COUNTER_BITS_EXT)) ext = null;
    this.ext = ext;
  }

  /** From here to `end`, the time goes to `into[at]`. */
  begin(into: Float32Array, at: number): void {
    if (!this.ext || this.waiting.length > 60) return;
    const query = this.spare.pop() ?? this.gl.createQuery();
    if (!query) return;
    this.gl.beginQuery(this.ext.TIME_ELAPSED_EXT, query);
    this.waiting.push({ query, into, at });
    this.open = true;
  }

  end(): void {
    if (!this.ext || !this.open) return;
    this.gl.endQuery(this.ext.TIME_ELAPSED_EXT);
    this.open = false;
  }

  /** Collect what has been answered. Not between `begin` and `end`. */
  poll(): void {
    const { gl, ext, waiting } = this;
    if (!ext || !waiting.length) return;
    // The graphics card changed its clock or was taken away: nothing that is still open can be trusted.
    if (gl.getParameter(ext.GPU_DISJOINT_EXT)) {
      for (const w of waiting.splice(0)) gl.deleteQuery(w.query);
      return;
    }
    while (waiting.length && gl.getQueryParameter(waiting[0]!.query, gl.QUERY_RESULT_AVAILABLE)) {
      const { query, into, at } = waiting.shift()!;
      into[at] = (gl.getQueryParameter(query, gl.QUERY_RESULT) as number) / 1e6;
      this.spare.push(query);
    }
  }

  get drained(): boolean {
    return this.waiting.length === 0;
  }
}
