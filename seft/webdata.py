"""The atlas page's bundles in data/computed/atlas/ (read by web/index.html).

    python -m seft.cli run            # scores the watersheds and writes index.json, d_<district>.json, v_<district>.json
    python -m seft.cli atlas          # serves the repository and opens web/index.html

Bundles are plain JSON. The page fetches them over http, so it has to be served (the `atlas` command, or any
static server at the repository root): browsers do not let a page opened from disk (file://) read other files.

The page reads the district list from index.json, so adding districts (`add`, `fetch`, `run`) needs no change
to the page. `run --merge` keeps the bundles of districts that the run did not produce (their entries are carried
over into the new index); without it, bundles of districts not in the run are removed.
"""
import argparse, json, shutil
from pathlib import Path

from .util import ROOT, atlas_dir

def build(src, dest=None, merge=False):
    """Move the bundles a run wrote to src (a staging folder) into the atlas folder."""
    src = Path(src); dest = Path(dest or atlas_dir())
    if not (src / 'index.json').exists():
        raise SystemExit(f'{src / "index.json"} not found.')
    dest.mkdir(parents=True, exist_ok=True)
    index = json.loads((src / 'index.json').read_text(encoding='utf-8'))
    if merge and (dest / 'index.json').exists():
        old = json.loads((dest / 'index.json').read_text(encoding='utf-8'))
        have = {d['district'] for d in index['districts']}
        kept = [d for d in old['districts'] if d['district'] not in have and (dest / f"d_{d['slug']}.json").exists()]
        index['districts'] += kept
        if kept:
            print('kept from earlier runs:', ', '.join(d['district'] for d in kept),
                  '(pooled percentiles and knowledge come from the new run)')
    names = ['index'] + [f"d_{d['slug']}" for d in index['districts']]
    for n in names:
        if n == 'index':
            (dest / 'index.json').write_text(json.dumps(index, separators=(',', ':'), ensure_ascii=False), encoding='utf-8')
        elif (src / f'{n}.json').exists():
            shutil.copyfile(src / f'{n}.json', dest / f'{n}.json')
    if not merge:   # remove bundles of districts no longer in the index
        for f in dest.glob('d_*.json'):
            if f.stem not in names:
                f.unlink()
    write_cc(dest)
    print(f'wrote {len(names)} bundles to {dest}: {", ".join(d["district"] for d in index["districts"])}')
    print('view the atlas: python -m seft.cli atlas')

def write_cc(dest=None, kd=None):
    """commons_connect.json: the Commons Connect forms for the page's Commons Connect tab."""
    cc = Path(kd or ROOT / 'knowledge') / 'commons_connect.json'
    if not cc.exists(): return False
    dest = Path(dest or atlas_dir()); dest.mkdir(parents=True, exist_ok=True)
    text = json.dumps(json.loads(cc.read_text(encoding='utf-8')), separators=(',', ':'), ensure_ascii=False)
    (dest / 'commons_connect.json').write_text(text, encoding='utf-8')
    return True

def refresh_knowledge(dest=None, kd=None):
    """Replace the knowledge embedded in the atlas's index.json and waterbody/index.json with the current
    knowledge files, keeping every result. For changes that do not alter scoring (interventions, notes, sources,
    scheme text); after changing signals, rules, questions or types, run `run` / `wb-run` instead."""
    from .export import _knowledge, _scheme_names, _wb_rule_labels
    dest = Path(dest or atlas_dir()); kd = Path(kd or ROOT / 'knowledge')
    done = []
    if (dest / 'index.json').exists():
        index = json.loads((dest / 'index.json').read_text(encoding='utf-8'))
        K = _knowledge(kd); index['knowledge'] = K; index['scheme_names'] = _scheme_names(K); index['wb_rule_labels'] = _wb_rule_labels()
        (dest / 'index.json').write_text(json.dumps(index, separators=(',', ':'), ensure_ascii=False), encoding='utf-8')
        done.append('watershed')
    wd = dest / 'waterbody'
    if (wd / 'index.json').exists():
        from .wb.score import load_knowledge
        index = json.loads((wd / 'index.json').read_text(encoding='utf-8'))
        index['knowledge'] = load_knowledge(); index['scheme_names'] = _scheme_names(_knowledge(kd))
        (wd / 'index.json').write_text(json.dumps(index, separators=(',', ':'), ensure_ascii=False), encoding='utf-8')
        done.append('waterbody')
    if write_cc(dest, kd): done.append('Commons Connect')
    print('knowledge refreshed in', ', '.join(done) or 'nothing (no index.json found)')

import http.server as _hs

class RangeHandler(_hs.SimpleHTTPRequestHandler):
    """SimpleHTTPRequestHandler with single-range requests (Range: bytes=a-b), which the PMTiles map tiles of the
    pan-India page (web/india.html) need. Apache and nginx answer range requests by themselves."""
    def send_head(self):
        rng = self.headers.get('Range')
        path = self.translate_path(self.path)
        import os, re
        if not rng or not os.path.isfile(path):
            return super().send_head()
        m = re.match(r'bytes=(\d*)-(\d*)$', rng.strip())
        size = os.path.getsize(path)
        if not m or (not m.group(1) and not m.group(2)):
            return super().send_head()
        if m.group(1):
            a = int(m.group(1)); b = int(m.group(2)) if m.group(2) else size - 1
        else:
            a = max(0, size - int(m.group(2))); b = size - 1
        b = min(b, size - 1)
        if a > b:
            self.send_error(416); return None
        f = open(path, 'rb'); f.seek(a)
        self.send_response(206)
        self.send_header('Content-Type', self.guess_type(path))
        self.send_header('Content-Range', f'bytes {a}-{b}/{size}')
        self.send_header('Content-Length', str(b - a + 1))
        self.send_header('Accept-Ranges', 'bytes')
        self.end_headers()
        self._range_left = b - a + 1
        return f

    def copyfile(self, source, outputfile):
        left = getattr(self, '_range_left', None)
        if left is None:
            return super().copyfile(source, outputfile)
        while left > 0:
            chunk = source.read(min(65536, left))
            if not chunk:
                break
            outputfile.write(chunk); left -= len(chunk)
        self._range_left = None

def serve(port=8000, open_browser=True, page='web/index.html'):
    """Serve the repository over http and open the atlas (the page reads ../data/computed/atlas/); page
    web/india.html?data=india opens the pan-India map (tools/india/)."""
    import functools, http.server, threading, webbrowser
    if page == 'web/index.html' and not (atlas_dir() / 'index.json').exists():
        print(f'No atlas yet in {atlas_dir()}: run `python -m seft.cli examples` (or fetch and run) first.')
    handler = functools.partial(RangeHandler, directory=str(ROOT))
    httpd = http.server.ThreadingHTTPServer(('127.0.0.1', port), handler)
    url = f'http://127.0.0.1:{httpd.server_address[1]}/{page}'
    print(f'atlas at {url}  (Ctrl+C to stop)')
    if open_browser:
        threading.Timer(0.5, lambda: webbrowser.open(url)).start()
    try:
        httpd.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        httpd.server_close()

def main(argv=None):
    ap = argparse.ArgumentParser(prog='seft.webdata', description='serve the atlas (same as `seft.cli atlas`)')
    ap.add_argument('--port', type=int, default=8000)
    ap.add_argument('--no-browser', action='store_true')
    a = ap.parse_args(argv)
    serve(a.port, not a.no_browser)

if __name__ == '__main__':
    main()
