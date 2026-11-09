"""HTML report generation: templates and country cluster report builder."""

from .render import render_country_cluster_report
from .country_report import build_country_cluster_report_context

__all__ = ["render_country_cluster_report", "build_country_cluster_report_context"]
