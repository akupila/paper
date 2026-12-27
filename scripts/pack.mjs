// Squeezes what the asset pipeline writes to data/world into the small files the game downloads (public/world). usage: node scripts/pack.mjs [shared|city] ...
// A pack is one gzip stream: [length of the header, header as JSON, streams]. Numbers are rounded to a fixed step, predicted from their neighbours and coded with meshoptimizer; src/pack.ts undoes it.
import { existsSync, mkdirSync, readFileSync, writeFileSync } from 'node:fs'
import { gzipSync } from 'node:zlib'
import { MeshoptEncoder as E } from 'meshoptimizer'
await E.ready
const FINE = 256      // steps per metre in the city: 4 mm
const mb = n => (n / 1e6).toFixed(2)

class Pack {
  parts = []; at = 0; streams = {}
  put(name, codec, bytes, info) { const b = Buffer.from(bytes.buffer, bytes.byteOffset, bytes.byteLength); this.streams[name] = { c: codec, o: this.at, l: b.length, ...info }; this.parts.push(b); this.at += b.length }
  /** Whole numbers, `width` of them per vertex. */
  ints(name, v, width, info) { this.put(name, 'v', E.encodeVertexBufferLevel(new Uint8Array(v.buffer, v.byteOffset, v.byteLength), v.length / width, width * 4, 3, 1), { n: v.length / width, w: width, ...info }) }
  /** Decimal numbers, rounded to 1/scale. */
  floats(name, v, width, scale) { this.ints(name, round(v, scale, name), width, { s: scale }) }
  bytes(name, v, width = 4) { this.put(name, 'b', E.encodeVertexBufferLevel(new Uint8Array(v.buffer, v.byteOffset, v.byteLength), v.byteLength / width, width, 3, 1), { n: v.byteLength / width, w: width }) }
  index(name, v) { this.put(name, 'i', E.encodeIndexBuffer(new Uint8Array(v.slice().buffer), v.length, 4), { n: v.length }) }
  write(file, meta) {
    const head = Buffer.from(JSON.stringify({ ...meta, streams: this.streams })), len = Buffer.alloc(4); len.writeUInt32LE(head.length); const raw = Buffer.concat([len, head, ...this.parts]), z = gzipSync(raw, { level: 9 })
    writeFileSync(file, z); console.log(file, mb(raw.length), '->', mb(z.length), 'MB'); return z.length
  }
}
function round(v, s, name) { const o = new Int32Array(v.length); for (let i = 0; i < v.length; i++) { const q = Math.round(v[i] * s); if (!(Math.abs(q) < 2 ** 31)) throw new Error(`${name}: ${v[i]} does not fit`); o[i] = q } return o }
const file = f => { const b = readFileSync(f); return b.buffer.slice(b.byteOffset, b.byteOffset + b.length) }, json = f => JSON.parse(readFileSync(f, 'utf8'))

function models(from, to) {
  const j = json(`${from}/models.json`), b = file(`${from}/models.bin`), p = new Pack(), names = []
  for (const k in j) {
    if (k === '_lights') continue
    names.push(k); const f = q => new Float32Array(b, ...q); p.floats(`${k}.pos`, f(j[k].pos), 3, 2048); p.floats(`${k}.nor`, f(j[k].nor), 3, 256); p.floats(`${k}.col`, f(j[k].col), 3, 1024); p.floats(`${k}.mat`, f(j[k].mat), 2, 1024); p.floats(`${k}.uv`, f(j[k].uv), 2, 2048); p.index(`${k}.idx`, new Uint32Array(b, ...j[k].idx))
  }
  return p.write(`${to}/models.pak`, { names, lights: j._lights })
}

function city(from, to) {
  const m = json(`${from}/city.json`), b = file(`${from}/city.bin`), p = new Pack(), meta = { ...m }
  for (const g of ['buildings', 'ground', 'far', 'farGround']) meta[g] = m[g].map((h, i) => {
    const id = `${g}${i}`, pos = round(new Float32Array(b, ...h.pos), FINE, 'pos'), nor = new Int8Array(b, ...h.nor), uv = round(new Float32Array(b, ...h.uv), FINE, 'uv'), n = pos.length / 3
    // surface coordinates mostly repeat the position: only what differs is stored
    for (let k = 0; k < n; k++) { const x = pos[k * 3], y = pos[k * 3 + 1], z = pos[k * 3 + 2]; if (Math.abs(nor[k * 4 + 1]) > 114) { uv[k * 4] -= x; uv[k * 4 + 1] += z; uv[k * 4 + 3] -= y } else uv[k * 4 + 1] -= y }
    p.ints(`${id}.pos`, pos, 3, { s: FINE }); p.bytes(`${id}.nor`, nor); p.ints(`${id}.uv`, uv, 4, { s: FINE }); p.bytes(`${id}.bld`, new Uint8Array(b, ...h.bld)); p.bytes(`${id}.col`, new Uint8Array(b, ...h.col)); p.index(`${id}.idx`, new Uint32Array(b, ...h.idx)); return { id, min: h.min, max: h.max }
  })
  meta.props = Object.keys(m.props); for (const k in m.props) p.floats(`prop.${k}`, new Float32Array(b, ...m.props[k]), 7, 1024)
  // height map: each cell as the step from the one before it
  const h = new Uint16Array(file(`${from}/height.bin`)), d = new Uint16Array(h.length); for (let i = 0, a = 0; i < h.length; i++) { d[i] = h[i] - a; a = h[i] }
  p.put('height', 'd', planes(d), { n: h.length }); return p.write(`${to}/city.pak`, meta)
}
/** Low bytes first, then high bytes: they compress better apart. */
function planes(v) { const n = v.length, o = new Uint8Array(n * 2); for (let i = 0; i < n; i++) { o[i] = v[i] & 255; o[i + n] = v[i] >> 8 & 255 } return o }

function wind(from, to) {
  const h = new Uint16Array(file(`${from}/wind.bin`)), X = 256, Z = 256, N = h.length / 4, Y = N / X / Z, S = 50, half = v => { const s = v & 0x8000 ? -1 : 1, e = v >> 10 & 31, m = v & 1023; return e ? s * 2 ** (e - 15) * (1 + m / 1024) : s * 2 ** -14 * m / 1024 }
  const p = new Pack(), q = new Int32Array(N), r = new Uint16Array(N), g = (x, y, z) => x < 0 || y < 0 || z < 0 ? 0 : q[(z * Y + y) * X + x]
  for (let k = 0; k < 3; k++) {      // steps of 2 cm/s, predicted from the seven neighbours already known
    for (let i = 0; i < N; i++) q[i] = Math.round(half(h[i * 4 + k]) * S)
    for (let z = 0, i = 0; z < Z; z++) for (let y = 0; y < Y; y++) for (let x = 0; x < X; x++, i++) { const e = q[i] - (g(x - 1, y, z) + g(x, y - 1, z) + g(x, y, z - 1) - g(x - 1, y - 1, z) - g(x - 1, y, z - 1) - g(x, y - 1, z - 1) + g(x - 1, y - 1, z - 1)); r[i] = e << 1 ^ e >> 31 }
    p.put('xyz'[k], 'd', planes(r), { n: N })
  }
  return p.write(`${to}/wind.pak`, { size: [X, Y, Z], step: 1 / S })
}

const asked = process.argv.slice(2), all = ['shared', 'crowd', 'nyc', 'tokyo', 'paris', 'dubai', 'helsinki']
for (const c of asked.length ? asked : all) {
  const from = c === 'shared' ? 'data/world' : `data/world/${c}`, to = c === 'shared' ? 'public/world' : `public/world/${c}`; mkdirSync(to, { recursive: true })
  if (existsSync(`${from}/models.bin`)) models(from, to)
  if (c === 'shared' || c === 'crowd') continue
  city(from, to); if (existsSync(`${from}/wind.bin`)) wind(from, to); else console.log(`no wind for ${c} yet: node scripts/bake_wind.mjs ${c}`)
}
