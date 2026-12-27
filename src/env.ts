import * as THREE from 'three/webgpu'
import { T } from './tsl'
import { WX } from './weather'
const { vec3, uniform, normalize } = T

const az = THREE.MathUtils.degToRad(WX.az), el = THREE.MathUtils.degToRad(WX.el)
/** Direction towards the sun. Fixed: everything the sun touches is baked once at load. */
export const SUN = new THREE.Vector3(Math.sin(az) * Math.cos(el), Math.sin(el), -Math.cos(az) * Math.cos(el)).normalize()
/** Where the sky model has the sun: after sunset, below the horizon. */
const se = THREE.MathUtils.degToRad(WX.below ? -WX.below : WX.el)
export const skySun = vec3(Math.sin(az) * Math.cos(se), Math.sin(se), -Math.cos(az) * Math.cos(se))
export const sunDir = vec3(SUN.x, SUN.y, SUN.z)
/** Irradiance of direct sun at ground level (sky model uses 20 at the top of the atmosphere). */
export const sunColor = vec3(...WX.sun)
export const uTime = uniform(0)
/** The time shown in the frame before. */
export const uBefore = uniform(0)
/** Wet surfaces trace reflections only where they reflect more than this share of light. Raised by the quality governor. */
export const uMirror = uniform(0.03)
/** Frame index, used to rotate sampling noise so temporal accumulation converges. */
export const uFrame = uniform(0)
/** Size of a finished pixel relative to a rendered one. Patterns are filtered for the finished picture; the upscaler gathers their detail over several frames. */
export const uFoot = uniform(1), uBias = uniform(0)
export const foot = (v: any) => T.fwidth(v).mul(uFoot)
/** Camera velocity in m/s, for streaks */
export const uCamVel = uniform(new THREE.Vector3())
export const uCam = uniform(new THREE.Vector3())
export const MAP = 3584
/** Share of the full draw distance for cars, trees and rooftop clutter. Lowered by the quality governor. */
export const detail3d = { k: 1 }
export const up = vec3(0, 1, 0)
export const tangentOf = (n: any) => normalize(vec3(n.z, 0, n.x.negate()))
