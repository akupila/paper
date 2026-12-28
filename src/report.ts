import * as THREE from 'three/webgpu'
import { PHONE } from './touch'

/** A phone has no console to look into. If the picture stays black there, the page says why: what the graphics refused, and how far down the chain of buffers the picture still exists. `?report=1` shows it in any case. */
const said: string[] = [], add = (kind: string, x: unknown[]) => { const t = `${kind}: ${x.map(v => v instanceof Error ? v.message : String(v)).join(' ')}`.replace(/\s+/g, ' ').slice(0, 420); if (said.length < 12 && !said.includes(t)) said.push(t) }
if (PHONE) {
  for (const k of ['error', 'warn'] as const) { const old = console[k]; console[k] = (...x: unknown[]) => { add(k, x); old.apply(console, x) } }
  addEventListener('error', e => add('uncaught', [e.message])); addEventListener('unhandledrejection', e => add('rejected', [e.reason]))
}
/** The first thing to call: notes when and where the graphics stop, and which wait for them was the longest. An iPhone stops them when a single piece of work takes 3 seconds, or when memory runs out. */
export const gone = { how: '' }, slow = { ms: 0, at: '' }
export function guard(device: GPUDevice) {
  const at = () => `${document.getElementById('msg')?.textContent?.slice(0, 40)}, ${(performance.now() / 1000).toFixed(1)} s after opening`; let back = -1e9; document.addEventListener('visibilitychange', () => { if (!document.hidden) back = performance.now() })
  device.lost.then(i => { if (document.hidden || performance.now() - back < 3000) { location.reload(); return } gone.how = `${i.reason} "${i.message}" at: ${at()}`; if (reportNow) reportNow(); else panel(['The graphics stopped while loading', navigator.userAgent.replace(/^.*?\(/, '('), `screen ${innerWidth}x${innerHeight}x${devicePixelRatio}`, `graphics lost: ${gone.how}`, `slowest wait ${Math.round(slow.ms)} ms at: ${slow.at}`, ...said]) })      // in the background a phone takes the graphics away: then simply start again
  const Q = device.queue, old = Q.onSubmittedWorkDone.bind(Q); Q.onSubmittedWorkDone = () => { const t = performance.now(), where = at(); return old().then(v => { const ms = performance.now() - t; if (ms > slow.ms) { slow.ms = ms; slow.at = where } return v }) }
}
/** Pictures sent to the graphics and not finished yet. Safari on a phone shows nothing at all when new ones keep arriving before the old ones are done, and in the end gives up; so there only two may overlap. One at a time (`?ahead=1`) is much slower: an iPhone 16 Pro then misses every second refresh. */
export class Turns {
  ahead = +(new URLSearchParams(location.search).get('ahead') ?? 2); wait = 0; stuck = false; private out = 0; private last = 0; private queue: GPUQueue
  constructor(device: GPUDevice) { this.queue = device.queue }
  get ready() { if (this.out >= this.ahead && performance.now() - this.last > 2500 && !document.hidden && !this.stuck) { this.stuck = true; note(`no answer from the graphics for 2.5 s, ${this.out} pictures under way`); reportNow?.() } return this.stuck || this.out < this.ahead }
  sent() { const t = this.last = performance.now(); this.out++; const back = () => { this.out--; const ms = performance.now() - t; this.wait = this.wait ? this.wait * 0.9 + ms * 0.1 : ms }; this.queue.onSubmittedWorkDone().then(back, back) }
  get waiting() { return this.out }
}
const diary: string[] = []; export const note = (s: string) => { diary.push(`${(performance.now() / 1000).toFixed(0)}s ${s}`); if (diary.length > 24) diary.shift() }
let reportNow: (() => void) | null = null
function panel(lines: string[]) {
  const box = document.createElement('div'), text = lines.join('\n'), pre = document.createElement('pre'), key = (n: string, f: (b: HTMLButtonElement) => void) => { const b = document.createElement('button'); b.textContent = n; b.onclick = () => f(b); box.append(b) }; box.id = 'report'; pre.textContent = text; box.append(pre)
  key('Copy', b => { navigator.clipboard.writeText(text).then(() => { b.textContent = 'Copied' }, () => { b.textContent = 'Select the text instead' }) }); key('Close', () => box.remove()); document.body.append(box); console.log(text)
}
const patient = <X>(p: Promise<X>, ms = 4000) => Promise.race([p, new Promise<string>(r => setTimeout(() => r('no answer'), ms))])
/** Mean colour in the middle of the canvas. To be asked right after a frame was drawn, while the canvas still has it. */
function seen(canvas: HTMLCanvasElement) {
  const c = document.createElement('canvas'); c.width = c.height = 16; const g = c.getContext('2d', { willReadFrequently: true })!; g.drawImage(canvas, 0, 0, 16, 16); const d = g.getImageData(0, 0, 16, 16).data, m = [0, 0, 0, 0]; for (let i = 0; i < d.length; i++) m[i % 4] += d[i] / 256; return m.map(Math.round)
}
export function watch(renderer: THREE.WebGPURenderer, adapter: GPUAdapter, frame: () => void, targets: () => Record<string, THREE.RenderTarget | undefined>, state: () => string) {
  const device = (renderer.backend as unknown as { device: GPUDevice }).device, forced = new URLSearchParams(location.search).has('report'); let shown = false
  const show = async (why: string) => {
    if (shown) return; shown = true; const lines = [why, navigator.userAgent.replace(/^.*?\(/, '('), `${adapter.info?.vendor} ${adapter.info?.architecture} ${adapter.info?.device}, screen ${innerWidth}x${innerHeight}x${devicePixelRatio}, canvas ${renderer.domElement.width}x${renderer.domElement.height}`, state(), `slowest wait ${Math.round(slow.ms)} ms at: ${slow.at}`, gone.how ? `graphics lost: ${gone.how}` : 'graphics not lost']
    const w = await patient(device.queue.onSubmittedWorkDone()); if (typeof w === 'string') lines.push('graphics: ' + w)
    if (!gone.how) for (const [k, t] of Object.entries(targets())) { let s = 'none'; if (t) try { const n = 8, r = await patient(renderer.readRenderTargetPixelsAsync(t, t.width >> 1, t.height >> 1, n, n) as Promise<ArrayLike<number>>); if (typeof r === 'string') s = r; else { const half = r instanceof Uint16Array, m = [0, 0, 0, 0]; for (let i = 0; i < n * n * 4 && i < r.length; i++) m[i % 4] += (half ? THREE.DataUtils.fromHalfFloat(r[i]) : r[i]) / (n * n); s = m.map(v => v.toFixed(3)).join(' ') } } catch (e) { s = 'failed: ' + (e as Error).message.slice(0, 160) } lines.push(`${k} ${t?.width}x${t?.height}: ${s}`) }
    const L = device.limits as unknown as Record<string, number>; lines.push(...said, 'limits: ' + ['maxTextureDimension2D', 'maxBufferSize', 'maxStorageBufferBindingSize', 'maxSampledTexturesPerShaderStage', 'maxStorageBuffersPerShaderStage', 'maxInterStageShaderVariables', 'maxColorAttachmentBytesPerSample', 'maxVertexBuffers', 'maxVertexAttributes'].map(k => `${k.slice(3)} ${L[k]}`).join(', '), 'features: ' + [...device.features].join(' '))
    lines.splice(6, 0, ...diary); panel(lines)
  }
  const check = async (when: string) => {
    if (shown) return; if (gone.how) return show(`The graphics stopped (${when})`)
    if (typeof await patient(device.queue.onSubmittedWorkDone(), 9000) === 'string') return show(`The graphics no longer answer (${when})`)
    const s = await new Promise<number[]>(r => requestAnimationFrame(() => { frame(); r(seen(renderer.domElement)) })); if (forced || s[0] + s[1] + s[2] < 6) await show(`${forced ? 'Report' : 'The picture is black'} (${when}), canvas shows ${s.join(' ')}`)
  }
  reportNow = () => { void show(gone.how ? 'The graphics stopped' : 'The graphics no longer answer') }
  return { async start() { if (PHONE) { await check('at the start'); } } }
}
