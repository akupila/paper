import './fullscreen'
import { PHONE } from './touch'
import { cutShort } from './attempt'
import { chosen } from './city'
import { leave, showMenu } from './menu'

/** The opening screen needs only this script and one picture per city. The game itself, and one city's worth of data, are fetched once a city has been picked. */
const msg = (t: string) => { document.getElementById('msg')!.textContent = t }
document.documentElement.classList.toggle('touch', PHONE)
if (!chosen) { msg(PHONE ? 'Pick a city and its weather' : 'Left and right for the city, up and down for the weather, Space to fly'); showMenu() }
else if (!navigator.gpu) msg(PHONE ? 'This needs WebGPU: iOS 26 or later, or a current Chrome on Android.' : 'This needs WebGPU. Open it in a current version of Chrome.')
else if (cutShort) {      // starting over by itself would only end the same way
  msg(`The phone closed this city, probably for lack of memory. It had got to: ${cutShort}`)
  const row = document.createElement('div'); row.id = 'keys'; for (const [text, f] of [['Cities', leave], ['Try again', () => { row.remove(); start() }]] as const) { const b = document.createElement('button'); b.textContent = text; b.onclick = f; row.append(b) } document.getElementById('msg')!.after(row)
} else start()
function start() { import('./game').then(g => g.boot()).catch(e => { console.error(e); msg(`Something failed while starting: ${e.message}`) }) }
