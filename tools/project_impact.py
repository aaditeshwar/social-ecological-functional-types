"""Impact projection of Commons Connect works, without the seft CLI.

    python tools/project_impact.py --works plan.json [--settlements settlements.json] [--state S --district D]
        [--horizon 10] [--weights sc=1.5,st=1.5] [--out projection.json] [--csv works.csv] [--data-dir DIR]

plan.json is a list of works or {"works": [...], "settlements": [...], "state": ..., "district": ...};
see examples/projection/ and docs/impact_projection.md for the fields. Prints the village summary."""
import argparse, csv, json, os, sys
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import core_seft
from seft.impact.projection import summary_lines, works_rows

def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('--works', required=True); ap.add_argument('--settlements')
    ap.add_argument('--state'); ap.add_argument('--district'); ap.add_argument('--horizon', type=int)
    ap.add_argument('--weights'); ap.add_argument('--out', default='projection.json'); ap.add_argument('--csv')
    ap.add_argument('--data-dir', help='core-seft data folder (default: core-seft\'s own)')
    ap.add_argument('--no-fetch', action='store_true')
    a = ap.parse_args()
    if a.data_dir: core_seft.configure(data_dir=a.data_dir)
    doc = json.load(open(a.works, encoding='utf-8-sig'))
    works = doc if isinstance(doc, list) else doc.get('works', [])
    sets = json.load(open(a.settlements, encoding='utf-8-sig')) if a.settlements else (None if isinstance(doc, list) else doc.get('settlements'))
    weights = {k: float(v) for k, v in (x.split('=') for x in a.weights.split(','))} if a.weights else None
    r = core_seft.crude_projection(works, sets, state=a.state or (None if isinstance(doc, list) else doc.get('state')),
                          district=a.district or (None if isinstance(doc, list) else doc.get('district')),
                          horizon=a.horizon, weights=weights, fetch=not a.no_fetch)
    json.dump(r, open(a.out, 'w', encoding='utf-8'), indent=1, ensure_ascii=False)
    if a.csv:
        rows = works_rows(r)
        with open(a.csv, 'w', newline='', encoding='utf-8') as f:
            w = csv.DictWriter(f, fieldnames=list(rows[0])); w.writeheader(); w.writerows(rows)
    print('\n'.join(summary_lines(r)))

if __name__ == '__main__':
    main()
