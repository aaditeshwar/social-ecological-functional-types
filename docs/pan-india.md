# Pan-India atlas (branch `pan-india`)

The atlas on `main` and `waterbody-atlas` covers the districts in `config/locations.json` (about 40 districts and
227 tehsils), keeps its data in `data/` and is published as one page. This branch adds an atlas of every
tehsil CoRE Stack serves: 4,686 SOI tehsils, of which 4,645 have the waterbody data. It also adds a national map
that loads quickly at any zoom. The scoring is unchanged: the same knowledge pack and the published pools
(`knowledge/pools.json`) are used, so the pools and ground-truth samples, and every existing result, stay as they
are.

## Switching branches

Nothing on this branch writes to `data/` or to the locations files in `config/`.

| | `main`, `waterbody-atlas` | `pan-india` |
|---|---|---|
| Data | `data/` | `data/` as before, plus `data-india/` (gitignored) |
| `web/index.html` | reads `data/computed/atlas/` | the same by default; with `?data=india` it reads `data-india/atlas/` |
| National map | none | `web/india.html` (reads `data-india/atlas/` and `data-india/tiles/`) |
| Commands | `python -m seft.cli ...` | the same, plus `--data-dir` and `tools/india/` |

After `git switch main`, the atlas and commands work on `data/` exactly as before. `data-india/` is simply
ignored. After `git switch pan-india`, the existing atlas still opens at `web/index.html`, and the pan-India
atlas opens at `web/india.html`.

The code changes outside `tools/india/` and `web/india.html` are small, and they leave behaviour unchanged when
the new options are not used:
- `seft.util.data_root()` honours `SEFT_DATA`;
- `python -m seft.cli --data-dir DIR ...` sets the data folder for any command;
- `SEFT_NO_SYNC=1` stops the commands from registering locations in the repository's locations files;
- `seft.cli atlas` serves HTTP range requests, which PMTiles need, and `atlas --india` opens the national map;
- `web/index.html` reads `?data=` and groups the district lists by state when it is set.

The branch also merges `fix-concurrent-writes`, which matters when several commands write results at once.

## Plan

| Phase | What | Status |
|---|---|---|
| 0 | Branch, a data folder per district, `--data-dir`, no writes to `data/` or `config/` | done |
| 1 | `tools/india/locations.py`: every tehsil from `/api/v2/list_tehsils` into `config/india/<state>.json` | written; run it on act4d (needs the API key) and commit `config/india/` |
| 2 | `tools/india/pipeline.py`: per district fetch, run, wb-fetch, wb-run; parallel, resumable, with a log and status per district | written; tested offline on Godda and Pune |
| 3 | `tools/india/assemble.py`: one atlas in `data-india/atlas/` with unique district names, the national summary `india.json`, search shards | written; tested |
| 4 | `tools/india/tiles.py`: PMTiles for states, districts, tehsils, micro-watersheds (largest system, likely stresses, each pathway's probability), waterbodies and villages | written; tested |
| 5 | `web/india.html`: MapLibre and PMTiles map with search, state and district pickers, colouring by system or pathway, and links into the district atlas | written; tested on the example districts |
| 6 | Trial on one state on act4d, measure time and size, then all of India | to do |
| 7 | Impact (desilting, new farm ponds) for the pan-India atlas; reading CoRE Stack's cs-geodata national GeoParquets instead of one API call per tehsil; the Commons Connect and KG server on the pan-India data | later |

## Running it (act4d)

```bash
git fetch && git switch pan-india
pip install -e .
sudo apt install tippecanoe          # Ubuntu 24.04 / Debian 12; else build https://github.com/felt/tippecanoe
export CORE_STACK_API_KEY=...        # as for fetch

# 1. the list of tehsils (once; commit config/india/ so every machine uses the same list)
python tools/india/locations.py
git add config/india && git commit -m "pan-India tehsil list" && git push

# 2. where the data go: data-india/ in the repository, or a bigger disk linked there
#    (for example: mkdir -p /data/seft-india && ln -s /data/seft-india data-india)

# 3. a trial on one state, to measure time and size before the whole country
python tools/india/pipeline.py district --states Goa --workers 4
python tools/india/pipeline.py status
python tools/india/pipeline.py assemble
python tools/india/pipeline.py tiles
python -m seft.cli atlas --india      # or open https://act4d.iitd.ac.in/seft/web/india.html?data=india
du -sh data-india/districts data-india/atlas data-india/tiles

# 4. all of India, in tmux or with nohup; it can be stopped and started again (finished steps are skipped)
nohup python tools/india/pipeline.py district --workers 6 > data-india/district.log 2>&1 &
python tools/india/pipeline.py status                       # while it runs
python tools/india/pipeline.py district --retry-failed      # afterwards, for districts that failed
python tools/india/pipeline.py assemble && python tools/india/pipeline.py tiles
```

`--wb-source api` fetches waterbodies through the CoRE Stack v2 APIs when GeoServer cannot be reached. `--states` and `--districts` take comma-separated names; `--limit N` takes the first N districts; `--dry-run`
lists them; `--force` redoes finished steps. `pipeline.py fetch` (or `run`, `wb-fetch`, `wb-run`) runs one step
only; `pipeline.py all` runs the four steps, then assembles and builds the tiles.

What each district gets, in `data-india/districts/<state>/<district>/`:
- the data folder for `python -m seft.cli --data-dir`;
- `locations.json`: the district's tehsils;
- `status.json`: each step's outcome, time, and the tehsils left out for lack of data;
- `logs/<step>.log`.

If a tehsil fails to fetch, it is left out of the scoring instead of failing the district. It is fetched again
the next time `fetch` runs.

**After a knowledge-pack change:**

```bash
python tools/india/pipeline.py run --force
python tools/india/pipeline.py wb-run --force
python tools/india/pipeline.py assemble
python tools/india/pipeline.py tiles
```

This needs no downloads.

**For new CoRE Stack data:** run `pipeline.py fetch --force`, then the same four commands.

## Trial: Goa (19 Dec 2026)

Two districts, 11 tehsils, 384 micro-watersheds, run in a cloud container with 2 workers. The waterbodies came
from `--wb-source api`, because GeoServer could not be reached from there; on act4d the default GeoServer
layers work.

| Step | North Goa (6 tehsils) | South Goa (5 tehsils) |
|---|---|---|
| fetch | 346 s | 292 s |
| run | 3 s | 4 s |
| wb-fetch (API) | 103 s | 95 s |
| wb-run | 6 s | 6 s |
| District folder | 15 MB | 11 MB |

That is about 75 s and 2.4 MB per tehsil. Assembling took under a second, and the tiles took 2 s (2.2 MB in
all). For India that projects to:
- fetching: about 100 hours one tehsil at a time, or about 16–20 hours with 6 workers if the API keeps pace;
- district folders: about 11 GB;
- micro-watershed tiles: about 300 MB.

The trial found two bugs, both fixed:
- `--data-dir` did not reach worker threads, which wrote into `data/`; the CLI now also sets `SEFT_DATA`;
- API waterbody fields that mix booleans and numbers failed the parquet write.

`pipeline.py` now marks a fetch as failed when nothing was cached, since the fetch commands exit with 0 even
when every tehsil failed.

## Time and space (estimates; replace them with the trial's numbers)

From the per-tehsil figures in the README (a first fetch of about 30–100 s and 3–6 MB per tehsil, most of it
download):

| | Per tehsil | All India (4,686 tehsils) |
|---|---|---|
| Fetch, watershed and waterbody | 30–100 s | 40–130 hours one at a time; about 8–20 hours with 6 workers, if the API keeps up |
| Scoring, run and wb-run | 2–6 s | about 4–8 hours one at a time; well under 2 hours with 6 workers |
| District folders | 3–6 MB | about 15–30 GB |
| Assembled atlas | hard links to the district bundles, plus `india.json` and search | about 1 GB extra |
| Tiles | | about 0.5–1.5 GB in four PMTiles files (the trial on Godda and Pune gave 0.6 MB for 509 micro-watersheds) |

The API's rate limits decide how many workers help. Start with 4–6, and watch the fetch logs for HTTP 429 and
retries.

## Serving on act4d (Apache)

The pages read `../data-india/...` relative to `web/`, so the repository root has to be served, as it is now
for `/seft/`. PMTiles are read with HTTP range requests, which Apache answers by itself. They must not be
compressed on the fly, because compressed responses break ranges.

```apache
# in the <Directory> or <VirtualHost> that serves the repository at /seft/
<Directory /path/to/social-ecological-functional-types/data-india>
    Options FollowSymLinks            # if data-india links to another disk
    Require all granted
</Directory>
AddType application/octet-stream .pmtiles
<FilesMatch "\.pmtiles$">
    SetEnv no-gzip 1                   # keep range requests intact
    Header set Cache-Control "public, max-age=86400"
</FilesMatch>
AddOutputFilterByType DEFLATE application/json text/html application/javascript text/css
<FilesMatch "\.json$">
    Header set Cache-Control "public, max-age=3600"
</FilesMatch>
```

`mod_headers` and `mod_deflate` must be enabled (`sudo a2enmod headers deflate`).

The national map loads MapLibre GL and the PMTiles reader from unpkg.com. It needs WebGL, which every current
browser has. The district atlas (`index.html?data=india`) needs no WebGL.

## How the pages fit together

`web/india.html` starts from `india.json`: the states and districts, with their bounds, system mix and pathway
rates. It then draws from the tiles:
- **India and state zoom:** districts coloured by their largest system.
- **From zoom 6:** micro-watersheds, coloured by:
  - their largest system;
  - the number of likely stresses or opportunities;
  - the data-based probability of any one causal pathway (the prior the atlas shows before community answers;
    likely from 50%).
- **From zoom 9:** waterbodies, as points coloured by how often they hold water.
- **From zoom 10, when switched on:** village outlines.

Search covers district and tehsil names (`search/index.json`), village names (`search/v_<first two letters>.json`,
fetched as you type) and micro-watershed ids (`search/m_<prefix>.json`). Clicking a district, micro-watershed,
waterbody or village shows a summary, with links that open the full district atlas (`index.html?data=india&...`)
at that place: watersheds, waterbodies, villages or Commons Connect.

The district atlas is the same page as on `main`. With `?data=india` it reads `data-india/atlas/`, lists the
districts grouped by state, and links back to the national map. It only loads a district's bundles when that
district is opened, so it stays quick with every district listed.

## Caveats

- District names shared by several states (Aurangabad, Bilaspur, Hamirpur, Pratapgarh, ...) are shown as
  "Aurangabad (Bihar)" in the pan-India atlas. Their slugs carry the state.
- A micro-watershed that crosses a district boundary appears in both districts' bundles, as it does in the current
  atlas. The tiles draw it twice, on top of each other.
- Desilting and farm-pond impact are not computed for the pan-India atlas yet (phase 7). The waterbody atlas
  says that its intervention data did not load.
- `india.json` and the district index grow with the number of districts. At about 750 districts, `index.json` is
  a few MB (district outlines and summaries), compressed by Apache to well under half that.
