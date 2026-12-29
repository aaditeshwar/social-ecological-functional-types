"""core-seft: on-demand analysis of CoRE Stack micro-watersheds, waterbodies, tehsils and districts."""
__version__ = "0.5.10"

from .errors import CacheMiss, CoreSeftError, KnowledgeError, UnknownColumn, UnknownEntity
from .session import Session, analyse, configure, predict_impact, site_suitability, report, data, fieldsheet, project
from .types import AnalyseResult, ReportResult
__all__ = [
    "Session", "analyse", "configure", "predict_impact", "site_suitability", "report", "data", "fieldsheet", "project",
    "AnalyseResult", "ReportResult",
    "CacheMiss", "CoreSeftError", "KnowledgeError", "UnknownColumn", "UnknownEntity",
    "__version__",
]
