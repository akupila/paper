/** Steering with a finger: wherever it lands is the middle, and how far it is dragged is how far the stick is pushed. A second finger turns the camera. */
const REACH = 64, EDGE = 0.06
export function makeStick(pad: HTMLElement) {
  const s = { x: 0, y: 0, looking: false, dx: 0, dy: 0 }; let steer = -1, eye = -1, ox = 0, oy = 0, ex = 0, ey = 0
  const soft = (v: number) => { const a = Math.min(1, Math.abs(v)); return a < EDGE ? 0 : Math.sign(v) * ((a - EDGE) / (1 - EDGE)) ** 1.35 }      // fine near the middle
  pad.addEventListener('pointerdown', e => { if (e.pointerType === 'mouse' && e.button) return; pad.setPointerCapture(e.pointerId); if (steer < 0) { steer = e.pointerId; ox = e.clientX; oy = e.clientY } else if (eye < 0) { eye = e.pointerId; ex = e.clientX; ey = e.clientY; s.looking = true } })
  pad.addEventListener('pointermove', e => {
    if (e.pointerId === steer) { const x = e.clientX - ox, y = e.clientY - oy, r = Math.hypot(x, y); if (r > REACH) { ox += x * (1 - REACH / r); oy += y * (1 - REACH / r) } s.x = soft((e.clientX - ox) / REACH); s.y = soft((oy - e.clientY) / REACH) }      // the middle comes along, so turning back is felt at once
    else if (e.pointerId === eye) { s.dx += e.clientX - ex; s.dy += e.clientY - ey; ex = e.clientX; ey = e.clientY }
  })
  const up = (e: PointerEvent) => { if (e.pointerId === steer) { steer = -1; s.x = s.y = 0 } else if (e.pointerId === eye) { eye = -1; s.looking = false } }
  pad.addEventListener('pointerup', up); pad.addEventListener('pointercancel', up)
  pad.addEventListener('touchstart', e => { if (e.cancelable) e.preventDefault() }, { passive: false })      // no swiping back, zooming or selecting in flight
  return s
}
