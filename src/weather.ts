import { CITY, chosen } from './city'

export type WeatherId = 'rain' | 'dusk' | 'winter'
type RGB = [number, number, number]
const snowCity = chosen === 'nyc' || chosen === 'paris' || chosen === 'helsinki', seaOfFog = chosen === 'dubai'

/** Helsinki in winter is the morning before Christmas: still dark, with fifteen centimetres of snow and the lights on over Aleksanterinkatu. */
const julmorgon = {
  az: 128, el: 2.9, below: 4.0, gain: [2.2, 3.3, 7.3] as RGB, night: true, sun: [0.012, 0.014, 0.022] as RGB, disc: [0, 0, 0] as RGB, glare: [0, 0, 0] as RGB,
  cover: [0.50, 0.74], cirrus: 0.55, cloudSun: [0.16, 0.06, 0.05] as RGB, cirrusSun: [0.75, 0.46, 0.50] as RGB, cloudLow: [0.050, 0.066, 0.105] as RGB, cloudHigh: [0.060, 0.090, 0.17] as RGB, gap: 0.62,
  lamps: 1.5, beams: 1.5, glow: 1.7, home: 0.50, office: [0.86, 0.10], street: 0.35, low: 0.35, banks: 0.25, veil: 0.35, haze: 0.6, expo: 0.62,
  shade: [0.86, 0.96, 1.16] as RGB, light: [1.05, 1.0, 0.93] as RGB, sat: 0.95, halation: 0.24, balance: [0.95, 1.0, 1.16] as RGB,
}
/** Each entry is a time of day, a sky and a state of the ground. Light, shadows and materials are baked or compiled for it at load, so none of it costs anything per frame. */
const all = {
  /** Late October, the shower has just passed. */
  rain: {
    name: 'Golden hour', az: 293, el: 7.6, below: 0, gain: [1, 1, 1] as RGB, night: false, morning: false, sun: [13.0, 6.7, 2.55] as RGB, disc: [1, 0.62, 0.3] as RGB, glare: [1, 0.56, 0.27] as RGB,
    mie: 1, cover: [0.47, 0.70], cirrus: 0.34, cloudSun: [15.5, 8.2, 3.7] as RGB, cirrusSun: [13.5, 6.8, 3.4] as RGB, cloudLow: [0.30, 0.27, 0.33] as RGB, cloudHigh: [0.42, 0.52, 0.78] as RGB, gap: 0.16,
    wet: true, snow: false, trees: 'autumn' as 'autumn' | 'summer' | 'bare', lamps: 1, beams: 1, glow: 1, home: 0.60, office: [0.94, 0.12],
    street: 1, low: 1, banks: 1, veil: 1, sea: 0, haze: 1, rainbow: 1, expo: 0.54,
    shade: [0.84, 0.99, 1.13] as RGB, light: [1.05, 1.0, 0.92] as RGB, sat: 1, halation: 0.22, balance: [1, 1, 1] as RGB,
  },
  /** The sun has just gone: a red horizon, the last pink on the high clouds, and a city lit by its own windows, lamps and cars.
   *  `below` puts the sun of the sky model under the horizon, while `sun`, the direct light in the streets, is all but gone. */
  dusk: {
    name: 'Summer evening', az: 292.5, el: 2.9, below: 3.0, gain: [5.2, 3.45, 4.7] as RGB, night: true, morning: false, sun: [0.05, 0.014, 0.007] as RGB, disc: [0, 0, 0] as RGB, glare: [0, 0, 0] as RGB,
    mie: 0.8, cover: [0.545, 0.76], cirrus: 0.62, cloudSun: [0.30, 0.07, 0.04] as RGB, cirrusSun: [2.6, 0.62, 0.40] as RGB, cloudLow: [0.10, 0.055, 0.075] as RGB, cloudHigh: [0.075, 0.065, 0.12] as RGB, gap: 0.62,
    wet: false, snow: false, trees: 'summer' as 'autumn' | 'summer' | 'bare', lamps: 1.5, beams: 1.6, glow: 1.8, home: 0.40, office: [0.80, 0.05],
    street: 0.35, low: 0.35, banks: 0.25, veil: 0.40, sea: 0, haze: 0.8, rainbow: 0, expo: 0.60,
    shade: [0.90, 0.95, 1.18] as RGB, light: [1.05, 1.0, 0.94] as RGB, sat: 0.92, halation: 0.24, balance: [1.0, 0.98, 1.16] as RGB,
  },
  /** Soon after sunrise: cold clear air, snow in New York, Paris and Helsinki, a sea of fog below the towers of Dubai. The sun is in the south-east, so you stand on the other side of the building. */
  winter: {
    name: 'Winter morning', az: 114, el: 7.0, below: 0, gain: [1, 1, 1] as RGB, night: false, morning: true, sun: [13.2, 9.3, 5.6] as RGB, disc: [1, 0.78, 0.52] as RGB, glare: [1, 0.72, 0.46] as RGB,
    mie: 0.32, cover: snowCity ? [0.46, 0.68] : [0.53, 0.76], cirrus: 0.42, cloudSun: [15.0, 9.6, 5.6] as RGB, cirrusSun: [14.0, 9.4, 6.2] as RGB, cloudLow: [0.34, 0.37, 0.46] as RGB, cloudHigh: [0.44, 0.58, 0.88] as RGB, gap: snowCity ? 0.30 : 0.5,
    wet: false, snow: snowCity, trees: 'bare' as 'autumn' | 'summer' | 'bare', lamps: 0, beams: 0.45, glow: 0.7, home: 0.70, office: [0.95, 0.30],
    street: 0.4, low: 0.55, banks: 0.4, veil: 0.5, sea: seaOfFog ? 1 : 0, haze: 0.55, rainbow: 0, expo: snowCity ? 0.62 : 0.56,
    shade: [0.82, 0.96, 1.20] as RGB, light: [1.03, 1.0, 0.95] as RGB, sat: 0.92, halation: 0.10, balance: [0.84, 1.0, 1.42] as RGB,
    ...(chosen === 'helsinki' ? julmorgon : {}),
  },
}
export const WEATHERS = Object.keys(all) as WeatherId[]
export const weatherOf = (id: WeatherId) => all[id]
const asked = new URLSearchParams(location.search).get('weather') as WeatherId | null
export const weather: WeatherId = asked && WEATHERS.includes(asked) ? asked : 'rain'
const sun = (CITY as { sun?: Record<WeatherId, number> }).sun
export const WX = { ...all[weather], ...(sun ? { az: sun[weather] } : {}) }      // where the sun stands over this city, if it differs
/** Snow lies 10 to 20 cm deep, and the streets are dressed for Christmas. */
export const DEEP = weather === 'winter' && chosen === 'helsinki'
/** Lamps and windows are what the camera would be balanced for indoors: undo most of the white balance for them, so they stay warm. */
export const LAMP = WX.balance.map(v => Math.pow(v, -0.85)) as RGB
/** Monuments on show; `not` lists the weathers a landmark is away in (the ferries, once the harbour is frozen), `only` those it is there for, and the plane flies through a `ghost`. */
type Landmark = { model: string, at: number[], yaw: number, not?: string[], only?: string[], ghost?: boolean, far?: string, collide?: string, pads?: number[][] }
export const LANDMARKS = (CITY.landmark as Landmark[]).filter(l => !l.not?.includes(weather) && (l.only?.includes(weather) ?? true)), AWAY = (CITY.landmark as Landmark[]).filter(l => l.not?.includes(weather))
/** Whether cafes have their tables out: on summer evenings, and in Dubai also on a winter morning. */
export const TERRACES = (WX.night && !WX.snow) || (chosen === 'dubai' && WX.morning)
/** The launch deck on the side of the building that faces the sun. */
export const DECK = WX.morning ? CITY.morning : { deck: CITY.deck, out: CITY.out, tilt: CITY.tilt }
