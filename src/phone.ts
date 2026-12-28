import * as THREE from 'three/webgpu'
import { PHONE } from './touch'

/** A phone's browser closes a page that takes much more than a gigabyte, graphics included. Here whatever has reached the GPU is let go of in JavaScript; larger screens keep it, as they have the room. */
type Shape = { width: number, height: number, depth?: number }
/** Forgets the pixels of a texture as soon as they have been handed over. */
export function once<X extends THREE.Texture>(t: X): X {
  if (PHONE) t.onUpdate = () => { const i = t.image as Shape & { close?: () => void }, s: Shape = { width: i.width, height: i.height, depth: i.depth }; t.source.data = s; i.close?.(); t.onUpdate = null }
  return t
}
/** Forgets vertices once they are on the GPU. A mesh is only sent there when it is first seen, so this is asked now and then. */
export function shed(renderer: THREE.WebGPURenderer, geos: THREE.BufferGeometry[]) {
  const wait = new Set<THREE.BufferAttribute>(); if (PHONE) for (const g of geos) { for (const k in g.attributes) wait.add(g.attributes[k] as THREE.BufferAttribute); if (g.index) wait.add(g.index) }
  const gpu = renderer.backend as unknown as { has(o: object): boolean, get(o: object): { buffer?: GPUBuffer } }
  return () => { for (const a of wait) if (gpu.has(a) && gpu.get(a).buffer) { a.array = new (a.array.constructor as Uint8ArrayConstructor)(0); wait.delete(a) } }
}
