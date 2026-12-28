import * as THREE from 'three/webgpu'
import { T } from './tsl'
import { MAP } from './env'
import { heightTex } from './gi'
import type { Traffic } from './traffic'
import type { Pack } from './pack'
import { CITY } from './city'
import { PHONE } from './touch'
import { once } from './unload'
const { texture3D, uniform, vec3, vec4, select, abs, max, Fn } = T

/* D3Q19 lattice Boltzmann with a Smagorinsky sub-grid model.
 * - `bakeCityWind` solves the steady flow over the entire map on a 14 m grid. Run once at build time (scripts/bake_wind.mjs).
 * - `LiveWind` solves unsteady flow on a 1.5 m grid that travels with the plane, fed at its edges by the baked field plus gusts.
 *   Buildings are solid cells; moving vehicles impose their own velocity, so they shove air aside and leave wakes. */
const MAXCARS = 48
/** Layers of the baked wind field, 14 m each. */
const LAYERS = Math.ceil(CITY.top / 224) * 16, TOP = LAYERS * 14
const WGSL = /* wgsl */`
struct Car { pos: vec4f, half: vec4f, vel: vec4f }
struct Params { origin: vec4f, shift: vec4i, dims: vec4u, scale: f32, time: f32, live: f32, ncars: f32, cars: array<Car, ${MAXCARS}> }
@group(0) @binding(0) var<uniform> P: Params;
@group(0) @binding(1) var<storage, read> src: array<f32>;
@group(0) @binding(2) var<storage, read_write> dst: array<f32>;
@group(0) @binding(3) var heights: texture_2d<f32>;
@group(0) @binding(4) var base: texture_3d<f32>;
@group(0) @binding(5) var smp: sampler;
@group(0) @binding(6) var<storage, read_write> avg: array<vec4f>;
@group(0) @binding(7) var outT: texture_storage_3d<rgba16float, write>;
const C = array<vec3i, 19>(vec3i(0,0,0), vec3i(1,0,0), vec3i(-1,0,0), vec3i(0,1,0), vec3i(0,-1,0), vec3i(0,0,1), vec3i(0,0,-1), vec3i(1,1,0), vec3i(-1,-1,0), vec3i(1,-1,0), vec3i(-1,1,0), vec3i(1,0,1), vec3i(-1,0,-1), vec3i(1,0,-1), vec3i(-1,0,1), vec3i(0,1,1), vec3i(0,-1,-1), vec3i(0,1,-1), vec3i(0,-1,1));
const O = array<u32, 19>(0,2,1,4,3,6,5,8,7,10,9,12,11,14,13,16,15,18,17);
fn wt(i: u32) -> f32 { if (i == 0u) { return 1./3.; } if (i < 7u) { return 1./18.; } return 1./36.; }
fn at(c: vec3i) -> u32 { return (u32(c.z) * P.dims.y + u32(c.y)) * P.dims.x + u32(c.x); }
fn wpos(c: vec3i) -> vec3f { return P.origin.xyz + (vec3f(c) + .5) * P.origin.w; }
fn solid(c: vec3i) -> bool { let p = wpos(c); if (p.y < 0.) { return true; } let t = (p.xz / ${MAP}. + .5) * 2048.; if (t.x < 0. || t.y < 0. || t.x >= 2048. || t.y >= 2048.) { return false; } return textureLoad(heights, vec2i(t), 0).x > p.y; }
fn feq(i: u32, rho: f32, u: vec3f) -> f32 { let cu = dot(vec3f(C[i]), u); return wt(i) * rho * (1. + 3. * cu + 4.5 * cu * cu - 1.5 * dot(u, u)); }
fn gust(p: vec3f, t: f32) -> vec3f { // divergence-free travelling eddies, 18 to 150 m across
  var g = vec3f(0.); var k = .042; var a = .5; for (var i = 0; i < 4; i++) { let f = f32(i); let q = p * k + vec3f(t * (.21 + f * .13), f * 7.1, -t * (.17 + f * .09)); g += a * vec3f(sin(q.z + 1.7 * sin(q.y + f)), .75 * sin(q.x + 1.3 * sin(q.z * .8)), sin(q.x * .9 + q.y + f * 2.1)); k *= 2.03; a *= .62; }
  return g; }
fn target_(c: vec3i) -> vec3f { let p = wpos(c); 
  if (P.live < .5) { let h = max(p.y, 2.); return vec3f(${CITY.wind.map(v => v.toFixed(4)).join(', ')}) * 2.7 * pow(h / 10., .22) * P.scale; }
  let b = textureSampleLevel(base, smp, vec3f(p.x / ${MAP}. + .5, p.y / ${TOP}., p.z / ${MAP}. + .5), 0.).xyz; let s = length(b);
  var v = b * (1. + .22 * sin(P.time * .37) * sin(P.time * .113 + 1.)) + gust(p, P.time) * (.25 + s * .30); v.y *= smoothstep(0., 12., p.y); return clamp(v * P.scale, vec3f(-.2), vec3f(.2)); }
@compute @workgroup_size(8, 8, 4) fn step(@builtin(global_invocation_id) gid: vec3u) {
  if (any(gid >= P.dims.xyz)) { return; }
  let c = vec3i(gid); let D = vec3i(P.dims.xyz); let self_ = at(c); let N = P.dims.x * P.dims.y * P.dims.z;
  if (solid(c)) { for (var i = 0u; i < 19u; i++) { dst[i * N + self_] = wt(i); } textureStore(outT, c, vec4f(0.)); return; }
  let here = c + P.shift.xyz; let known = all(here >= vec3i(0)) && all(here < D); let tgt = target_(c);
  var f: array<f32, 19>; var rho = 0.; var u = vec3f(0.);
  for (var i = 0u; i < 19u; i++) { let q = c - C[i]; let o = here - C[i]; var v: f32;
    if (known && solid(q)) { v = src[O[i] * N + at(here)]; } else if (all(o >= vec3i(0)) && all(o < D)) { v = src[i * N + at(o)]; } else { v = feq(i, 1., tgt); }
    f[i] = v; rho += v; u += v * vec3f(C[i]); }
  rho = clamp(rho, .8, 1.2); u = clamp(u / rho, vec3f(-.25), vec3f(.25));
  // sponge towards the driving flow at the edges of the box
  let e = min(c, D - 1 - c); let ed = f32(min(min(e.x, e.z), select(1000, D.y - 1 - c.y, true))); let sp = select(0., .35, ed < 1.) + .08 * smoothstep(7., 1., ed); let gentle = select(0., .004, P.live > .5);
  var un = mix(u, tgt, clamp(sp + gentle, 0., 1.));
  let p = wpos(c); for (var k = 0u; k < u32(P.ncars); k++) { let a = P.cars[k]; let d = p - a.pos.xyz; let l = vec3f(d.x * a.pos.w - d.z * a.half.w, d.y, d.x * a.half.w + d.z * a.pos.w); // yaw as cos, sin
    let q = abs(l) - a.half.xyz - P.origin.w * .35; if (all(q < vec3f(0.))) { un = a.vel.xyz * P.scale; } }
  var pi = array<f32, 6>(0., 0., 0., 0., 0., 0.); for (var i = 0u; i < 19u; i++) { let n = f[i] - feq(i, rho, u); let v = vec3f(C[i]); pi[0] += n * v.x * v.x; pi[1] += n * v.y * v.y; pi[2] += n * v.z * v.z; pi[3] += n * v.x * v.y; pi[4] += n * v.y * v.z; pi[5] += n * v.x * v.z; }
  let q = sqrt(pi[0]*pi[0] + pi[1]*pi[1] + pi[2]*pi[2] + 2. * (pi[3]*pi[3] + pi[4]*pi[4] + pi[5]*pi[5])); let t0 = .5065; let tau = .5 * (t0 + sqrt(t0 * t0 + 25.4 * .028 * q / rho));
  for (var i = 0u; i < 19u; i++) { dst[i * N + self_] = f[i] - (f[i] - feq(i, rho, u)) / tau + feq(i, rho, un) - feq(i, rho, u); }
  let U = un / P.scale; if (P.live < .5) { if (P.time > 0.) { avg[self_] += vec4f(U, 1.); } } else { textureStore(outT, c, vec4f(U, length(un - tgt) / P.scale)); }
}
@compute @workgroup_size(8, 8, 4) fn init(@builtin(global_invocation_id) gid: vec3u) { if (any(gid >= P.dims.xyz)) { return; } let c = vec3i(gid); let N = P.dims.x * P.dims.y * P.dims.z; let u = target_(c); for (var i = 0u; i < 19u; i++) { dst[i * N + at(c)] = select(feq(i, 1., u), wt(i), solid(c)); } }
`
const PROBE = /* wgsl */`
struct Q { origin: vec4f, size: vec4f, p: array<vec4f, 8> }
@group(0) @binding(0) var<uniform> q: Q; @group(0) @binding(1) var t: texture_3d<f32>; @group(0) @binding(2) var s: sampler; @group(0) @binding(3) var<storage, read_write> o: array<vec4f, 8>;
@compute @workgroup_size(1) fn main() { for (var i = 0; i < 8; i++) { o[i] = textureSampleLevel(t, s, (q.p[i].xyz - q.origin.xyz) / q.size.xyz, 0.); } }`

const gpuTex = (r: THREE.WebGPURenderer, t: any): GPUTexture => { (r as any).initTexture(t); return (r.backend as any).get(t).texture }
class Solver {
  dev: GPUDevice; f: GPUBuffer[]; ub: GPUBuffer; pd = new ArrayBuffer(80 + MAXCARS * 48); F = new Float32Array(this.pd); I = new Int32Array(this.pd); avg: GPUBuffer; pipe: Record<string, GPUComputePipeline> = {}; bg: GPUBindGroup[]; k = 0; dims: number[]
  constructor(r: THREE.WebGPURenderer, dims: number[], dx: number, live: boolean, base: GPUTexture, out: GPUTexture) {
    this.dev = (r.backend as any).device; this.dims = dims; const d = this.dev, n = dims[0] * dims[1] * dims[2], U = GPUBufferUsage
    this.f = [0, 1].map(() => d.createBuffer({ size: n * 19 * 4, usage: U.STORAGE })); this.avg = d.createBuffer({ size: live ? 16 : n * 16, usage: U.STORAGE | U.COPY_SRC }); this.ub = d.createBuffer({ size: this.pd.byteLength, usage: U.UNIFORM | U.COPY_DST })
    const m = d.createShaderModule({ code: WGSL }), S = GPUShaderStage.COMPUTE, l = d.createBindGroupLayout({ entries: [{ binding: 0, visibility: S, buffer: {} }, { binding: 1, visibility: S, buffer: { type: 'read-only-storage' } }, { binding: 2, visibility: S, buffer: { type: 'storage' } }, { binding: 3, visibility: S, texture: { sampleType: 'unfilterable-float' } }, { binding: 4, visibility: S, texture: { viewDimension: '3d' } }, { binding: 5, visibility: S, sampler: {} }, { binding: 6, visibility: S, buffer: { type: 'storage' } }, { binding: 7, visibility: S, storageTexture: { format: 'rgba16float', viewDimension: '3d' } }] })
    const layout = d.createPipelineLayout({ bindGroupLayouts: [l] }); for (const e of ['step', 'init']) this.pipe[e] = d.createComputePipeline({ layout, compute: { module: m, entryPoint: e } })
    const smp = d.createSampler({ minFilter: 'linear', magFilter: 'linear' }), hv = gpuTex(r, heightTex).createView()
    this.bg = [0, 1].map(i => d.createBindGroup({ layout: l, entries: [{ binding: 0, resource: { buffer: this.ub } }, { binding: 1, resource: { buffer: this.f[i] } }, { binding: 2, resource: { buffer: this.f[1 - i] } }, { binding: 3, resource: hv }, { binding: 4, resource: base.createView() }, { binding: 5, resource: smp }, { binding: 6, resource: { buffer: this.avg } }, { binding: 7, resource: out.createView() }] }))
    this.I.set([0, 0, 0, 0, ...dims, 0], 4); this.F[3] = dx; this.F[14] = live ? 1 : 0
  }
  run(enc: GPUCommandEncoder, entry: string) { const p = enc.beginComputePass(); p.setPipeline(this.pipe[entry]); p.setBindGroup(0, this.bg[this.k]); p.dispatchWorkgroups(Math.ceil(this.dims[0] / 8), Math.ceil(this.dims[1] / 8), Math.ceil(this.dims[2] / 4)); p.end(); this.k = 1 - this.k }
}
const store3 = (x: number, y: number, z: number) => { const t = new (THREE as any).Storage3DTexture(x, y, z); t.type = THREE.HalfFloatType; t.format = THREE.RGBAFormat; t.generateMipmaps = false; return t }
export const BASE = [256, LAYERS, 256]

export async function bakeCityWind(r: THREE.WebGPURenderer, progress: (f: number) => void, steps = 14000): Promise<Uint16Array> {
  const dummy = gpuTex(r, store3(1, 1, 1)), dummy2 = gpuTex(r, store3(...(BASE as [number, number, number]))), s = new Solver(r, BASE, MAP / 256, false, dummy, dummy2), d = s.dev
  s.F[0] = -MAP / 2; s.F[1] = 0; s.F[2] = -MAP / 2; s.F[12] = 0.018; s.F[13] = 0; d.queue.writeBuffer(s.ub, 0, s.pd)
  let e = d.createCommandEncoder(); s.run(e, 'init'); d.queue.submit([e.finish()])
  for (let i = 0; i < steps; i += 50) { if (i >= steps * 0.55) s.F[13] = 1; d.queue.writeBuffer(s.ub, 0, s.pd); e = d.createCommandEncoder(); for (let k = 0; k < 50; k++) s.run(e, 'step'); d.queue.submit([e.finish()]); await d.queue.onSubmittedWorkDone(); progress(i / steps) }
  const n = BASE[0] * BASE[1] * BASE[2], rb = d.createBuffer({ size: n * 16, usage: GPUBufferUsage.COPY_DST | GPUBufferUsage.MAP_READ }); e = d.createCommandEncoder(); e.copyBufferToBuffer(s.avg, 0, rb, 0, n * 16); d.queue.submit([e.finish()]); await rb.mapAsync(GPUMapMode.READ)
  const a = new Float32Array(rb.getMappedRange()), o = new Uint16Array(n * 4); for (let i = 0; i < n; i++) { const w = Math.max(a[i * 4 + 3], 1); for (let k = 0; k < 3; k++) o[i * 4 + k] = THREE.DataUtils.toHalfFloat(a[i * 4 + k] / w) }
  return o
}

/** The baked field, from the steps scripts/pack.mjs left of it. */
export function unpackWind(p: Pack<{ size: number[], step: number }>) {
  const [X, Y, Z] = p.meta.size, n = X * Y * Z, o = new Uint16Array(n * 4), q = new Int32Array(n), half = new Map<number, number>()
  for (let k = 0; k < 3; k++) {
    const r = p.steps('xyz'[k])
    for (let z = 0, i = 0; z < Z; z++) for (let y = 0; y < Y; y++) for (let x = 0; x < X; x++, i++) {
      const a = x ? 1 : 0, b = y ? X : 0, c = z ? X * Y : 0, d = r[i]
      let v = d >> 1 ^ -(d & 1); if (a) v += q[i - 1]; if (b) v += q[i - b]; if (c) v += q[i - c]; if (a && b) v -= q[i - 1 - b]; if (a && c) v -= q[i - 1 - c]; if (b && c) v -= q[i - b - c]; if (a && b && c) v += q[i - 1 - b - c]
      q[i] = v; let h = half.get(v); if (h === undefined) half.set(v, h = THREE.DataUtils.toHalfFloat(v * p.meta.step)); o[i * 4 + k] = h
    }
  }
  return o
}

const N = PHONE ? [56, 40, 56] : [80, 56, 80], DX = 1.5
const uOrigin = uniform(new THREE.Vector3()); let baseTex: THREE.Data3DTexture, liveTex: any
/** Air velocity (m/s) anywhere in the city: live solver near the plane, baked field elsewhere. */
export const windAt = Fn(([p]: any) => {
  const q = p.sub(uOrigin).div(vec3(N[0] * DX, N[1] * DX, N[2] * DX)).toVar(), a = abs(q.sub(0.5)).toVar(), b = texture3D(baseTex, vec3(p.x.div(MAP).add(0.5), p.y.div(TOP), p.z.div(MAP).add(0.5))).level(0)
  return select(max(max(a.x, a.y), a.z).lessThan(0.48), texture3D(liveTex, q).level(0), vec4(b.xyz, 0))
})
export class LiveWind {
  s: Solver; cell = [0, 0, 0]; t = 0; probe: GPUComputePipeline; pub: GPUBuffer; pbg: GPUBindGroup; po: GPUBuffer; ring: { b: GPUBuffer, busy: boolean }[]; pv = new Float32Array(40); samples = new Float32Array(32); fresh = false; first = true
  constructor(r: THREE.WebGPURenderer, base: Uint16Array) {
    baseTex = new THREE.Data3DTexture(base, BASE[0], BASE[1], BASE[2]); baseTex.type = THREE.HalfFloatType; baseTex.format = THREE.RGBAFormat; baseTex.minFilter = baseTex.magFilter = THREE.LinearFilter; baseTex.needsUpdate = true; once(baseTex); liveTex = store3(N[0], N[1], N[2])
    const out = gpuTex(r, liveTex); this.s = new Solver(r, N, DX, true, gpuTex(r, baseTex), out); this.s.F[12] = 1 / 60 / DX; const d = this.s.dev, U = GPUBufferUsage
    this.probe = d.createComputePipeline({ layout: 'auto', compute: { module: d.createShaderModule({ code: PROBE }), entryPoint: 'main' } }); this.pub = d.createBuffer({ size: 160, usage: U.UNIFORM | U.COPY_DST }); this.po = d.createBuffer({ size: 128, usage: U.STORAGE | U.COPY_SRC })
    this.ring = [0, 1, 2, 3].map(() => ({ b: d.createBuffer({ size: 128, usage: U.COPY_DST | U.MAP_READ }), busy: false }))
    this.pbg = d.createBindGroup({ layout: this.probe.getBindGroupLayout(0), entries: [{ binding: 0, resource: { buffer: this.pub } }, { binding: 1, resource: out.createView() }, { binding: 2, resource: d.createSampler({ minFilter: 'linear', magFilter: 'linear' }) }, { binding: 3, resource: { buffer: this.po } }] })
  }
  /** Advances the solver by whole 1/60 s ticks and requests wind at the given points. */
  update(ticks: number, at: THREE.Vector3, vel: THREE.Vector3, probes: THREE.Vector3[], traffic?: Traffic) {
    const s = this.s, d = s.dev, want = [at.x + vel.x * 1.2, Math.max(at.y + vel.y * 1.5, N[1] * DX * 0.5 - 1.5), at.z + vel.z * 1.2].map((v, i) => Math.round(v / DX) - N[i] / 2); if (want[1] < -1) want[1] = -1
    if (this.first || want.some((w, i) => Math.abs(w - this.cell[i]) > 40)) { this.cell = want; this.first = true }
    for (let k = 0; k < Math.max(ticks, this.first ? 90 : 0); k++) {
      const sh = want.map((w, i) => Math.max(-2, Math.min(2, w - this.cell[i]))); this.cell = this.cell.map((c, i) => c + sh[i]); this.t += 1 / 60; s.I.set(sh, 4); for (let i = 0; i < 3; i++) s.F[i] = this.cell[i] * DX; s.F[13] = this.t
      let n = 0; if (traffic) for (const c of traffic.nearCars) { if (n >= MAXCARS) break; if (Math.abs(c.v) < 0.5 || Math.hypot(c.cur[0] - at.x, c.cur[2] - at.z) > 70 || at.y > 90) continue; const o = 16 + n * 12, a = c.cur[3], cs = Math.cos(a), sn = Math.sin(a); s.F.set([c.cur[0], c.hh / 2, c.cur[2], cs, c.len / 2, c.hh / 2, c.hw, sn, cs * c.v, 0, -sn * c.v, 0], o); n++ }
      s.F[15] = n; d.queue.writeBuffer(s.ub, 0, s.pd); const e = d.createCommandEncoder(); if (this.first) { s.run(e, 'init'); this.first = false } s.run(e, 'step'); d.queue.submit([e.finish()])
    }
    uOrigin.value.set(this.cell[0] * DX, this.cell[1] * DX, this.cell[2] * DX)
    const free = this.ring.find(b => !b.busy); if (!free) return
    this.pv.set([this.cell[0] * DX, this.cell[1] * DX, this.cell[2] * DX, 0, N[0] * DX, N[1] * DX, N[2] * DX, 0]); probes.forEach((p, i) => this.pv.set([p.x, p.y, p.z, 0], 8 + i * 4)); d.queue.writeBuffer(this.pub, 0, this.pv)
    const e = d.createCommandEncoder(), p = e.beginComputePass(); p.setPipeline(this.probe); p.setBindGroup(0, this.pbg); p.dispatchWorkgroups(1); p.end(); e.copyBufferToBuffer(this.po, 0, free.b, 0, 128); d.queue.submit([e.finish()]); free.busy = true
    free.b.mapAsync(GPUMapMode.READ).then(() => { this.samples.set(new Float32Array(free.b.getMappedRange())); free.b.unmap(); free.busy = false; this.fresh = true }, () => { free.busy = false })
  }
}
