"""Result objects returned by core_seft.analyse and core_seft.report."""
from dataclasses import dataclass, field, asdict
from typing import Any, Optional


def _dict(o):
    return asdict(o) if hasattr(o, '__dataclass_fields__') else o


@dataclass
class AnalyseResult:
    kind: str
    state: str
    district: str
    library_version: str
    knowledge_version: str
    tehsil: Optional[str] = None
    uid: Optional[str] = None
    identity: dict = field(default_factory=dict)
    context: Any = None
    mix: Any = None
    mix_before: Any = None
    intro_note: Optional[str] = None
    notes: list = field(default_factory=list)
    observed_stresses: list = field(default_factory=list)
    pathways: list = field(default_factory=list)
    signals: list = field(default_factory=list)
    indicators: dict = field(default_factory=dict)
    schemes: list = field(default_factory=list)
    interventions: list = field(default_factory=list)
    questions: list = field(default_factory=list)
    commons_connect: list = field(default_factory=list)
    # questions that test the diagnosis (knowledge/validation.json); record-only, see docs/validation.md
    validation: list = field(default_factory=list)
    villages: list = field(default_factory=list)
    production_systems: list = field(default_factory=list)
    must_ask_summary: dict = field(default_factory=dict)
    answers_applied: dict = field(default_factory=dict)
    evidence: dict = field(default_factory=dict)
    diff: Optional[dict] = None
    # waterbody
    type: Optional[str] = None
    status: Optional[str] = None
    roles: dict = field(default_factory=dict)
    # district / tehsil
    tehsils: list = field(default_factory=list)
    waterbodies: Optional[dict] = None
    # village: the micro-watersheds it falls in, with their summaries; its outline (seft.geo encoding)
    mws: list = field(default_factory=list)
    outline: Optional[str] = None

    def to_dict(self):
        keep_empty = {
            'kind', 'state', 'district', 'library_version', 'knowledge_version',
            'questions', 'answers_applied', 'notes', 'interventions', 'schemes',
        }
        return {k: v for k, v in asdict(self).items() if k in keep_empty or v not in (None, [], {})}


@dataclass
class ReportResult:
    """Briefing document: JSON spec plus an HTML wrapper that a browser can open."""
    kind: str
    persona: str
    state: str
    district: str
    spec: dict = field(default_factory=dict)
    tehsil: Optional[str] = None
    uid: Optional[str] = None

    def to_dict(self):
        return self.spec

    def to_html(self, embed=False, timeout=30):
        """HTML page. embed=True fetches the map images from GeoServer now and puts them in the page, so the
        file shows its maps without the network and in viewers that block outside images (file previews,
        e-mail). Run it where GeoServer is reachable; images that fail fall back to live GeoServer links."""
        from .report import html as render_html, embed_images
        if embed and not self.spec.get('embedded'):
            import copy
            spec = copy.deepcopy(self.spec)
            ok, bad = embed_images(spec, timeout=timeout)
            spec['embed_stats'] = {'fetched': ok, 'failed': bad}
            return render_html(spec)
        return render_html(self.spec)

    def save(self, path, embed=None, timeout=30):
        """Write the HTML page to path. Maps are embedded unless embed=False (already embedded when the
        report was made with report(..., embed_maps=True))."""
        embed = True if embed is None else embed
        from pathlib import Path
        path = Path(path); path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(self.to_html(embed=embed, timeout=timeout), encoding='utf-8')
        return path


@dataclass
class ReportBundle:
    """Several linked report pages (a village cover page, index.html, and one page per micro-watershed)."""
    kind: str
    persona: str
    state: str
    district: str
    pages: dict = field(default_factory=dict)      # file name -> page spec
    tehsil: Optional[str] = None
    uid: Optional[str] = None

    def to_dict(self):
        return {'kind': self.kind, 'persona': self.persona, 'uid': self.uid, 'pages': self.pages}

    def html(self, name='index.html'):
        from .report import html as render_html
        return render_html(self.pages[name])

    def save(self, folder, embed=None, timeout=30):
        """Write every page into folder (index.html is the village). Maps are embedded unless embed=False
        (already embedded when the report was made with report(..., embed_maps=True))."""
        from pathlib import Path
        from .report import html as render_html, embed_images
        import copy
        folder = Path(folder)
        folder.mkdir(parents=True, exist_ok=True)
        embed = True if embed is None else embed
        out = []
        for name, spec in self.pages.items():
            if embed and not spec.get('embedded'):
                spec = copy.deepcopy(spec)
                ok, bad = embed_images(spec, timeout=timeout)
                spec['embed_stats'] = {'fetched': ok, 'failed': bad}
            p = folder / name
            p.write_text(render_html(spec), encoding='utf-8')
            out.append(p)
        return out
