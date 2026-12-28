import * as THREE from 'three/webgpu'
import { loadTextures } from './textures'
import { loadCity, buildWorld } from './world'
import { bakeSky, makeSkyMesh } from './sky'
import { cityMap, carMap, planeMap, fitCity } from './shadows'
import { loadModels, makeProps, uWind, landmarkGeo, landmarkLights, BALCONY, BALCONY_OUT } from './props'
import { makeTraffic } from './traffic'
import { LiveWind, bakeCityWind, unpackWind, BASE } from './wind'
import { makeParticles, makeSteam, makeBirds, motes } from './particles'
import { makePlane, restHeight, REST, uFlex, uFlutter, uCrumple } from './plane'
import { Collider, Flight, PACE } from './flight'
import { Governor } from './quality'
import { Pace } from './pace'
import { bakeGI } from './gi'
import { makePost } from './post'
import { makeMirror, REACH } from './mirror'
import { makeLamps } from './lamps'
import { makeShops } from './shops'
import { makeShow } from './show'
import { Wash } from './wash'
import { makeHelicopter } from './helicopter'
import { makeBoats } from './boats'
import { makeAirliners } from './airliners'
import { glow, makeFixed } from './glow'
import { CITY, WORLD } from './city'
import { DECK, WX } from './weather'
import { leave } from './menu'
import { PHONE } from './touch'
import { shed } from './unload'
import { makeStick } from './stick'
import { makeTilt } from './tilt'
import { stage as reached } from './attempt'
import { guard, watch, note, Turns } from './report'
import { makeScreen, SHOW } from './screen'
import { Pack, progress } from './pack'
import { uFrame, uTime, uBefore, uCam, uCamVel, uMirror } from './env'

const Q = new URLSearchParams(location.search), $ = (id: string) => document.getElementById(id)!
const msg = (t: string) => { $('msg').textContent = t; reached(t) }
const V3 = THREE.Vector3
const step = () => new Promise(r => setTimeout(r))

export async function boot() {
  const adapter = await navigator.gpu.requestAdapter({ powerPreference: 'high-performance' }); if (!adapter) { msg('No WebGPU adapter was found.'); return }
  const L = adapter.limits
  const renderer = new THREE.WebGPURenderer({ antialias: false, reversedDepthBuffer: true, powerPreference: 'high-performance', requiredLimits: { maxTextureDimension2D: L.maxTextureDimension2D, maxBufferSize: L.maxBufferSize, maxStorageBufferBindingSize: L.maxStorageBufferBindingSize, maxSampledTexturesPerShaderStage: L.maxSampledTexturesPerShaderStage, maxStorageBuffersPerShaderStage: L.maxStorageBuffersPerShaderStage } } as any)
  await renderer.init(); document.body.prepend(renderer.domElement); if (PHONE) guard((renderer.backend as any).device)
  const camera = new THREE.PerspectiveCamera(58, 1, 0.05, 14000), scene = new THREE.Scene()
  const t0 = performance.now(), log: string[] = [], mark = (n: string) => log.push(`${n} ${Math.round(performance.now() - t0)}ms`)
  progress.seen = f => msg(`Unfolding ${CITY.name} ${Math.round(f * 100)}%`); msg(`Unfolding ${CITY.name}`)
  const baking = Q.has('bakewind'), loading = loadModels(), [city, , models, base, , boats] = await Promise.all([loadCity(), loadTextures(), loading, baking ? null : Pack.open(`${WORLD}/wind.pak`).then(unpackWind), baking ? null : makeShops(scene), baking ? null : makeBoats(scene, loading)]); progress.seen = null; mark('load')
  if (baking) {
    const w = await bakeCityWind(renderer, f => msg(`Solving wind ${Math.round(f * 100)}%`)), u8 = new Uint8Array(w.buffer); let s = ''; for (let i = 0; i < u8.length; i += 32766) s += btoa(String.fromCharCode(...u8.subarray(i, i + 32766)))
    const g = THREE.DataUtils.fromHalfFloat, stat = [1, 4, 10, 22, 30].map(y => { let m = 0, up = 0, mx = 0, n = 0; for (let z = 40; z < 216; z++) for (let x = 40; x < 216; x++) { const o = ((z * BASE[1] + y) * BASE[0] + x) * 4, a = g(w[o]), b = g(w[o + 1]), c = g(w[o + 2]); m += Math.hypot(a, c); up = Math.max(up, b); mx = Math.max(mx, Math.hypot(a, b, c)); n++ } return `h=${y * 14 + 7}: mean ${(m / n).toFixed(2)} max ${mx.toFixed(2)} updraft ${up.toFixed(2)}` })
    Object.assign(window as any, { __windStats: stat, __wind: s }); return
  }
  msg('Growing clouds'); await bakeSky(renderer, () => {}); mark('sky')
  const cullOuter = buildWorld(scene, city); scene.add(makeSkyMesh())
  const props = makeProps(scene, city, models), traffic = makeTraffic(scene, city, models)
  msg('Casting shadows'); await step(); fitCity(); if (PHONE) await cityMap.renderInParts(renderer); else cityMap.render(renderer); (renderer.backend as any).destroyTexture(cityMap.rt.texture); mark('shadow')      // only its depth is ever read
  await bakeGI(renderer, f => msg(`Bouncing light ${Math.round(f * 100)}%`)); mark('light')
  msg('Letting the wind in'); await step()
  const wind = new LiveWind(renderer, base!), particles = makeParticles(scene, renderer); makeSteam(scene, city); makeBirds(scene); makeLamps(city); const show = makeShow(scene, city, models), chopper = makeHelicopter(scene, models), airliners = makeAirliners(scene, models), fixed = makeFixed(city, landmarkLights), wash = new Wash(city)
  const plane = makePlane(), stage = new THREE.Scene(); stage.add(plane.mesh); const collider = new Collider([...city.chunks.buildings, ...landmarkGeo(models)]), fl = Object.assign(new Flight(collider), { wash }), street = new Collider([...city.chunks.ground, ...city.chunks.farGround]); mark('wind+collision')
  const post = makePost(renderer, scene, stage, camera, 0.56, chopper?.rotor), gov = new Governor(post, Q.has('level') ? +Q.get('level')! : undefined), timer = new THREE.GPUTimer(renderer)
  const resize = () => { renderer.setPixelRatio(+(Q.get('dpr') ?? Math.min(devicePixelRatio, 2, Math.sqrt((PHONE ? 2.4e6 : 6.4e6) / (innerWidth * innerHeight))))); renderer.setSize(innerWidth, innerHeight, false); camera.aspect = innerWidth / innerHeight; camera.zoom = PHONE ? Math.min(1, 0.36 + 0.64 * camera.aspect) : 1; camera.updateProjectionMatrix() }      // upright, a phone needs a wider lens
  resize(); addEventListener('resize', resize)

  // ---------------------------------------------------------------- game state
  const OUT = BALCONY_OUT, SIDE = new V3(-OUT.z, 0, OUT.x), HEAD = Math.atan2(OUT.x, -OUT.z), onBalcony = (o: number, y: number, s: number, v = new V3()) => v.copy(BALCONY).addScaledVector(OUT, o).addScaledVector(SIDE, s).setY(BALCONY.y + y)
  const LEDGE = 1.12, qRest = new THREE.Quaternion(), qAim = new THREE.Quaternion(), eul = new THREE.Euler()
  /** Lying on the ledge, a little askew; `lift` is how far a gust has raised the wing it leans on. */
  const lie = (lift: number) => qRest.setFromEuler(eul.set(REST.pitch, -HEAD + 0.34, REST.roll + lift, 'YXZ'))
  const DOWN = new V3(0, -1, 0), START = onBalcony(2.83, LEDGE + restHeight(lie(0)), 0.1), RELEASE = onBalcony(3.7, 1.62, 0.1), WIND_UP = 0.42, THROW = 0.60, keys = new Set<string>(); let state: 'title' | 'throw' | 'fly' | 'down' = 'title', throwT = 0, follow = 1, free = false, invert = true, t = 0, n = 0, downAt = 0, dist = 0, orbit = 0, simTime = 0
  let lens = true; const input = { x: 0, y: 0 }, camPos = new V3(), camDir = new V3(0, 0, -1), look = new V3(), tmp = new V3(), tmp2 = new V3(), flat = new V3(), auto = Q.has('auto')
  const reset = () => { fl.launch(START, HEAD, 0.001); fl.v.set(0, 0, 0); state = 'title'; camDir.set(Math.sin(HEAD), -0.08, -Math.cos(HEAD)); uCrumple.value = 0; wind.first = true }
  const release = () => { fl.launch(RELEASE, HEAD, 14.5 * PACE); fl.w.x = -0.15; state = 'fly'; dist = 0; follow = 0; camDir.copy(OUT); boom = 1.3 }
  const launch = () => { reached('In flight'); state = 'throw'; throwT = 0; $('ui').classList.add('hidden') }
  const card = (title: string, m: string) => { $('title').textContent = title; $('title').className = /\d/.test(title) ? 'time' : ''; $('msg').textContent = m; $('ui').classList.remove('hidden') }
  const stick = PHONE ? makeStick(renderer.domElement) : null, tilt = PHONE ? makeTilt(note) : null
  const title = () => { reset(); card('PAPER', PHONE ? tilt!.on ? 'Drag anywhere to steer. Turn the phone to look around.' : 'Drag anywhere to steer. A second finger looks around.' : 'Space to fly. Arrow keys to steer, with Shift to look around. F for fullscreen. Esc for another city or weather.') }
  addEventListener('keydown', e => {
    if (e.key.startsWith('Arrow') || e.key === ' ') e.preventDefault(); if (e.repeat) return; keys.add(e.key)
    if (e.key === ' ' || e.key === 'Enter') { if (state === 'title') launch(); else if (state === 'down' && t - downAt > 1) title() } else if (e.key === 'r') title(); else if (e.key === 'Escape') leave(); else if (e.key === 'i') invert = !invert; else if (e.key === 'b') lens = !lens; else if (e.key === 'd') $('dbg').style.display = $('dbg').style.display === 'block' ? 'none' : 'block'
  })
  addEventListener('keyup', e => keys.delete(e.key)); addEventListener('blur', () => keys.clear())
  if (PHONE) {
    const row = document.createElement('div'), key = (text: string, f: () => void, big = false) => { const b = document.createElement('button'); b.textContent = text; b.onclick = f; if (big) b.className = 'big'; row.append(b); return b }, way = () => { dir.textContent = invert ? 'Drag down to climb' : 'Drag up to climb' }
    row.id = 'keys'; invert = localStorage.getItem('pitch') !== 'direct'; key('Cities', leave); key('Fly', async () => { if (state === 'down' && t - downAt > 1) title(); if (state === 'title') { (navigator as any).wakeLock?.request('screen').catch(() => {}); await tilt!.ask(); if (state !== 'title') return; tilt!.center(); launch() } }, true)
    const quit = document.createElement('button'); quit.id = 'quit'; quit.textContent = '\u2715'; quit.setAttribute('aria-label', 'Back to the start'); quit.onclick = () => title(); $('ui').after(quit)
    const dir = key('', () => { invert = !invert; localStorage.setItem('pitch', invert ? 'stick' : 'direct'); way() }); way(); const turn = key('', () => { tilt!.set(!tilt!.on); felt(); if (state === 'title') title() }), felt = () => { turn.textContent = `Turn to look: ${tilt!.on ? 'on' : 'off'}` }; felt(); $('msg').after(row)
  }
  const looking = () => keys.has('Shift'), arrows = (a: string, b: string) => (keys.has('Arrow' + a) ? 1 : 0) - (keys.has('Arrow' + b) ? 1 : 0), UP = new V3(0, 1, 0)
  const end = (why: string) => { state = 'down'; downAt = t; const s = Math.round(fl.time), d = Math.hypot(fl.p.x - START.x, fl.p.z - START.z); setTimeout(() => { if (state === 'down') card(`${Math.floor(s / 60)}:${String(s % 60).padStart(2, '0')}`, `${why} ${d > 1000 ? (d / 1000).toFixed(2) + ' km' : Math.round(d) + ' m'} away.${PHONE ? '' : ' Space to fly again, Esc for another city or weather.'}`) }, 1400) }

  /** Height of the road, pavement, lawn or water under the plane. */
  const floor = () => { const c = street.cast(tmp2.set(fl.p.x, fl.p.y + 1, fl.p.z), DOWN, fl.p.y + 2); return c ? fl.p.y + 1 - c.t : -1.8 }
  const simulate = (dt: number) => {
    t += dt; simTime += dt; const ticks = Math.min(3, Math.floor(simTime * 60 + 0.01)); simTime -= ticks / 60; if (simTime > 0.1) simTime = 0
    traffic.update(dt, fl.p, camera); boats?.update(dt, camera); airliners?.update(t); wind.update(ticks, fl.p, fl.v, fl.probes(), traffic)
    if (state === 'throw') {                                                          // lifted off the ledge, drawn back, flung
      throwT += dt; const a = THREE.MathUtils.smoothstep(throwT, 0, WIND_UP), b = Math.min(1, Math.max(0, (throwT - WIND_UP) / (THROW - WIND_UP))), back = onBalcony(2.25, 1.66, 0.16, tmp)
      fl.p.lerpVectors(START, back, a).lerp(RELEASE, b * b); fl.p.y += Math.sin(a * Math.PI) * 0.07; fl.q.copy(lie(0)).slerp(qAim.setFromEuler(eul.set(0.16 * (1 - b) - 0.03 * b, -HEAD, 0, 'YXZ')), a); if (throwT >= THROW) release()
    } else if (state === 'fly') {
      const g = looking() ? 0 : 1; input.x = arrows('Right', 'Left') * g; input.y = arrows('Up', 'Down') * (invert ? -1 : 1) * g; if (stick) { input.x = THREE.MathUtils.clamp(input.x + stick.x, -1, 1); input.y = THREE.MathUtils.clamp(input.y + stick.y * (invert ? -1 : 1), -1, 1) }
      wash.begin(fl.p, t); const o = tmp.copy(fl.p), hit = fl.step(dt, input, wind.samples, traffic); dist += fl.p.distanceTo(o); if (chopper && fl.time - fl.hitAt > 0.4 && wash.strike(fl.p, tmp2)) { fl.v.copy(tmp2); fl.w.set(Math.random() * 30 - 15, Math.random() * 20 - 10, Math.random() * 30 - 15); fl.damage = Math.min(1, fl.damage + 0.4); fl.hitAt = fl.time; fl.rough = 1 } uCrumple.value = fl.damage
      if (hit === 'ground') { fl.v.y = 0; end('Touched down') } else if (fl.rest > 2.5) end('Came to rest on a rooftop')
    } else if (state === 'down' && fl.p.y < 1) {                                   // skid to a stop on the street
      const s = fl.v.length(); fl.v.multiplyScalar(Math.max(0, 1 - dt * 2.4)); fl.p.addScaledVector(fl.v, dt); const e = new THREE.Euler().setFromQuaternion(fl.q, 'YXZ'); e.x *= 1 - dt * 5; e.z += (0.22 - e.z) * dt * 5; e.y += s * dt * 0.12; fl.q.setFromEuler(e); fl.p.y += (floor() + restHeight(fl.q) - fl.p.y) * Math.min(1, dt * 14)
    } else if (state === 'title') { const g = Math.sin(t * 1.1) * Math.sin(t * 2.7 + 1); fl.p.copy(START); fl.q.copy(lie(Math.max(0, g - 0.25) * 0.05)); fl.p.y = BALCONY.y + LEDGE + restHeight(fl.q) }
    plane.mesh.position.copy(fl.p); plane.mesh.quaternion.copy(fl.q); plane.sync()
    const V = fl.air.length(), stall = Math.max(0, Math.abs(fl.alpha) - 0.26); uFlex.value += ((state === 'fly' ? fl.load : 0.2) - uFlex.value) * Math.min(1, dt * 12); uFlutter.value = state === 'fly' ? Math.min(1.6, Math.max(0, V / PACE - 9) * 0.12 + stall * 4 + fl.rough * 1.1) + 0.1 : 0.05
    uWind.value.set(wind.samples[0], 0, wind.samples[2]).clampLength(0, 9)
  }
  const EYE = 'eye' in CITY ? CITY.eye : 0       // a balloon's rim hides more of the ground than a balcony, so you stand taller there
  /** Shift and the arrows swing the camera around the plane, which flies on by itself; let go of Shift and a spring brings it back behind. */
  const glance = { yaw: 0, pitch: 0, vy: 0, vp: 0 }, SPRING = 3.4
  const swing = (dt: number) => {
    tilt?.update(dt)
    if (stick?.looking) { glance.yaw += stick.dx * 0.0065; glance.pitch = THREE.MathUtils.clamp(glance.pitch - stick.dy * 0.0055, -1.25, 0.95); glance.vy = glance.vp = stick.dx = stick.dy = 0; return }
    if (tilt?.live && state !== 'title') { const k = 1 - Math.exp(-dt * 9); glance.yaw = tilt.yaw + (glance.yaw - tilt.yaw) * (1 - k); glance.pitch = tilt.pitch + (glance.pitch - tilt.pitch) * (1 - k); glance.vy = glance.vp = 0; return }
    const g = glance, held = looking(), k = 1 - Math.exp(-dt * 7)
    if (held) { g.vy += (arrows('Right', 'Left') * 2 - g.vy) * k; g.vp += (arrows('Up', 'Down') * 1.3 - g.vp) * k } else { g.vy -= (g.vy * 2 + g.yaw * SPRING) * SPRING * dt; g.vp -= (g.vp * 2 + g.pitch * SPRING) * SPRING * dt }
    g.yaw += g.vy * dt; g.pitch += g.vp * dt; if (held) { g.yaw -= Math.round(g.yaw / 6.2832) * 6.2832; const p = THREE.MathUtils.clamp(g.pitch, -1.25, 0.95); if (p !== g.pitch) { g.pitch = p; g.vp = 0 } }      // home by the shorter way round
    if (!held && Math.abs(g.yaw) + Math.abs(g.pitch) + Math.abs(g.vy) + Math.abs(g.vp) < 1e-4) g.yaw = g.pitch = g.vy = g.vp = 0
  }
  /** Leaving the balcony, focus is pulled from the plane out to 700 m, and everything nearer than that is sharp. `far` is how large a distant point of light then appears, as a share of the picture's height. */
  let far = 0.016 / 1.5; const FAR = Q.has('far') ? +Q.get('far')! : 0.0014, FOCUS = 700, racking = (dt: number) => {
    const k = 1 - Math.exp(-dt * 2.4), f = 1 / post.focus.value; far += ((lens ? FAR : 0) - far) * k; post.focus.value = 1 / (f + (1 / FOCUS - f) * k); post.aperture.value = far * post.focus.value; post.nearK.value -= post.nearK.value * k; if (post.nearK.value < 0.002) post.nearK.value = 0
  }
  const viewDir = new V3(), chase = (dt: number) => {
    swing(dt)
    if (state === 'title' || state === 'throw') {                                      // standing on the balcony, the city past the ledge
      orbit += dt * (state === 'throw' ? 0 : 0.16); const s = Math.sin(orbit), k = state === 'throw' ? THREE.MathUtils.smoothstep(throwT, 0, WIND_UP) : 0
      onBalcony(1.80 - k * 0.45, 1.56 + EYE + Math.sin(orbit * 0.7) * 0.03 + k * 0.14, -0.26 + s * 0.22, camera.position); onBalcony(9, 0.55 - DECK.tilt, 0.45 + s * 0.3, look); camera.up.set(0, 1, 0); camera.lookAt(look); camera.rotateOnWorldAxis(UP, -glance.yaw); camera.rotateX(glance.pitch); camera.fov = 62 - k * 4; camera.updateProjectionMatrix(); balconyCam.copy(camera.position); balconyQ.copy(camera.quaternion); post.focus.value = camera.position.distanceTo(fl.p); post.aperture.value = lens ? 0.016 : 0; far = post.aperture.value / post.focus.value; post.nearK.value = 1; post.bars.value = 1; return
    }
    racking(dt); post.bars.value += ((state === 'down' ? 1 : 0) - post.bars.value) * Math.min(1, dt * 1.3); if (post.bars.value < 0.002) post.bars.value = 0
    const sp = fl.v.length(); if (sp > 0.6) { flat.copy(fl.v).normalize(); flat.y = THREE.MathUtils.clamp(flat.y, -0.55, 0.35) * 0.8; const nose = tmp.set(0, 0, -1).applyQuaternion(fl.q); nose.y *= 0.4; flat.addScaledVector(nose, fl.time - fl.hitAt < 1.5 ? 0.1 : 0.5).normalize(); camDir.lerp(flat, 1 - Math.exp(-dt * (fl.time - fl.hitAt < 1.2 ? 1.2 : 2.6))).normalize() }
    const back = 1.22 + Math.max(0, sp - 9) * 0.02; viewDir.copy(camDir); if (glance.yaw || glance.pitch) { const h = Math.hypot(camDir.x, camDir.z), up = THREE.MathUtils.clamp(Math.atan2(camDir.y, h) + glance.pitch, -1.4, 1.2), a = Math.atan2(camDir.x, -camDir.z) + glance.yaw; viewDir.set(Math.sin(a) * Math.cos(up), Math.sin(up), -Math.cos(a) * Math.cos(up)) }
    look.copy(fl.p).addScaledVector(viewDir, 1.6); look.y += 0.05
    tmp.copy(viewDir).multiplyScalar(-back); tmp.y += 0.36; const L = tmp.length(), dir = tmp2.copy(tmp).multiplyScalar(1 / L), c = collider.cast(fl.p, dir, L + 0.3), want = c ? Math.max(0.35, c.t - 0.3) : L
    boom += (want - boom) * Math.min(1, dt * (want < boom ? 18 : 2.5)); camPos.copy(fl.p).addScaledVector(dir, boom); camPos.y = Math.max(camPos.y, 0.22)
    const shake = Math.min(1.6, fl.w.length() * 0.02 + fl.rough * 0.8 + Math.max(0, sp / PACE - 9) * 0.045) * 0.014; camPos.x += Math.sin(t * 13.1) * shake; camPos.y += Math.sin(t * 17.3) * shake
    camera.position.copy(camPos); camera.up.set(0, 1, 0); camera.lookAt(look); const right = tmp.set(1, 0, 0).applyQuaternion(fl.q); roll += (THREE.MathUtils.clamp(Math.asin(THREE.MathUtils.clamp(right.y, -1, 1)), -0.7, 0.7) * 0.32 * Math.cos(glance.yaw) - roll) * Math.min(1, dt * 3); camera.rotateZ(roll); camera.fov += (61 + Math.min(20, Math.max(0, sp - 9) * 1.6) - camera.fov) * Math.min(1, dt * 2.2)
    if (follow < 1) {                                                                  // the camera leaps off the balcony after the plane
      follow = Math.min(1, follow + dt / 1.25); const k = follow * follow * (3 - 2 * follow), q = camera.quaternion.clone(); camera.position.lerpVectors(balconyCam, camPos, k * k); camera.position.y += Math.sin(k * Math.PI) * 0.22; camera.quaternion.copy(balconyQ).slerp(q, k); camera.fov += Math.sin(k * Math.PI) * 0.9
    }
    camera.updateProjectionMatrix()
  }
  const balconyCam = new V3(), balconyQ = new THREE.Quaternion(), prevCam = new V3()
  let boom = 1.35, roll = 0, last = performance.now(), busy = false
  const mirror = makeMirror(renderer, plane.mesh, plane.solid)
  /** Height of whatever the plane is above: the ledge it rests on, a roof, or the street. */
  const below = () => { if (state === 'title' || state === 'throw') return BALCONY.y + LEDGE; const c = collider.cast(fl.p, DOWN, REACH); return c ? fl.p.y - c.t : fl.p.y < REACH ? floor() + 0.01 : -1e4 }
  /** The mark in the middle is the plane, always pointing up; the dial turns around it so that N lies where north is (-z in the city), seen from its direction of flight. */
  const dial = $('dial'); let heading = 1e9
  const compass = () => { const d = Math.hypot(fl.v.x, fl.v.z) > 0.6 ? fl.v : tmp.set(0, 0, -1).applyQuaternion(fl.q), h = Math.round(Math.atan2(d.x, -d.z) * 360 / Math.PI) / 2; if (h !== heading) { heading = h; dial.style.transform = `rotate(${-h}deg)` } }
  const tidy = shed(renderer, Object.values(city.chunks).flat())
  const pace = new Pace(), turns = PHONE ? new Turns((renderer.backend as any).device) : null, display = PHONE ? makeScreen(renderer.domElement) : null; let told = 0, toldAt = 0, cpu = 0
  const tick = (now: number) => {
    const r = pace.due(now, turns?.ready); if (!r) return; const c0 = performance.now(); frame(now, r); cpu += (performance.now() - c0 - cpu) * 0.1; if (!turns) return; display!.frame(); turns.sent()
    if (now - toldAt > 1000) { const s = `${Math.round((n - told) * 1000 / (now - toldAt))} fps, prepare ${Math.round(cpu)} ms, wait ${Math.round(turns.wait)} ms, ${turns.waiting} under way, ${gov.info.name}`; if (toldAt) { note(`${state} ${s}`); display!.second(s) } told = n; toldAt = now }
  }
  /** `refreshes`: how long the previous picture was up, in refreshes of the screen. */
  const frame = (now: number, refreshes = 0) => {
    const raw = refreshes ? Math.min(100, refreshes * 1000 / pace.hz) : Math.min(100, now - last); last = now; const dt = auto ? 1 / 60 : Math.min(raw / 1000, 0.05); n++; uFrame.value = n % 61; glow.begin(fl.p); simulate(dt); uBefore.value = uTime.value; uTime.value = t; show.update(t); if (chopper) { chopper.update(t); wash.rotor(t, chopper.hub, chopper.axis, chopper.right, chopper.speed) } fixed(); glow.commit(); if (!free) chase(dt); if (free) { post.bars.value = 0; if (Q.has('far')) { post.focus.value = FOCUS; post.nearK.value = 0; post.aperture.value = FAR * FOCUS } else post.aperture.value = 0 }
    uCam.value.copy(camera.position); if (dt > 0) { tmp.copy(camera.position).sub(prevCam).multiplyScalar(1 / dt); if (tmp.length() < 60) uCamVel.value.lerp(tmp, 0.35); prevCam.copy(camera.position) }
    const timed = !busy && n % 6 === 0 && (!PHONE || Q.has('timer')); if (timed) { busy = true; timer.begin() }
    props.update(camera); cullOuter(camera.position); particles.update(free ? camera.position : fl.p, dt); if (fl.p.y < 140) carMap.follow(tmp.set(fl.p.x, 0, fl.p.z), 62, 160); if (n < 3 || !WX.night) { if (fl.p.y < 140 || n < 3) carMap.render(renderer); planeMap.render(renderer) } mirror.render(camera, below()); post.render(); compass()
    if (timed) timer.end().then((r: any) => { busy = false; if (r) gov.sample(r.delta) }, () => { busy = false })
    if (turns) gov.gpu = turns.wait; gov.frame(raw, refreshes > pace.hold * (PHONE ? 2 : 1)); if (n === 2) mark('first frame'); if (n % 60 === 2) tidy()
    if (n % 12 === 0 && $('dbg').style.display === 'block') $('dbg').textContent = `${(1000 / gov.ms).toFixed(0)} fps   gpu ${gov.gpu.toFixed(1)} ms\nquality ${gov.info.name} (${Math.round(gov.info.scale * 100)}%)\nair ${fl.air.length().toFixed(1)} m/s   ground ${fl.v.length().toFixed(1)} m/s\nwind ${fl.wind.length().toFixed(1)} m/s   lift ${fl.wind.y.toFixed(1)}\nheight ${fl.p.y.toFixed(0)} m   climb ${fl.v.y.toFixed(1)} m/s\ntriangles ${(renderer.info.render.triangles / 1e6).toFixed(1)} M   cars ${traffic.count}`
  }
  reset(); msg('Folding the plane'); await step(); const done = () => (renderer.backend as any).device.queue.onSubmittedWorkDone() as Promise<void>
  if (PHONE) {      // the first picture is built up a few things at a time: preparing everything at once takes more memory than a phone gives
    const hidden = new Map<THREE.Object3D, number>(); for (const s of [scene, motes.scene]) s.traverse(o => { if ((o as THREE.Mesh).isMesh || (o as THREE.Points).isPoints) { hidden.set(o, o.layers.mask); o.layers.mask = 0 } })
    const all = [...hidden], N = 4
    for (let i = 0; i <= all.length; i += N) { frame(performance.now()); await done(); tidy(); await step(); msg(`Folding the plane ${Math.round(i / all.length * 100)}%`); for (const [o, m] of all.slice(i, i + N)) o.layers.mask = m }
  }
  frame(performance.now()); await done(); tidy()
  await watch(renderer, adapter, () => frame(performance.now()), post.chain, () => `${CITY.name} ${WX.name}, ${state}, ${n} frames, quality ${gov.info.name}, show ${SHOW}, ${log.join(', ')}`).start()
  renderer.setAnimationLoop(tick); if (auto) launch(); else title(); $('shade').style.opacity = '0'
  const lookAt = (s: string) => { free = true; const [x, y, z, yaw, pitch, fov] = s.split(',').map(Number); camera.position.set(x, y, z); camera.rotation.set(pitch * Math.PI / 180, -yaw * Math.PI / 180, 0, 'YXZ'); if (fov) { camera.fov = fov; camera.updateProjectionMatrix() }; fl.p.set(x, y, z) }
  Object.assign(window as any, { __dbg: { motes, uMirror, frame, tick, renderer, camera, scene, post, cityMap, look: lookAt, log, frames: () => n, THREE, fl, keys, gov, pace, wind, traffic, launch, title, release, glance, tilt, stick, chopper, boats, airliners, wash, glow, state: () => state, time: () => t, clock: (v: number, k: number) => { t = v; n = k }, chase: () => { free = false } } })
}
