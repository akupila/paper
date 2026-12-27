"""Fetches the people of the summer evening: characters and motions from Microsoft's Rocketbox avatar library (MIT licence). About 600 MB into data/raw/people. Run: python3 scripts/fetch_people.py"""
import os, urllib.parse, urllib.request, json
B = 'https://raw.githubusercontent.com/microsoft/Microsoft-Rocketbox/master/'; OUT = os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'data', 'raw', 'people')
PEOPLE = ['Female_Adult_01', 'Female_Adult_03', 'Female_Adult_08', 'Female_Adult_12', 'Female_Adult_17', 'Female_Party_02', 'Male_Adult_01', 'Male_Adult_06', 'Male_Adult_08', 'Male_Adult_09', 'Male_Adult_11', 'Male_Adult_12', 'Male_Adult_16', 'Male_Adult_21', 'Female_Adult_10']
MOVES = ['f_sit_table_idle_relaxed_01', 'f_sit_table_gestic_thoughtful', 'f_sit_table_idle_neutral_01', 'm_sit_table_idle_relaxed_01', 'm_sit_table_gestic_shrug_01', 'm_sit_table_idle_neutral_02', 'f_sit_chair_idle_relaxed_01', 'm_sit_chair_idle_relaxed_01', 'f_sit_chair_idle_neutral_01', 'm_sit_chair_idle_neutral_01',
    'f_cheer_01', 'f_cheer_03', 'f_claphands_01', 'f_dancing_neutral', 'f_dancing_cool', 'm_cheer_01', 'm_cheer_04', 'm_claphands_01', 'm_dancing_cool', 'm_dancing_neutral', 'f_drink_idle', 'm_drink_idle', 'm_take_picture', 'f_gestic_talk_relaxed_01', 'm_gestic_talk_relaxed_01']
def get(p, o):
    if os.path.exists(o) and os.path.getsize(o) > 1000: return
    os.makedirs(os.path.dirname(o), exist_ok=True); d = urllib.request.urlopen(urllib.request.Request(B+urllib.parse.quote(p), headers={'User-Agent': 'asset-script'}), timeout=300).read(); open(o, 'wb').write(d); print(len(d)//1000, 'kB', o.rsplit('/', 1)[1], flush=True)
if __name__ == '__main__':
    tree = os.path.join(OUT, 'tree.json')
    if not os.path.exists(tree): os.makedirs(OUT, exist_ok=True); open(tree, 'wb').write(urllib.request.urlopen(urllib.request.Request('https://api.github.com/repos/microsoft/Microsoft-Rocketbox/git/trees/master?recursive=1', headers={'User-Agent': 'asset-script'}), timeout=60).read())
    P = [t['path'] for t in json.load(open(tree))['tree']]; get('LICENSE.md', f'{OUT}/LICENSE.md')
    for m in MOVES: get(f'Assets/Animations/all_animations_max_motextr_static/{next(p.rsplit("/", 1)[1] for p in P if p.endswith("/"+m+".max.fbx"))}', f'{OUT}/moves/{m}.fbx')
    for c in PEOPLE:
        for p in P:
            if p == f'Assets/Avatars/Adults/{c}/Export/{c}.fbx' or p.startswith(f'Assets/Avatars/Adults/{c}/Textures/') and p.endswith('_color.tga'): get(p, f'{OUT}/{c}/{p.rsplit("/", 1)[1]}')
