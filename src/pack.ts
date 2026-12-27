import { MeshoptDecoder } from 'three/addons/libs/meshopt_decoder.module.js'

type Stream = { c: 'v' | 'b' | 'i' | 'd', o: number, l: number, n: number, w: number, s: number }
/** Address of a file next to the page, wherever that is hosted. */
export const asset = (path: string) => import.meta.env.BASE_URL + path

/** Bytes that have arrived and that are expected, over all downloads so far. The share is only known once every file has answered with its size. */
export const progress = { got: 0, all: 0, asked: 0, seen: null as ((share: number) => void) | null }
const count = async (path: string) => {
  progress.asked++; const r = await fetch(asset(path))
  if (!r.ok || !r.body) throw new Error(`${r.url.replace(/^.*\/\/[^/]*/, '')} could not be loaded (${r.status})`)
  progress.asked--; progress.all += +(r.headers.get('content-length') ?? 0)
  return r.body.pipeThrough(new TransformStream<Uint8Array<ArrayBuffer>, Uint8Array<ArrayBuffer>>({ transform(b, c) { progress.got += b.length; if (!progress.asked && progress.all) progress.seen?.(Math.min(1, progress.got / progress.all)); c.enqueue(b) } }))
}
export const download = async (path: string) => new Response(await count(path)).blob()

/** One of the files written by scripts/pack.mjs, unzipped while it downloads. */
export class Pack<M = any> {
  constructor(private bytes: Uint8Array<ArrayBuffer>, private base: number, readonly meta: M & { streams: Record<string, Stream> }) {}
  static async open<M = any>(path: string) {
    const [b] = await Promise.all([count(path).then(s => new Response(s.pipeThrough(new DecompressionStream('gzip'))).arrayBuffer()), MeshoptDecoder.ready])
    const n = new DataView(b).getUint32(0, true); return new Pack<M>(new Uint8Array(b), 4 + n, JSON.parse(new TextDecoder().decode(new Uint8Array(b, 4, n))))
  }
  private at(name: string) { const s = this.meta.streams[name]; return { s, b: this.bytes.subarray(this.base + s.o, this.base + s.o + s.l) } }
  /** The rounded whole numbers. */
  ints(name: string) { const { s, b } = this.at(name), o = new Int32Array(s.n * s.w); MeshoptDecoder.decodeVertexBuffer(new Uint8Array(o.buffer), s.n, s.w * 4, b); return o }
  floats(name: string) { const q = this.ints(name), k = 1 / this.meta.streams[name].s, f = new Float32Array(q.buffer); for (let i = 0; i < q.length; i++) f[i] = q[i] * k; return f }      // in place: each number is read before its slot is written
  raw(name: string) { const { s, b } = this.at(name), o = new Uint8Array(s.n * s.w); MeshoptDecoder.decodeVertexBuffer(o, s.n, s.w, b); return o }
  index(name: string) { const { s, b } = this.at(name), o = new Uint32Array(s.n); MeshoptDecoder.decodeIndexBuffer(new Uint8Array(o.buffer), s.n, 4, b); return o }
  /** 16-bit steps, stored as all low bytes and then all high ones. */
  steps(name: string) { const { s, b } = this.at(name), o = new Uint16Array(s.n); for (let i = 0; i < s.n; i++) o[i] = b[i] | b[i + s.n] << 8; return o }
}
