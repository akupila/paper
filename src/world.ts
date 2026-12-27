import * as THREE from 'three/webgpu'
import { cityMap } from './shadows'
import { buildingMaterial } from './facade'
import { groundMaterial, waterMaterial } from './ground'
import { setHeight, HRES } from './gi'
import { WORLD } from './city'
import { MAP } from './env'
import { AWAY } from './weather'
import { Pack, download } from './pack'
import { picture } from './textures'

type Chunk = { id: string, min: number[], max: number[] }
export type Path = { name: string, w: number, lanes: number, one: boolean, axis: number, pts: [number, number][], y?: number, /** height at each point, for bridges */ h?: number[], stops: number[], bus?: number[] }
export type City = { meta: any, props: Record<string, Float32Array>, traffic: Path[], chunks: { buildings: THREE.BufferGeometry[], ground: THREE.BufferGeometry[], far: THREE.BufferGeometry[], farGround: THREE.BufferGeometry[] } }

export async function loadCity(): Promise<City> {
  const [pack, alb] = await Promise.all([Pack.open(`${WORLD}/city.pak`), download(`${WORLD}/albedo.webp`).then(picture)]), meta = pack.meta
  const h = pack.steps('height'); for (let i = 1; i < h.length; i++) h[i] += h[i - 1]
  // a ship that has sailed leaves no obstacle behind in the height map
  for (const l of AWAY) for (const [x0, y0, x1, y1] of l.pads ?? []) {
    const c = Math.cos(l.yaw), s = Math.sin(l.yaw), k = HRES / MAP, R = Math.hypot(Math.max(-x0, x1), Math.max(-y0, y1)) + 2, cx = (l.at[0] + MAP / 2) * k, cz = (l.at[2] + MAP / 2) * k
    for (let j = Math.max(0, Math.floor(cz - R * k)); j < Math.min(HRES, cz + R * k); j++) for (let i = Math.max(0, Math.floor(cx - R * k)); i < Math.min(HRES, cx + R * k); i++) { const dx = (i + 0.5 - cx) / k, dn = -(j + 0.5 - cz) / k, u = dx * c + dn * s, v = dn * c - dx * s; if (u > x0 - 1.5 && u < x1 + 1.5 && v > y0 - 1.5 && v < y1 + 1.5) h[j * HRES + i] = 0 }
  }
  setHeight(h, alb)
  const geo = (c: Chunk) => {
    const g = new THREE.BufferGeometry(), nor = new Int8Array(pack.raw(`${c.id}.nor`).buffer), pos = pack.floats(`${c.id}.pos`), uv = pack.floats(`${c.id}.uv`), n = pos.length / 3
    for (let k = 0; k < n; k++) { const x = pos[k * 3], y = pos[k * 3 + 1], z = pos[k * 3 + 2]; if (Math.abs(nor[k * 4 + 1]) > 114) { uv[k * 4] += x; uv[k * 4 + 1] -= z; uv[k * 4 + 3] += y } else uv[k * 4 + 1] += y }      // what scripts/pack.mjs took out
    g.setAttribute('position', new THREE.BufferAttribute(pos, 3)); g.setAttribute('nor', new THREE.BufferAttribute(nor, 4, true)); g.setAttribute('wuv', new THREE.BufferAttribute(uv, 4))
    g.setAttribute('bld', new THREE.BufferAttribute(pack.raw(`${c.id}.bld`), 4, true)); g.setAttribute('col', new THREE.BufferAttribute(pack.raw(`${c.id}.col`), 4, true)); g.setIndex(new THREE.BufferAttribute(pack.index(`${c.id}.idx`), 1))
    g.boundingBox = new THREE.Box3(new THREE.Vector3(...c.min), new THREE.Vector3(...c.max)); g.boundingSphere = g.boundingBox.getBoundingSphere(new THREE.Sphere()); return g
  }
  const chunks: any = {}; for (const k of ['buildings', 'ground', 'far', 'farGround']) chunks[k] = meta[k].map(geo)
  const props: any = {}; for (const k of meta.props) props[k] = pack.floats(`prop.${k}`)
  return { meta, props, traffic: meta.traffic, chunks }
}

export const depthOnly = () => { const m = new THREE.MeshBasicNodeMaterial({ fog: false, side: THREE.DoubleSide }); m.colorNode = null; return m }

/** Cuts a large mesh into square tiles that share its vertex data, so whatever lies outside the view is skipped. */
function tiles(g: THREE.BufferGeometry, size: number) {
  const P = g.attributes.position, I = g.index!, cells = new Map<string, { i: number[], box: THREE.Box3 }>(), v = new THREE.Vector3()
  for (let t = 0; t < I.count; t += 3) {
    const a = I.getX(t), k = `${Math.floor(P.getX(a) / size)},${Math.floor(P.getZ(a) / size)}`; let c = cells.get(k); if (!c) cells.set(k, c = { i: [], box: new THREE.Box3() })
    for (let j = 0; j < 3; j++) { const n = I.getX(t + j); c.i.push(n); c.box.expandByPoint(v.fromBufferAttribute(P as THREE.BufferAttribute, n)) }
  }
  return [...cells.values()].map(c => { const o = new THREE.BufferGeometry(); for (const k in g.attributes) o.setAttribute(k, g.attributes[k]); o.setIndex(new THREE.BufferAttribute(new Uint32Array(c.i), 1)); o.boundingBox = c.box; o.boundingSphere = c.box.getBoundingSphere(new THREE.Sphere()); return o })
}

export function buildWorld(scene: THREE.Scene, city: City) {
  const bm = buildingMaterial(), gm = groundMaterial(), dm = depthOnly()
  const add = (g: THREE.BufferGeometry, m: THREE.Material, shadow: boolean, order: number) => { const o = new THREE.Mesh(g, m); o.matrixAutoUpdate = false; o.renderOrder = order; scene.add(o); if (shadow) { const s = new THREE.Mesh(g, dm); s.matrixAutoUpdate = false; cityMap.scene.add(s) } return o }
  city.chunks.buildings.forEach(g => add(g, bm, true, 0)); city.chunks.ground.forEach(g => add(g, gm, false, 2))
  const fm = buildingMaterial(true), fg = groundMaterial(true)
  const outer = city.chunks.far.flatMap(g => tiles(g, 1600)).map(g => add(g, fm, false, 3)); city.chunks.farGround.forEach(g => add(g, fg, false, 4))
  const water = new THREE.Mesh(new THREE.PlaneGeometry(40000, 40000).rotateX(-Math.PI / 2), waterMaterial()); water.position.set(0, -1.8, 0); water.renderOrder = 5; scene.add(water)
  /** Skips the outlying blocks that the haze hides completely. */
  return (eye: THREE.Vector3) => { for (const o of outer) o.visible = o.geometry.boundingBox!.distanceToPoint(eye) < 3200 }
}
