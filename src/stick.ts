/** Steering with a finger: wherever it lands is the middle, and how far it is dragged is how far the stick is pushed. Other fingers are ignored. */
const REACH = 64, EDGE = 0.06
export function makeStick(pad: HTMLElement) {
  const s = { x: 0, y: 0 }; let steer: number | null = null, ox = 0, oy = 0
  const soft = (v: number) => { const a = Math.min(1, Math.abs(v)); return a < EDGE ? 0 : Math.sign(v) * ((a - EDGE) / (1 - EDGE)) ** 1.35 }, drop = () => { steer = null; s.x = s.y = 0 }      // fine near the middle
  const all = (f: (t: Touch) => void) => (e: TouchEvent) => { if (e.cancelable) e.preventDefault(); for (const t of e.changedTouches) f(t) }, on = { passive: false }      // no swiping back, zooming or selecting in flight
  const down = all(t => { if (steer === null) { steer = t.identifier; ox = t.clientX; oy = t.clientY } }), up = all(t => { if (t.identifier === steer) drop() })
  const move = all(t => { if (t.identifier !== steer) return; const x = t.clientX, y = t.clientY, r = Math.hypot(x - ox, y - oy); if (r > REACH) { ox += (x - ox) * (1 - REACH / r); oy += (y - oy) * (1 - REACH / r) } s.x = soft((x - ox) / REACH); s.y = soft((oy - y) / REACH) })      // the middle comes along, so turning back is felt at once
  pad.addEventListener('touchstart', e => { if (![...e.touches].some(t => t.identifier === steer)) drop(); down(e) }, on)      // in case the phone never said that the finger left
  pad.addEventListener('touchmove', move, on); pad.addEventListener('touchend', up, on); pad.addEventListener('touchcancel', up, on)
  for (const k of ['gesturestart', 'gesturechange']) document.addEventListener(k, e => e.preventDefault(), on)      // two fingers would zoom the page
  return s
}
