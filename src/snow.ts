import * as THREE from 'three/webgpu'
import { T } from './tsl'
import { vnoise } from './noise'
import { DEEP } from './weather'
const { vec3, float, normalize, mix, smoothstep } = T

/** Fresh snow seen from above: near white, a little blue, with soft wind-packed waves. */
export const snowAlbedo = (xz: any) => vec3(0.80, 0.84, 0.90).mul(vnoise(xz.mul(1.3)).mul(0.06).add(vnoise(xz.mul(31)).mul(0.05)).add(0.90))
/** Its surface: drifts a stride long, grain a finger wide. `near` fades the grain out before it turns into noise. */
export const snowNormal = (n: any, xz: any, near: any = 1) => normalize(n.add(vec3(vnoise(xz.mul(0.8)).sub(0.5).mul(0.34).add(vnoise(xz.mul(19)).sub(0.5).mul(near).mul(0.22)), 0, vnoise(xz.mul(0.8).add(41)).sub(0.5).mul(0.34).add(vnoise(xz.mul(19).add(17)).sub(0.5).mul(near).mul(0.22)))))
/** How much snow clings to a face, from its slope; the edge of the cover wanders. */
export const snowCover = (ny: any, xz: any) => smoothstep(DEEP ? 0.30 : 0.42, DEEP ? 0.50 : 0.68, ny.add(vnoise(xz.mul(3.1)).sub(0.5).mul(0.22)))
export const grain = (dist: any) => mix(1, 0, smoothstep(6, 40, float(dist)))

/** The cover as a solid: every face of a model that looks up is raised by `depth`, rounded off towards the edge of its surface and closed at the sides. For things you come close to; elsewhere a white surface is enough. */
export function snowCap(g: THREE.BufferGeometry, depth: number, steep = 0.62) {
  const P = g.attributes.position, I = g.index!.array, ids = new Map<string, number>(), pts: number[][] = [], tris: number[][] = [], a = new THREE.Vector3(), b = new THREE.Vector3(), c = new THREE.Vector3()
  const id = (i: number) => { const p = [P.getX(i), P.getY(i), P.getZ(i)], k = p.map(v => Math.round(v * 250)).join(); let n = ids.get(k); if (n === undefined) { ids.set(k, n = pts.length); pts.push(p) } return n }
  for (let i = 0; i < I.length; i += 3) { a.fromBufferAttribute(P, I[i]); b.fromBufferAttribute(P, I[i + 1]).sub(a); c.fromBufferAttribute(P, I[i + 2]).sub(a); b.cross(c); const L = b.length(); if (L > 2e-4 && Math.abs(b.y) / L > steep && a.y > 0.35) { const t = [id(I[i]), id(I[i + 1]), id(I[i + 2])]; if (b.y < 0) t.reverse(); if (new Set(t).size === 3) tris.push(t) } }
  const edges = new Map<string, number[]>(); for (const t of tris) for (let k = 0; k < 3; k++) { const u = t[k], v = t[(k + 1) % 3], back = `${v},${u}`; if (edges.has(back)) edges.delete(back); else edges.set(`${u},${v}`, [u, v]) }
  const rim = new Set([...edges.values()].flat()), up = pts.map((p, i) => [p[0], p[1] + depth * (rim.has(i) ? 0.55 : 1), p[2]]), pos: number[] = []
  for (const t of tris) for (const k of t) pos.push(...up[k])
  for (const [u, v] of edges.values()) { const [p, q, r, s] = [pts[u], pts[v], up[v], up[u]]; pos.push(...p, ...q, ...r, ...p, ...r, ...s) }
  if (!pos.length) return g
  // joined to the model, so it costs no extra draw
  const n0 = P.count, n1 = pos.length / 3, out = new THREE.BufferGeometry(), flat = new THREE.BufferGeometry(); flat.setAttribute('position', new THREE.Float32BufferAttribute(pos, 3)); flat.computeVertexNormals()
  const add: Record<string, (i: number) => number[]> = { position: i => pos.slice(i * 3, i * 3 + 3), nrm3: i => [flat.attributes.normal.getX(i), flat.attributes.normal.getY(i), flat.attributes.normal.getZ(i)], tint: () => [0.78, 0.82, 0.88], mat2: () => [0, 0.9], uv: () => [0, 0] }
  for (const k in g.attributes) { const s = g.attributes[k] as THREE.BufferAttribute, m = s.itemSize, d = new Float32Array((n0 + n1) * m); d.set(s.array as Float32Array); for (let i = 0; i < n1; i++) d.set(add[k](i), (n0 + i) * m); out.setAttribute(k, new THREE.BufferAttribute(d, m)) }
  out.setIndex([...I, ...Array.from({ length: n1 }, (_, i) => n0 + i)]); return out
}
