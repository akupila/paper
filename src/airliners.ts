import * as THREE from 'three/webgpu'
import { Stream, type Models } from './props'
import { chosen } from './city'
import { WX } from './weather'
import { Flares } from './flares'

/** One way in or out of the city's airport: the point where the aircraft passes, its heading, height there, climb, speed and the time between two of them; then the airlines' colours. */
type Way = { at: [number, number], to: number, h: number, climb: number, v: number, every: number }
const WAYS: Record<string, { ways: Way[], fins: number[][] }> = {
  nyc: { ways: [{ at: [-2900, -300], to: 200, h: 820, climb: -0.045, v: 78, every: 95 }, { at: [2600, -1800], to: 42, h: 1500, climb: 0.08, v: 110, every: 170 }], fins: [[0.01, 0.03, 0.20], [0.30, 0.02, 0.03], [0.01, 0.08, 0.36], [0.16, 0.17, 0.19]] },
  tokyo: { ways: [{ at: [-2700, -400], to: 162, h: 720, climb: -0.052, v: 74, every: 90 }], fins: [[0.45, 0.01, 0.02], [0.01, 0.05, 0.30], [0.01, 0.05, 0.30], [0.02, 0.16, 0.32]] },      // the afternoon approach to Haneda over Shibuya
  paris: { ways: [{ at: [-1500, -4300], to: 266, h: 2300, climb: 0.07, v: 125, every: 120 }], fins: [[0.01, 0.02, 0.12], [0.40, 0.02, 0.03], [0.50, 0.22, 0.01]] },      // airliners stay high above Paris
  dubai: { ways: [{ at: [-1200, -3600], to: 302, h: 950, climb: 0.10, v: 92, every: 85 }], fins: [[0.40, 0.01, 0.01], [0.01, 0.09, 0.22], [0.40, 0.01, 0.01]] },
  helsinki: { ways: [{ at: [-2600, 300], to: 338, h: 1050, climb: -0.045, v: 80, every: 130 }], fins: [[0.01, 0.02, 0.14], [0.01, 0.02, 0.14], [0.45, 0.02, 0.02]] },
}
const HALF = 7600

/** Airliners on their way in or out, far beyond the reach of a paper plane. */
export function makeAirliners(scene: THREE.Scene, models: Models) {
  const { ways, fins } = WAYS[chosen ?? 'nyc']; if (!models.jet) return null
  const draw = new Stream(models.jet, 8, true, false, undefined, scene, 1).name('airliner'), flares = new Flares(48), last = new Map<string, Float32Array>(), cur = [0, 0, 0, 0], NIGHT = WX.night ? 1 : 0.4
  const now: number[][] = []
  return {
    at: (i: number) => now[i],
    update(t: number) {
      draw.reset(); flares.reset(); now.length = 0
      ways.forEach((w, wi) => {
        const a = w.to * Math.PI / 180, fx = Math.sin(a), fz = -Math.cos(a), T = t + 40 + wi * 60, span = HALF * 2 / w.v
        for (let k = Math.ceil((T - span) / w.every); k <= Math.floor(T / w.every); k++) {
          const h = Math.abs(Math.sin(k * 91.7 + wi * 7.3) * 4375.85) % 1, s = (T - k * w.every) * w.v - HALF, off = (h - 0.5) * 240, x = w.at[0] + fx * s - fz * off, z = w.at[1] + fz * s + fx * off, y = Math.max(w.h + s * w.climb * (s > 0 && w.climb < 0 ? 0.55 : 1), 260); cur[0] = x; cur[1] = y; cur[2] = z; cur[3] = Math.atan2(-fz, fx)
          const id = `${wi}:${k}`; let p = last.get(id); if (!p) { if (last.size > 24) last.clear(); last.set(id, p = Float32Array.from(cur)) } const c = fins[Math.floor(h * 7919) % fins.length]
          draw.push(x, y, z, cur[3], 1, 1, 1, 0.5, [c[0], c[1], c[2], WX.night ? 1 : -0.03], p); p.set(cur); now.push([x, y, z])
          const lamp = (u: number, up: number, side: number, size: number, r: number, g: number, b: number) => flares.push(x + fx * u - fz * side, y + up, z + fz * u + fx * side, size, r * NIGHT, g * NIGHT, b * NIGHT), q = (T + h * 3) % 1.2
          lamp(-5, 0.6, -17, 3, 9, 0.3, 0.12); lamp(-5, 0.6, 17, 3, 0.2, 7, 1.4); lamp(-19.5, 1.4, 0, 3, 5, 5, 5.5)      // red to the left, green to the right, white behind
          if (q < 0.05 || (q > 0.12 && q < 0.17)) { lamp(-5, 0.6, -17, 7, 34, 34, 38); lamp(-5, 0.6, 17, 7, 34, 34, 38) } if ((T + h) % 1.05 < 0.09) lamp(0, 2.2, 0, 6, 26, 0.8, 0.3)
          if (w.climb < 0) { lamp(3, -1, -2.5, 9, 26, 25, 22); lamp(3, -1, 2.5, 9, 26, 25, 22) }      // landing lights
        }
      })
      draw.commit(); flares.commit()
    },
  }
}
