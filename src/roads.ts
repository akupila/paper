/** Cars on the street network that scripts/roadnet.py lays out: they follow each other, stop at red lights, give way, wait until a junction is clear and there is room behind it, and make way for sirens. No graphics in here; scripts/traffic_test.mjs runs it on its own. */
export type Net = { lanes: { p: number[], k: number, l: number, w: number, v: number, one?: 1, bus?: number[], end?: 1, src?: 1, rev: number }[], moves: { a: number, b: number, t: number, j: number, ph: number, pr: number, hot: number[] }[], heads?: number[][], juncs: { x: number, z: number, share?: number[], at?: number }[] }
export type Mover = { kind: number, len: number, hw: number, v0: number, s: number, v: number, seg: number, next: number, from: number, going: boolean, wait: number, y: number, pull: number, passing: boolean, t: number, cur: Float32Array, prev: Float32Array, call?: number, served?: number, halt?: number, out: boolean, hint: number, was: number, moved: number }
type Seg = { p: number[], cum: number[], len: number, v: number, move: boolean, cars: Mover[], out: number[], to: number, j: number, ph: number, pr: number, t: number, hot: number[], past: number[], used: number, going: number, claim: number, k: number, n: number, mates: number[], rev: number, one: boolean, w: number, bus?: number[], end: boolean, x: number, z: number, r: number, part: Map<number, number>, ghosts: Mover[] }
export const YELLOW = 3, CLEAR = 2.2, cycleOf = (n: number) => 52 + n * 13
/** When a phase is green, in seconds from the start of the cycle. */
export function greenOf(share: number[], ph: number) { const T = cycleOf(share.length), free = T - share.length * (YELLOW + CLEAR); let a = 0; for (let i = 0; i < ph; i++) a += share[i] * free + YELLOW + CLEAR; return [a, a + share[ph] * free] }

export class Roads {
  segs: Seg[] = []; cars: Mover[] = []; time = 100; L: number; sources: number[] = []; waiting: Mover[] = []
  junc: { x: number, z: number, T: number, at: number, green: number[][] | null, hold: Mover | null, holdT: number }[]
  /** Something else in the way (trams): shortens the free distance ahead of a car, and says how fast it moves. */
  ahead?: (c: Mover, gap: number) => number; aheadV = 0
  private rnd: () => number; private A = [0, 0]; private B = [0, 0]; private n = 0; private every: Uint8Array; private side: number
  constructor(net: Net, side = 1, seed = 5) {
    let r = seed; this.rnd = () => (r = (r * 16807) % 2147483647) / 2147483647; this.L = net.lanes.length; this.side = side
    const seg = (p: number[], o: Partial<Seg>): Seg => {
      const cum = [0]; let x0 = 1e9, x1 = -1e9, z0 = 1e9, z1 = -1e9; for (let i = 0; i < p.length; i += 2) { if (i) cum.push(cum[cum.length - 1] + Math.hypot(p[i] - p[i - 2], p[i + 1] - p[i - 1])); x0 = Math.min(x0, p[i]); x1 = Math.max(x1, p[i]); z0 = Math.min(z0, p[i + 1]); z1 = Math.max(z1, p[i + 1]) }
      return { p, cum, len: cum[cum.length - 1], v: 11, move: false, cars: [], out: [], to: -1, j: -1, ph: 0, pr: 0, t: 0, hot: [], past: [], used: 0, going: 0, claim: 0, k: 0, n: 1, mates: [], rev: -1, one: false, w: 10, end: false, x: (x0 + x1) / 2, z: (z0 + z1) / 2, r: Math.hypot(x1 - x0, z1 - z0) / 2, part: new Map(), ghosts: [], ...o }
    }
    const link = new Map<number, number[]>(); net.lanes.forEach((l, i) => { const m = link.get(l.l); if (m) m.push(i); else link.set(l.l, [i]) })
    for (const l of net.lanes) this.segs.push(seg(l.p, { v: l.v, k: l.k, n: link.get(l.l)!.length, mates: link.get(l.l)!, rev: l.rev, one: !!l.one, w: l.w, bus: l.bus, end: !!l.end }))
    net.lanes.forEach((l, i) => { if (l.src) this.sources.push(i) })
    net.moves.forEach((m, i) => {
      const a = net.lanes[m.a].p, b = net.lanes[m.b].p, e = a.length, x0 = a[e - 2], z0 = a[e - 1], x3 = b[0], z3 = b[1], D = Math.hypot(x3 - x0, z3 - z0), l0 = Math.hypot(x0 - a[e - 4], z0 - a[e - 3]) || 1, l3 = Math.hypot(b[2] - x3, b[3] - z3) || 1, k = m.t < 3 ? D * (m.t ? 0.42 : 0.36) : Math.max(6, D), N = Math.max(3, Math.floor(D / 1.6) + 1)
      const x1 = x0 + (x0 - a[e - 4]) / l0 * k, z1 = z0 + (z0 - a[e - 3]) / l0 * k, x2 = x3 - (b[2] - x3) / l3 * k, z2 = z3 - (b[3] - z3) / l3 * k, q: number[] = []; for (let i = 0; i < N; i++) { const t = i / (N - 1), u = 1 - t, A = u * u * u, B = 3 * u * u * t, C = 3 * u * t * t, E = t * t * t; q.push(A * x0 + B * x1 + C * x2 + E * x3, A * z0 + B * z1 + C * z2 + E * z3) }
      const n = q.length, a0 = Math.atan2(q[3] - q[1], q[2] - q[0]), a1 = Math.atan2(q[n - 1] - q[n - 3], q[n - 2] - q[n - 4]); let d = a1 - a0; d = Math.abs(d - Math.round(d / 6.2831853) * 6.2831853); const s = seg(q, { move: true, to: m.b, j: m.j, ph: m.ph, pr: m.pr, t: m.t, hot: m.hot.map(h => h + this.L) })
      s.v = Math.min(this.segs[m.a].v, this.segs[m.b].v, Math.max(3.2, Math.sqrt(2.6 * s.len / Math.max(d, 0.05)))); s.n = this.segs[m.b].n; this.segs.push(s); this.segs[m.a].out.push(this.L + i); this.segs[m.a].j = m.j
    })
    // two ways that start from the same lane: how far they run together
    for (let a = 0; a < this.L; a++) for (const m of this.segs[a].out) for (const o of this.segs[a].out) if (o !== m) { const S = this.segs[m], O = this.segs[o]; let s = 0; for (; s < S.len; s += 1) { this.spot(S, s, this.A); this.spot(O, Math.min(s, O.len), this.B); if (Math.hypot(this.A[0] - this.B[0], this.A[1] - this.B[1]) > 2.4) break } S.part.set(o, s) }
    // of two ways that cross, how far along the other one a car must be before it is out of the way of this one
    for (let i = this.L; i < this.segs.length; i++) { const M = this.segs[i]; M.past = M.hot.map(h => { const H = this.segs[h]; if (H.to === M.to) return H.len; let s = H.len; for (; s > 0; s -= 1) { this.spot(H, s, this.A); if (Math.hypot(this.A[0] - M.x, this.A[1] - M.z) < M.r + 3 && this.off(M, this.A) < 2.5) break } return s }) }
    this.junc = net.juncs.map(j => ({ x: j.x, z: j.z, T: j.share ? cycleOf(j.share.length) : 0, at: j.at ?? 0, green: j.share ? j.share.map((_, i) => greenOf(j.share!, i)) : null, hold: null, holdT: 0 }))
    this.every = new Uint8Array(this.segs.length).fill(1)
  }
  spot(S: Seg, s: number, o: number[], hint = 0) { const c = S.cum, n = c.length - 2, p = S.p; let i = Math.min(hint, n); while (i < n && c[i + 1] <= s) i++; while (i > 0 && c[i] > s) i--; const f = (s - c[i]) / (c[i + 1] - c[i] || 1); i *= 2; o[0] = p[i] + (p[i + 2] - p[i]) * f; o[1] = p[i + 1] + (p[i + 3] - p[i + 1]) * f; return i / 2 }
  private off(S: Seg, a: number[]) { const p = S.p; let best = 1e9; for (let i = 2; i < p.length; i += 2) { const x = p[i - 2], z = p[i - 1], dx = p[i] - x, dz = p[i + 1] - z, f = Math.max(0, Math.min(1, ((a[0] - x) * dx + (a[1] - z) * dz) / (dx * dx + dz * dz || 1))); best = Math.min(best, Math.hypot(a[0] - x - dx * f, a[1] - z - dz * f)) } return best }
  /** Is anyone on way `h`, or let into it, who has not yet passed `end`? */
  private busy(h: number, end: number) { const H = this.segs[h]; if (!H.used) return false; if (H.going) return true; for (const q of H.cars) if (q.s - q.len / 2 < end + 0.6) return true; const B = this.segs[H.to].cars; for (let i = B.length - 1; i >= 0; i--) if (B[i].from === h && H.len + B[i].s - B[i].len / 2 < end + 0.6) return true; return false }
  /** 0 red, 1 green, 2 yellow */
  light(j: number, ph: number) { const J = this.junc[j]; if (!J.green) return 1; const t = ((this.time - J.at) % J.T + J.T) % J.T, g = J.green[ph]; return t >= g[0] && t < g[1] ? 1 : t >= g[1] && t < g[1] + YELLOW ? 2 : 0 }
  /** Fills the streets. `make` gives each car its looks. */
  fill(limit: number, make: (lane: { w: number, k: number, bus: boolean }) => { kind: number, len: number, hw: number, v0: number }) {
    const room = (S: Seg) => S.v < 9 ? 2.4 : 1; let want = 0; for (let i = 0; i < this.L; i++) { const l = this.segs[i].len; want += l < 16 ? 0.35 : (l - 6) / (15 + 18 * room(this.segs[i])) }; const p = Math.min(1, limit / want)
    for (let i = 0; i < this.L; i++) {
      const S = this.segs[i]; let s = S.len - 4 - this.rnd() * 25
      while (s > 8) { const c = { ...make({ w: S.w, k: S.k, bus: !!S.bus }), s, v: S.v * 0.6, seg: i, next: -1, from: -1, going: false, wait: 0, y: 0, pull: 0, passing: false, t: this.time, cur: new Float32Array(4), prev: new Float32Array(4), out: false, hint: 0, was: -1, moved: this.rnd() * 9 } as Mover; if (s - c.len / 2 < 1) break; if (this.rnd() < p) { S.cars.push(c); this.cars.push(c); this.choose(c); this.pose(c, true); c.prev.set(c.cur) } s -= c.len + 6 + this.rnd() * this.rnd() * 78 * room(S) }
    }
  }
  private choose(c: Mover, not = -1) {
    const S = this.segs[c.seg]; if (S.move || !S.out.length) { c.next = -1; return } if (S.out.length === 1) { c.next = S.out[0]; return }
    let sum = 0; const w = S.out.map(m => { const M = this.segs[m], B = this.segs[M.to]; let q = (M.t === 0 ? 5 : M.t === 1 ? 1.3 : M.t === 2 ? 1 : 0.05) * (B.v / 10) * (B.w > 13 ? 1.5 : 1); if (c.kind === 4) q *= M.t === 0 ? 4 : B.w > 11 ? 1 : 0.1; if (c.call !== undefined) q *= B.n > 1 ? 5 : B.one ? 1 : 0.15; if (m === not) q *= 0.02; const last = B.cars[B.cars.length - 1], full = last && last.v < 3 ? Math.min(1, Math.max(0, last.s - last.len / 2 - B.claim) / 40) : 1; q *= 0.04 + full * full;      // rather not into a street that is full already
       sum += q; return q })
    let q = this.rnd() * sum; for (let i = 0; i < w.length; i++) { q -= w[i]; if (q <= 0) { c.next = S.out[i]; return } } c.next = S.out[0]
  }
  /** May this car go into the junction now? If so, its way is taken. `d` is how far it is from the line. */
  private jammed = false
  private enter(c: Mover, d: number) {
    this.jammed = false
    const M = this.segs[c.next], J = this.junc[M.j], call = c.call !== undefined
    if (J.hold && J.hold !== c) { if (this.time - J.holdT > 1.5) J.hold = null; else { const h = J.hold.next; if (h >= 0 && M.hot.includes(h)) return false } }
    if (J.green && !call) { const l = this.light(M.j, M.ph); if (l === 0 || (l === 2 && c.v * c.v / 7 < d)) return false }
    for (let i = 0; i < M.hot.length; i++) if (this.busy(M.hot[i], M.past[i])) return false
    const B = this.segs[M.to], last = B.cars[B.cars.length - 1]; if ((last || B.claim > 0) && !(call && B.n > 1)) { const head = B.cars[0], flows = (!head || head.v > 3) && (!last || last.v > 3) && (B.j < 0 || B.end || !this.junc[B.j].green || B.out.some(m => this.light(B.j, this.segs[m].ph) === 1)), free = last ? last.s - last.len / 2 + last.v * 1.6 : B.len; if (free - (flows ? Math.min(B.claim, 12) : B.claim) < (c.wait > 35 ? c.len * 0.5 : c.len + 2.5)) { this.jammed = true; return false } }
    if (c.wait < 25 && !call && (!J.green || M.t > 1)) for (const h of M.hot) {      // give way to who comes on the bigger street, or straight on
      const H = this.segs[h]; if (J.green ? H.t > 1 || H.ph !== M.ph : H.pr <= M.pr) continue
      const F = this.laneOf(h), q = F.cars[0]; if (q && q.next === h && q.v > 1.5 && (F.len - q.s) / q.v < 3.4 && (!J.green || this.light(H.j, H.ph) === 1)) return false
    }
    M.used++; M.going++; B.claim += c.len + 2.5; c.going = true; if (J.hold === c) J.hold = null; return true
  }
  private feeder: Int32Array | null = null
  private laneOf(m: number) { if (!this.feeder) { this.feeder = new Int32Array(this.segs.length); for (let i = 0; i < this.L; i++) for (const o of this.segs[i].out) this.feeder[o] = i } return this.segs[this.feeder[m]] }
  private pose(c: Mover, first = false) {
    const S = this.segs[c.seg], A = this.A, B = this.B, h = c.len * 0.3; c.hint = this.spot(S, c.s, A, c.hint); const x = A[0], z = A[1]; let f = c.s + h, b = c.s - h
    if (f <= S.len) this.spot(S, f, A, c.hint); else { const N = S.move ? this.segs[S.to] : c.next >= 0 ? this.segs[c.next] : null; if (N) this.spot(N, Math.min(f - S.len, N.len), A); else this.spot(S, f, A, c.hint) }
    if (b >= 0) this.spot(S, b, B, c.hint); else { const Q = c.from >= 0 ? this.segs[c.from] : null; if (Q) this.spot(Q, Math.max(0, Q.len + b), B, 1e9); else this.spot(S, b, B, 0) }
    let dx = A[0] - B[0], dz = A[1] - B[1]; const L = Math.hypot(dx, dz) || 1; dx /= L; dz /= L; const w = c.y * this.side      // to the left of travel, where the kerb is on the right
    let yaw = Math.atan2(-dz, dx); if (!first) { let d = yaw - c.cur[3]; d -= Math.round(d / 6.2831853) * 6.2831853; yaw = c.cur[3] + d }
    c.cur[0] = x + dz * w; c.cur[1] = 0.01; c.cur[2] = z - dx * w; c.cur[3] = yaw
  }
  /** Sets how often each street is worked out, by its distance from the eye. */
  watch(x: number, y: number, z: number, near: number, far: number) { const S = this.segs, E = this.every; for (let i = 0; i < S.length; i++) { const s = S[i], d = Math.hypot(Math.max(0, Math.hypot(s.x - x, s.z - z) - s.r), y); E[i] = d > far ? 8 : d > near ? 2 : 1 } }
  step(dt: number) {
    this.time += dt; this.n++; const n = this.n, now = this.time, segs = this.segs
    for (const c of this.cars) if (c.call !== undefined && !c.out) this.siren(c)
    for (let i = 0; i < segs.length; i++) {
      const S = segs[i], e = this.every[i]; if (!S.cars.length) continue; if ((n + i) % e) { if (e < 8) for (const c of S.cars) c.prev.set(c.cur); continue }
      for (let k = 0; k < S.cars.length; k++) {
        const c = S.cars[k], h = Math.min(now - c.t, 0.4); if (h <= 0) continue; c.t = now; c.prev.set(c.cur); this.drive(c, S, k, h)
        if (S.n > 1 && !S.move && now - c.moved > 5 && this.swap(c, S, k)) { k--; this.pose(c); continue }
        if (c.s >= S.len) { if (this.on(c, S)) k-- } else if (k > 0 && c.s > S.cars[k - 1].s) { S.cars[k] = S.cars[k - 1]; S.cars[k - 1] = c }
        if (!c.out) this.pose(c)
        if (c.from >= 0 && !segs[c.seg].move && c.s - c.len / 2 > 0.3) { segs[c.from].used--; c.from = -1 }
      }
    }
    if (this.waiting.length && n % 7 === 0) {      // back into town at another edge of the map
      const i = this.sources[Math.floor(this.rnd() * this.sources.length)], c = this.waiting[0]; if (i !== undefined) { const S = segs[i], last = S.cars[S.cars.length - 1]; if (!last || last.s - last.len / 2 > c.len + 14) { this.waiting.shift(); c.out = false; c.seg = i; c.s = c.len / 2; c.v = S.v * 0.8; c.t = now; c.from = -1; c.going = false; c.y = 0; c.hint = 0; S.cars.push(c); this.choose(c); this.pose(c, true); c.prev.set(c.cur) } }
    }
  }
  private on(c: Mover, S: Seg) {      // over to the next stretch
    const at = S.cars.indexOf(c); S.cars.splice(at, 1); const id = c.seg
    if (S.move) { const B = this.segs[S.to]; c.s -= S.len; c.seg = S.to; c.from = id; B.claim = Math.max(0, B.claim - c.len - 2.5); c.served = undefined; let k = B.cars.length; while (k > 0 && B.cars[k - 1].s < c.s) k--; B.cars.splice(k, 0, c); c.hint = 0; c.was = -1; this.choose(c) }
    else if (c.next < 0) { if (c.from >= 0) this.segs[c.from].used--; c.from = -1; c.out = true; this.waiting.push(c) }
    else { const M = this.segs[c.next]; M.going--; c.s -= S.len; if (c.from >= 0) this.segs[c.from].used--; c.from = id; c.seg = c.next; c.next = -1; c.going = false; c.wait = 0; M.cars.push(c); c.hint = 0; for (let k = M.cars.length - 1; k > 0 && M.cars[k - 1].s < c.s; k--) { M.cars[k] = M.cars[k - 1]; M.cars[k - 1] = c } }
    // `from` on a way through a junction is the lane it came from (only for its pose); on a lane it is the way it still blocks
    return true
  }
  /** Over to the next lane if there is clearly more room in it. */
  private swap(c: Mover, S: Seg, k: number) {
    const rest = S.len - c.s; if (c.call !== undefined || c.going || c.pull > this.time || c.from >= 0 || Math.abs(c.y) > 0.05 || rest < 16 || c.s < c.len || c.v < 0.8 || (c.kind === 4 && S.bus)) return false
    const lead = S.cars[k - 1], gap = lead ? lead.s - c.s - (lead.len + c.len) / 2 : 1e3; c.moved = this.time - 4 + this.rnd(); if (gap > 45 && k < 3) return false
    for (const d of this.rnd() < 0.5 ? [-1, 1] : [1, -1]) {
      const id = S.mates.find(m => this.segs[m].k === S.k + d); if (id === undefined) continue; const T = this.segs[id]; if (!T.out.length && !T.end) continue
      const s = c.s * T.len / S.len; let i = T.cars.length; while (i > 0 && T.cars[i - 1].s < s) i--      // i: where it would stand in that lane
      const a = T.cars[i - 1], b = T.cars[i], ga = a ? a.s - s - (a.len + c.len) / 2 : 1e3, gb = b ? s - b.s - (b.len + c.len) / 2 : 1e3; if (ga < 3.5 + c.v * 0.5 || gb < 3 + (b?.v ?? 0) * 0.9 || gap < 3 || (b && (b.going || b.call !== undefined)) || !(i + 1 < k || ga > gap * 1.7 + 6)) continue
      S.cars.splice(k, 1); T.cars.splice(i, 0, c); S.ghosts.push(c); c.was = c.seg; c.seg = id; c.s = s; c.y = -d * 3.1; c.moved = this.time; c.hint = 0; c.wait = 0; this.choose(c); return true
    }
    return false
  }
  /** Those ahead of a siren pull over and let it pass between the lanes. */
  private siren(c: Mover) {
    const S = this.segs[c.seg], now = this.time, tell = (L: Seg, from: number, to: number) => { for (const q of L.cars) if (q !== c && q.call === undefined && q.s > from && q.s < to) q.pull = now + 1.2 }
    if (S.move) { const B = this.segs[S.to]; for (const m of B.mates) tell(this.segs[m], -9, 45); return }
    for (const m of S.mates) tell(this.segs[m], c.s - 4, c.s + 60)
    if (c.next >= 0 && S.len - c.s < 60) { const M = this.segs[c.next], J = this.junc[M.j]; if (!J.hold || J.hold === c || now - J.holdT > 1.5) { J.hold = c; J.holdT = now } for (const m of this.segs[M.to].mates) tell(this.segs[m], -9, 40) }
  }
  private drive(c: Mover, S: Seg, k: number, h: number) {
    const segs = this.segs, call = c.call !== undefined, now = this.time; let gap = 1e3, lv = 0, limit = Math.min(c.v0 * (call ? 1.7 : 1), S.v * (call ? 1.55 : 1.15) * (S.move && call ? 0.85 : 1))
    const lead = (q: Mover, at: number) => { if (q === c || q.out || (call ? q.pull > now && Math.abs(q.y - c.y) > 1.6 : q.call !== undefined && Math.abs(q.y - c.y) > 1.6)) return false; const g = at - c.s - (q.len + c.len) / 2; if (g < gap) { gap = g; lv = q.v } return true }
    for (let i = k - 1; i >= 0; i--) if (lead(S.cars[i], S.cars[i].s)) break
    if (S.ghosts.length) for (let i = S.ghosts.length - 1; i >= 0; i--) { const q = S.ghosts[i]; if (q.was !== c.seg || Math.abs(q.y) < 1) S.ghosts.splice(i, 1); else if (q.s > c.s) lead(q, q.s) }      // who has not quite left this lane
    if (Math.abs(c.y) > 1.1 && c.was >= 0 && !S.move) for (const q of segs[c.was].cars) if (q.s > c.s && q.s - c.s < 40) lead(q, q.s)      // still halfway out of the old lane
    if (S.move) {
      if (gap > 60) { const B = segs[S.to].cars; for (let i = B.length - 1; i >= 0; i--) if (lead(B[i], S.len + B[i].s)) break }
      for (const [o, d] of S.part) { const O = segs[o].cars; for (let i = O.length - 1; i >= 0; i--) if (O[i].s > c.s && O[i].s - O[i].len / 2 < d + 1 && c.s < d + 1) lead(O[i], O[i].s) }
    } else if (c.next < 0) { /* off the map */ } else {
      const rest = S.len - c.s, M = segs[c.next]
      if (rest < 70) {
        if (gap > 60 || k === 0 || call) {
          for (let i = M.cars.length - 1; i >= 0; i--) if (lead(M.cars[i], S.len + M.cars[i].s)) break
          for (const [o, d] of M.part) { const O = segs[o].cars; for (let i = O.length - 1; i >= 0; i--) if (O[i].s - O[i].len / 2 < d + 1) lead(O[i], S.len + O[i].s) }
          if (gap > 1e2) { const B = segs[M.to].cars; for (let i = B.length - 1; i >= 0; i--) if (lead(B[i], S.len + M.len + B[i].s)) break }
        }
        limit = Math.min(limit, Math.sqrt((M.v * (call ? 1.3 : 1)) ** 2 + 2 * 1.9 * Math.max(0, rest)))
        if (!c.going) {
          const d = rest - c.len / 2 - 0.4, first = k === 0 || S.cars[k - 1].going || call
          if (first && d < c.v * c.v / 3 + c.v * 1.2 + 8) this.enter(c, d)
          if (!c.going) { if (d + 1.9 < gap) { gap = Math.max(d + 1.9, 0.1); lv = 0 } if (c.v < 0.3) { c.wait += h; if (c.wait > 9 && d < 6 && S.out.length > 1 && k === 0 && this.jammed) { this.choose(c, c.next); c.wait = 4 } } }
        }
      }
    }
    if (c.kind === 4 && S.bus) for (const st of S.bus) { const d = st - c.len / 2 - c.s; if (st === c.served || d < -1.5 || d > 45) continue; if (c.v < 0.4 && d < 3) { c.halt = (c.halt ?? 0) + h; if (c.halt > 9) { c.served = st; c.halt = 0; break } } if (d + 2.2 < gap) { gap = Math.max(d + 2.2, 0.1); lv = 0 } break }
    if (this.ahead) { const g = this.ahead(c, gap); if (g < gap) { gap = g; lv = this.aheadV } }
    // to the side, and back
    if (Math.abs(c.y) < 0.02) c.was = -1; const wide = !S.move && (S.n > 1 || S.one) || S.move && c.y !== 0, pulled = c.pull > now && !call; let y = 0
    if (pulled && wide && !S.move) { y = S.n === 1 ? -1.05 : S.k === 0 ? -0.75 : 0.75; limit = Math.min(limit, 2.5) } else if (pulled && !wide) limit *= 1.35
    if (call && wide) { let busy = false; for (let i = k - 1; i >= 0 && !busy; i--) busy = S.cars[i].s - c.s < 45; for (let i = k + 1; i < S.cars.length && !busy; i++) busy = c.s - S.cars[i].s < 9; if (busy || S.move) y = S.move ? c.y : S.n === 1 ? 1.15 : S.k === 0 ? 1.55 : -1.55 }
    if (!call && !pulled) for (const q of S.cars) if (q.call !== undefined && q.s - c.s < 12 && c.s - q.s < 12 && q.y !== 0) { y = c.y; limit = Math.min(limit, 2.5) }
    c.y += Math.max(-1.3 * h, Math.min(1.3 * h, y - c.y)) * Math.min(1, c.v / 2 + 0.05)
    const dv = c.v - lv, want = 2.1 + Math.max(0, c.v * (call ? 0.7 : 1.15) + c.v * dv / 5.3), acc = (call ? 3.2 : 2) * (1 - (c.v / limit) ** 4 - (want / Math.max(gap, 0.25)) ** 2); c.v = Math.max(0, c.v + Math.max(-8, acc) * h); if (gap < 0.4) c.v = 0
    c.s += c.v * h
  }
}
