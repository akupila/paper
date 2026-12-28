#!/usr/bin/env bash
# Downloads the OpenStreetMap extracts used by build_city.py (ODbL, (c) OpenStreetMap contributors).
set -euo pipefail
cd "$(dirname "$0")/.." && mkdir -p data/raw/{nyc,tokyo,paris,dubai,helsinki} data/raw/font
get() { curl -fsS -m 280 -A "osm-extract-script/1.0" --data-urlencode "data=$(cat)" https://overpass-api.de/api/interpreter -o "data/raw/$1.json"; }
get nyc/core <<'Q'
[out:json][timeout:280][bbox:40.6962,-74.0352,40.7292,-73.9916];
(
  way["building"];
  way["building:part"];
  relation["building"];
  relation["building:part"];
  way["highway"];
  way["leisure"~"park|garden|pitch"];
  relation["leisure"~"park|garden"];
  way["natural"="water"];
  relation["natural"="water"];
  way["landuse"~"grass|brownfield|construction"];
  way["man_made"~"pier|bridge"];
  relation["man_made"="bridge"];
  node["natural"="tree"];
  node["highway"="traffic_signals"];
);
out body geom;
Q
get nyc/wide <<'Q'
[out:json][timeout:280][bbox:40.625,-74.115,40.812,-73.900];
(
  way["building"]["height"~"^(3[5-9]|[4-9][0-9]|[1-5][0-9][0-9])([.]|$| )"];
  way["building"]["building:levels"~"^(1[2-9]|[2-9][0-9]|1[0-9][0-9])$"];
  way["leisure"="park"](if:length()>1400);
  relation["leisure"="park"];
);
out body geom;
Q
get nyc/coast <<'Q'
[out:json][timeout:280][bbox:40.56,-74.20,40.88,-73.80];
way["natural"="coastline"];
out body geom;
Q
# Liberty Island with its shore, and what stands on Ellis Island and Governors Island
get nyc/statue <<'Q'
[out:json][timeout:180][bbox:40.6875,-74.0480,40.6915,-74.0425];
(way["building"];way["building:part"];relation["building"];relation["building:part"];way["highway"];way["man_made"];way["leisure"];);
out body geom;
Q
get nyc/isles <<'Q'
[out:json][timeout:150];
(
  way["building"](40.6965,-74.0450,40.7015,-74.0360);
  way["building"](40.6830,-74.0270,40.6945,-74.0105);
  relation["building"](40.6965,-74.0450,40.7015,-74.0360);
  relation["building"](40.6830,-74.0270,40.6945,-74.0105);
);
out body geom;
Q
# The other cities: a detailed core, the skyline around it, and a wider cut of the coast where there is one.
get tokyo/core <<'Q'
[out:json][timeout:240][bbox:35.6424,139.7255,35.6748,139.7654];
(
  way["building"];
  way["building:part"];
  relation["building"];
  relation["building:part"];
  way["highway"];
  way["leisure"~"park|garden"];
  relation["leisure"~"park|garden"];
  way["natural"~"water|wood"];
  relation["natural"="water"];
  way["railway"="rail"];
  node["natural"="tree"];
  node["highway"="traffic_signals"];
);
out body geom;
Q
get tokyo/wide <<'Q'
[out:json][timeout:280][bbox:35.575,139.645,35.745,139.850];
(
  way["building"]["height"~"^(3[5-9]|[4-9][0-9]|[1-6][0-9][0-9])([.]|$| )"];
  way["building"]["building:levels"~"^(1[2-9]|[2-9][0-9])$"];
  way["natural"="coastline"];
  way["leisure"="park"](if:length()>1400);
  relation["leisure"="park"];
);
out body geom;
Q
get tokyo/coast <<'Q'
[out:json][timeout:200][bbox:35.52,139.60,35.80,139.90];
way["natural"="coastline"];
out body geom;
Q
get paris/core <<'Q'
[out:json][timeout:280][bbox:48.8420,2.2696,48.8748,2.3194];
(
  way["building"];
  way["building:part"];
  relation["building"];
  relation["building:part"];
  way["highway"];
  way["leisure"~"park|garden|pitch"];
  relation["leisure"~"park|garden"];
  way["natural"~"water|sand"];
  relation["natural"="water"];
  way["landuse"~"grass|brownfield|construction"];
  way["railway"~"rail|subway|light_rail"];
  node["natural"="tree"];
  node["highway"="traffic_signals"];
);
out body geom;
Q
get paris/wide <<'Q'
[out:json][timeout:280][bbox:48.775,2.170,48.942,2.419];
(
  way["building"]["height"~"^(3[5-9]|[4-9][0-9]|[1-8][0-9][0-9])([.]|$| )"];
  way["building"]["building:levels"~"^(1[2-9]|[2-9][0-9]|1[0-9][0-9])$"];
  way["natural"="coastline"];
  way["natural"="water"](if:length()>1200);
  relation["natural"="water"];
  way["leisure"="park"](if:length()>1400);
  relation["leisure"="park"];
);
out body geom;
Q
get dubai/core <<'Q'
[out:json][timeout:280][bbox:25.1808,55.2563,25.2136,55.2925];
(
  way["building"];
  way["building:part"];
  relation["building"];
  relation["building:part"];
  way["highway"];
  way["leisure"~"park|garden|pitch"];
  relation["leisure"~"park|garden"];
  way["natural"~"water|sand"];
  relation["natural"="water"];
  way["landuse"~"grass|brownfield|construction"];
  way["railway"~"rail|subway|light_rail"];
  node["natural"="tree"];
  node["highway"="traffic_signals"];
);
out body geom;
Q
get dubai/wide <<'Q'
[out:json][timeout:280][bbox:25.110,55.180,25.285,55.370];
(
  way["building"]["height"~"^(3[5-9]|[4-9][0-9]|[1-8][0-9][0-9])([.]|$| )"];
  way["building"]["building:levels"~"^(1[2-9]|[2-9][0-9]|1[0-9][0-9])$"];
  way["natural"="coastline"];
  way["natural"="water"](if:length()>1200);
  relation["natural"="water"];
  way["leisure"="park"](if:length()>1400);
  relation["leisure"="park"];
);
out body geom;
Q
get dubai/coast <<'Q'
[out:json][timeout:280][bbox:25.03,55.08,25.37,55.47];
way["natural"="coastline"];
out body geom;
Q
get helsinki/core <<'Q'
[out:json][timeout:280][bbox:60.1564,24.9128,60.1895,24.9790];
(
  way["building"];
  way["building:part"];
  relation["building"];
  relation["building:part"];
  way["highway"];
  way["leisure"~"park|garden|pitch"];
  relation["leisure"~"park|garden"];
  way["natural"~"water|sand|wood|bare_rock"];
  relation["natural"~"water|wood|bare_rock"];
  way["landuse"~"grass|brownfield|construction|cemetery"];
  way["railway"~"rail|tram|platform"];
  node["natural"="tree"];
  node["highway"="traffic_signals"];
);
out body geom;
Q
get helsinki/wide <<'Q'
[out:json][timeout:280][bbox:60.095,24.790,60.255,25.105];
(
  way["building"]["height"~"^(3[5-9]|[4-9][0-9]|[1-8][0-9][0-9])([.]|$| )"];
  way["building"]["building:levels"~"^(1[2-9]|[2-9][0-9]|1[0-9][0-9])$"];
  way["natural"="coastline"];
  way["natural"="water"](if:length()>1200);
  relation["natural"="water"];
  way["leisure"="park"](if:length()>1400);
  relation["leisure"="park"];
);
out body geom;
Q
get helsinki/coast <<'Q'
[out:json][timeout:280][bbox:60.02,24.65,60.33,25.25];
way["natural"="coastline"];
out body geom;
Q
# life in the streets: cafes and bars with their terraces, bus and tram stops
for c in nyc:40.6962,-74.0352,40.7292,-73.9916 tokyo:35.6424,139.7255,35.6748,139.7654 paris:48.8420,2.2696,48.8748,2.3194 dubai:25.1808,55.2563,25.2136,55.2925 helsinki:60.1564,24.9128,60.1895,24.9790; do
get "${c%%:*}/life" <<Q
[out:json][timeout:180][bbox:${c#*:}];
(
  node["amenity"~"^(cafe|restaurant|bar|pub|ice_cream)$"];
  way["leisure"="outdoor_seating"];
  node["railway"="tram_stop"];
  node["highway"="bus_stop"];
);
out body geom;
Q
done
# what is on the ground floors, and small things on the pavements
for c in nyc:40.6962,-74.0352,40.7292,-73.9916 tokyo:35.6424,139.7255,35.6748,139.7654 paris:48.8420,2.2696,48.8748,2.3194 dubai:25.1808,55.2563,25.2136,55.2925 helsinki:60.1564,24.9128,60.1895,24.9790; do
get "${c%%:*}/shops" <<Q
[out:json][timeout:240][bbox:${c#*:}];
(
  nwr["shop"]["name"];
  nwr["amenity"~"^(bank|pharmacy|fast_food|restaurant|cafe|bar|pub|ice_cream|cinema|theatre|post_office|bicycle_rental|fuel|police|fire_station|vending_machine)$"];
  nwr["tourism"~"^(hotel|museum)$"]["name"];
  node["railway"="subway_entrance"];
  node["amenity"~"^(bench|waste_basket|post_box|telephone)$"];
  node["emergency"="fire_hydrant"];
  node["advertising"];
  way["route"="ferry"];
);
out body center;
Q
done
# Noto Sans JP (SIL Open Font License) for the shop signs in Tokyo
[ -f data/raw/font/NotoSansJP.ttf ] || curl -fsSL -A "osm-extract-script/1.0" -o data/raw/font/NotoSansJP.ttf "https://github.com/google/fonts/raw/main/ofl/notosansjp/NotoSansJP%5Bwght%5D.ttf"
# lettering on the trains and ferries in Helsinki (SIL Open Font License)
for f in anton/Anton-Regular playfairdisplaysc/PlayfairDisplaySC-Black; do [ -f "data/raw/font/${f#*/}.ttf" ] || curl -fsSL -A "osm-extract-script/1.0" -o "data/raw/font/${f#*/}.ttf" "https://github.com/google/fonts/raw/main/ofl/$f.ttf"; done
# lettering over the shops (SIL Open Font License)
while read -r name path; do [ -f "data/raw/font/$name.ttf" ] || curl -fsSL -A "osm-extract-script/1.0" -o "data/raw/font/$name.ttf" "https://github.com/google/fonts/raw/main/ofl/$path"; done <<'F'
Montserrat montserrat/Montserrat%5Bwght%5D.ttf
Oswald oswald/Oswald%5Bwght%5D.ttf
Playfair playfairdisplay/PlayfairDisplay%5Bwght%5D.ttf
Cormorant cormorantgaramond/CormorantGaramond%5Bwght%5D.ttf
Pacifico pacifico/Pacifico-Regular.ttf
Lobster lobster/Lobster-Regular.ttf
Josefin josefinsans/JosefinSans%5Bwght%5D.ttf
Archivo archivoblack/ArchivoBlack-Regular.ttf
WorkSans worksans/WorkSans%5Bwght%5D.ttf
Kufi notokufiarabic/NotoKufiArabic%5Bwght%5D.ttf
Fredoka fredoka/Fredoka%5Bwdth,wght%5D.ttf
Slab zillaslab/ZillaSlab-Bold.ttf
F
# where the boats go (scripts/waterways.py)
for c in nyc:40.6962,-74.0352,40.7292,-73.9916 tokyo:35.6424,139.7255,35.6748,139.7754 paris:48.8420,2.2696,48.8748,2.3194 dubai:25.1808,55.2563,25.2136,55.2925 helsinki:60.1564,24.9128,60.1895,24.9790; do
get "${c%%:*}/boats" <<Q
[out:json][timeout:180][bbox:${c#*:}];
(
  way["route"="ferry"];
  way["waterway"~"^(river|canal|fairway)$"];
);
out geom;
Q
sleep 6
done
# Blender only knows the lightest cut of a variable font, so the vans (scripts/vans.py) get heavy ones of their own
for f in Montserrat:wght=800 WorkSans:wght=700 Fredoka:wght=700,wdth=100 NotoSansJP:wght=900 Kufi:wght=800; do n=${f%%:*}; [ -f "data/raw/font/$n-Heavy.ttf" ] || uv run --with fonttools fonttools varLib.instancer "data/raw/font/$n.ttf" $(echo "${f#*:}" | tr ',' ' ') -o "data/raw/font/$n-Heavy.ttf" -q; done
