export interface VerticalSpan {
  top: number;
  bottom: number;
}

/** True when any part of a box, measured from the viewport top, is on screen. */
export function isInViewport(box: VerticalSpan, viewportHeight: number): boolean {
  return box.bottom > 0 && box.top < viewportHeight;
}
