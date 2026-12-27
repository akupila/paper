import { T } from './tsl'
import { vnoise } from './noise'
const { vec3, float, normalize, mix, smoothstep } = T

/** Fresh snow seen from above: near white, a little blue, with soft wind-packed waves. */
export const snowAlbedo = (xz: any) => vec3(0.80, 0.84, 0.90).mul(vnoise(xz.mul(1.3)).mul(0.06).add(vnoise(xz.mul(31)).mul(0.05)).add(0.90))
/** Its surface: drifts a stride long, grain a finger wide. `near` fades the grain out before it turns into noise. */
export const snowNormal = (n: any, xz: any, near: any = 1) => normalize(n.add(vec3(vnoise(xz.mul(0.8)).sub(0.5).mul(0.34).add(vnoise(xz.mul(19)).sub(0.5).mul(near).mul(0.22)), 0, vnoise(xz.mul(0.8).add(41)).sub(0.5).mul(0.34).add(vnoise(xz.mul(19).add(17)).sub(0.5).mul(near).mul(0.22)))))
/** How much snow clings to a face, from its slope; the edge of the cover wanders. */
export const snowCover = (ny: any, xz: any) => smoothstep(0.42, 0.68, ny.add(vnoise(xz.mul(3.1)).sub(0.5).mul(0.22)))
export const grain = (dist: any) => mix(1, 0, smoothstep(6, 40, float(dist)))
