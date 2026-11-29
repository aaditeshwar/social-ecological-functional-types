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
        Path(path).write_text(self.to_html(embed=embed, timeout=timeout), encoding='utf-8')
        return path
