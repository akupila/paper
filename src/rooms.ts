import { T } from './tsl'
import { roomsTex } from './textures'
import { WX } from './weather'
const { Fn, vec2, vec3, float, texture, clamp, abs, min, max, floor, dot, log2, pow } = T

/** Kinds of room in the picture made by scripts/rooms.py. */
export const ROOMS = 12, GAIN = WX.night ? 1.7 : 2.4
/** A room 6 m wide, 3.3 m high and 5 m deep behind an opening of the same size, as one picture taken from 5 m in front of it. `o` is where the line of sight enters, measured from the middle, `d` how far it moves sideways and up per metre into the room,
 *  `id` which of the 24 pictures, `flip` 1 or -1 to mirror it, `px` the size of a pixel in metres. Finds the wall, floor or ceiling the line meets and looks that point up. */
export const roomAt = Fn(([o, d, id, flip, px]: any) => {
  const hit = min(float(3).sub(o.x.mul(d.x.sign())).div(max(abs(d.x), 1e-3)), min(float(1.65).sub(o.y.mul(d.y.sign())).div(max(abs(d.y), 1e-3)), 5)).max(0).toVar(), f = float(5).div(hit.add(5)).toVar()
  const at = o.add(d.mul(hit)).mul(f).div(vec2(3, 1.65)), lod = clamp(log2(max(px.mul(107).mul(f), 0.01)), 0, 4).toVar(), inset = pow(2, lod).mul(0.75)
  const u = clamp(at.x.mul(flip).mul(0.5).add(0.5), inset.div(640), float(1).sub(inset.div(640))), v = clamp(at.y.mul(0.5).add(0.5), inset.div(352), float(1).sub(inset.div(352)))
  const c = texture(roomsTex, vec2(id.mod(4).add(u).div(4), float(1).sub(floor(id.div(4)).add(1).sub(v).div(6)))).level(lod).rgb.toVar(), l = dot(c, vec3(0.3, 0.6, 0.1));
  return c.mul(l.mul(l).mul(0.9).add(1))
})
