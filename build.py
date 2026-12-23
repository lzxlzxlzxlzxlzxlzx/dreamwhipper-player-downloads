import hashlib, html, json, os, re, shutil, sys, time, zipfile
from pathlib import Path
from urllib.request import urlopen, urlretrieve
from concurrent.futures import ThreadPoolExecutor
base='https://github.com/lzxlzxlzxlzxlzxlzx/dreamwhipper-player-downloads/releases/download/android/'
catalog='games-save-v1.json'
out=Path('_site')
cache=Path('.packages')
cache.mkdir(exist_ok=True)
def fetch(name):
    for attempt in range(4):
        try:
            with urlopen(base+name,timeout=90) as r, (cache/name).open('wb') as f:
                shutil.copyfileobj(r,f)
            return cache/name
        except OSError:
            if attempt==3: raise
            time.sleep(3)
def digest(p):
    with p.open('rb') as f: return hashlib.file_digest(f,'sha256').hexdigest()
def update_arena_loader(dest, entry):
    # Keep the release's drawing code. Retire this override automatically
    # when upstream replaces the legacy four-second loader.
    terrain = dest / 'terrain.mjs'
    if not terrain.exists():
        return
    code = terrain.read_text(encoding='utf-8')
    old = next((line for line in code.splitlines() if line.startswith('export function loadTerrain(')), '')
    if hashlib.sha256(old.encode()).hexdigest() != '7148157667486a5374324924328444be2870816c49b6a7e9b5d6caba5d112a72':
        print('Using upstream arena terrain loader')
        return
    loader = Path('arena-terrain.mjs')
    terrain.write_text(code.replace(old, loader.read_text(encoding='utf-8').rstrip()), encoding='utf-8')
    # Version both links so cached modules cannot keep the old loader alive.
    for parent, child in [(dest / 'play.mjs', terrain), (dest / entry, dest / 'play.mjs')]:
        source = parent.read_text(encoding='utf-8')
        if source.count(child.name) != 1:
            raise ValueError(f'Unexpected arena import in {parent}')
        version = digest(child)[:12]
        parent.write_text(source.replace(child.name, f'{child.name}?v={version}'), encoding='utf-8')

def package(g):
    slug=g['slug']
    build=g['build']
    h=build['sha256']
    if not re.fullmatch('[a-z0-9]+(-[a-z0-9]+)*',slug) or not re.fullmatch('[0-9a-f]{64}',h): raise ValueError(slug)
    p=cache/(h+'.zip')
    if not p.exists() or digest(p)!=h: fetch(p.name)
    if digest(p)!=h: raise ValueError(slug)
    dest=out/'games'/slug
    with zipfile.ZipFile(p) as z:
        if sum(i.file_size for i in z.infolist())>240*1024**2: raise ValueError('Oversize '+slug)
        for i in z.infolist():
            if not (dest/i.filename).resolve().is_relative_to(dest.resolve()) or '\\' in i.filename: raise ValueError(i.filename)
        z.extractall(dest)
    entry=build['entry']
    if not re.fullmatch(r'[\w/-]+\.html',entry) or not (dest/entry).is_file(): raise ValueError(entry)
    if slug == 'arena-roguelike':
        update_arena_loader(dest, entry)
    print(slug,build['studio_build_number'],p.stat().st_size,flush=True)
def read():
    data=fetch(catalog).read_bytes()
    games=json.loads(data)['games']
    if not games or len(set(g['slug'] for g in games))!=len(games): raise ValueError('Invalid catalog')
    return data,games
if __name__=='__main__':
    data,games=read()
    if '--check' in sys.argv:
        try:
            with urlopen(os.environ['SITE'].rstrip('/')+'/catalog.json',timeout=15) as r: old=r.read()
        except OSError: old=None
        if old==data: sys.exit()
        if old:
            current={g['slug']:g['build'] for g in games}
            for g in json.loads(old)['games']:
                a,b=g['build'],current[g['slug']]
                if b['studio_build_number']<=a['studio_build_number'] and b['sha256']!=a['sha256']: raise ValueError('Conflicting release')
    out.mkdir()
    shutil.copytree('icons',out/'icons')
    with ThreadPoolExecutor(4) as pool: list(pool.map(package,games))
    if read()[0]!=data: raise ValueError('Catalog changed during build')
    (out/'catalog.json').write_bytes(data)
    shutil.copy('lobby.html',out/'index.html')
    if os.getenv('GITHUB_OUTPUT'):
        with open(os.environ['GITHUB_OUTPUT'],'a') as f: print('deploy=yes',file=f)
