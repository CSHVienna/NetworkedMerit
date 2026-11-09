"""Render HTML reports from Jinja2 templates."""

from pathlib import Path

from jinja2 import Environment, FileSystemLoader


def _get_templates_dir() -> Path:
    return Path(__file__).resolve().parent / "templates"


def render_country_cluster_report(context: dict, output_path: Path | str) -> None:
    """Load country_index_cluster.html, render with context, write to output_path (UTF-8)."""
    output_path = Path(output_path)
    templates_dir = _get_templates_dir()
    env = Environment(loader=FileSystemLoader(str(templates_dir)))
    template = env.get_template("country_index_cluster.html")
    html_doc = template.render(**context)
    output_path.parent.mkdir(parents=True, exist_ok=True)
    output_path.write_text(html_doc, encoding="utf-8")
