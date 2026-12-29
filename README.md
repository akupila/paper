# Paper

A paper plane over New York, Tokyo, Paris, Dubai and Helsinki. three.js + WebGPU, runs in Chrome.

Play it at https://akupila.github.io/paper/

    nix develop
    pnpm install
    pnpm dev            # http://localhost:5199

Left and right pick a city, up and down the weather, Space or a click on the city starts; Esc returns to the menu. F toggles fullscreen, B the depth of field (only things more than 700 m away go soft in flight). `?city=paris&weather=winter` opens one directly.

The weathers are Golden hour just after a shower (`rain`), Summer evening just after sunset (`dusk`) and Winter morning (`winter`), with snow in New York and Paris, the dark morning before Christmas in Helsinki (15 cm of snow, ice on the harbour, lights over Aleksanterinkatu, a market on Senate Square), and low fog in Dubai.

Space launches the plane. Left/right bank, up lowers the nose, down raises it, as on a flight stick. Shift with the arrows looks around; letting go of Shift swings the camera back behind the plane. `I` swaps up and down, `R` restarts, `D` shows the debug overlay.

## Generated assets (not in git)

    pnpm assets:fetch   # OpenStreetMap extracts, CC0 textures (Poly Haven, ambientCG), Noto Sans JP (OFL), people (Rocketbox, MIT; 620 MB)
    pnpm assets:build   # all cities: mesh, traffic paths, height map, Blender models; then packs them
    pnpm assets:wind    # citywide wind solve; needs `pnpm dev` running; then packs again

One city at a time: `uv run scripts/build_city.py paris`, `uv run scripts/shops.py paris`, `$BLENDER --background --python scripts/build_landmarks.py -- paris`, `node scripts/bake_wind.mjs paris`. Rerun the wind whenever a city's buildings change, and finish with `node scripts/pack.mjs paris` (and `uv run scripts/pack_images.py paris` for ground colours and menu pictures): the scripts write to `data/world`, the game only reads the packed files in `public/`.

## What gets downloaded, and when

1. The menu: a small script (`src/main.ts`) and one picture per city for the weather on show. Other weathers' pictures come when that weather is chosen.
2. Once a city is picked: the game itself (`src/game.ts` with three.js), shared textures and props, and that city's `city.pak`, `models.pak`, `wind.pak` and `albedo.webp`. Leaf textures only in seasons with leaves.

`scripts/pack.mjs` rounds coordinates (4 mm steps in the city, 0.5 mm in models, 2 cm/s in the wind), predicts each number from its neighbours, runs meshoptimizer and gzips the result; `src/pack.ts` undoes it while the file arrives. `pnpm build` writes a plain static site to `dist/`, which works in any folder of any HTTPS host (WebGPU needs HTTPS). `bash scripts/publish.sh` builds it and puts it on GitHub Pages.

## Adding a city

1. Map queries in `scripts/fetch_osm.sh`, and a wider `coast` cut if the sea is near.
2. Position, launch deck, wind and ground colours in `cities.json`.
3. Materials, street widths and guessed heights in the `STYLE` table of `scripts/build_city.py`.
4. The tower, its deck and any local props as a function in `scripts/build_landmarks.py`.
5. Its id in `CITIES` in `src/city.ts`, and its camera positions in `scripts/menu_shots.mjs`, which renders the menu pictures into `data/menu/`: tall ones for cities side by side, and wide ones from afar for upright phones; `scripts/pack_images.py` makes the small versions.

Each city needs two launch decks: one facing the evening sun, and `morning` on the opposite side.

## Landmarks

Monuments with a model of their own are listed under `landmark` in `cities.json`: `at` and `yaw` place the model, and

- `replaces` (metres) and `drop` (map ids) name the mapped buildings it stands in for, `keep` spares some of them;
- `solid` is the largest footprint among those that stays as an obstacle for wind, trees and lamps, `pads` adds plain blocks for ground the model brings along (`[x0, y0, x1, y1, height]` along the model's axes);
- `far` names a simpler model shown beyond 480 m, `collide` one used only for collisions, `not` the weathers it is away in (the ferries leave Helsinki in winter), `only` the ones it is there for.
- `above` replaces only mapped parts that start above that height, `drop` lists map ids to replace; the plane flies through a `ghost`.

`LOOK` in `scripts/build_city.py` sets style and colour for well-known buildings that keep their mapped shape. The models are in `scripts/helsinki.py` and `scripts/monuments.py`; `scripts/christmas.py` has Helsinki's Christmas lights, whose glow on walls and snow is computed in `src/shading.ts`.

`scripts/arc.py` holds the Arc de Triomphe with its sculpture, `scripts/liberty.py` sculpts the Statue of Liberty (its result is kept in `data/raw/liberty.npz`), `scripts/isle.py` lays out her island from the map, `scripts/downtown.py` holds the Brooklyn and Manhattan Bridges, the Oculus, the memorial pools and the spire of One World Trade Center, `scripts/helsinki.py` everything in Helsinki (with the station's trains and platform roofs in `scripts/trains.py` and the two ferries in `scripts/ships.py`), `scripts/blendkit.py` the shared tools. The `FLOOD` and `CARVED` materials are weathered stone with evening floodlights, with and without visible courses of blocks. Preview a model without the game:

    $BLENDER --background --python scripts/helsinki.py -- preview out cathedral 30,-120,40:0,0,20:60

## Weather

`src/weather.ts` holds sun, sky, haze, ground, trees, lamps and colour grade for each weather, shared by all cities. It is applied at load, when light and shadows are baked. Snow surfaces are in `src/snow.ts`.

## How it fits together

- `scripts/build_city.py` turns map data into meshes with facade coordinates, party walls, curbs, markings and props.
- `src/sky.ts`, `src/gi.ts`, `src/shadows.ts`: the sun never moves, so sky, clouds, bounced light and city shadows are computed once at load.
- `src/facade.ts`: windows, interiors and glass reflections, all procedural.
- `scripts/shops.py`: every shop, cafe, bank and hotel on the map gets a front on the nearest free wall, with its name over the door. The lettering is set in free fonts and the company's colours, without logo artwork, and stored as distance fields (`signs.webp`). `scripts/rooms.py` renders the rooms behind the glass in Blender; `src/shops.ts` draws the fronts and `src/rooms.ts` looks into the rooms with one texture read.
- `scripts/furniture.py` and `scripts/kerbside.py`: models of what stands on each city's pavements, and where. Hydrants, bins, benches, post boxes, metro entrances, advertising columns and bicycle docks are at their mapped places; fire escapes line up with the window floors of `src/facade.ts`.
- `scripts/vans.py`: four delivery vans per city, in the colours of companies that drive there. Some are parked, some take part in the traffic.
- `scripts/waterways.py`, `scripts/boats.py`, `src/boats.ts`: boats on the mapped ferry lines and on the Seine, with wakes and with their lights on the water.
- `src/cyclists.ts`: cyclists at the kerb of the same streets, stopping at the same lights; cars give way to them. `src/airliners.ts`: airliners on their way in or out, with their lights.
- `scripts/roadnet.py`: lanes, junctions, ways through them and the phases of the traffic lights, from the mapped streets. `src/roads.ts` drives on it: cars queue, change lanes, give way, and pull aside for sirens. `scripts/signals.py` and `src/signals.ts` are the masts and their lamps, lit by the same clock.
- `src/wind.ts`: D3Q19 lattice Boltzmann solver. Coarse and baked for the whole city, 1.5 m and live around the plane.
- `scripts/rails.py`, `src/trains.ts`: a way through the mapped tracks from every platform to the edge of the map, and trains that never take conflicting ones.
- `scripts/streetlife.py`: tram and metro lines, overhead wires, stops with people waiting, terraces in front of the mapped cafes, and the ways people walk. `src/transit.ts` runs the trams (Helsinki) and the metro (Dubai), `src/people.ts` the walkers, `src/traffic.ts` cars and buses, which pull up at their stops and give way to trams.
- `scripts/transit.py` and `scripts/people.py`: Blender models of trams, metro, each city's bus, people and cafe furniture. Terraces are out on summer evenings, in Dubai also on winter mornings.
- Summer evenings: `scripts/crowd.py` poses scanned characters twice each at three levels of detail (1.6 MB, loaded only then), and the game sways between the poses. `scripts/streetlife.py` puts them on terraces, blankets and in audiences. `scripts/events.py` has the concert stage (Champ-de-Mars, Burj Park), the film screen at the Battery and the Bon dance at Zojo-ji; `src/show.ts` their moving lights and pictures, Dubai's fountains and lasers, and the fireworks and glitter of the Eiffel Tower on the fourteenth of July, `src/event.ts` the light they throw and the moving pictures on the Burj Khalifa.
- `src/flight.ts`: glider dynamics and exact mesh collisions.
- `src/wash.ts`: air moved by machines. Fans on New York's roofs (`scripts/rooftop.py`) blow turbulent jets, and the helicopter leaves a column of downwash when slow and two tip vortices when fast. The plane feels the air at its centre, wingtips, nose and tail, so it is tipped over and not only lifted.
- `src/helicopter.ts`, `scripts/cars.py`: New York's helicopter, police cars and ambulances. `src/flares.ts` draws lamps that move.
- `src/glow.ts`: lamps, sirens, lasers and fireworks near the plane light its paper.
- `src/plane.ts`: the plane, drawn at full resolution with multisampling on top of the upscaled city.
- `src/upscale.ts`: temporal upscaler. The city is drawn at 60 % of the output resolution with a shifting sub-pixel offset, and the detail is gathered over many frames.
- `src/post.ts`: mist, ambient occlusion, bloom, lens effects, motion blur, sharpening and grade.
- `src/quality.ts`: adaptive quality. Starts at the level that holds 60 fps on an M2 Pro and steps down on missed frames, not on GPU time.
- `src/pace.ts`: shows every picture for the same number of screen refreshes, so a 120 Hz screen gets an even 60 fps.

## Phones

Needs iOS 26 or later; Chrome and Safari use the same engine there. `src/touch.ts` decides whether this is a phone (`?phone=1` or `0` overrides it). Smaller light, shadow and sky buffers, half-size pictures (`scripts/pack_phone.py`) and a city that is revealed piece by piece keep the page within what iOS allows.

- Never more than two pictures under way (`Turns` in `src/report.ts`). An iPhone's browser stopped the graphics after a while when they were sent without a limit; one at a time halves the frame rate.
- An iPhone draws everything and still shows a black screen when nothing else on the page changes. `src/screen.ts` nudges the canvas once a second, which cures it; `?show=0` to `4` compares other remedies, `?stats=1` shows frame rate and waiting time.
- `src/tilt.ts` turns the camera with the phone. Permission can only be asked from a tap, so Fly does it. `node scripts/tilt.mjs` checks the angles.
- The simulator has no WebGPU; only a real phone tells. If the graphics fail there, the page shows a report that can be copied. `?report=1` shows it always, with a status line.
- `node scripts/touch.mjs outDir city:weather` plays with fingers, upright and sideways. `PHONE=1 node scripts/memory.mjs` measures the phone's memory.

## Performance rules

- Upload only what changed. Instances that change every frame go through `Stream` (three buffers in turn), so the CPU never overwrites what the GPU is still reading. Do not mark attributes as dynamic: three.js then uploads them every frame.
- Uniforms made with `T.uniform` share one buffer for all objects.
- Patterns are filtered with `foot()` instead of `fwidth()`, and textures use `uBias`: both account for the upscaler, which resolves more than one frame's pixels.
- Anything that moves needs `positionPrevious`, or the upscaler smears it.
- Models with many instances need a version for the distance (`thin()` in `src/props.ts` makes one for trees).
- Let go of what is no longer needed (`src/unload.ts`): `once(texture)` drops a picture's pixels after they reach the GPU, `shed()` does the same for geometry. Anything that still reads an array on the CPU, like the collider, keeps its own attribute.

## Checks

    pnpm check
    node scripts/shot.mjs outDir name=x,y,z,yaw,pitch   # render viewpoints
    CITY=tokyo node scripts/soak.mjs 6                  # full random flights; CITY and WEATHER work for all of these
    N=2400 node scripts/traffic_test.mjs nyc 8           # the traffic alone: speeds, queues, overlapping cars
    node scripts/flight.mjs 60 2                        # real flight at 60 Hz: missed frames, uploads, CPU
    node scripts/load.mjs 2                             # frame cost with the GPU at full clock; ignore the first row
    node scripts/passes.mjs 2                           # GPU time per pass
    node scripts/cost.mjs paris dusk 2 "-300,170,300,60,-12,60"   # what each group of meshes costs on the GPU, repeatable to 0.05 ms
    node scripts/memory.mjs paris:dusk                  # what is held on the GPU and in JavaScript
    node scripts/perf.mjs 2                             # cost per feature
    node scripts/still.mjs out.png x,y,z,yaw,pitch,fov  # repeatable picture in motion, for judging sharpness

Close other tabs running the game while measuring. Apple GPUs lower their clock under light load, so compare milliseconds from `load.mjs`, not from the others.

## License

The code is under the [MIT License](LICENSE). What it builds on keeps its own terms:

- Map data: © [OpenStreetMap contributors](https://www.openstreetmap.org/copyright), ODbL. This includes the city data made from it.
- People on summer evenings: [Microsoft Rocketbox](https://github.com/microsoft/Microsoft-Rocketbox) avatar library, MIT (`public/licences/rocketbox.txt`).
- Textures: [Poly Haven](https://polyhaven.com) and [ambientCG](https://ambientcg.com), CC0.
- Fonts used for lettering: from Google Fonts, SIL Open Font License.
- Names of shops and companies belong to their owners; they are there because they are on the map.
