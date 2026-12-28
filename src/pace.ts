/** Evens out the rhythm of the frames. A 120 Hz screen lets a 14 ms frame appear after 8, 17 or 25 ms; the eye reads that as stutter even when the average is high.
 *  So the screen's own rate is measured, every picture stays up for the same number of refreshes, and time advances in whole refreshes. */
const RATES = [240, 165, 144, 120, 100, 90, 75, 60, 50]
export class Pace {
  hz = 60; hold = 1; private seen: number[] = []; private last = 0; private shown = 0
  /** Refreshes since the last picture if it is time for a new one, otherwise 0. */
  due(now: number, ready = true) {
    const d = now - this.last; this.last = now
    if (d > 2 && d < 60) { this.seen.push(d); if (this.seen.length >= 90) { const s = this.seen.sort((a, b) => a - b), q = 1000 / s[9]; this.seen = []; this.hz = RATES.reduce((a, b) => Math.abs(b - q) < Math.abs(a - q) ? b : a); this.hold = Math.max(1, Math.round(this.hz / 60)) } }      // refreshes between callbacks: the shortest gaps seen are single ones
    const n = Math.max(1, Math.round((now - this.shown) * this.hz / 1000)); if (n < this.hold || !ready) return 0
    this.shown = now; return n
  }
}
