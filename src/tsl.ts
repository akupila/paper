// TSL's node typings fight heavily chained shader code, so shader modules use this untyped view.
import * as raw from 'three/tsl'
const R = raw as any
/** Every uniform here is a global: one value for the whole render. Declared as such they share one small buffer; three.js would otherwise write a copy for every object, every frame. */
export const T = { ...R, uniform: (...a: any[]) => R.uniform(...a).setGroup(R.renderGroup) } as any
