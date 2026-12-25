/**
 * Something that has been downloaded and decoded and now has to reach the GPU, in pieces small enough for one frame.
 */
export interface Cargo {
  /** Bytes of the next piece, or 0 when everything has been handed over. */
  nextBytes(): number;
  /** Hand over the next piece. It goes to the GPU while this frame is drawn. */
  next(): void;
  /** True once the GPU has all of it. Asked at the start of each frame. */
  done(): boolean;
  /** Free what was handed over. */
  discard(): void;
}
