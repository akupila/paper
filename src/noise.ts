import { T } from './tsl'
const { wgslFn, interleavedGradientNoise, screenCoordinate, fract, float } = T
import { uFrame } from './env'

export const hash12 = wgslFn(`fn hash12(p: vec2f) -> f32 { var q = fract(vec3f(p.xyx) * .1031); q += dot(q, q.yzx + 33.33); return fract((q.x + q.y) * q.z); }`)
export const hash22 = wgslFn(`fn hash22(p: vec2f) -> vec2f { var q = fract(vec3f(p.xyx) * vec3f(.1031, .1030, .0973)); q += dot(q, q.yzx + 33.33); return fract((q.xx + q.yz) * q.zy); }`)
export const hash33 = wgslFn(`fn hash33(p: vec3f) -> vec3f { var q = fract(p * vec3f(.1031, .1030, .0973)); q += dot(q, q.yxz + 33.33); return fract((q.xxy + q.yxx) * q.zyx); }`)
/** Smooth 2D value noise */
export const vnoise = wgslFn(`fn vnoise(p: vec2f) -> f32 { let i = floor(p); var f = fract(p); f = f * f * (3. - 2. * f);
  return mix(mix(hash12(i), hash12(i + vec2f(1., 0.)), f.x), mix(hash12(i + vec2f(0., 1.)), hash12(i + vec2f(1., 1.)), f.x), f.y); }`, [hash12])
/** Screen-space noise, decorrelated over time */
export const ign = () => fract(interleavedGradientNoise(screenCoordinate.xy).add(float(uFrame).mul(0.61803399)))
