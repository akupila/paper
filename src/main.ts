import './fullscreen'
import { chosen } from './city'
import { showMenu } from './menu'

/** The opening screen needs only this script and one picture per city. The game itself, and one city's worth of data, are fetched once a city has been picked. */
const msg = (t: string) => { document.getElementById('msg')!.textContent = t }
if (!chosen) { msg('Left and right for the city, up and down for the weather, Space to fly'); showMenu() }
else if (!navigator.gpu) msg('This needs WebGPU. Open it in a current version of Chrome.')
else import('./game').then(g => g.boot()).catch(e => { console.error(e); msg(`Something failed while starting: ${e.message}`) })
