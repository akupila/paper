import * as THREE from 'three/webgpu'

/** Looking around by turning the phone. The way it points when a flight begins is straight ahead; from there a turn to the side is a look to the side, a little enlarged so the screen stays in view.
 *  Banking the phone like a steering wheel changes nothing. Angles are in radians, to the right and up. */
const DEAD = 0.07, GAIN = 1.7, DEAD_UP = 0.12, GAIN_UP = 1.3, D = Math.PI / 180, KEY = 'tilt'
type Ask = { requestPermission?: () => Promise<string> }
export function makeTilt(say: (s: string) => void) {
  const q = new THREE.Quaternion(), e = new THREE.Euler(), f = new THREE.Vector3(), u = new THREE.Vector3(); let heading = 0, height = 0, h0: number | null = null, p0 = 0, heard = 0, asked = false, listening = false
  const wrap = (a: number) => a - Math.round(a / (2 * Math.PI)) * 2 * Math.PI, past = (v: number, dead: number) => Math.sign(v) * Math.max(0, Math.abs(v) - dead)
  const hear = (o: DeviceOrientationEvent) => {
    if (o.alpha === null || o.beta === null || o.gamma === null) return
    q.setFromEuler(e.set(o.beta * D, o.alpha * D, -o.gamma * D, 'YXZ')); f.set(0, -1, 0).applyQuaternion(q); u.set(0, 0, -1).applyQuaternion(q)      // out of the back, and towards the top edge
    const turn = (screen.orientation?.angle ?? 0) * D; if (turn) { const side = new THREE.Vector3(1, 0, 0).applyQuaternion(q); u.multiplyScalar(Math.cos(turn)).addScaledVector(side, Math.sin(turn)) }
    const flat = THREE.MathUtils.smoothstep(Math.abs(f.y), 0.85, 0.98), s = f.y < 0 ? 1 : -1; heading = Math.atan2(f.x * (1 - flat) + u.x * s * flat, -(f.z * (1 - flat) + u.z * s * flat)); height = Math.asin(THREE.MathUtils.clamp(f.y, -1, 1))      // lying flat, the back points nowhere useful
    if (!heard) say('turning: first reading'); heard = performance.now(); if (h0 === null) { h0 = heading; p0 = height }
  }
  const t = {
    on: localStorage.getItem(KEY) !== 'off', yaw: 0, pitch: 0,
    get live() { return t.on && h0 !== null && performance.now() - heard < 1000 },
    /** From a tap: phones ask before a page may feel how they are held. */
    async ask() {
      if (!t.on || asked) return; asked = true; const X = (window as any).DeviceOrientationEvent as Ask | undefined; if (!X) { say('turning: not available'); return }
      try { if (X.requestPermission) { const r = await X.requestPermission(); say('turning: ' + r); if (r !== 'granted') return } else say('turning: no permission needed') } catch (x) { say('turning: ' + (x as Error).message); asked = false; return }
      if (!listening) { listening = true; addEventListener('deviceorientation', hear) }
    },
    set(on: boolean) { t.on = on; localStorage.setItem(KEY, on ? 'on' : 'off'); asked &&= listening },
    center() { h0 = null; t.yaw = t.pitch = 0 },
    update(dt: number) {
      if (!t.live || h0 === null) { t.yaw = t.pitch = 0; return }
      const y = wrap(heading - h0), p = height - p0; if (Math.abs(y) < 0.2 && Math.abs(p) < 0.25) { const k = 1 - Math.exp(-dt / 20); h0 = wrap(h0 + y * k); p0 += p * k }      // nobody sits still: straight ahead slowly follows
      const k = 1 - Math.exp(-dt * 14); t.yaw += (THREE.MathUtils.clamp(past(y, DEAD) * GAIN, -2.9, 2.9) - t.yaw) * k; t.pitch += (THREE.MathUtils.clamp(past(p, DEAD_UP) * GAIN_UP, -1.1, 0.85) - t.pitch) * k
    },
  }
  addEventListener('orientationchange', () => setTimeout(t.center, 400)); return t
}
