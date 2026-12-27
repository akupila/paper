import * as THREE from 'three/webgpu'
import { T } from './tsl'
import { ign } from './noise'
const { Fn, vec2, vec3, vec4, float, uniform, positionWorld, screenUV, texture, cameraViewMatrix, abs, max, pow, smoothstep, length, mix, If } = T

/** The plane's reflection in whatever wet surface lies beneath it: the plane alone, seen by the camera mirrored in that surface. */
const rt = new THREE.RenderTarget(16, 16, { type: THREE.HalfFloatType, depthBuffer: true }); rt.texture.minFilter = rt.texture.magFilter = THREE.LinearFilter
const uLevel = uniform(-1e4), uAbove = uniform(100), uAtPlane = uniform(new THREE.Vector3())
export const REACH = 9

/** Lays the reflection over a finished surface colour. `n` is the rippled normal, `deep` how still the water is, `v` the direction to the eye. */
export const withMirror = Fn(([col, n, deep, v]: any) => {
  const out = vec3(col).toVar(), P = positionWorld
  If(abs(P.y.sub(uLevel)).lessThan(0.3).and(length(P.xz.sub(uAtPlane.xz)).lessThan(uAbove.mul(4).add(3))), () => {
    // ripples shift the image, more so the higher the plane is above the water; rough film also spreads it
    const d = length(T.cameraPosition.sub(P)), h = uAbove.add(0.04), bend = cameraViewMatrix.mul(vec4(n.x, 0, n.z, 0)).xy.mul(vec2(1, -1)).mul(h).div(d).mul(0.9), spread = h.mul(mix(0.055, 0.008, deep)).div(d).add(0.0006), a0 = ign().mul(6.2832), acc = vec4(0).toVar()
    for (let i = 0; i < 6; i++) { const a = a0.add(i * 2.399963), q = Math.sqrt((i + 0.5) / 6); acc.addAssign(texture(rt.texture, screenUV.add(bend).add(vec2(a.cos(), a.sin().mul(1.6)).mul(spread).mul(q))).level(0)) }
    acc.divAssign(6)
    // a little stronger than bare water, so it reads from the chase camera's height
    const F = pow(float(1).sub(max(n.dot(v), 0.02)), 3).mul(0.78).add(0.20).mul(mix(0.70, 1, deep)).mul(smoothstep(REACH, REACH * 0.35, uAbove)).toVar()
    out.assign(out.mul(float(1).sub(acc.a.mul(F).mul(0.8))).add(acc.rgb.mul(F)))      // rgb is already weighted by coverage
  })
  return out
})

export function makeMirror(renderer: THREE.WebGPURenderer, plane: THREE.Mesh, solid: THREE.Material) {
  const scene = new THREE.Scene(), twin = new THREE.Mesh(plane.geometry, solid), cam = new THREE.PerspectiveCamera(), flip = new THREE.Matrix4(), size = new THREE.Vector2(), clear = new THREE.Color()
  twin.frustumCulled = false; twin.matrixAutoUpdate = twin.matrixWorldAutoUpdate = false; scene.add(twin); cam.matrixAutoUpdate = cam.matrixWorldAutoUpdate = false
  let empty = false
  return {
    /** `level` is the height of the surface below the plane. */
    render(camera: THREE.PerspectiveCamera, level: number) {
      const above = plane.position.y - level; uAbove.value = Math.max(0, above); uLevel.value = above < REACH ? level : -1e4; uAtPlane.value.copy(plane.position)
      if (above >= REACH || camera.position.y <= level) { uLevel.value = -1e4; empty = true; return } empty = false
      renderer.getDrawingBufferSize(size); const w = Math.max(16, size.x >> 1), h = Math.max(16, size.y >> 1); if (rt.width !== w || rt.height !== h) rt.setSize(w, h)
      camera.updateMatrixWorld(); flip.makeScale(1, -1, 1).setPosition(0, 2 * level, 0); cam.matrixWorld.multiplyMatrices(flip, camera.matrixWorld); cam.matrixWorldInverse.copy(cam.matrixWorld).invert(); cam.projectionMatrix.copy(camera.projectionMatrix); cam.projectionMatrixInverse.copy(camera.projectionMatrixInverse); cam.near = camera.near; cam.far = camera.far; (cam as any)._reversedDepth = camera.reversedDepth; cam.coordinateSystem = camera.coordinateSystem
      twin.matrixWorld.copy(plane.matrixWorld)
      const old = renderer.getRenderTarget(), alpha = renderer.getClearAlpha(); renderer.getClearColor(clear as any); renderer.setRenderTarget(rt); renderer.setClearColor(0x000000, 0); renderer.render(scene, cam); renderer.setRenderTarget(old); renderer.setClearColor(clear, alpha)
    },
    get idle() { return empty },
  }
}
