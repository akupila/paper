/** Phones and tablets: the finger is the main pointer. They get smaller lighting tables and pictures, and are steered by touch. `?phone=1` tries it anywhere. */
const asked = new URLSearchParams(location.search).get('phone')
export const PHONE = asked ? asked !== '0' : matchMedia('(pointer: coarse)').matches && navigator.maxTouchPoints > 0
