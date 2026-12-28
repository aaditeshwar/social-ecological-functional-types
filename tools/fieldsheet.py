"""Print SEFT field sheets (A4 PDFs) for one or more entities, standalone.

    python tools/fieldsheet.py --kind mws --state Jharkhand --district Godda --uid 12_333040
    python tools/fieldsheet.py --kind village --state Jharkhand --district Godda --uid 357091 357120 --outdir sheets/
    python tools/fieldsheet.py --kind waterbody --state Maharashtra --district Pune --uid 3229013 --data-dir ~/core-seft-data

Each sheet shows what the atlas shows for the entity, with its validation questions (tick boxes and note lines)
beside each part; see docs/validation.md for how to enter the answers. Uses core-seft (core_seft.fieldsheet).
"""
import argparse
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))


def _extra(x):
    if x and x.startswith('@'):
        return open(x[1:], encoding='utf-8').read()
    return x or None


def main(argv=None):
    p = argparse.ArgumentParser(description=__doc__.split('\n')[1])
    p.add_argument('--kind', required=True, choices=['mws', 'waterbody', 'wb', 'village'])
    p.add_argument('--state', required=True)
    p.add_argument('--district', required=True)
    p.add_argument('--tehsil')
    p.add_argument('--uid', required=True, nargs='+', help='one or more MWS uids, waterbody ids or village census codes')
    p.add_argument('--outdir', default='.', help='folder for the PDFs (default: here)')
    p.add_argument('--data-dir', help='core-seft data folder (default: the repository data/ when run from a clone)')
    p.add_argument('--optional', action='store_true', help='also print the lower-priority questions')
    p.add_argument('--extra', help='custom fields for the sheet as JSON, e.g. \'{"row": 3, "phase": "Phase 1"}\', '
                   'or @file.json; printed in a box under the facts')
    p.add_argument('--atlas-url', help='atlas page the QR code opens, e.g. https://act4d.iitd.ac.in/seft/web/index.html '
                   '(default: SEFT_ATLAS_URL, else the published claude.ai atlas)')
    p.add_argument('--no-community', action='store_true',
                   help='leave out the must-ask community questions (by default added where they fit without a new page)')
    p.add_argument('--no-fetch', action='store_true', help='use cached data only')
    a = p.parse_args(argv)
    import core_seft
    from seft.util import data_root, gs_slug
    core_seft.configure(data_dir=a.data_dir or data_root(), log=lambda *x, **k: None)
    os.makedirs(a.outdir, exist_ok=True)
    for uid in a.uid:
        out = os.path.join(a.outdir, f'fieldsheet_{a.kind}_{gs_slug(a.district)}_{uid}.pdf')
        r = core_seft.fieldsheet(a.kind, state=a.state, district=a.district, tehsil=a.tehsil, uid=uid, out=out,
                                 fetch=not a.no_fetch, optional=a.optional, community=not a.no_community,
                                 atlas_url=a.atlas_url, extra=_extra(a.extra))
        print(f"{r['path']}: {r['pages']} page(s), {r['questions']} questions"
              + (f", {r['left_out']} lower-priority left out" if r['left_out'] else '')
              + (f", {r['community']} of {r['community_must_ask']} must-ask community questions" if r['community_must_ask'] else ''))


if __name__ == '__main__':
    main()
