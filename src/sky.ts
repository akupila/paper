import * as THREE from 'three/webgpu'
import { T } from './tsl'
import { PHONE } from './touch'
import { sunDir, skySun } from './env'
import { WX } from './weather'
const { wgslFn, Fn, vec2, vec3, vec4, float, uv, texture, texture3D, textureStore, uvec3, globalId, uniform, atan, sqrt, max, abs, fract, normalize, dot, smoothstep, exp, mix, positionWorld, cameraPosition } = T

const tileNoise = wgslFn(`fn tileNoise(p: vec3f) -> vec4f {
  var pf = 0.; var a = .6; var f = 4.; for (var i = 0; i < 5; i++) { pf += a * grad(p, f); a *= .55; f *= 2.; }
  let w1 = worley(p, 4.) * .625 + worley(p, 8.) * .25 + worley(p, 16.) * .125;
  let w2 = worley(p, 12.) * .625 + worley(p, 24.) * .25 + worley(p, 40.) * .125;
  let pn = clamp(pf * .9 + .5, 0., 1.);
  return vec4f(clamp((pn - (w1 - 1.)) / (2. - w1) * 1.0, 0., 1.), w1, w2, pn); }
fn h3(p: vec3f) -> vec3f { var q = fract(p * vec3f(.1031, .1030, .0973)); q += dot(q, q.yxz + 33.33); return fract((q.xxy + q.yxx) * q.zyx); }
fn worley(p: vec3f, f: f32) -> f32 { let q = p * f; let i = floor(q); let u = fract(q); var d = 1.;
  for (var x = -1; x <= 1; x++) { for (var y = -1; y <= 1; y++) { for (var z = -1; z <= 1; z++) { let o = vec3f(f32(x), f32(y), f32(z)); let c = i + o; let w = c - floor(c / f) * f; let r = o + h3(w + 17.) - u; d = min(d, dot(r, r)); } } }
  return 1. - clamp(d, 0., 1.); }
fn grad(p: vec3f, f: f32) -> f32 { let q = p * f; let i = floor(q); let u = fract(q); let s = u * u * u * (u * (u * 6. - 15.) + 10.); var r = 0.;
  for (var k = 0; k < 8; k++) { let o = vec3f(f32(k & 1), f32((k >> 1) & 1), f32((k >> 2) & 1)); let c = i + o; let w = c - floor(c / f) * f; let g = h3(w + 5.) * 2. - 1.; let t = mix(1. - s, s, o); r += t.x * t.y * t.z * dot(g, u - o); }
  return r; }`)

// Single scattering with ozone plus an isotropic multiple-scattering estimate.
const atmosphere = wgslFn(`fn atmosphere(dirIn: vec3f, sun: vec3f) -> vec3f {
  let dir = normalize(vec3f(dirIn.x, max(dirIn.y, .0005), dirIn.z)); let R = 6360000.; let o = vec3f(0., R + 200., 0.); let L = min(shell(o, dir, R + 70000.), 600000.);
  var od = vec3f(0.); var sum = vec3f(0.); var ms = vec3f(0.); let mu = dot(dir, sun); let g = .8; var prev = 0.;
  let pr = .0597 * (1. + mu * mu); let pm = .1194 * (1. - g * g) * (1. + mu * mu) / ((2. + g * g) * pow(1. + g * g - 2. * g * mu, 1.5));
  for (var i = 0; i < 40; i++) { let t1 = L * pow(f32(i + 1) / 40., 2.); let ds = t1 - prev; let p = o + dir * (prev + ds * .5); prev = t1;
    let h = length(p) - R; let d = dens(h); od += d * ds * .5; let l2 = shell(p, sun, R + 70000.); var ol = vec3f(0.); var pv = 0.;
    for (var j = 0; j < ${WX.below ? 24 : 10}; j++) { let s1 = l2 * pow(f32(j + 1) / ${WX.below ? 24 : 10}., 1.6); let q = p + sun * (pv + s1) * .5; ol += dens(length(q) - R) * (s1 - pv); pv = s1; }
    let tv = exp(-ext(od)); let tr = tv * exp(-ext(ol)); let br = vec3f(5.8e-6, 13.5e-6, 33.1e-6) * d.x; let bm = vec3f(8.2e-6) * d.y;
    sum += tr * (br * pr + bm * pm) * ds; ms += tv * exp(-ext(ol) * .45) * (br + bm) * ds * .024; od += d * ds * .5; }
  return (sum + ms) * 20. * vec3f(${WX.gain.map(x => x.toFixed(3)).join(', ')}); }
fn dens(h0: f32) -> vec3f { let h = max(h0, -15000.); return vec3f(exp(-h / 8000.), exp(-h / 1200.) * ${WX.mie.toFixed(3)}, max(0., 1. - abs(h - 25000.) / 15000.)); }
fn ext(d: vec3f) -> vec3f { return vec3f(5.8e-6, 13.5e-6, 33.1e-6) * d.x + vec3f(9e-6) * d.y + vec3f(.65e-6, 1.88e-6, .085e-6) * d.z; }
fn shell(o: vec3f, d: vec3f, r: f32) -> f32 { let b = dot(o, d); let c = dot(o, o) - r * r; return -b + sqrt(max(0., b * b - c)); }`)

const v3 = (c: number[]) => `vec3f(${c.map(x => x.toFixed(3)).join(', ')})`
const hg = wgslFn(`fn hg(mu: f32, g: f32) -> f32 { return .0796 * (1. - g * g) / pow(1. + g * g - 2. * g * mu, 1.5); }`)

const clouds = wgslFn(`fn clouds(dir: vec3f, sun: vec3f, sky: vec3f, n: texture_3d<f32>, s: sampler, jitter: f32) -> vec3f {
  var col = sky; if (dir.y < .004) { return col; }
  let mu = dot(dir, sun); let R = 6360000.;
  let hit = vec2f(-R * dir.y + sqrt(R * R * dir.y * dir.y + 2. * R * 1900.), -R * dir.y + sqrt(R * R * dir.y * dir.y + 2. * R * 3400.));
  // cirrus: thin, wind-combed ice sheets high above
  let tc = min(-R * dir.y + sqrt(R * R * dir.y * dir.y + 2. * R * 8500.), 260000.); let pc = dir.xz * tc; let ca = vec2f(pc.x * .83 + pc.y * .55, -pc.x * .55 + pc.y * .83);
  let warp = textureSampleLevel(n, s, vec3f(pc / 60000., .3), 0.).w; let f1 = textureSampleLevel(n, s, vec3f(ca.x / 110000. + warp * .10, ca.y / 34000. + warp * .10, .71), 0.).w; let f2 = textureSampleLevel(n, s, vec3f(ca.x / 42000., ca.y / 9000. + warp * .25, .37), 0.).w; let f3 = textureSampleLevel(n, s, vec3f(ca.x / 15000., ca.y / 3300. + warp * .5, .1), 0.).w;
  let ci = smoothstep(.46, .74, f1) * (.12 + .88 * smoothstep(.38, .72, f2 * .6 + f3 * .4)); let cfade = exp(-tc / 130000.);
  col = mix(col, ${v3(WX.cirrusSun)} * (.13 + 1.1 * hg(mu, .72) + .12 * hg(mu, .2)) + sky * .55, ci * ${WX.cirrus.toFixed(3)} * cfade);
  if (hit.x > 90000.) { return col; }
  let N = 120; let len = min(hit.y - hit.x, 14000.); let dt = len / f32(N); var T = 1.; var acc = vec3f(0.); var t = hit.x + dt * jitter; var tw = 0.; var ts = 0.;
  let ph = mix(hg(mu, .78), hg(mu, -.18), .45) + .025;
  for (var i = 0; i < N; i++) { let x = dir * t; let p = vec3f(x.x, x.y + dot(x.xz, x.xz) / (2. * R), x.z); let d = cdens(p, n, s, true);
    if (d > 0.) { var od = 0.; var st = 40.; var q = p; for (var j = 0; j < 7; j++) { q += sun * st; od += cdens(q, n, s, j < 3) * st; st *= 1.75; }
      let hf = clamp((p.y - 1900.) / 1500., 0., 1.); let sunL = ${v3(WX.cloudSun)} * (exp(-od) * ph * 5.5 + exp(-od * .22) * .085 + exp(-od * .06) * .022);
      let amb = mix(${v3(WX.cloudLow)}, ${v3(WX.cloudHigh)}, hf) * .85; let a = 1. - exp(-d * dt); acc += T * a * (sunL + amb); ts += t * a * T; tw += a * T; T *= 1. - a; if (T < .01) { break; } }
    t += dt; }
  if (tw > 0.) { let far = exp(-(ts / tw) / 19000.); return mix(col, acc + col * T, far); }
  return col; }
fn cdens(p: vec3f, n: texture_3d<f32>, s: sampler, detail: bool) -> f32 {
  let hf = (p.y - 1900.) / 1500.; if (hf < 0. || hf > 1.) { return 0.; }
  let q = p + vec3f(3100., 0., 5200.);
  let cov = textureSampleLevel(n, s, vec3f(q.x, 0., q.z) / 42000., 0.).w * .65 + textureSampleLevel(n, s, vec3f(q.z, 900., q.x) / 17000., 0.).w * .35;
  let c = smoothstep(${WX.cover[0].toFixed(3)}, ${WX.cover[1].toFixed(3)}, cov); if (c <= 0.) { return 0.; }
  let sh = smoothstep(0., .12, hf) * smoothstep(1., .35, hf / max(.25, c));
  let b = textureSampleLevel(n, s, q / vec3f(9000., 6200., 9000.), 0.); var d = clamp((b.x * sh - (1. - c * .72)) / (c * .72 + .001), 0., 1.);
  if (d <= 0.) { return 0.; }
  if (detail) { let e = textureSampleLevel(n, s, q / 1500., 0.); d = clamp((d - (1. - e.z) * .34) / .66, 0., 1.); }
  return d * .014; }`, [hg])

/** The sky dome is stored with sqrt-spaced elevation so the horizon, where the drama is, gets most texels. */
export const skyUV = (d: any) => vec2(fract(atan(d.z, d.x).div(6.2831853).add(1)), sqrt(max(d.y, 0)).mul(0.985).add(0.0075))
let skyTex: any, hazeTex: any
/** Tiling 3D cloud noise, reused by the fog */
export let noiseTex: any
/** Cloudless atmosphere, used for aerial perspective so single clouds never tint the distance. */
export const hazeRadiance = (d: any) => texture(hazeTex.texture, skyUV(d)).level(0).rgb
export const skyRadiance = (d: any, lod: any = 0) => texture(skyTex.texture, skyUV(d)).level(lod).rgb

export async function bakeSky(renderer: THREE.WebGPURenderer, progress: (f: number) => void) {
  const S = 128, noise: any = new (THREE as any).Storage3DTexture(S, S, S)
  noise.wrapS = noise.wrapT = noise.wrapR = THREE.RepeatWrapping; noise.generateMipmaps = false; noiseTex = noise
  await renderer.computeAsync(Fn(() => { textureStore(noise, globalId, tileNoise(vec3(globalId).add(0.5).div(S))).toWriteOnly() })().compute([S / 4, S / 4, S / 4] as any, [4, 4, 4]))

  const W = PHONE ? 4096 : 8192, H = W / 4
  const opts = { type: THREE.HalfFloatType, depthBuffer: false, wrapS: THREE.RepeatWrapping, minFilter: THREE.LinearMipmapLinearFilter, magFilter: THREE.LinearFilter } as const
  skyTex = new THREE.RenderTarget(W, H, { ...opts, generateMipmaps: true })
  const dir = Fn(() => { const p = uv(), e = p.y.sub(0.0075).div(0.985).clamp(0, 1), y = e.mul(e), a = p.x.mul(6.2831853), r = sqrt(max(float(1).sub(y.mul(y)), 0)); return vec3(a.cos().mul(r), y, a.sin().mul(r)) })
  const mat = new THREE.NodeMaterial(); const quad = new THREE.QuadMesh(mat); const n3 = texture3D(noise)
  const jit = wgslFn(`fn jit(p: vec2f) -> f32 { return fract(52.9829189 * fract(dot(p, vec2f(.06711056, .00583715)))); }`)
  mat.fragmentNode = Fn(() => { const d = normalize(dir()).toVar(); const s = atmosphere(d, skySun); return vec4(clouds(d, skySun, s, n3, T.sampler(n3), jit(T.screenCoordinate.xy)), 1) })()
  hazeTex = new THREE.RenderTarget(512, 128, { type: THREE.HalfFloatType, depthBuffer: false, wrapS: THREE.RepeatWrapping }); const hm = new THREE.NodeMaterial(); hm.fragmentNode = Fn(() => vec4(atmosphere(normalize(dir()), skySun), 1))()
  renderer.setRenderTarget(hazeTex); new THREE.QuadMesh(hm).render(renderer)
  const ac = renderer.autoClear; renderer.autoClear = false; skyTex.scissorTest = true
  const N = PHONE ? 64 : 32   // must divide H, or fractional scissors leave seams
  for (let i = 0; i < N; i++) {     // strips keep each submit short, so the browser never stalls
    skyTex.scissor.set(0, i * H / N, W, H / N);
    renderer.setRenderTarget(skyTex); quad.render(renderer); await (renderer.backend as any).device.queue.onSubmittedWorkDone(); progress(i / N)
  }
  renderer.setRenderTarget(null); renderer.autoClear = ac; skyTex.scissorTest = false
}

/** Sky seen by the camera: baked dome, plus the sun disc and its aureole. */
export function makeSkyMesh() {
  const m = new THREE.MeshBasicNodeMaterial({ side: THREE.BackSide, depthWrite: false, fog: false })
  m.colorNode = Fn(() => {
    const d = normalize(positionWorld.sub(cameraPosition)).toVar(), mu = dot(d, sunDir).toVar(), c = skyRadiance(d).toVar()
    const veil = exp(max(0, float(1).sub(mu)).mul(-900)).mul(5)
    const disc = smoothstep(0.999945, 0.99996, mu).mul(520)
    return c.add(vec3(...WX.disc).mul(veil.add(disc)))
  })()
  const mesh = new THREE.Mesh(new THREE.SphereGeometry(11000, 64, 32), m); mesh.renderOrder = 10; mesh.frustumCulled = false
  mesh.onBeforeRender = (_r, _s, cam) => { mesh.position.copy(cam.position); mesh.updateMatrixWorld() }
  return mesh
}
