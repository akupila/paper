import * as THREE from 'three/webgpu'
import { T } from './tsl'
import { uBias } from './env'
import { download } from './pack'
import { WX } from './weather'
import { CITY } from './city'
import { PHONE } from './touch'
import { once } from './unload'
const { texture, vec3, float } = T
export const LAYER = { brick: 0, stone: 1, concrete: 2, paving: 3, asphalt: 4, roof: 5, grass: 6, bark: 7 }
let D: THREE.DataArrayTexture, N: THREE.DataArrayTexture
export let foliageTex: THREE.Texture, leafTex: THREE.Texture, roomsTex: THREE.Texture

/** Phones load half-size pictures, see scripts/pack_phone.py. */
export const HALF = PHONE ? '-s' : ''
/** A picture as a texture, the first row at the bottom unless told otherwise, like three.js's own loader. */
export async function picture(b: Blob) { if (PHONE) { const t = new THREE.Texture(await createImageBitmap(b) as any); t.needsUpdate = true; return once(t) } const i = new Image(), u = URL.createObjectURL(b); i.src = u; await i.decode(); URL.revokeObjectURL(u); const t = new THREE.Texture(i); t.needsUpdate = true; return once(t) }
async function layers(url: string, srgb: boolean) {
  const bmp = await createImageBitmap(await download(url), { colorSpaceConversion: 'none' }), w = bmp.width, n = bmp.height / w
  const c = new OffscreenCanvas(w, bmp.height), g = c.getContext('2d', { willReadFrequently: true })!; g.drawImage(bmp, 0, 0)
  const t = new THREE.DataArrayTexture(new Uint8Array(g.getImageData(0, 0, w, bmp.height).data.buffer), w, w, n)
  t.format = THREE.RGBAFormat; t.wrapS = t.wrapT = THREE.RepeatWrapping; t.generateMipmaps = true; t.minFilter = THREE.LinearMipmapLinearFilter; t.magFilter = THREE.LinearFilter; t.anisotropy = 8
  if (srgb) t.colorSpace = THREE.SRGBColorSpace
  t.needsUpdate = true; return once(t)
}
/** Leaves are only fetched for a season that has them. */
const card = (name: string, needed: boolean) => needed ? download(`tex/${name}.webp`).then(picture) : Promise.resolve(new THREE.DataTexture(new Uint8Array(4), 1, 1) as THREE.Texture)
export async function loadTextures() {
  ;[D, N, foliageTex, leafTex, roomsTex] = await Promise.all([layers(`tex/detail${HALF}.avif`, true), layers(`tex/nr${HALF}.avif`, false), card('foliage', WX.trees !== 'bare'), card('leaf', WX.trees === 'autumn' && CITY.leaves > 0), download(`tex/rooms${HALF}.avif`).then(picture)]); roomsTex.colorSpace = THREE.SRGBColorSpace
  for (const t of [foliageTex, leafTex, roomsTex]) { t.anisotropy = 8; t.generateMipmaps = true; t.minFilter = THREE.LinearMipmapLinearFilter }
}
/** Albedo multiplier: neutral is 1 */
export const detail = (uv: any, layer: any) => texture(D, uv).depth(layer).bias(uBias).rgb.mul(4)
/** Tangent normal xy and roughness */
export const nrm = (uv: any, layer: any) => { const s = texture(N, uv).depth(layer).bias(uBias); return vec3(s.xy.mul(2).sub(1), s.z) }
export const one = float(1)
