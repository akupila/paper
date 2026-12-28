import { PHONE } from './touch'
/** A phone closes a page that takes too much memory without a word, and opens it again. So the page notes how far it has got, and wipes the note when it is left in the ordinary way; one that is still there at the start tells where the last attempt ended. */
const KEY = 'unfinished', keep = (v: string) => { try { if (v) sessionStorage.setItem(KEY, v); else sessionStorage.removeItem(KEY) } catch { /* private browsing */ } }
let note = ''; export let cutShort = ''
if (PHONE) { try { cutShort = sessionStorage.getItem(KEY) ?? '' } catch { /* as above */ } keep(''); addEventListener('pagehide', () => keep('')); document.addEventListener('visibilitychange', () => keep(document.hidden ? '' : note)) }
export const stage = (what: string) => { if (PHONE && what !== note) keep(note = what) }
