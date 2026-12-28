import { isFullscreen } from './fullscreen'
import { PHONE } from './touch'
import { CITIES, cityOf, type CityId } from './city'
import { WEATHERS, weatherOf, type WeatherId } from './weather'

/** The opening screen: one tall view per city, and the weather below. Picking a city reloads the page with both, because light, shadows and wind are baked while loading. */
export function showMenu() {
  const root = document.getElementById('menu')!, last = localStorage.getItem('city') as CityId | null; let at = Math.max(0, CITIES.indexOf(last!))
  let sky: WeatherId = WEATHERS.includes(localStorage.getItem('weather') as WeatherId) ? localStorage.getItem('weather') as WeatherId : 'rain'
  const go = (id: CityId) => { localStorage.setItem('city', id); const q = new URLSearchParams(location.search); q.set('city', id); q.set('weather', sky)
    if (!isFullscreen()) { location.search = q.toString(); return }
    // loading a new page would drop out of fullscreen, so there the city opens in a frame on top of the menu
    frame = document.createElement('iframe'); frame.src = `?${q}`; frame.style.cssText = 'position:fixed;inset:0;width:100%;height:100%;border:0;background:#000;z-index:10'; const f = frame; f.onload = () => f.contentWindow?.focus(); document.body.append(f); f.focus()
  }
  const panels = CITIES.map((id, i) => {
    const b = document.createElement('button'), n = document.createElement('span'); n.textContent = cityOf(id).name
    for (const w of WEATHERS) { const i = new Image(); i.alt = ''; i.dataset.sky = w; b.append(i) }
    b.append(n); b.onclick = () => PHONE ? mark(i) : go(id); b.onpointerenter = () => mark(i); b.onfocus = () => mark(i); root.append(b); return b
  })
  /** Pictures are fetched when their weather is first chosen, in the size and shape this screen needs. The old ones stay until the new ones are ready. An upright phone stacks the cities, so there each is seen from afar, in a wide picture. */
  const upright = matchMedia('(orientation:portrait)'), size = () => PHONE && upright.matches ? '-wide' : innerHeight * devicePixelRatio > 2100 ? '' : '-s', fetchSky = (w: WeatherId) => Promise.allSettled([...root.querySelectorAll<HTMLImageElement>(`img[data-sky=${w}]`)].map((i, k) => { const src = `${import.meta.env.BASE_URL}menu/${CITIES[k]}-${w}${size()}.avif`; if (i.getAttribute('src') !== src) i.src = src; return i.decode() }))
  const mark = (i: number) => { at = i; panels.forEach((p, k) => p.classList.toggle('on', k === i)) }
  const bar = document.createElement('div'); bar.id = 'skies'; bar.setAttribute('role', 'radiogroup'); bar.setAttribute('aria-label', 'Weather')
  const skies = WEATHERS.map(w => { const b = document.createElement('button'); b.textContent = weatherOf(w).name; b.setAttribute('role', 'radio'); b.tabIndex = -1; b.onclick = () => choose(w); bar.append(b); return b })
  const choose = (w: WeatherId) => { sky = w; localStorage.setItem('weather', w); skies.forEach((b, i) => b.setAttribute('aria-checked', String(WEATHERS[i] === w))); fetchSky(w).then(() => { if (sky === w) root.dataset.sky = w }) }
  root.after(bar); choose(sky); if (PHONE) upright.addEventListener('change', () => choose(sky))
  if (PHONE) { const f = document.createElement('button'); f.id = 'go'; f.textContent = 'Fly'; f.onclick = () => go(CITIES[at]); bar.after(f) }
  addEventListener('keydown', e => {
    const v = e.key === 'ArrowDown' ? 1 : e.key === 'ArrowUp' ? -1 : 0
    if (!frame && v) { e.preventDefault(); choose(WEATHERS[(WEATHERS.indexOf(sky) + v + WEATHERS.length) % WEATHERS.length]); return }
    if (frame) { frame.contentWindow?.focus(); return }
    const d = e.key === 'ArrowRight' ? 1 : e.key === 'ArrowLeft' ? -1 : 0
    if (d) { e.preventDefault(); mark((at + d + CITIES.length) % CITIES.length); panels[at].focus() } else if ((e.key === ' ' || e.key === 'Enter') && !e.repeat) { e.preventDefault(); go(CITIES[at]) }
  })
  mark(at); root.hidden = false; document.getElementById('shade')!.style.opacity = '0'
}
let frame: HTMLIFrameElement | null = null
addEventListener('message', e => { if (e.source === frame?.contentWindow && e.data === 'leave') { frame!.remove(); frame = null; window.focus() } })
/** Back to the menu. */
export const leave = () => { if (window.parent !== window) { window.parent.postMessage('leave', location.origin); return } const q = new URLSearchParams(location.search); q.delete('city'); q.delete('weather'); location.search = q.toString() }
