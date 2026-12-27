import cities from '../cities.json'

export type CityId = keyof typeof cities
/** Order of the menu. A city appears here once its world has been built. */
export const CITIES: CityId[] = ['nyc', 'tokyo', 'paris', 'dubai', 'helsinki']
const asked = new URLSearchParams(location.search).get('city') as CityId | null
/** The city this page is showing, or null while the menu is up. Everything about a city is baked at load, so changing city reloads the page. */
export const chosen: CityId | null = asked && CITIES.includes(asked) ? asked : null
export const cityOf = (id: CityId) => cities[id]
export const CITY = cities[chosen ?? 'nyc']
export const WORLD = `world/${chosen ?? 'nyc'}`
/** Unit vectors along the street grid, in (x, z): used to align paving, shopfronts and roof seams. */
const g = CITY.grid * Math.PI / 180
export const GRID = [Math.cos(g), Math.sin(g)]
