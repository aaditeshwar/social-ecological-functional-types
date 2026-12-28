"""Field sheet: an A4 PDF of one micro-watershed, waterbody or village, as the atlas shows it, with the
validation questions (knowledge/validation.json, knowledge/waterbody/validation.json) beside each part of the
diagnosis: tick-box options and space for notes, for a field team to check the analysis on paper.

    from core_seft import fieldsheet
    fieldsheet('mws', state='Jharkhand', district='Godda', uid='12_333040', out='mws_12_333040.pdf')

    python -m seft.cli fieldsheet --kind mws --state Jharkhand --district Godda --uid 12_333040

Each section pairs what the atlas shows (left) with the questions that check it (right). Only the questions in
the 'ask' band are printed unless optional=True; the sheet says how many were left out. Answers written on the
sheet are entered in the format of docs/validation.md (question id and item id are printed beside each question).

Needs reportlab and matplotlib (pip install core-seft[print]).
"""
import datetime as _dt
import io
import os

from seft.util import gs_slug, load_geometry

A4_W, A4_H = 595.27, 841.89
MARGIN = 28.0
_FONT = None
INK, MUTED, LINE, ACCENT, STRESS, OPP = '#1d2a33', '#66737d', '#c9d1d6', '#1f5f8b', '#a3301f', '#1f6b3f'


# ---------------------------------------------------------------- fonts and styles
def _fonts():
    """DejaVu Sans (shipped with matplotlib) for the tick boxes and Unicode labels; Helvetica otherwise."""
    global _FONT
    if _FONT:
        return _FONT
    from reportlab.pdfbase import pdfmetrics
    from reportlab.pdfbase.ttfonts import TTFont
    try:
        import matplotlib
        d = os.path.join(matplotlib.get_data_path(), 'fonts', 'ttf')
        pdfmetrics.registerFont(TTFont('FS', os.path.join(d, 'DejaVuSans.ttf')))
        pdfmetrics.registerFont(TTFont('FS-B', os.path.join(d, 'DejaVuSans-Bold.ttf')))
        pdfmetrics.registerFont(TTFont('FS-I', os.path.join(d, 'DejaVuSans-Oblique.ttf')))
        from reportlab.lib.fonts import addMapping
        addMapping('FS', 0, 0, 'FS'); addMapping('FS', 1, 0, 'FS-B'); addMapping('FS', 0, 1, 'FS-I'); addMapping('FS', 1, 1, 'FS-B')
        _FONT = ('FS', 'FS-B', 'FS-I')
    except Exception:
        _FONT = ('Helvetica', 'Helvetica-Bold', 'Helvetica-Oblique')
    return _FONT


def _styles(scale=1.0):
    from reportlab.lib.styles import ParagraphStyle
    f, fb, fi = _fonts()
    s = lambda n, **k: ParagraphStyle(n, fontName=k.pop('font', f), textColor=k.pop('color', INK), **k)
    z = scale
    return {
        'title': s('title', font=fb, fontSize=13 * z, leading=15 * z),
        'sub': s('sub', fontSize=7.5 * z, leading=9.5 * z, color=MUTED),
        'h': s('h', font=fb, fontSize=9 * z, leading=11 * z, color=ACCENT, spaceBefore=5 * z, spaceAfter=1.5 * z),
        'body': s('body', fontSize=7.5 * z, leading=9.3 * z),
        'small': s('small', fontSize=6.6 * z, leading=8.2 * z, color=MUTED),
        'cell': s('cell', fontSize=7.2 * z, leading=8.8 * z),
        'cellb': s('cellb', font=fb, fontSize=7.2 * z, leading=8.8 * z),
        'q': s('q', fontSize=7.2 * z, leading=8.8 * z),
        'opt': s('opt', fontSize=7 * z, leading=9.4 * z),
        'id': s('id', fontSize=5.4 * z, leading=6.4 * z, color=MUTED),
    }


def _esc(x):
    from xml.sax.saxutils import escape
    return escape(str(x if x is not None else ''))


# ---------------------------------------------------------------- small drawings
def _png(fig, dpi=200):
    import matplotlib.pyplot as plt
    buf = io.BytesIO()
    fig.savefig(buf, format='png', dpi=dpi, bbox_inches='tight', pad_inches=0.02)
    plt.close(fig)
    buf.seek(0)
    return buf


def _image(buf, width, max_h=None):
    from reportlab.lib.utils import ImageReader
    from reportlab.platypus import Image
    iw, ih = ImageReader(buf).getSize()
    buf.seek(0)
    h = width * ih / iw
    if max_h and h > max_h:
        width, h = width * max_h / h, max_h
    return Image(buf, width=width, height=h)


def _plot_shape(ax, g, **kw):
    from shapely.geometry import Polygon
    if g is None or g.is_empty:
        return
    polys = [g] if isinstance(g, Polygon) else list(getattr(g, 'geoms', []))
    for p in polys:
        if not isinstance(p, Polygon):
            continue
        x, y = p.exterior.xy
        if kw.get('fill'):
            ax.fill(x, y, color=kw['fill'], alpha=kw.get('alpha', 1), lw=0, zorder=kw.get('z', 1))
        if kw.get('edge'):
            ax.plot(x, y, color=kw['edge'], lw=kw.get('lw', 0.6), zorder=kw.get('z', 1) + 0.1)


def _map_axes(w_in, h_in):
    import matplotlib
    matplotlib.use('Agg')
    import matplotlib.pyplot as plt
    fig, ax = plt.subplots(figsize=(w_in, h_in))
    ax.set_aspect('equal'); ax.axis('off')
    return fig, ax


def _bounds_pad(ax, g, pad=0.12):
    x0, y0, x1, y1 = g.bounds
    dx, dy = (x1 - x0) or 0.002, (y1 - y0) or 0.002
    ax.set_xlim(x0 - pad * dx, x1 + pad * dx); ax.set_ylim(y0 - pad * dy, y1 + pad * dy)


def _scale_note(g):
    import math
    x0, y0, x1, y1 = g.bounds
    km = (x1 - x0) * 111.32 * math.cos(math.radians((y0 + y1) / 2))
    return f'about {km:.1f} km across' if km >= 1 else f'about {km * 1000:.0f} m across'


def _mws_map(district, tehsil, uid, wbs=None, w_in=2.6, h_in=2.3):
    """The micro-watershed (filled) with its neighbours, village points and waterbodies; tehsil locator inset."""
    from seft.geo import to_shape
    block = load_geometry().get(f'{gs_slug(district)}/{gs_slug(tehsil)}') or {}
    enc = (block.get('mws') or {}).get(str(uid))
    if not enc:
        for b in load_geometry().values():        # an MWS listed under another tehsil of the district
            if str(uid) in (b.get('mws') or {}):
                block, enc = b, b['mws'][str(uid)]
                break
    g = to_shape(enc) if enc else None
    if g is None:
        return None, None
    fig, ax = _map_axes(w_in, h_in)
    for k, e in (block.get('mws') or {}).items():
        if k != str(uid):
            _plot_shape(ax, to_shape(e), edge='#b8c2c8', lw=0.4)
    _plot_shape(ax, g, fill='#f3e3b5', edge='#8a5a00', lw=1.0, z=2)
    for w in wbs or []:
        xy = w.get('centroid') or []
        if len(xy) == 2:
            ax.scatter([xy[0]], [xy[1]], s=max(2, min(40, (w.get('area_ha') or 0.1) * 4)), c='#2c6a9e', zorder=4, lw=0)
    from shapely.geometry import Point
    pts = [(Point(v[2] / 1e4, v[3] / 1e4), str(v[1])) for v in block.get('vill') or [] if len(v) >= 4]
    pts = [(p, n) for p, n in pts if g.contains(p)]
    placed = []
    span = max(g.bounds[2] - g.bounds[0], g.bounds[3] - g.bounds[1])
    for p, n in pts:
        ax.scatter([p.x], [p.y], s=4, c=INK, zorder=5, lw=0)
        if all(abs(p.x - q.x) > span * 0.12 or abs(p.y - q.y) > span * 0.05 for q in placed):
            ax.annotate(n[:16], (p.x, p.y), xytext=(2, 1.5), textcoords='offset points', fontsize=4.4, color=INK, zorder=6)
            placed.append(p)
    _bounds_pad(ax, g)
    teh = to_shape(block.get('teh')) if block.get('teh') else None
    if teh is not None:
        ins = fig.add_axes([0.0, 0.72, 0.26, 0.26])
        ins.set_aspect('equal'); ins.axis('off')
        _plot_shape(ins, teh, fill='#eef1f3', edge='#7d8a93', lw=0.5)
        _plot_shape(ins, g, fill='#8a5a00', z=2)
    return _png(fig), _scale_note(g)


def _wb_map(b_geom, home_enc, w_in=2.6, h_in=2.2):
    from shapely.geometry import shape
    from seft.geo import to_shape
    g = shape(b_geom) if b_geom else None
    home = to_shape(home_enc) if home_enc else None
    if g is None and home is None:
        return None, None
    fig, ax = _map_axes(w_in, h_in)
    if home is not None:
        _plot_shape(ax, home, fill='#f7f0dc', edge='#8a5a00', lw=0.8)
    if g is not None:
        _plot_shape(ax, g, fill='#2c6a9e', edge='#173b57', lw=0.6, z=3)
        if home is not None:
            ins = fig.add_axes([0.66, 0.0, 0.34, 0.34]); ins.set_aspect('equal'); ins.axis('off')
            _plot_shape(ins, g, fill='#2c6a9e', edge='#173b57', lw=0.5)
            _bounds_pad(ins, g, 0.25)
    _bounds_pad(ax, home if home is not None else g, 0.08)
    return _png(fig), _scale_note(g if g is not None else home)


def _village_map(outline_enc, mws_rows, district, w_in=2.6, h_in=2.2):
    from seft.geo import to_shape
    v = to_shape(outline_enc) if outline_enc else None
    geo = load_geometry()
    fig, ax = _map_axes(w_in, h_in)
    shapes = []
    for i, m in enumerate(mws_rows or []):
        blk = geo.get(f"{gs_slug(district)}/{gs_slug(m.get('tehsil') or '')}") or {}
        e = (blk.get('mws') or {}).get(str(m['uid']))
        if not e:
            continue
        g = to_shape(e)
        shapes.append(g)
        _plot_shape(ax, g, fill=['#f3e3b5', '#dbe8d0', '#dde3f0', '#f0dde6'][i % 4], edge='#8a5a00', lw=0.6)
        c = g.representative_point()
        ax.annotate(str(m['uid']), (c.x, c.y), fontsize=4.8, color='#5a3d00', ha='center', zorder=6)
    if v is not None:
        _plot_shape(ax, v, edge='#c2185b', lw=1.3, z=5)
    if v is None and not shapes:
        return None, None
    from shapely.ops import unary_union
    _bounds_pad(ax, unary_union(shapes + ([v] if v is not None else [])), 0.05)
    return _png(fig), _scale_note(v if v is not None else shapes[0])


def _mix_bar(mix, A, w_in=3.2):
    import matplotlib
    matplotlib.use('Agg')
    import matplotlib.pyplot as plt
    shares = (mix or {}).get('shares') or {}
    cols = {a['id']: a.get('color', '#999') for a in (A or {}).get('archetypes') or []}
    fig, ax = plt.subplots(figsize=(w_in, 0.16))
    x = 0
    for k, v in sorted(shares.items(), key=lambda kv: -(kv[1] or 0)):
        if v and v > 0.003:
            ax.barh(0, v, left=x, color=cols.get(k, '#999'), height=1, lw=0)
            x += v
    ax.set_xlim(0, 1); ax.axis('off')
    return _png(fig)


def _water_chart(years, k, kr, krz, w_in=3.0, h_in=0.95):
    import matplotlib
    matplotlib.use('Agg')
    import matplotlib.pyplot as plt
    fig, ax = plt.subplots(figsize=(w_in, h_in))
    n = len(years)
    for j, (s, c, lab) in enumerate(((k, '#2c6a9e', 'Kharif'), (kr, '#5fae9e', 'Rabi'), (krz, '#d6a51f', 'Summer'))):
        ax.bar([i + (j - 1) * 0.27 for i in range(n)], [x or 0 for x in s], width=0.26, color=c, label=lab, lw=0)
    ax.set_xticks(range(n)); ax.set_xticklabels([str(y)[2:] for y in years], fontsize=5)
    ax.set_yticks([0, 50, 100]); ax.set_yticklabels(['0', '50%', '100%'], fontsize=5); ax.set_ylim(0, 105)
    for s in ('top', 'right'):
        ax.spines[s].set_visible(False)
    ax.spines['left'].set_linewidth(0.4); ax.spines['bottom'].set_linewidth(0.4)
    ax.tick_params(length=1.5, width=0.4, pad=1)
    ax.legend(fontsize=4.8, frameon=False, ncol=3, loc='upper left', bbox_to_anchor=(0, 1.28), handlelength=0.8, columnspacing=0.8)
    return _png(fig)


def _ibar(intensity, posterior, opp=False):
    """Intensity bar (0-100) as a tiny drawing."""
    from reportlab.graphics.shapes import Drawing, Rect, String
    f = _fonts()[0]
    d = Drawing(70, 8)
    d.add(Rect(0, 1.5, 44, 5, fillColor=_c('#e7ecef'), strokeColor=None))
    v = max(0, min(100, intensity or 0))
    d.add(Rect(0, 1.5, 44 * v / 100, 5, fillColor=_c(OPP if opp else STRESS), strokeColor=None))
    d.add(String(47, 1.6, f'{round(v)}', fontName=f, fontSize=6, fillColor=_c(MUTED)))
    return d


def _c(hexs):
    from reportlab.lib import colors
    return colors.HexColor(hexs)


def _qr(url, size=52):
    from reportlab.graphics.barcode.qr import QrCodeWidget
    from reportlab.graphics.shapes import Drawing
    w = QrCodeWidget(url)
    b = w.getBounds()
    d = Drawing(size, size, transform=[size / (b[2] - b[0]), 0, 0, size / (b[3] - b[1]), 0, 0])
    d.add(w)
    return d


# ---------------------------------------------------------------- atlas link
def atlas_url(kind, district, uid, tehsil=None, base=None):
    """Link to the entity in an atlas deployment.

    base: the deployment's page, e.g. https://act4d.iitd.ac.in/seft/web/index.html (any ?atlas=... on it is
    replaced). Default: the SEFT_ATLAS_URL environment variable, else knowledge/villages.json atlas_url (the
    published claude.ai atlas). A claude.ai artifact link gets a #m- / #w- / #v- anchor, since only an anchor
    reaches the page there; any other address gets ?atlas=ws|wb|vl&district=...&tehsil=...&mws=|wb=|village=."""
    from urllib.parse import urlencode, urlsplit, urlunsplit, parse_qsl
    from .village import anchor
    base = base or os.environ.get('SEFT_ATLAS_URL')
    if not base:
        from seft import villages as V
        base = V.settings().get('atlas_url')
    if not base:
        return None
    u = urlsplit(base)
    if u.netloc.endswith('claude.ai') and '/artifact/' in u.path:
        return urlunsplit((u.scheme, u.netloc, u.path, '', anchor(kind, district, uid)))
    keep = [(k, v) for k, v in parse_qsl(u.query) if k not in ('atlas', 'district', 'tehsil', 'mws', 'wb', 'village')]
    atlas, key = {'mws': ('ws', 'mws'), 'waterbody': ('wb', 'wb'), 'village': ('vl', 'village')}[kind]
    q = keep + [('atlas', atlas), ('district', district)] + ([('tehsil', tehsil)] if tehsil else []) + [(key, str(uid))]
    return urlunsplit((u.scheme, u.netloc, u.path, urlencode(q), ''))


_link_for = atlas_url      # fieldsheet() has a parameter of the same name


def custom_fields(extra):
    """[(label, value)] from a dict, a list of pairs, or a JSON text of either; empty values are left out."""
    import json
    if not extra:
        return []
    if isinstance(extra, str):
        extra = json.loads(extra)
    items = extra.items() if isinstance(extra, dict) else [tuple(x) for x in extra]
    out = []
    for k, v in items:
        if v is None or (isinstance(v, float) and v != v) or str(v).strip() == '':
            continue
        if isinstance(v, float) and v.is_integer():
            v = int(v)
        lab = str(k).replace('_', ' ').strip()
        out.append((lab[:1].upper() + lab[1:], str(v)))
    return out


# ---------------------------------------------------------------- questions
class Sheet:
    """Collects sections: rows of [what the atlas shows, the questions that check it]."""

    def __init__(self, validation, optional=False, scale=1.0, community=None, custom=None):
        self.st = _styles(scale)
        self.custom = custom or []                # [(label, value)] printed in a box under the facts
        self.community = community or []          # [(question, unit uid or None)], must-ask community questions
        self.optional = optional
        self.qs = [q for q in validation or [] if optional or q.get('band') != 'optional']
        self.left_out = sum(1 for q in validation or [] if q.get('band') == 'optional') if not optional else 0
        self.used = set()
        self.flow = []
        self.n = 0

    def take(self, qid, item=None, any_item=False):
        out = []
        for i, q in enumerate(self.qs):
            if i in self.used or q['id'] != qid:
                continue
            if any_item or q.get('item') == item:
                self.used.add(i); out.append(q)
        return out

    def take_layer(self, layer):
        out = []
        for i, q in enumerate(self.qs):
            if i not in self.used and q['layer'] == layer:
                self.used.add(i); out.append(q)
        return out

    def qblock(self, q, text=True):
        from reportlab.platypus import Paragraph
        st = self.st
        self.n += 1
        opts = '   '.join(f'\u2610\u2009{_esc(o.get("short") or o["label"])}' for o in q['options'])
        out = []
        ref = f'Q{self.n} · {q["id"]}' + (f' · {q["item"]}' if q.get('item') else '')
        if text:
            out.append(Paragraph(f'<b>Q{self.n}.</b> {_esc(q["text"])}', st['q']))
            out.append(Paragraph(opts, st['opt']))
            if q.get('note'):
                out.append(Paragraph('Note: ' + '_' * 58, st['small']))
        else:                       # compact: number, options and a short note line together
            out.append(Paragraph(f'<b>Q{self.n}.</b> {opts}' + (f'   <font color="{MUTED}">Note: {"_" * 22}</font>' if q.get('note') else ''), st['opt']))
        out.append(Paragraph(ref if text else ref, st['id']))
        return out

    def qcell(self, qs, text=True):
        cell = []
        for q in qs:
            cell += self.qblock(q, text)
        return cell

    def heading(self, text, about=None):
        from reportlab.platypus import Paragraph
        p = Paragraph(_esc(text) + (f' <font color="{MUTED}" size="6.6">· {_esc(about)}</font>' if about else ''), self.st['h'])
        p.keepWithNext = 1
        self.flow.append(p)

    def rows(self, rows, left_w=0.46):
        """rows: [[left flowables, right flowables]] as one table that splits between rows."""
        from reportlab.platypus import Table, TableStyle
        if not rows:
            return
        W = A4_W - 2 * MARGIN
        t = Table([[l or '', r or ''] for l, r in rows], colWidths=[W * left_w, W * (1 - left_w)], splitByRow=1)
        t.setStyle(TableStyle([
            ('VALIGN', (0, 0), (-1, -1), 'TOP'),
            ('LINEBELOW', (0, 0), (-1, -1), 0.3, _c(LINE)),
            ('LEFTPADDING', (0, 0), (-1, -1), 2), ('RIGHTPADDING', (0, 0), (-1, -1), 4),
            ('TOPPADDING', (0, 0), (-1, -1), 2.2), ('BOTTOMPADDING', (0, 0), (-1, -1), 2.6),
            ('LINEBEFORE', (1, 0), (1, -1), 0.3, _c(LINE)), ('LEFTPADDING', (1, 0), (1, -1), 6),
        ]))
        self.flow.append(t)

    def grid(self, qs, tail=None):
        """Questions with nothing to show beside them, two to a row across the page."""
        from reportlab.platypus import Table, TableStyle
        cells = [self.qblock(q) for q in qs] + [[t] for t in tail or []]
        if not cells:
            return
        W = A4_W - 2 * MARGIN
        rows = [cells[i:i + 2] + ([''] if i + 1 >= len(cells) else []) for i in range(0, len(cells), 2)]
        t = Table(rows, colWidths=[W / 2, W / 2], splitByRow=1)
        t.setStyle(TableStyle([('VALIGN', (0, 0), (-1, -1), 'TOP'), ('LINEBELOW', (0, 0), (-1, -1), 0.3, _c(LINE)),
                               ('LEFTPADDING', (0, 0), (-1, -1), 2), ('RIGHTPADDING', (0, 0), (-1, -1), 6),
                               ('TOPPADDING', (0, 0), (-1, -1), 2.2), ('BOTTOMPADDING', (0, 0), (-1, -1), 2.6),
                               ('LINEBEFORE', (1, 0), (1, -1), 0.3, _c(LINE)), ('LEFTPADDING', (1, 0), (1, -1), 6)]))
        self.flow.append(t)

    def para(self, text, style='body'):
        from reportlab.platypus import Paragraph
        return Paragraph(text, self.st[style])


def _header(sh, title, sub, facts, url, map_img, map_note, extra=None, intro=None):
    from reportlab.platypus import Paragraph, Spacer, Table, TableStyle
    st = sh.st
    W = A4_W - 2 * MARGIN
    head = [Paragraph(_esc(title), st['title']), Paragraph(sub, st['sub']), Spacer(1, 3)]
    if facts:
        ft = Table([[Paragraph(_esc(k), st['small']), Paragraph(v, st['cell'])] for k, v in facts],
                   colWidths=[W * 0.14, W * 0.40 - 58])
        ft.setStyle(TableStyle([('LEFTPADDING', (0, 0), (-1, -1), 0), ('TOPPADDING', (0, 0), (-1, -1), 0.6),
                                ('BOTTOMPADDING', (0, 0), (-1, -1), 0.6), ('VALIGN', (0, 0), (-1, -1), 'TOP')]))
        head.append(ft)
    if sh.custom:
        ct = Table([[Paragraph(_esc(k), st['small']), Paragraph(f'<b>{_esc(v)}</b>', st['cell'])] for k, v in sh.custom],
                   colWidths=[W * 0.14, W * 0.40 - 58])
        ct.setStyle(TableStyle([('LEFTPADDING', (0, 0), (-1, -1), 3), ('TOPPADDING', (0, 0), (-1, -1), 0.8),
                                ('BOTTOMPADDING', (0, 0), (-1, -1), 0.8), ('VALIGN', (0, 0), (-1, -1), 'TOP'),
                                ('BOX', (0, 0), (-1, -1), 0.5, _c(ACCENT)), ('BACKGROUND', (0, 0), (-1, -1), _c('#eef4f9'))]))
        head += [Spacer(1, 3), ct]
    head += extra or []
    rt = []
    if map_img is not None:
        rt.append(_image(map_img, W * 0.40, max_h=118))
        if map_note:
            rt.append(Paragraph(_esc(map_note), st['small']))
    qr = [_qr(url), Paragraph(f'<font size="4.6">{_esc(url)}</font>', st['id'])] if url else ''
    t = Table([[head, qr, rt]], colWidths=[W * 0.54 - 58 + 58, 58, W * 0.46 - 58])
    t.setStyle(TableStyle([('VALIGN', (0, 0), (-1, -1), 'TOP'), ('LEFTPADDING', (0, 0), (-1, -1), 0),
                           ('RIGHTPADDING', (0, 0), (-1, -1), 2)]))
    sh.flow.append(t)
    form = Paragraph('Visit date: ____________   Team: ______________________   Respondents (number, who): '
                     '________________________   Method: \u2610 village meeting  \u2610 household visit  \u2610 field staff', st['small'])
    sh.flow += [Spacer(1, 3), form]
    if intro:
        sh.flow += [Spacer(1, 2), Paragraph(_esc(intro), st['body'])]
    sh.flow.append(Paragraph('Tick one box per question; write a note where asked. Left: what the atlas shows. '
                             'Right: questions that check it (their answers are recorded, not applied). '
                             'Enter answers by question id and item, as in docs/validation.md.', st['small']))


def _footer_fn(label, versions):
    def fn(canvas, doc):
        canvas.saveState()
        canvas.setFont(_fonts()[0], 6)
        canvas.setFillColor(_c(MUTED))
        canvas.drawString(MARGIN, 16, f'{label} · SEFT field sheet · library {versions[0]}, knowledge {versions[1]} · '
                                      f'printed {_dt.date.today().isoformat()}')
        canvas.drawRightString(A4_W - MARGIN, 16, f'page {doc.page}')
        canvas.restoreState()
    return fn


def _build_pdf(sh, out, label, versions):
    from reportlab.platypus import SimpleDocTemplate
    buf = io.BytesIO()
    doc = SimpleDocTemplate(buf, pagesize=(A4_W, A4_H), leftMargin=MARGIN, rightMargin=MARGIN,
                            topMargin=MARGIN - 4, bottomMargin=MARGIN, title=label, author='SEFT (core-seft)')
    fn = _footer_fn(label, versions)
    doc.build(sh.flow, onFirstPage=fn, onLaterPages=fn)
    data = buf.getvalue()
    if out:
        with open(out, 'wb') as fh:
            fh.write(data)
    return data, doc.page


def _pct(v):
    return '–' if v is None else f'{round(v * 100)}%'


def _plain(label):
    import re
    s = str(label or '')
    return re.sub(r'\s*\(.*$', '', s).strip() or s


# ---------------------------------------------------------------- micro-watershed
def mws_sheet(r, session, state, district, uid, optional=False, scale=1.0, community=None, link=None, custom=None):
    from seft.archetypes import load_archetypes
    from seft.context import load_contexts
    A, C = load_archetypes(), load_contexts()
    sh = Sheet(r.validation, optional, scale, community, custom)
    ident = r.identity or {}
    teh = ident.get('tehsil') or r.tehsil
    wbs = []
    try:
        wbs = [b for b in session._district_wb(state, district, compute=False) or [] if str(b.get('home_mws')) == str(uid)]
    except Exception:
        wbs = []
    img, note = _mws_map(district, teh, uid, wbs)
    mix = r.mix or {}
    labels = mix.get('labels') or {}
    facts = [('Area', f"{ident.get('area_ha', 0):.0f} ha ({ident.get('area_km2', '–')} km²)"),
             ('Villages', f"{ident.get('n_villages', '–')} assigned by largest overlap"),
             ('Waterbodies', f'{len(wbs)} with this as home MWS' if wbs else '–'),
             ('Main system', f"{_esc(mix.get('dominant_label') or '')} ({_pct((mix.get('shares') or {}).get(mix.get('dominant')))})")]
    _header(sh, f'Micro-watershed {uid}', f'{_esc(district)} district, {_esc(state)} · {_esc(teh)} tehsil'
            + (f" (also {_esc(', '.join(t for t in ident.get('tehsils') or [] if t != teh))})" if len(ident.get('tehsils') or []) > 1 else ''),
            facts, link, img, ('Map: this micro-watershed (filled), neighbours, villages (dots), '
                                                            f'waterbodies (blue); tehsil inset; {note}') if img else None,
            intro=r.intro_note)
    st = sh.st
    # data
    dq = sh.take_layer('data')
    if dq:
        sh.heading('What the data show', 'CoRE Stack layers; the values are in the questions')
        sh.grid(dq)
    # systems
    shares = mix.get('shares') or {}
    pres = [k for k, v in sorted(shares.items(), key=lambda kv: -(kv[1] or 0)) if (v or 0) >= 0.01]
    conf = {a['id']: a.get('confidence') for a in A['archetypes']}
    left = [_image(_mix_bar(mix, A), (A4_W - 2 * MARGIN) * 0.44)]
    left.append(sh.para('<br/>'.join(f"{_esc(labels.get(k, k))}: <b>{_pct(shares[k])}</b>"
                                     f"{' (present)' if k in (mix.get('present') or []) else ''}"
                                     f"<font color='{MUTED}'> · {conf.get(k) or ''} confidence</font>" for k in pres[:7]), 'cell'))
    sh.heading('Farming and land-use systems', 'share of the micro-watershed')
    sh.rows([[left, sh.qcell(sh.take_layer('system'))]])
    # context
    ctx = r.context or {}
    cl = ctx.get('labels') or {}
    crow = [sh.para('<br/>'.join(f"{_esc(_plain(d['label']))}: <b>{_esc(_plain(cl.get(d['id'], '')))}</b>"
                                 for d in C['dimensions'] if ctx.get(d['id'])), 'cell')]
    cq = sh.take_layer('context')
    sh.heading('Landscape context')
    sh.rows([[crow, sh.qcell(cq)]])
    # stresses: one row per shown stress, with its explanation question
    rules_spec = {}
    try:
        from seft.stresses import load_graph
        rules_spec = {x['id']: x for x in load_graph()['stresses']}
    except Exception:
        pass
    st_rows = []
    obs = {o['id']: o for o in r.observed_stresses or []}
    stress_qs = [q for q in sh.qs if q['id'] in ('val_stress_real', 'val_opp_real')]
    for q in stress_qs:
        o = obs.get(q['item']) or {}
        opp = q['id'] == 'val_opp_real'
        causes = [rules_spec.get(x, {}).get('label', x) for x in o.get('positive') or []]
        left = [sh.para(f"<b>{_esc(o.get('label') or q['item'])}</b> <font color='{MUTED}'>{'opportunity' if opp else (o.get('severity') or '')}</font>", 'cell'),
                _ibar(o.get('intensity'), o.get('posterior'), opp),
                sh.para(f"Probability {_pct(o.get('posterior'))}" + (f" · pathways: {_esc('; '.join(causes))}" if causes else ''), 'small')]
        right = sh.qcell(sh.take(q['id'], q['item'])) + sh.qcell(sh.take('val_stress_cause', q['item']))
        st_rows.append([left, right])
    miss = sh.take('val_stress_missing', any_item=True)
    if miss:
        st_rows.append([sh.para('Anything the atlas missed', 'small'), sh.qcell(miss)])
    sh.take_layer('explanation')            # any explanation left (all are placed with their stress)
    if st_rows:
        sh.heading('Observed stresses and opportunities', 'biggest claims first; bar = intensity 0–100')
        sh.rows(st_rows)
    # interventions and schemes
    ivs = {x['id']: x for x in r.interventions or []}
    sch = {x['id']: x for x in r.schemes or []}
    irows = []
    for q in sh.take_layer('intervention'):
        x = ivs.get(q['item']) or sch.get(q['item']) or {}
        kind = 'Scheme' if q['id'] == 'val_scheme' else 'Intervention'
        why = ', '.join(_esc(rules_spec.get(b, {}).get('label', b)) for b in (x.get('because') or [])[:2])
        irows.append([sh.para(f"<b>{_esc(x.get('name') or q['item'])}</b> <font color='{MUTED}' size='6'>{kind}"
                              + (f' · for {why}' if why else '') + '</font>', 'small'), sh.qblock(q, text=False)])
    if irows:
        sh.heading('Suggested interventions and schemes', 'Has it been done here, and would it suit? / Is the scheme used, or could it help?')
        sh.rows(irows)
    _closing(sh)
    return sh


def _community(sh):
    """Must-ask community questions (questions.json): these answers are applied, as in the atlas."""
    from reportlab.platypus import Paragraph, Table, TableStyle
    if not sh.community:
        return
    st = sh.st
    sh.heading('Ask the community (must-ask)', 'these answers change the diagnosis: enter them as community answers, not as validation answers')
    cells = []
    for i, (q, unit) in enumerate(sh.community, 1):
        c = [Paragraph(f'<b>C{i}.</b> {_esc(q["text"])}', st['q'])]
        c += [Paragraph(f'\u2610\u2009{_esc(o["label"])}', st['opt']) for o in q.get('options') or []]
        why = (q.get('must_ask') or {}).get('why')
        c.append(Paragraph(f'C{i} · {q["id"]}' + (f' · for micro-watershed {unit}' if unit else '') + (f' · {_esc(why)}' if why else ''), st['id']))
        cells.append(c)
    W = A4_W - 2 * MARGIN
    rows = [cells[i:i + 2] + ([''] if i + 1 >= len(cells) else []) for i in range(0, len(cells), 2)]
    t = Table(rows, colWidths=[W / 2, W / 2], splitByRow=1)
    t.setStyle(TableStyle([('VALIGN', (0, 0), (-1, -1), 'TOP'), ('LINEBELOW', (0, 0), (-1, -1), 0.3, _c(LINE)),
                           ('LEFTPADDING', (0, 0), (-1, -1), 2), ('RIGHTPADDING', (0, 0), (-1, -1), 6),
                           ('TOPPADDING', (0, 0), (-1, -1), 2.2), ('BOTTOMPADDING', (0, 0), (-1, -1), 2.6),
                           ('LINEBEFORE', (1, 0), (1, -1), 0.3, _c(LINE)), ('LEFTPADDING', (1, 0), (1, -1), 6)]))
    sh.flow.append(t)


def _closing(sh):
    _community(sh)
    from reportlab.platypus import Paragraph
    qs = sh.take_layer('overall')
    rest = [q for i, q in enumerate(sh.qs) if i not in sh.used]
    sh.used.update(range(len(sh.qs)))
    obs = Paragraph('<b>Other observations</b><br/>' + '<br/>'.join(['_' * 62] * 3), sh.st['small'])
    sh.heading('Overall')
    sh.grid(qs + rest, tail=[obs])
    if sh.left_out:
        sh.flow.append(Paragraph(f'{sh.left_out} lower-priority questions are not printed (see the atlas, or print with optional=True).', sh.st['small']))


# ---------------------------------------------------------------- waterbody
def waterbody_sheet(r, session, state, district, uid, optional=False, scale=1.0, community=None, link=None, custom=None):
    from .report import _wb_mask
    sh = Sheet(r.validation, optional, scale, community, custom)
    ident = r.identity or {}
    teh = ident.get('tehsil') or r.tehsil
    mask, _ = (None, None)
    try:
        mask, _ = _wb_mask(state, district, teh, uid)
    except Exception:
        pass
    home_enc = None
    for b in load_geometry().values():
        if str(ident.get('home_mws')) in (b.get('mws') or {}):
            home_enc = b['mws'][str(ident.get('home_mws'))]
            break
    img, note = _wb_map((mask or {}).get('geometry'), home_enc)
    ser = {}
    try:
        ser = session.data('waterbody', state=state, district=district, id=uid, detail=True, fetch=False)
    except Exception:
        ser = {}
    facts = [('Type', _esc(ident.get('type_label') or r.type)), ('Area', f"{ident.get('area_ha', '–')} ha"),
             ('Home MWS', _esc(ident.get('home_mws') or '–')), ('Stream order', _esc(ident.get('stream_order', '–'))),
             ('Villages', _esc(', '.join((ident.get('villages') or [])[:4]) or '–')),
             ('Location', f"{ident.get('lat', 0):.4f}, {ident.get('lon', 0):.4f}")]
    extra = []
    if ser.get('years') and ser.get('k'):
        extra = [_image(_water_chart(ser['years'], ser['k'], ser.get('kr') or [], ser.get('krz') or []), (A4_W - 2 * MARGIN) * 0.44),
                 sh.para('Share of the mapped extent holding water each season, per hydrological year (July–June).', 'small')]
    name = ident.get('name') or f'Waterbody {uid}'
    _header(sh, name, f'{_esc(district)} district, {_esc(state)} · {_esc(teh)} tehsil · id {uid}', facts,
            link, img,
            (f'Map: the waterbody (blue) in its home micro-watershed; inset: its outline; {note}') if img else None,
            intro=r.intro_note)
    sh.heading('What the data show', 'water spread, status and size')
    sh.rows([[extra or None, sh.qcell(sh.take_layer('data'))]])
    roles = r.roles or {}
    rl = (r.evidence or {}).get('role_labels') or {}
    left = [sh.para(f"<b>{_esc(ident.get('type_label') or r.type)}</b>", 'cell'),
            sh.para(_esc(ident.get('type_description') or ''), 'small'),
            sh.para('Roles (0–1): ' + ', '.join(f"{_esc(rl.get(k, k))} {v:.2f}" for k, v in sorted(roles.items(), key=lambda kv: -kv[1])), 'small')]
    sh.heading('Type and uses')
    sh.rows([[left, sh.qcell(sh.take_layer('type'))]])
    paths = {p['id']: p for p in r.pathways or []}
    srows = []
    for q in [q for q in sh.qs if q['layer'] == 'stress']:
        if q.get('item'):
            p = paths.get(q['item']) or {}
            left = [sh.para(f"<b>{_esc(p.get('label') or q['item'])}</b>", 'cell'),
                    _ibar(p.get('intensity'), p.get('posterior'), q['id'] == 'val_wb_opp_real'),
                    sh.para(f"Probability {_pct(p.get('posterior'))}", 'small')]
        else:
            left = sh.para('Anything the atlas missed', 'small')
        srows.append([left, sh.qcell(sh.take(q['id'], q.get('item')))])
    sh.heading('Observed stresses and opportunities', 'none shown as likely' if all(not q.get('item') for q in sh.qs if q['layer'] == 'stress') else 'biggest claims first')
    sh.rows(srows)
    imp = sh.take_layer('impact')
    if imp:
        sh.heading('Works on this waterbody', 'desilting in the works registry; a pond made within the series')
        sh.grid(imp)
    ivs = {x['id']: x for x in r.interventions or []}
    irows = [[sh.para(f"<b>{_esc((ivs.get(q['item']) or {}).get('name') or q['item'])}</b>", 'cell'), sh.qblock(q, text=False)]
             for q in sh.take_layer('intervention')]
    if irows:
        sh.heading('Suggested interventions', 'Has it been done here, and would it suit this waterbody?')
        sh.rows(irows)
    _closing(sh)
    return sh


# ---------------------------------------------------------------- village
def village_sheet(r, session, state, district, uid, optional=False, scale=1.0, community=None, link=None, custom=None):
    sh = Sheet(r.validation, optional, scale, community, custom)
    ident = r.identity or {}
    v = (r.villages or [{}])[0]
    img, note = _village_map(r.outline, r.mws, district)
    pop = v.get('population')
    facts = [('Area', f"{ident.get('area_ha', '–')} ha"), ('Population (2011)', _esc(pop if pop is not None else '–')),
             ('ST / SC', f"{_pct((v.get('st_population') or 0) / pop) if pop else '–'} / {_pct((v.get('sc_population') or 0) / pop) if pop else '–'}"),
             ('Literacy', f"{v.get('literacy_rate'):.1f}%" if v.get('literacy_rate') is not None else '–'),
             ('Micro-watersheds', _esc(', '.join(f"{m['uid']} ({round(100 * m['share'])}%)" for m in r.mws or [])))]
    _header(sh, ident.get('name') or f'Village {uid}', f"{_esc(district)} district, {_esc(state)} · {_esc(ident.get('tehsil') or '')} tehsil · census code {uid}",
            facts, link or ident.get('atlas'), img, (f'Map: the village (outline) and the micro-watersheds it lies in; {note}') if img else None,
            intro=r.intro_note)
    flagged = {}
    for m in r.mws or []:
        for o in m.get('observed_stresses') or []:
            flagged.setdefault(o['id'], []).append(m)
    rows = []
    for q in [q for q in sh.qs if q['layer'] == 'relevance']:
        if q.get('item'):
            ms = flagged.get(q['item']) or []
            left = sh.para(f"<b>{_esc(q['item'].split('.')[-1].replace('_', ' ').capitalize())}</b><br/><font color='{MUTED}'>flagged in "
                           + ', '.join(f"{m['uid']} ({round(100 * m['share'])}% of the village)" for m in ms) + '</font>', 'cell')
        else:
            left = sh.para('Anything not listed', 'small')
        rows.append([left, sh.qcell(sh.take(q['id'], q.get('item')))])
    if rows:
        sh.heading('Do the micro-watershed stresses affect this village?', 'the most important check')
        sh.rows(rows)
    dev = v.get('development') or {}
    prow = []
    for q in sh.take_layer('profile'):
        prow.append([sh.para(_esc(q['text'].split('. Is')[0].replace('Mission Antyodaya (2020) rated ', '').replace(' in this village', '')), 'cell'),
                     sh.qblock(q, text=False)])
    if prow:
        sh.heading('Is the village profile still true?', f"Mission Antyodaya 2020: {len(dev.get('gaps') or [])} of {dev.get('n_themes', '–')} themes rated low; road distances")
        sh.rows(prow)
    _closing(sh)
    return sh


# ---------------------------------------------------------------- entry point
TARGET_PAGES = {'mws': 2, 'waterbody': 1, 'village': 1}
FIT_SCALES = (1.0, 0.94, 0.9)


def _must_ask(session, kind, r, state, district, fetch):
    """[(question, unit)]: must-ask community questions, highest score first. A village takes those of the
    micro-watersheds it lies in (largest first; unit = the MWS uid the answer belongs to)."""
    must = lambda qs: [q for q in qs or [] if (q.get('must_ask') or {}).get('band') == 'must' and q.get('applies', True)]
    if kind != 'village':
        return [(q, None) for q in sorted(must(r.questions), key=lambda q: -(q['must_ask'].get('score') or 0))]
    out, seen = [], set()
    for m in sorted(r.mws or [], key=lambda m: -(m.get('share') or 0)):
        if m.get('error'):
            continue
        try:
            mr = session.analyse('mws', state=state, district=district, tehsil=m.get('tehsil'), uid=m['uid'], fetch=fetch)
        except Exception:
            continue
        for q in must(mr.questions):
            if q['id'] not in seen:
                seen.add(q['id']); out.append((q, m['uid']))
    return sorted(out, key=lambda x: -(x[0]['must_ask'].get('score') or 0))


def fieldsheet(session, kind, *, state, district, tehsil=None, uid=None, out=None, answers=None, fetch=True,
               optional=False, scale=None, community=True, atlas_url=None, extra=None):
    """Write the field sheet of one entity ('mws', 'waterbody' or 'village') to out (a path) and return
    {'path', 'pages', 'questions', 'left_out', 'scale', 'bytes'}. optional=True also prints the lower-priority
    questions. Without scale, the text is set at full size and shrunk a little (to 94%, then 90%) only when that
    keeps the sheet to one side (waterbody, village) or two sides (micro-watershed) of A4. community=True then adds
    as many must-ask community questions (highest score first) as fit without adding a page. atlas_url: the atlas
    deployment the QR code links to (see atlas_url()). extra: custom fields printed in a box under the facts, a dict
    (keys become labels: 'waterbody_name' -> 'Waterbody name') or a list of [label, value] pairs, e.g. the row and
    survey phase of the list a field team works from."""
    kind = {'wb': 'waterbody'}.get(kind, kind)
    if kind not in ('mws', 'waterbody', 'village'):
        raise ValueError("kind must be 'mws', 'waterbody' or 'village'")
    r = session.analyse(kind, state=state, district=district, tehsil=tehsil, uid=uid, answers=answers, fetch=fetch)
    fn0 = {'mws': mws_sheet, 'waterbody': waterbody_sheet, 'village': village_sheet}[kind]
    teh_q = (r.identity or {}).get('tehsil') or r.tehsil
    link = _link_for(kind, district, r.uid or uid, teh_q, atlas_url)
    custom = custom_fields(extra)
    fn = lambda *a, **k: fn0(*a, link=link, custom=custom, **k)
    label = {'mws': f'Micro-watershed {r.uid}', 'waterbody': f'Waterbody {r.uid}', 'village': f"Village {(r.identity or {}).get('name', r.uid)}"}[kind]
    if out is None:
        out = f"fieldsheet_{kind}_{gs_slug(district)}_{str(r.uid).replace('/', '_')}.pdf"
    best = None
    for z in ([scale] if scale else FIT_SCALES):
        sh = fn(r, session, state, district, r.uid or uid, optional=optional, scale=z)
        data, pages = _build_pdf(sh, None, f'{label}, {district}', (r.library_version, r.knowledge_version))
        if best is None or pages < best[1]:
            best = (data, pages, sh, z)
        if pages <= TARGET_PAGES[kind]:
            break
    data, pages, sh, z = best
    cands = _must_ask(session, kind, r, state, district, fetch) if community else []
    k_best = 0
    if cands:
        def render(k):
            s2 = fn(r, session, state, district, r.uid or uid, optional=optional, scale=z, community=cands[:k])
            d2, p2 = _build_pdf(s2, None, f'{label}, {district}', (r.library_version, r.knowledge_version))
            return d2, p2, s2
        lo, hi, got = 1, len(cands), None
        while lo <= hi:                       # the most questions that add no page
            mid = (lo + hi) // 2
            d2, p2, s2 = render(mid)
            if p2 <= pages:
                got, lo = (d2, s2, mid), mid + 1
            else:
                hi = mid - 1
        if got:
            data, sh, k_best = got
    with open(out, 'wb') as fh:
        fh.write(data)
    return {'path': os.path.abspath(out), 'pages': pages, 'questions': sh.n, 'left_out': sh.left_out, 'scale': z,
            'community': k_best, 'community_must_ask': len(cands), 'atlas_url': link, 'bytes': len(data)}
