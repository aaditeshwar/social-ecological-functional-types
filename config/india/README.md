# config/india (branch pan-india)

`<state>.json`: every tehsil that CoRE Stack serves in a state, grouped by district, with the role `coverage`.
`index.json`: counts per state. Both are written by `python tools/india/locations.py` (needs CORE_STACK_API_KEY)
from `/api/v2/list_tehsils`; commit them so that every machine fetches the same list. Read by
`tools/india/pipeline.py`. See docs/pan-india.md.

These files are not the atlas's own locations files (`config/locations.json` and the module files): the pan-India
tools never write to those.
