/** Steering with a finger: wherever it lands is the middle, and how far it is dragged is how far the stick is pushed. A second finger turns the camera. */
const REACH = 64, EDGE = 0.06
export function makeStick(pad: HTMLElement) {
  const s = { x: 0, y: 0, looking: false, dx: 0, dy: 0 }; let steer: number | null = null, eye: number | null = null, ox = 0, oy = 0, ex = 0, ey = 0
  const soft = (v: number) => { const a = Math.min(1, Math.abs(v)); return a < EDGE ? 0 : Math.sign(v) * ((a - EDGE) / (1 - EDGE)) ** 1.35 }      // fine near the middle
  const down = (id: number, x: number, y: number) => { if (steer === null) { steer = id; ox = x; oy = y } else if (eye === null) { eye = id; ex = x; ey = y; s.looking = true } }
  const move = (id: number, x: number, y: number) => {
    if (id === steer) { const r = Math.hypot(x - ox, y - oy); if (r > REACH) { ox += (x - ox) * (1 - REACH / r); oy += (y - oy) * (1 - REACH / r) } s.x = soft((x - ox) / REACH); s.y = soft((oy - y) / REACH) }      // the middle comes along, so turning back is felt at once
    else if (id === eye) { s.dx += x - ex; s.dy += y - ey; ex = x; ey = y }
  }
  const up = (id: number) => { if (id === steer) { steer = null; s.x = s.y = 0 } else if (id === eye) { eye = null; s.looking = false } }
  // touch events rather than pointer events: with those, a second finger did nothing on a real iPhone
  const all = (f: (id: number, x: number, y: number) => void) => (e: TouchEvent) => { if (e.cancelable) e.preventDefault(); for (const t of e.changedTouches) f(t.identifier, t.clientX, t.clientY) }, on = { passive: false }      // and no swiping back, zooming or selecting in flight
  pad.addEventListener('touchstart', e => { const there = new Set([...e.touches].map(t => t.identifier)); if (steer !== null && !there.has(steer)) up(steer); if (eye !== null && !there.has(eye)) up(eye); all(down)(e) }, on)
  pad.addEventListener('touchmove', all(move), on); pad.addEventListener('touchend', all(up), on); pad.addEventListener('touchcancel', all(up), on)
  for (const k of ['gesturestart', 'gesturechange']) document.addEventListener(k, e => e.preventDefault(), on)      // two fingers would zoom the page
  return s
}
