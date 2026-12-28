import { PHONE } from './touch'

/** An iPhone's browser draws the picture but does not always put it on the screen: with nothing else on the page being repainted it stays black (seen on iOS 27.3, never on a Mac or in the simulator).
 *  `?show=` picks the remedy: 0 none, 1 a line of text that changes every second, 2 the same line, too faint to see, 3 a nudge to the canvas itself, 4 every picture copied to an ordinary canvas. */
export const SHOW = PHONE ? +(new URLSearchParams(location.search).get('show') ?? 1) : 0
export function makeScreen(canvas: HTMLCanvasElement) {
  const line = document.getElementById('status')!, copy = SHOW === 4 ? document.createElement('canvas') : null, g = copy?.getContext('2d', { alpha: false }) ?? null; let odd = false
  if (SHOW === 2) line.style.opacity = '0.02'
  if (copy) { copy.style.pointerEvents = 'none'; canvas.after(copy) }
  return {
    /** Right after a picture was drawn, while the canvas still has it. */
    frame() { if (!copy || !g) return; if (copy.width !== canvas.width || copy.height !== canvas.height) { copy.width = canvas.width; copy.height = canvas.height } g.drawImage(canvas, 0, 0) },
    second(text: string) { if (SHOW === 1 || SHOW === 2) line.textContent = text; if (SHOW === 3) { odd = !odd; canvas.style.transform = `translate3d(0,0,${odd ? 0.01 : 0}px)` } },
  }
}
