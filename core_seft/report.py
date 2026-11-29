"""Build a briefing spec from analyse results; render HTML/JS for a browser."""
import json
from pathlib import Path

from seft.util import gs_slug, geom_path, load_json, knowledge_dir, raw_dir
from seft.geo import to_shape

from .errors import UnknownEntity
from .types import ReportResult
from .present import jsonable

REPORT_KINDS = ('mws', 'waterbody')
GEOSERVER = 'https://geoserver.core-stack.org:8443/geoserver'
_JS = Path(__file__).resolve().parent / 'static' / 'report.js'


def _report_dir(kd=None):
    kd = Path(kd or knowledge_dir())
    d = kd / 'report'
    if (d / 'layers.json').exists():
        return d
    from .knowledge import bundled_knowledge
    return bundled_knowledge() / 'report'


def load_report_knowledge(kd=None):
    d = _report_dir(kd)
    return {
        'layers': load_json(d / 'layers.json'),
        'chapters': load_json(d / 'chapters.json'),
        'personas': load_json(d / 'personas.json'),
    }


def _persona(pack, name):
    doc = pack['personas']
    name = name or doc.get('default') or 'facilitator'
    p = (doc.get('personas') or {}).get(name)
    if not p:
        raise UnknownEntity(f'persona must be one of {sorted(doc.get("personas") or {})}, not {name!r}')
    return name, p


def _shape_geojson(encoded):
    if not encoded:
        return None
    s = to_shape(encoded)
    if s is None or s.is_empty:
        return None
    from shapely.geometry import mapping
    g = jsonable(mapping(s))
    return {'type': 'Feature', 'properties': {}, 'geometry': g}


def _mws_mask(district, tehsil, uid):
    p = geom_path()
    if not p.exists() or not tehsil:
        return None, None
    geo = load_json(p)
    block = geo.get(f'{gs_slug(district)}/{gs_slug(tehsil)}') or {}
    mask = _shape_geojson((block.get('mws') or {}).get(str(uid)))
    outline = _shape_geojson(block.get('teh'))
    if mask:
        mask['properties'] = {'uid': str(uid), 'kind': 'mws'}
    if outline:
        outline['properties'] = {'kind': 'tehsil', 'name': tehsil}
    return mask, outline


def _wb_mask(state, district, tehsil, uid):
    p = raw_dir(state, district, tehsil) / 'swb_layers.json.gz'
    if not p.exists():
        return None, None
    import gzip
    with gzip.open(p, 'rt', encoding='utf-8') as f:
        doc = json.load(f)
    want = str(uid)
    geom = None
    for row in doc.get('waterbodies') or []:
        wid = row.get('wb_id') or row.get('Unique_ID') or row.get('unique_id')
        if str(wid) == want and row.get('geom'):
            geom = row['geom']
            break
    mask = None
    if geom and geom.get('coordinates'):
        mask = {'type': 'Feature', 'properties': {'uid': want, 'kind': 'waterbody'},
                'geometry': {'type': geom.get('type') or 'Polygon', 'coordinates': geom['coordinates']}}
    outline = None
    pgeo = geom_path()
    if pgeo.exists() and tehsil:
        block = load_json(pgeo).get(f'{gs_slug(district)}/{gs_slug(tehsil)}') or {}
        outline = _shape_geojson(block.get('teh'))
        if outline:
            outline['properties'] = {'kind': 'tehsil', 'name': tehsil}
    return mask, outline


def _fill(template, district, tehsil, year=None):
    return (template or '').format(
        district=gs_slug(district), tehsil=gs_slug(tehsil),
        year=year or '23_24',
    )


def _xml(s):
    return (s or '').replace('&', '&amp;').replace('<', '&lt;').replace('>', '&gt;')


def _sld_wrap(named):
    if not named:
        return None
    return (
        '<?xml version="1.0" encoding="UTF-8"?>'
        '<StyledLayerDescriptor version="1.0.0" xmlns="http://www.opengis.net/sld" '
        'xmlns:ogc="http://www.opengis.net/ogc" xmlns:xlink="http://www.w3.org/1999/xlink" '
        'xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance">'
        f'{named}</StyledLayerDescriptor>'
    )


def _keep_set(spec):
    out = set()
    for v in spec.get('keep_values') or []:
        try:
            out.add(int(v))
        except (TypeError, ValueError):
            out.add(v)
    return out


def _legend_value(item):
    v = (item or {}).get('value')
    try:
        return int(v)
    except (TypeError, ValueError):
        return v


def _sld_named(layer_qname, spec):
    """One NamedLayer. Raster keeps GeoServer's colour map unless keep_values masks classes."""
    if spec.get('kind') == 'raster':
        keep = _keep_set(spec)
        if not keep:
            # NamedLayer with no UserStyle keeps GeoServer's raster colour map.
            return f'<NamedLayer><Name>{_xml(layer_qname)}</Name></NamedLayer>'
        entries = []
        for item in spec.get('legend') or []:
            val = _legend_value(item)
            if val is None:
                continue
            col = item.get('color') or '#000000'
            op = '1' if val in keep else '0'
            entries.append(
                f'<ColorMapEntry color="{col}" quantity="{val}" opacity="{op}"/>'
            )
        if not entries:
            return f'<NamedLayer><Name>{_xml(layer_qname)}</Name></NamedLayer>'
        return (
            f'<NamedLayer><Name>{_xml(layer_qname)}</Name><UserStyle><Title>seft</Title>'
            f'<IsDefault>1</IsDefault><FeatureTypeStyle><Rule><RasterSymbolizer>'
            f'<ColorMap type="values">{"".join(entries)}</ColorMap>'
            '</RasterSymbolizer></Rule></FeatureTypeStyle></UserStyle></NamedLayer>'
        )
    sld = spec.get('sld') or {}
    classes = list(sld.get('classes') or [])
    prop = sld.get('property')
    geom = sld.get('geom') or spec.get('sld_geom') or 'polygon'
    stroke_only = geom == 'line'
    if not classes and spec.get('sld_fill'):
        classes = [{'color': spec['sld_fill']}]
    if not classes and spec.get('sld_stroke'):
        classes = [{'color': spec['sld_stroke']}]
        stroke_only = True
    if not classes:
        return None
    rules, prev = [], None
    for c in classes:
        color = c.get('color') or '#888'
        filt = ''
        if prop:
            parts = []
            if prev is not None:
                parts.append(
                    '<ogc:PropertyIsGreaterThanOrEqualTo><ogc:PropertyName>'
                    f'{_xml(prop)}</ogc:PropertyName><ogc:Literal>{prev}</ogc:Literal>'
                    '</ogc:PropertyIsGreaterThanOrEqualTo>'
                )
            if 'max' in c:
                parts.append(
                    '<ogc:PropertyIsLessThan><ogc:PropertyName>'
                    f'{_xml(prop)}</ogc:PropertyName><ogc:Literal>{c["max"]}</ogc:Literal>'
                    '</ogc:PropertyIsLessThan>'
                )
                prev = c['max']
            if len(parts) == 2:
                filt = '<ogc:Filter><ogc:And>' + ''.join(parts) + '</ogc:And></ogc:Filter>'
            elif parts:
                filt = '<ogc:Filter>' + parts[0] + '</ogc:Filter>'
        if stroke_only:
            sym = (
                '<LineSymbolizer><Stroke>'
                f'<CssParameter name="stroke">{color}</CssParameter>'
                '<CssParameter name="stroke-width">1.6</CssParameter>'
                '<CssParameter name="stroke-opacity">0.95</CssParameter>'
                '</Stroke></LineSymbolizer>'
            )
        else:
            sym = (
                '<PolygonSymbolizer>'
                f'<Fill><CssParameter name="fill">{color}</CssParameter>'
                '<CssParameter name="fill-opacity">0.88</CssParameter></Fill>'
                '<Stroke><CssParameter name="stroke">#4a4038</CssParameter>'
                '<CssParameter name="stroke-width">0.5</CssParameter></Stroke>'
                '</PolygonSymbolizer>'
            )
        rules.append(f'<Rule>{filt}{sym}</Rule>')
    return (
        f'<NamedLayer><Name>{_xml(layer_qname)}</Name><UserStyle><Title>seft</Title>'
        f'<IsDefault>1</IsDefault><FeatureTypeStyle>{"".join(rules)}</FeatureTypeStyle>'
        '</UserStyle></NamedLayer>'
    )


def _sld_body(layer_qname, spec):
    return _sld_wrap(_sld_named(layer_qname, spec))


def _layer_spec(pack, layer_id):
    layers = pack['layers'].get('layers') or {}
    spec = dict(layers.get(layer_id) or {})
    if not spec:
        return None, None
    if spec.get('use'):
        base = dict(layers.get(spec['use']) or {})
        if not base:
            return None, None
        overlays = spec.get('overlays') if 'overlays' in spec else base.get('overlays')
        merged = {**base, **spec}
        merged['overlays'] = overlays or []
        return merged, layers
    return spec, layers


def _wms_cql(spec, mask, cql=None):
    if cql:
        return cql
    field = spec.get('cql_field')
    props = (mask or {}).get('properties') or {}
    uid, kind = props.get('uid'), props.get('kind')
    if field == 'wb_id' and kind == 'waterbody' and uid:
        return f"{field}='{uid}'"
    return None


def _qname(spec, district, tehsil):
    if not spec:
        return None, None
    name, ws = spec.get('layer_name'), spec.get('workspace')
    if not name or not ws:
        return None, None
    return ws, f"{ws}:{_fill(name, district, tehsil, spec.get('year_default'))}"


def _wms_map(pack, layer_id, district, tehsil, mask=None, caption=None, cql=None, outline=None,
             halo=None):
    spec, _catalog = _layer_spec(pack, layer_id)
    ws0, q0 = _qname(spec, district, tehsil)
    if not spec or not q0:
        return None
    frame = spec.get('frame') or 'unit'
    cap = spec.get('caption') or caption
    try:
        cap = (cap or '').format(tehsil=tehsil or '', label=spec.get('label') or layer_id)
    except Exception:
        pass
    host = (pack['layers'].get('geoserver') or GEOSERVER).rstrip('/')
    stack = [(spec, q0)]
    for oid in spec.get('overlays') or []:
        if not oid or oid == layer_id:
            continue
        ospec, _ = _layer_spec(pack, oid)
        _ows, oqn = _qname(ospec, district, tehsil)
        if oqn:
            stack.append((ospec, oqn))
    qnames, named, legend = [], [], []
    for s, qn in stack:
        qnames.append(qn)
        named.append(_sld_named(qn, s) or f'<NamedLayer><Name>{_xml(qn)}</Name></NamedLayer>')
        items = list(s.get('legend') or [])
        keep = _keep_set(s)
        if keep:
            items = [it for it in items if _legend_value(it) in keep]
        for item in items:
            if item not in legend:
                legend.append(item)
    mixed = len(stack) > 1
    styled = any((s.get('kind') != 'raster') or s.get('keep_values') for s, _ in stack)
    if frame == 'tehsil':
        legend = list(legend) + [{'color': '#0b6e4f', 'label': 'This unit (outline)'}]
    if halo:
        legend = list(legend) + [
            {'color': '#c17a4a', 'label': 'Zone of influence (outline)'},
            {'color': '#0b6e4f', 'label': 'This waterbody'},
        ]
    kind_mask = ((mask or {}).get('properties') or {}).get('kind')
    min_span = 0.025 if kind_mask == 'waterbody' and frame != 'tehsil' and not halo else None
    return jsonable({
        'kind': 'wms',
        'layer_id': layer_id,
        'frame': frame,
        'min_span': min_span,
        'title': spec.get('label') or layer_id,
        'caption': cap or None,
        'wms': f'{host}/wms' if mixed else f'{host}/{ws0}/wms',
        'layers': ','.join(qnames),
        'cql': None if mixed else _wms_cql(spec, mask, cql),
        'sld': _sld_wrap(''.join(named)) if (mixed or styled) else None,
        'legend': legend,
        'mask': mask,
        'halo': halo,
        'outline': outline if frame == 'tehsil' else None,
    })


def _vector_map(mask, outline, caption, title='Location'):
    if not mask and not outline:
        return None
    return jsonable({
        'kind': 'vector',
        'title': title,
        'caption': caption,
        'mask': mask,
        'outline': outline,
        'legend': [
            {'color': '#0b6e4f', 'label': 'This unit'},
            {'color': '#90a4ae', 'label': 'Tehsil'},
        ],
    })


def _fmt(v, unit=None):
    if v is None:
        return None
    if isinstance(v, bool):
        return 'yes' if v else 'no'
    if isinstance(v, float):
        if unit in ('share', 'ratio') and abs(v) <= 1.5:
            return f'{round(v * 100, 1)}%'
        if abs(v) >= 100:
            return str(int(round(v)))
        return str(round(v, 1))
    return str(v)


def _var_meta(vid):
    try:
        V = load_json(knowledge_dir() / 'variables.json')
    except Exception:
        V = {}
    for v in V.get('variables') or []:
        if v['id'] == vid:
            return v.get('label') or vid, v.get('unit')
    W = knowledge_dir() / 'waterbody' / 'variables.json'
    if W.exists():
        for v in load_json(W).get('variables') or []:
            if v['id'] == vid:
                return v.get('label') or vid, v.get('unit')
    return vid, None


def _stat(label, value, unit=None, hint=None):
    shown = _fmt(value, unit)
    if shown is None:
        return None
    row = {'label': label, 'value': shown}
    if hint:
        row['hint'] = hint
    return row


def _indicator_stats(r, ids, max_n, recs=None, tehsil=None):
    out = []
    ind = r.indicators or {}
    for vid in ids or []:
        if len(out) >= max_n:
            break
        label, unit = _var_meta(vid)
        row = _stat(label, ind.get(vid), unit)
        if not row:
            continue
        if recs and tehsil:
            xs = []
            for rec in recs:
                if rec.get('tehsil') != tehsil:
                    continue
                v = (rec.get('ind') or {}).get(vid)
                if isinstance(v, (int, float)) and not isinstance(v, bool):
                    xs.append(float(v))
            if xs:
                mean = sum(xs) / len(xs)
                row['hint'] = f'tehsil mean {_fmt(mean, unit)}'
        out.append(row)
    return out


def _tehsil_share(unit, stress_id):
    for row in (unit.observed_stresses if unit else None) or []:
        if row.get('id') == stress_id:
            sh = row.get('share')
            if sh is None:
                return None
            return _stat('Share of this tehsil where it is flagged', sh, 'share',
                         f"{row.get('n_mws')} of {unit.identity.get('n_mws')} micro-watersheds")
    return None


def _questions(r, persona):
    bands = set(persona.get('question_bands') or ['must'])
    rows = []
    for q in r.questions or []:
        b = (q.get('must_ask') or {}).get('band')
        if b and b not in bands:
            continue
        rows.append({
            'id': q.get('id'), 'text': q.get('text') or q.get('label'),
            'band': b, 'why': (q.get('must_ask') or {}).get('why'),
        })
        if len(rows) >= int(persona.get('max_questions') or 6):
            break
    return rows


def _actions(r, persona):
    n = int(persona.get('max_interventions') or 5)
    out = []
    for iv in r.interventions or []:
        out.append({
            'id': iv.get('id'), 'name': iv.get('name'), 'fit': iv.get('fit'),
            'what': iv.get('what'), 'where': iv.get('where'),
            'caution': iv.get('caution') if persona.get('show_signals') else None,
            'schemes': iv.get('schemes') if persona.get('show_schemes_in_stress') else None,
        })
        if len(out) >= n:
            break
    return out


def _pct(part, whole):
    if not isinstance(part, (int, float)) or not isinstance(whole, (int, float)) or not whole:
        return None
    return round(100.0 * part / whole, 1)


def _village_row(v):
    pop = v.get('population')
    st, sc = v.get('st_population'), v.get('sc_population')
    st_pct, sc_pct = _pct(st, pop), _pct(sc, pop)
    other = None
    if st_pct is not None and sc_pct is not None:
        other = max(0.0, round(100.0 - st_pct - sc_pct, 1))
    return {
        'name': v.get('name'), 'population': pop,
        'st': st, 'sc': sc, 'st_pct': st_pct, 'sc_pct': sc_pct, 'other_pct': other,
        'literacy': jsonable(v.get('literacy_rate')),
        'livestock': v.get('livestock_total'),
        'overlap': jsonable(v.get('overlap_share')),
    }


def _people(r):
    return [_village_row(v) for v in r.villages or []]


def _village_profile(v):
    """Metric / value rows in the style of the CoRE Stack village report demographics table."""
    rows = []
    if v.get('population') is not None:
        rows.append({'metric': 'Total population', 'value': str(v['population'])})
    if v.get('st') is not None:
        pct = f" ({v['st_pct']}%)" if v.get('st_pct') is not None else ''
        rows.append({'metric': 'Scheduled Tribe population', 'value': f"{v['st']}{pct}"})
    if v.get('sc') is not None:
        pct = f" ({v['sc_pct']}%)" if v.get('sc_pct') is not None else ''
        rows.append({'metric': 'Scheduled Caste population', 'value': f"{v['sc']}{pct}"})
    if v.get('literacy') is not None:
        lit = v['literacy']
        shown = f"{round(lit * 100, 1)}%" if isinstance(lit, float) and abs(lit) <= 1.5 else f"{round(float(lit), 1)}%"
        rows.append({'metric': 'Literacy rate', 'value': shown})
    if v.get('livestock') is not None:
        rows.append({'metric': 'Livestock (all)', 'value': str(v['livestock'])})
    return rows


def _villages_table(r, note):
    vrows = _people(r)
    tot = _village_totals(vrows)
    profile = _village_profile(vrows[0]) if len(vrows) == 1 else None
    return {'rows': vrows, 'totals': tot, 'profile': profile, 'note': note}


def _village_totals(rows):
    pop = sum(v['population'] or 0 for v in rows)
    st = sum(v['st'] or 0 for v in rows)
    sc = sum(v['sc'] or 0 for v in rows)
    return {
        'n': len(rows), 'population': pop or None,
        'st_pct': _pct(st, pop), 'sc_pct': _pct(sc, pop),
    }


def _place(r):
    bits = [r.state, r.district]
    if r.tehsil:
        bits.append(r.tehsil)
    return ' / '.join(bits)


def _title(r):
    if r.kind == 'waterbody':
        lab = (r.identity or {}).get('type_label') or r.type or 'Waterbody'
        return f"{lab} {r.uid}"
    return f"Micro-watershed {r.uid}"


def _pick_layers(ch, stress_id, pathways_on):
    """One layer per fired pathway (water security → groundwater map and drought map), else the stress default."""
    pmaps = ch.get('pathway_maps') or {}
    out, seen = [], set()
    for pid in pathways_on or []:
        lid = pmaps.get(pid)
        if lid and lid not in seen:
            seen.add(lid)
            out.append((pid, lid))
    if out:
        return out
    lid = (ch.get('stress_maps') or {}).get(stress_id)
    return [(stress_id, lid)] if lid else []


def _mws_chapters(r, unit, recs, pack, persona, mask, outline):
    ch = pack['chapters']['mws']
    max_st = int(persona.get('max_stress_chapters') or 4)
    max_op = int(persona.get('max_opportunity_chapters') or 2)
    max_stats = int(persona.get('max_stats') or 2)
    mix = (r.mix or {}).get('dominant')
    layer = (ch.get('landscape_by_mix') or {}).get(mix) or (ch.get('landscape_by_mix') or {}).get('_default')
    chapters = [{
        'id': 'intro',
        'title': 'This micro-watershed',
        'prose': r.intro_note,
        'stats': [_stat('Area', (r.identity or {}).get('area_ha'), None, 'hectares'),
                  _stat('Villages', (r.identity or {}).get('n_villages'))],
        'map': _vector_map(mask, outline, (ch.get('intro_caption') or '').format(tehsil=r.tehsil or '')),
    }]
    chapters[0]['stats'] = [x for x in chapters[0]['stats'] if x]
    cap = ch.get('landscape_caption')
    mix_label = (r.mix or {}).get('dominant_label') or mix
    landscape = {
        'id': 'landscape',
        'title': 'How the land works',
        'prose': f"Mainly {mix_label}." if mix_label else None,
        'stats': [],
        'map': _wms_map(pack, layer, r.district, r.tehsil, mask, cap, outline=outline) if layer else None,
    }
    ctx = r.context or {}
    labels = ctx.get('labels') or {}
    for dim in ('rainfall', 'aquifer', 'terrain', 'gw_category'):
        if labels.get(dim):
            landscape['stats'].append(_stat(dim.replace('_', ' ').title(), labels[dim]))
    chapters.append(landscape)

    notes = list(r.notes or [])
    by_id = {o['id']: o for o in (r.observed_stresses or [])}
    stresses = [n for n in notes if n.get('type') != 'opportunity']
    opps = [n for n in notes if n.get('type') == 'opportunity']

    def _rank(n):
        o = by_id.get(n['id']) or {}
        return -(o.get('intensity') or 0)

    stresses.sort(key=_rank)
    opps.sort(key=_rank)

    pw_by = {p.get('id'): p for p in (r.pathways or [])}

    def _one(n, kind, collapsed=False):
        o = by_id.get(n['id']) or {}
        pairs = _pick_layers(ch, n['id'], o.get('positive'))
        stats = []
        if o.get('intensity') is not None:
            stats.append(_stat('How strong this looks in the data', o['intensity'], None, '0–100'))
        sh = _tehsil_share(unit, n['id'])
        if sh:
            stats.append(sh)
        stats.extend(_indicator_stats(r, (ch.get('stress_stats') or {}).get(n['id']), max_stats, recs, r.tehsil))
        extra = []
        fired = [pw_by[pid] for pid in (o.get('positive') or []) if pid in pw_by]
        if persona.get('show_signals') and fired:
            extra.append('Pathways that fired: ' + ', '.join(p.get('label') or p.get('id') for p in fired) + '.')
        lead = (ch.get('stress_leads') or {}).get(n['id'])
        prose = lead or n.get('public_note') or ''
        if extra:
            prose = (prose + ' ' + ' '.join(extra)).strip()
        blocks = []
        pstats = ch.get('pathway_stats') or {}
        for pid, lid in pairs:
            p = pw_by.get(pid) or {'id': pid, 'label': pid}
            cap = (p.get('label') or pid)
            blocks.append({
                'id': pid, 'title': p.get('label') or pid,
                'prose': p.get('public_note') if persona.get('show_signals') else None,
                'stats': _indicator_stats(r, pstats.get(pid), max_stats, recs, r.tehsil),
                'map': _wms_map(pack, lid, r.district, r.tehsil, mask, cap, outline=outline) if lid else None,
            })
        # water security (and any stress with several fired pathways) keeps one map per pathway
        split = len(blocks) > 1 or n['id'] == 'agriculture.water_security'
        top_map = None if split else (blocks[0]['map'] if blocks else None)
        if n['id'] == 'socio_economic.vulnerability':
            village_table = _villages_table(r, 'Census 2011, villages that overlap this micro-watershed. No map: composition and literacy are the briefing.')
        else:
            village_table = None
        return {
            'id': n['id'], 'kind': kind, 'title': n.get('label') or n['id'],
            'prose': prose, 'stats': stats[:max_stats + 2],
            'map': top_map, 'pathways': blocks if split else [],
            'villages_table': village_table,
            'collapsed': bool(collapsed),
        }

    collapse = bool(persona.get('collapse_rest'))
    for i, n in enumerate(stresses):
        chapters.append(_one(n, 'stress', collapsed=collapse and i >= max_st))
    for i, n in enumerate(opps):
        chapters.append(_one(n, 'opportunity', collapsed=collapse and i >= max_op))

    chapters.append({
        'id': 'actions', 'title': 'What can be done',
        'prose': 'Works that fit this landscape, given the stresses above.' if r.interventions else 'No suited work is listed from the data.',
        'items': _actions(r, persona),
        'schemes': [{'name': s.get('name'), 'level': s.get('level')} for s in (r.schemes or [])[:8]],
    })
    vuln_has_table = any(
        c.get('id') == 'socio_economic.vulnerability' and c.get('villages_table') for c in chapters
    )
    if r.villages and not vuln_has_table:
        tbl = _villages_table(r, 'Census 2011. Bar is ST (green) / SC (amber) / other. Literacy is the village rate.')
        tot = tbl['totals']
        n_v = tot.get('n') or 0
        prose = None
        if tot.get('population'):
            bits = [f"{n_v} village{'s' if n_v != 1 else ''}, {tot['population']} people (Census 2011)"]
            if tot.get('st_pct') is not None:
                bits.append(f"ST {tot['st_pct']}%")
            if tot.get('sc_pct') is not None:
                bits.append(f"SC {tot['sc_pct']}%")
            prose = ', '.join(bits) + '.'
        chapters.append({
            'id': 'people', 'title': 'Who lives here',
            'prose': prose,
            'villages_table': tbl,
        })
    qs = _questions(r, persona)
    chapters.append({
        'id': 'check', 'title': 'Before you plan',
        'prose': persona.get('question_lead'),
        'questions': qs,
    })
    return chapters


def _zoi_feature(body, n=48):
    """Circle (or bbox) of this waterbody's zone of influence, from the cached compact ZOI."""
    import math
    z = (body or {}).get('zoi') or {}
    centre = z.get('centre')
    r_m = z.get('zoi')
    if isinstance(centre, (list, tuple)) and len(centre) == 2 and r_m:
        lon, lat = float(centre[0]), float(centre[1])
        r_m = float(r_m)
        dlat = r_m / 110540.0
        dlon = r_m / (111320.0 * max(math.cos(math.radians(lat)), 0.2))
        ring = []
        for i in range(n):
            a = 2 * math.pi * i / n
            ring.append([round(lon + dlon * math.cos(a), 6), round(lat + dlat * math.sin(a), 6)])
        ring.append(ring[0])
        return {'type': 'Feature', 'properties': {'kind': 'zoi'},
                'geometry': {'type': 'Polygon', 'coordinates': [ring]}}
    bbox = z.get('bbox')
    if bbox and len(bbox) == 4:
        minx, miny, maxx, maxy = bbox
        ring = [[minx, miny], [maxx, miny], [maxx, maxy], [minx, maxy], [minx, miny]]
        return {'type': 'Feature', 'properties': {'kind': 'zoi'},
                'geometry': {'type': 'Polygon', 'coordinates': [ring]}}
    return None


def _wb_series(body):
    years = body.get('years') or []
    series = []
    for key, label in (('k', 'Kharif'), ('kr', 'Into rabi'), ('krz', 'Into summer')):
        vals = body.get(key)
        if years and isinstance(vals, list) and len(vals) == len(years):
            series.append({'id': key, 'label': label, 'values': jsonable(vals)})
    if not series:
        return None
    return {'labels': [str(y) for y in years], 'series': series}


def _wb_chapters(r, home, body, pack, persona, mask, outline):
    ch = pack['chapters']['waterbody']
    max_st = int(persona.get('max_stress_chapters') or 4)
    max_op = int(persona.get('max_opportunity_chapters') or 2)
    max_stats = int(persona.get('max_stats') or 2)
    ident = r.identity or {}
    chapters = [{
        'id': 'intro',
        'title': 'This waterbody',
        'prose': r.intro_note,
        'stats': [x for x in [
            _stat('Type', ident.get('type_label') or r.type),
            _stat('Area', ident.get('area_ha'), None, 'hectares'),
            _stat('Years with water', (r.indicators or {}).get('years_wet')),
        ] if x],
        'map': _vector_map(mask, outline, (ch.get('intro_caption') or '').format(tehsil=r.tehsil or ''),
                           title='This waterbody'),
    }]
    if home and home.intro_note:
        chapters.append({
            'id': 'home_mws',
            'title': 'The micro-watershed it sits in',
            'prose': home.intro_note,
        })
    hold_stats = _indicator_stats(r, ch.get('hold_stats'), max_stats + 2)
    chapters.append({
        'id': 'holds',
        'title': 'Does it hold water?',
        'prose': ch.get('hold_prose'),
        'stats': hold_stats,
        'chart': _wb_series(body or {}),
        'map': _wms_map(pack, ch.get('hold_layer'), r.district, r.tehsil, mask, ch.get('hold_caption'),
                        outline=outline) if ch.get('hold_layer') else None,
    })
    roles = r.roles or {}
    labels = (r.evidence or {}).get('role_labels') or {}
    top = sorted(((k, v) for k, v in roles.items() if isinstance(v, (int, float))),
                 key=lambda kv: -kv[1])[:3]
    role_text = None
    if top and top[0][1] > 0:
        role_text = 'Most likely uses: ' + ', '.join(
            f"{labels.get(k, k).replace('_', ' ')}" for k, v in top if v > 0.2
        ) + '.'
    chapters.append({
        'id': 'working',
        'title': 'Its working landscape',
        'prose': role_text,
        'map': _wms_map(pack, ch.get('zoi_layer') or ch.get('landscape_layer') or 'lulc',
                        r.district, r.tehsil, mask,
                        ch.get('zoi_caption') or ch.get('landscape_caption'),
                        outline=outline, halo=_zoi_feature(body)),
    })
    notes = list(r.notes or [])
    stresses = [n for n in notes if n.get('type') != 'opportunity']
    opps = [n for n in notes if n.get('type') == 'opportunity']
    rmaps = ch.get('rule_maps') or {}

    def _one(n, kind, collapsed=False):
        lid = rmaps.get(n['id'])
        cap = (ch.get('map_caption') or '{label}').format(label=n.get('label') or n['id'])
        return {
            'id': n['id'], 'kind': kind, 'title': n.get('label') or n['id'],
            'prose': n.get('public_note'), 'stats': [],
            'map': _wms_map(pack, lid, r.district, r.tehsil, mask, cap, outline=outline) if lid else None,
            'collapsed': bool(collapsed),
        }

    collapse = bool(persona.get('collapse_rest'))
    for i, n in enumerate(stresses):
        chapters.append(_one(n, 'stress', collapsed=collapse and i >= max_st))
    for i, n in enumerate(opps):
        chapters.append(_one(n, 'opportunity', collapsed=collapse and i >= max_op))
    chapters.append({
        'id': 'actions', 'title': 'What can be done',
        'prose': None, 'items': _actions(r, persona),
        'schemes': [{'name': s.get('name'), 'level': s.get('level')} for s in (r.schemes or [])[:8]],
    })
    qs = _questions(r, persona)
    chapters.append({
        'id': 'check', 'title': 'Before you plan',
        'prose': persona.get('question_lead'), 'questions': qs,
    })
    return chapters


def build(session, kind, *, state, district, tehsil=None, uid=None, persona=None,
          answers=None, fetch=True, include=None, detail=None):
    if kind not in REPORT_KINDS:
        raise UnknownEntity(f'report kind must be one of {REPORT_KINDS}, not {kind!r}')
    pack = load_report_knowledge(session.knowledge_dir)
    persona_id, pconf = _persona(pack, persona)
    det = detail if detail is not None else pconf.get('detail') or 'summary'
    r = session.analyse(kind, state=state, district=district, tehsil=tehsil, uid=uid,
                        answers=answers, fetch=fetch, include=include, detail=det)
    unit = home = body = recs = None
    teh = r.tehsil or tehsil
    if kind == 'mws' and teh:
        recs, _, _, _ = session._score_mws(state, district, [teh], fetch=fetch)
        unit = session.analyse('tehsil', state=state, district=district, tehsil=teh,
                               fetch=False, detail='summary')
        mask, outline = _mws_mask(district, teh, r.uid)
        chapters = _mws_chapters(r, unit, recs, pack, pconf, mask, outline)
    else:
        tehsils = [teh] if teh else session._tehsils_for_query(kind, state, district, tehsil=teh, uid=uid, fetch=fetch)
        bodies = session._score_wb(state, district, tehsils, fetch=fetch)
        try:
            body = session._find_wb(bodies, r.uid, state, district)
        except Exception:
            body = {}
        home_uid = (r.identity or {}).get('home_mws') or (body or {}).get('home_mws')
        if home_uid and teh:
            try:
                home = session.analyse('mws', state=state, district=district, tehsil=teh,
                                       uid=home_uid, fetch=fetch, detail='summary')
            except Exception:
                home = None
        mask, outline = _wb_mask(state, district, teh, r.uid)
        chapters = _wb_chapters(r, home, body, pack, pconf, mask, outline)
        try:
            impact = session.analyse('waterbody-impact', state=state, district=district,
                                     tehsil=teh, uid=r.uid, fetch=fetch)
            recs_i = (impact or {}).get('records') or []
            if recs_i:
                note = recs_i[0].get('note')
                chapters.insert(-1, {
                    'id': 'impact', 'title': 'Recorded intervention',
                    'prose': note, 'stats': [],
                })
        except Exception:
            pass

    spec = jsonable({
        'kind': r.kind, 'persona': persona_id,
        'persona_label': pconf.get('label'),
        'title': _title(r),
        'place': _place(r),
        'state': r.state, 'district': r.district, 'tehsil': r.tehsil, 'uid': r.uid,
        'intro_note': r.intro_note,
        'answers_applied': r.answers_applied or {},
        'diff': r.diff if pconf.get('show_diff') else None,
        'chapters': chapters,
        'maps_optional': True,
        'versions': {
            'library': r.library_version, 'knowledge': r.knowledge_version,
        },
    })
    return ReportResult(kind=r.kind, persona=persona_id, state=r.state, district=r.district,
                        tehsil=r.tehsil, uid=r.uid, spec=spec)


def html(spec):
    js = _JS.read_text(encoding='utf-8') if _JS.exists() else 'window.SEFTReport={render:function(){}};'
    payload = json.dumps(spec, ensure_ascii=False).replace('<', '\\u003c')
    title = (spec or {}).get('title') or 'Landscape report'
    return f"""<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="utf-8"/>
<meta name="viewport" content="width=device-width, initial-scale=1"/>
<title>{_esc(title)}</title>
<style>
:root {{ --ink:#1c1917; --muted:#57534e; --bg:#faf7f2; --card:#fff; --line:#e7e0d6; --accent:#0b6e4f; --warn:#9a3412; }}
* {{ box-sizing:border-box; }}
body {{ margin:0; font:16px/1.5 "Source Serif 4", Georgia, serif; color:var(--ink); background:var(--bg); }}
header {{ background:var(--accent); color:#fff; padding:1.25rem 1.5rem 1.5rem; }}
header .place {{ opacity:.85; font:13px/1.4 system-ui,sans-serif; letter-spacing:.04em; text-transform:uppercase; }}
header h1 {{ margin:.35rem 0 0; font-size:1.6rem; font-weight:600; }}
header .persona {{ display:inline-block; margin-top:.6rem; font:12px system-ui,sans-serif; background:#ffffff22; padding:.15rem .5rem; border-radius:999px; }}
main {{ max-width:44rem; margin:0 auto; padding:1.25rem 1.25rem 4rem; }}
.intro {{ font-size:1.12rem; margin:1.25rem 0 1.5rem; }}
.banner {{ background:#fff7ed; border:1px solid #fdba74; color:var(--warn); padding:.75rem 1rem; border-radius:.5rem; margin:0 0 1.25rem; font:14px system-ui,sans-serif; }}
section {{ background:var(--card); border:1px solid var(--line); border-radius:.75rem; padding:1.1rem 1.2rem 1.25rem; margin:0 0 1rem; }}
section h2 {{ margin:0 0 .5rem; font-size:1.15rem; }}
.prose {{ margin:0 0 .75rem; }}
dl.stats {{ display:grid; grid-template-columns:1fr auto; gap:.2rem .9rem; margin:0 0 .75rem; font:14px system-ui,sans-serif; }}
dl.stats dt {{ color:var(--muted); }}
dl.stats dd {{ margin:0; text-align:right; font-weight:600; }}
dl.stats .hint {{ font-weight:400; color:var(--muted); font-size:12px; }}
.map {{ border-radius:.5rem; overflow:hidden; background:#e7e5e4; position:relative; }}
.map .frame {{ position:relative; background:#ddd6cc; }}
.map img.wms {{ position:absolute; inset:0; display:block; width:100%; height:100%; object-fit:fill; border:0; }}
.map svg.overlay {{ position:absolute; inset:0; width:100%; height:100%; pointer-events:none; }}
.map .caption, .map .fail {{ font:12px/1.4 system-ui,sans-serif; color:var(--muted); padding:.4rem .6rem; }}
.map .fail {{ position:absolute; inset:auto 0 0 0; background:#fff9; z-index:2; }}
.legend {{ display:flex; flex-wrap:wrap; gap:.35rem .7rem; margin:.45rem 0 0; font:12px system-ui,sans-serif; color:var(--muted); }}
.legend i {{ display:inline-block; width:.7rem; height:.7rem; border-radius:.15rem; margin-right:.3rem; vertical-align:middle; }}
details.more {{ background:var(--card); border:1px dashed var(--line); border-radius:.75rem; padding:.4rem 1.2rem 1rem; margin:0 0 1rem; }}
details.more > summary {{ cursor:pointer; font:15px system-ui,sans-serif; color:var(--accent); padding:.5rem 0; }}
details.more section {{ border:none; padding:.4rem 0 0; margin:0; }}
table.villages {{ width:100%; border-collapse:collapse; font:13px/1.4 system-ui,sans-serif; }}
table.villages th, table.villages td {{ text-align:left; padding:.35rem .4rem; border-bottom:1px solid var(--line); vertical-align:middle; }}
table.villages th {{ color:var(--muted); font-weight:600; }}
table.villages td.num {{ text-align:right; white-space:nowrap; }}
.bar {{ display:flex; height:.7rem; background:#e7e5e4; border-radius:.25rem; overflow:hidden; min-width:6rem; }}
.bar span {{ display:block; height:100%; }}
.bar .st {{ background:#0b6e4f; }} .bar .sc {{ background:#c17a4a; }} .bar .ot {{ background:#d6d3d1; }}
.bar-legend {{ display:flex; flex-wrap:wrap; gap:.35rem .8rem; margin:.35rem 0 .6rem; font:12px system-ui,sans-serif; color:var(--muted); }}
.bar-legend i {{ display:inline-block; width:.7rem; height:.7rem; border-radius:.15rem; margin-right:.3rem; vertical-align:middle; }}
table.profile {{ width:100%; border-collapse:collapse; font:14px/1.4 system-ui,sans-serif; margin:0 0 .75rem; }}
table.profile th, table.profile td {{ text-align:left; padding:.4rem .5rem; border-bottom:1px solid var(--line); }}
table.profile th {{ background:var(--accent); color:#fff; font-weight:600; }}
table.profile td:last-child {{ text-align:right; font-weight:600; }}
table.villages tfoot td {{ font-weight:600; }}
.pathway {{ margin:0.75rem 0 0; padding-top:.5rem; border-top:1px solid var(--line); }}
.pathway h3 {{ margin:0 0 .4rem; font-size:1rem; font-weight:600; }}
ol.check, ul.items {{ margin:.3rem 0 0; padding-left:1.2rem; }}
ul.villages {{ list-style:none; padding:0; margin:0; font:14px system-ui,sans-serif; }}
ul.villages li {{ display:flex; justify-content:space-between; border-bottom:1px solid var(--line); padding:.35rem 0; }}
footer {{ max-width:44rem; margin:0 auto; padding:0 1.25rem 2rem; font:12px system-ui,sans-serif; color:var(--muted); }}
svg.chart {{ width:100%; height:140px; }}
</style>
</head>
<body>
<div id="report"></div>
<script type="application/json" id="report-spec">{payload}</script>
<script>
{js}
SEFTReport.render(document.getElementById('report'), JSON.parse(document.getElementById('report-spec').textContent));
</script>
</body>
</html>
"""


def _esc(s):
    return (s or '').replace('&', '&amp;').replace('<', '&lt;').replace('>', '&gt;')
