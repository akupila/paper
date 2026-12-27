import * as THREE from 'three/webgpu'
import TAAUNode from 'three/addons/tsl/display/TAAUNode.js'
import { T } from './tsl'
const { Fn, vec2, vec3, vec4, float, ivec2, uv, uniform, luminance, select, max, min, mix, smoothstep, floor, length, convertToTexture, If, safeHalfFloat } = T

const quad = new THREE.QuadMesh(undefined as any), size = new THREE.Vector2(); let kept: any
/** Temporal upscaling, built on three's TAAU node (camera jitter, reprojection and buffers) with a sharper resolve:
 *  - history is read through a Catmull-Rom filter. Bilinear reads blur it a little every frame, which in motion adds up to a soft picture;
 *  - alpha counts the samples behind each pixel, so freshly uncovered areas average quickly instead of keeping one noisy sample for a third of a second;
 *  - depth is compared as distance, so uncovered areas are recognised far away too;
 *  - a change of render resolution keeps the history, so quality steps are invisible. */
class Upscaler extends (TAAUNode as any) {
  k = { gamma: uniform(1.0), weight: uniform(0.03), hold: uniform(1.0), fresh: uniform(3), wide: uniform(1.8) }
  constructor(beauty: any, depth: any, vel: any, camera: THREE.Camera) { super(beauty, depth, vel, camera) }
  static get type() { return 'Upscaler' }
  updateBefore(frame: any) {
    const s = this as any, r = frame.renderer; s._cameraNearFar.value.set(s.camera.near, s.camera.far); r.getDrawingBufferSize(size); kept = (THREE as any).RendererUtils.resetRendererState(r, kept)
    const first = s._historyRenderTarget.width !== size.x || s._historyRenderTarget.height !== size.y; s.setSize(size.x, size.y)
    const h = s._historyRenderTarget; s._historyRenderTarget = s._resolveRenderTarget; s._resolveRenderTarget = h; s._historyTextureNode.value = s._historyRenderTarget.texture; s._textureNode.value = s._resolveRenderTarget.texture
    if (first) { r.setRenderTarget(s._historyRenderTarget); quad.material = s._seedMaterial; quad.render(r) }
    r.setRenderTarget(s._resolveRenderTarget); quad.material = s._resolveMaterial; quad.render(r); r.setRenderTarget(null)
    s._reprojection.update(r); (THREE as any).RendererUtils.restoreRendererState(r, kept)
  }
  setup(builder: any) {
    const out = super.setup(builder), s = this as any, K = this.k, hist = s._historyTextureNode, beauty = s.beautyNode, depth = s.depthNode, NEAR = 0.05
    s._resolveMaterial.fragmentNode = Fn(() => {
      const at = uv(), inS = vec2(beauty.size()).toVar(), outS = vec2(hist.size()).toVar(), pIn = at.mul(inS).toVar(), J = vec2(0.5).add(s._jitterOffset), tapF = pIn.sub(J).round().toVar(), top = inS.sub(1)
      // the nearest surface around this pixel decides how it moves, so silhouettes travel with their object (reversed depth: larger is nearer)
      const dn = float(-1).toVar(), df = float(2).toVar(), who = vec2(0).toVar()
      for (let y = -1; y <= 1; y++) for (let x = -1; x <= 1; x++) { const q = tapF.add(vec2(x, y)).clamp(vec2(0), top).toVar(), d = depth.load(ivec2(q)).r.toVar(); If(d.greaterThan(dn), () => { dn.assign(d); who.assign(q) }); df.assign(min(df, d)) }
      const mv = s.velocityNode.load(ivec2(who)).xy.mul(vec2(0.5, -0.5)).toVar(), from = at.sub(mv).toVar(), px = length(mv.mul(outS)).toVar()
      const onScreen = from.greaterThanEqual(0).all().and(from.lessThanEqual(1).all()), z = float(NEAR).div(max(dn, 1e-7)), was = (x: number, y: number) => s._reprojection.previousDepthNode.sample(from.add(vec2(x, y).div(inS))).r, zWas = float(NEAR).div(max(max(max(was(-0.6, -0.6), was(0.6, -0.6)), max(was(-0.6, 0.6), was(0.6, 0.6))), was(0, 0)).max(1e-7))      // a pixel around: what lay beside a moving outline borrowed its motion and holds nothing useful
      const uncovered = z.greaterThan(zWas.mul(1.08).add(0.4)), keep = onScreen.and(uncovered.not()).toVar()

      // this frame: Lanczos over the nine nearest jittered samples
      const ks = select(keep, outS.div(inS).min(K.wide), vec2(1)).toVar(), sum = vec3(0).toVar(), wsum = float(0).toVar(), m1 = vec3(0).toVar(), m2 = vec3(0).toVar(), lo = vec3(1e4).toVar(), hi = vec3(0).toVar(), soft = vec4(0).toVar()
      for (const [x, y] of [[0, 0], [-1, -1], [0, -1], [1, -1], [-1, 0], [1, 0], [-1, 1], [0, 1], [1, 1]]) {
        const tap = tapF.add(vec2(x, y)), c = safeHalfFloat(beauty.load(ivec2(tap.clamp(vec2(0), top)))).rgb.toVar(), dl0 = pIn.sub(tap.add(J)).toVar(), dl = dl0.mul(ks), g = dl0.dot(dl0).mul(-1.3).exp().div(luminance(c).add(1)), d2 = dl.dot(dl).toVar(), tp = d2.mul(0.25).oneMinus().max(0), w = d2.oneMinus().mul(tp).mul(tp).mul(tp).toVar()
        lo.assign(min(lo, c)); hi.assign(max(hi, c)); sum.addAssign(c.mul(w)); wsum.addAssign(w); m1.addAssign(c); m2.addAssign(c.mul(c)); soft.addAssign(vec4(c, 1).mul(g))
      }
      const some = wsum.greaterThan(1e-4), crisp = sum.div(max(wsum, 1e-4)).clamp(lo, hi), calm = soft.rgb.div(soft.a)

      // history: Catmull-Rom in five bilinear reads
      const sp = from.mul(outS), t1 = floor(sp.sub(0.5)).add(0.5).toVar(), f = sp.sub(t1).toVar(), w0 = f.mul(f.mul(f.mul(-0.5).add(1)).sub(0.5)).toVar(), w3 = f.mul(f).mul(f.mul(0.5).sub(0.5)).toVar(), w2 = f.mul(f.mul(f.mul(-1.5).add(2)).add(0.5)).toVar(), w12 = float(1).sub(w0).sub(w3).toVar()
      const p0 = t1.sub(1).div(outS), p3 = t1.add(2).div(outS), pc = t1.add(w2.div(w12)).div(outS).toVar(), H = (x: any, y: any) => safeHalfFloat(hist.sample(vec2(x, y)).level(0))
      const wa = w12.x.mul(w0.y), wb = w0.x.mul(w12.y), wc = w12.x.mul(w12.y), wd = w3.x.mul(w12.y), we = w12.x.mul(w3.y), hc = H(pc.x, pc.y).toVar()
      const old = max(H(pc.x, p0.y).rgb.mul(wa).add(H(p0.x, pc.y).rgb.mul(wb)).add(hc.rgb.mul(wc)).add(H(p3.x, pc.y).rgb.mul(wd)).add(H(pc.x, p3.y).rgb.mul(we)).div(wa.add(wb).add(wc).add(wd).add(we)), 0).toVar()

      const n = select(keep, hc.a.clamp(0, 40), 0).toVar(), gain = mix(1, select(some, wsum.mul(ks.x).mul(ks.y), 0).clamp(0, 2), smoothstep(0, 8, n)).toVar()      // how much this frame knows about this very pixel
      const now = select(some, mix(calm, crisp, smoothstep(0, 8, n)), calm).toVar()      // too few samples yet: a soft picture beats a noisy one
      // old colours that no longer fit their surroundings are pulled back; contrast finer than this frame can show is trusted while the picture moves slowly
      const mean = m1.div(9).toVar(), dev = m2.div(9).sub(mean.mul(mean)).max(0).sqrt().mul(K.gamma).add(1e-5).toVar(), off = old.sub(mean).toVar(), u = off.abs().div(dev), over = max(max(u.x, u.y), u.z), fit = mean.add(off.div(max(over, 1)))
      const ml = luminance(mean), detail = smoothstep(0, 0.2, luminance(now).sub(ml).abs().div(max(ml, 1e-4))).mul(smoothstep(24, 3, px)).mul(K.hold), past = mix(fit, old, detail)

      const a = select(n.lessThan(0.5), 1, max(K.weight.add(px.mul(0.0006)), K.fresh.div(n.add(K.fresh)).mul(0.6)).mul(gain).clamp(0, 1)), tone = (c: any) => float(1).div(luminance(c).add(1)), wn = a.mul(tone(now)), wo = a.oneMinus().mul(tone(past))
      return vec4(now.mul(wn).add(past.mul(wo)).div(max(wn.add(wo), 1e-5)), n.add(1).min(40))
    })()
    return out
  }
}
export const upscale = (beauty: any, depth: any, vel: any, camera: THREE.Camera): any => new (Upscaler as any)(convertToTexture(beauty), depth, vel, camera)
