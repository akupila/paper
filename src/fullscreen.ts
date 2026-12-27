/** F toggles fullscreen, in the menu, while a city loads and in flight. In a city opened from a fullscreen menu (see menu.ts) it acts on the page around it. */
const page = () => window.parent.document
export const isFullscreen = () => !!page().fullscreenElement
addEventListener('keydown', e => {
  if (e.key.toLowerCase() !== 'f' || e.repeat || e.metaKey || e.ctrlKey || e.altKey) return
  e.preventDefault(); (isFullscreen() ? page().exitFullscreen() : page().documentElement.requestFullscreen()).catch(() => {})      // the browser may refuse; nothing to do then
})
