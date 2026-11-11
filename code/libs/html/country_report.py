"""
Build context dict for the country index cluster HTML report.
Separates report logic (what to include, section content) from the template (layout).
"""

from __future__ import annotations

import html as html_module
import zipfile
from collections import defaultdict
from pathlib import Path
from typing import Any

import numpy as np
import pandas as pd
from sklearn.metrics import adjusted_rand_score, normalized_mutual_info_score

from libs.country.config import SOURCE_GROUPS, get_country_indices, get_membership_vectors, get_similarity_matrices, get_source_key
from libs.country.readme_metadata import display_label as _display_label_fn, get_config_display_info, get_metric_metadata
from libs.visuals.country import (
    _qualitative_colors_n,
    correlation_heatmap_to_inline_svg,
    heatmap_to_inline_svg,
    make_choropleth,
)

_SIMILARITY_LABEL: tuple[str, str] = (
    "Similarity matrices",
    "Pairwise country similarity/distance matrices.",
)

TOC_HTML = """
<nav class="toc">
  <h2>Contents</h2>
  <ul>
    <li><a href="#metrics-by-source">Indices by source</a></li>
    <li><a href="#bar-section">Index distribution and map</a></li>
    <li><a href="#correlation-section">Indices correlation (r)</a></li>
    <li><a href="#similarity-ari">Clusters similarity (ARI)</a></li>
    <li><a href="#similarity-nmi">Clusters similarity (NMI)</a></li>
    <li><a href="#additional-clusters">Additional clusters</a></li>
    <li><a href="#data-section">Data</a></li>
  </ul>
</nav>
"""

MODAL_HTML = """
<div id="metric-modal" aria-hidden="true">
  <div class="modal-content">
    <h3 id="modal-metric-name"></h3>
    <p id="modal-description-p"><strong>Description:</strong> <span id="modal-description"></span></p>
    <p><strong>Author:</strong> <span id="modal-author"></span></p>
    <p><strong>Source:</strong> <span id="modal-source"></span></p>
    <p id="modal-period-p"><strong>Period:</strong> <span id="modal-period"></span></p>
    <p><strong>Download date:</strong> <span id="modal-download-date"></span></p>
    <div class="modal-buttons">
      <button type="button" class="modal-close" id="modal-close">Close</button>
      <button type="button" class="modal-next" id="modal-next">Next</button>
    </div>
  </div>
</div>
"""

MODAL_JS = """
<script>
(function() {
  var modal = document.getElementById('metric-modal');
  var closeBtn = document.getElementById('modal-close');
  var nextBtn = document.getElementById('modal-next');
  var metricTitles = document.querySelectorAll('.metric-title');
  var metrics = Array.prototype.map.call(metricTitles, function(el) {
    return {
      name: el.getAttribute('data-metric-name'),
      description: el.getAttribute('data-description') || '',
      author: el.getAttribute('data-author'),
      source: el.getAttribute('data-source'),
      period: el.getAttribute('data-period'),
      downloadDate: el.getAttribute('data-download-date')
    };
  });
  var currentMetricIndex = 0;
  function showModal(metricName, description, author, source, period, downloadDate) {
    document.getElementById('modal-metric-name').textContent = metricName;
    var descEl = document.getElementById('modal-description');
    var descP = document.getElementById('modal-description-p');
    if (description) {
      descEl.textContent = description;
      descP.style.display = '';
    } else {
      descP.style.display = 'none';
    }
    document.getElementById('modal-author').textContent = author || '—';
    var sourceEl = document.getElementById('modal-source');
    var periodP = document.getElementById('modal-period-p');
    var periodSpan = document.getElementById('modal-period');
    if (source) {
      var a = document.createElement('a');
      a.href = source;
      a.target = '_blank';
      a.rel = 'noopener noreferrer';
      a.textContent = source;
      sourceEl.innerHTML = '';
      sourceEl.appendChild(a);
    } else {
      sourceEl.textContent = '—';
    }
    if (period) {
      periodSpan.textContent = period;
      periodP.style.display = '';
    } else {
      periodP.style.display = 'none';
    }
    document.getElementById('modal-download-date').textContent = downloadDate || '—';
    modal.classList.add('show');
    modal.setAttribute('aria-hidden', 'false');
  }
  function hideModal() {
    modal.classList.remove('show');
    modal.setAttribute('aria-hidden', 'true');
  }
  function showMetricByIndex(index) {
    var m = metrics[index];
    if (m) {
      currentMetricIndex = index;
      showModal(m.name, m.description, m.author, m.source, m.period, m.downloadDate);
    }
  }
  document.querySelectorAll('.metric-title').forEach(function(el, index) {
    el.addEventListener('click', function() {
      currentMetricIndex = index;
      showModal(this.getAttribute('data-metric-name'), this.getAttribute('data-description') || '',
        this.getAttribute('data-author'), this.getAttribute('data-source'),
        this.getAttribute('data-period'), this.getAttribute('data-download-date'));
    });
    el.addEventListener('keydown', function(e) {
      if (e.key === 'Enter' || e.key === ' ') { e.preventDefault(); this.click(); }
    });
  });
  nextBtn.addEventListener('click', function(e) {
    e.stopPropagation();
    var nextIndex = (currentMetricIndex + 1) % metrics.length;
    showMetricByIndex(nextIndex);
  });
  closeBtn.addEventListener('click', hideModal);
  modal.addEventListener('click', function(e) { if (e.target === modal) hideModal(); });
  document.addEventListener('keydown', function(e) { if (e.key === 'Escape') hideModal(); });
})();
</script>
"""


def _display_label(code: str, code_to_name: dict[str, str] | None = None) -> str:
    """Show index_name (index_code) for summary tables and report."""
    return _display_label_fn(code, code_to_name)


def _source_key(entry: dict) -> str:
    key = get_source_key(entry)
    return key if key in SOURCE_GROUPS else "other"


def _metrics_for_entry(entry: dict) -> list[tuple[str, str, str]]:
    """Return list of (index_code, index_name, description) for this config entry."""
    prefix = entry.get("index_code_prefix", "")
    rows = []
    if "value_columns" in entry:
        for v in entry["value_columns"]:
            code = prefix + "_" + v["code"]
            info = get_config_display_info(code)
            rows.append((code, info["index_name"], info["description"]))
    elif "xlsx_metrics" in entry:
        for m in entry["xlsx_metrics"]:
            code = prefix + "_" + m["code"]
            info = get_config_display_info(code)
            rows.append((code, info["index_name"], info["description"]))
    else:
        code = prefix + "_" + entry["code"]
        info = get_config_display_info(code)
        rows.append((code, info["index_name"], info["description"]))
    return rows


def _build_source_tables(cluster_cols: list[str]) -> list[dict]:
    clustered_index_codes = {c.replace("cluster_", "") for c in cluster_cols}
    by_key: dict[str, list] = defaultdict(list)
    for entry in get_country_indices():
        key = _source_key(entry)
        if key == "other":
            continue
        by_key[key].append(entry)
    source_tables = []
    for key in SOURCE_GROUPS:
        entries = by_key.get(key, [])
        if not entries:
            continue
        label, src_desc = SOURCE_GROUPS[key]
        metrics = []
        for entry in entries:
            for code, name, desc in _metrics_for_entry(entry):
                if code in clustered_index_codes:
                    metrics.append((name, desc))
        if metrics:
            source_tables.append({"label": label, "description": src_desc, "metrics": metrics})
    sim_metrics = [
        (e.get("name", e["code"]), e.get("description", ""))
        for e in get_similarity_matrices()
        if e.get("code") in clustered_index_codes
    ]
    if sim_metrics:
        label, src_desc = _SIMILARITY_LABEL
        source_tables.append({"label": label, "description": src_desc, "metrics": sim_metrics})
    return source_tables


def _metrics_section_html(source_tables: list[dict]) -> str:
    parts = ['<section id="metrics-by-source"><h2>Indices by source</h2>']
    for i in range(0, len(source_tables), 3):
        row = source_tables[i : i + 3]
        parts.append('<div class="metrics-tables-row">')
        for src in row:
            label_esc = html_module.escape(src["label"])
            desc_esc = html_module.escape(src["description"])
            parts.append(
                f'<div class="metrics-source-card"><h3>{label_esc}</h3><p class="metrics-source-desc">'
                f'{desc_esc}</p><table class="metrics-source-table"><thead><tr><th>Metric</th><th>Description</th></tr></thead><tbody>'
            )
            for name, desc in src["metrics"]:
                parts.append(f'<tr><td>{html_module.escape(name)}</td><td>{html_module.escape(desc)}</td></tr>')
            parts.append("</tbody></table></div>")
        parts.append("</div>")
    parts.append("</section>")
    return "".join(parts)


def _make_kept_radios_block(
    method_name: str,
    kept_by_threshold: dict[float, list[str]],
    code_to_name: dict[str, str],
) -> str:
    try:
        _thr_list = list(kept_by_threshold.keys())
        _labels = []
        _divs = []
        for th in _thr_list:
            th_safe = str(th).replace(".", "_")
            _labels.append(
                f'<label class="threshold-radio"><input type="radio" name="{method_name}_th" value="{th_safe}"> &gt;= {th}</label>'
            )
            kept = kept_by_threshold[th]
            list_items = "".join(
                f"<li>{html_module.escape(_display_label(x, code_to_name))}</li>" for x in kept
            )
            _divs.append(
                f'<div id="{method_name}_kept_{th_safe}" class="kept-list-content">'
                f'<p><strong>Metrics kept ({len(kept)}):</strong></p><ol>{list_items}</ol></div>'
            )
        _radios = (
            '<p class="threshold-radios-label">Select threshold to show metrics kept:</p><div class="threshold-radios">'
            + "".join(_labels)
            + "</div>"
        )
        _display = f'<div id="{method_name}_kept_display" class="kept-display"></div>'
        _first_safe = str(_thr_list[0]).replace(".", "_")
        _js = (
            f"<script>(function(){{ var d=document.getElementById('{method_name}_kept_display'); "
            f"var f=document.getElementById('{method_name}_kept_{_first_safe}'); if(d&&f) d.innerHTML=f.innerHTML; "
            f"document.querySelectorAll('input[name={method_name}_th]').forEach(function(r){{ "
            f"r.addEventListener('change',function(){{ var el=document.getElementById('{method_name}_kept_'+this.value); "
            f"if(d&&el) d.innerHTML=el.innerHTML; }}); }}); "
            f'var fr=document.querySelector("input[name={method_name}_th][value=\'{_first_safe}\']"); if(fr) fr.checked=true; }})();'
            "'</scr' + 'ipt>'</script>"
        )
        return _radios + '<div class="kept-display-wrap">' + _display + "".join(_divs) + "</div>" + _js
    except Exception:
        return ""


def _fmt_size(path: Path) -> str:
    if not path.exists():
        return "—"
    n = path.stat().st_size
    for u, unit in [(1e9, " GB"), (1e6, " MB"), (1e3, " KB")]:
        if n >= u:
            return f"{n / u:.1f}{unit}"
    return f"{n} B"


_BAR_SELECT_PREFIX_GROUPS: list[tuple[str, str]] = [
    ("eiu_", "EIU (via OWID)"),
    ("owid_", "Our World in Data"),
    ("datahub_", "Corruption Data Hub"),
    ("jj_", "Jeff M. Jones"),
    ("hofstede_", "Hofstede Insights"),
    ("numbeo_", "Numbeo"),
    ("wjp_rol_", "World Justice Project"),
    ("globe_", "GLOBE"),
    ("wb_hci_", "World Bank HCI+"),
    ("wb_", "World Bank"),
]


def _build_bar_metric_select(
    names: list[str],
    codes: list[str],
    select_id: str = "bar-metric-select",
    use_code_as_value: bool = False,
) -> str:
    """Return an HTML <select> for the bar-chart metric picker, grouped by source prefix."""
    groups: dict[str, list[tuple[Any, str]]] = {}
    ungrouped: list[tuple[Any, str]] = []
    for idx, (name, code) in enumerate(zip(names, codes)):
        val: Any = code if use_code_as_value else idx
        matched = False
        for prefix, label in _BAR_SELECT_PREFIX_GROUPS:
            if code.startswith(prefix):
                groups.setdefault(label, []).append((val, name))
                matched = True
                break
        if not matched:
            ungrouped.append((val, name))

    parts = [f'<select id="{html_module.escape(select_id)}">']
    first = True
    for _, label in _BAR_SELECT_PREFIX_GROUPS:
        items = groups.get(label)
        if not items:
            continue
        parts.append(f'<optgroup label="{html_module.escape(label)}">')
        for val, text in items:
            sel = " selected" if first else ""
            first = False
            parts.append(f'<option value="{html_module.escape(str(val))}"{sel}>{html_module.escape(text)}</option>')
        parts.append("</optgroup>")
    if ungrouped:
        parts.append('<optgroup label="Other">')
        for val, text in ungrouped:
            sel = " selected" if first else ""
            first = False
            parts.append(f'<option value="{html_module.escape(str(val))}"{sel}>{html_module.escape(text)}</option>')
        parts.append("</optgroup>")
    parts.append("</select>")
    return "\n".join(parts)


def _build_additional_clusters_section(
    df_cc: pd.DataFrame,
    membership_configs: list[dict],
    similarity_configs: list[dict],
) -> str:
    """Build the 'Additional clusters' section: maps for membership vectors and similarity matrices."""
    import plotly.io as pio

    additional_codes: dict[str, dict] = {}
    for cfg in membership_configs:
        col = f'cluster_{cfg["name"]}'
        if col in df_cc.columns:
            additional_codes[col] = {
                "label": cfg.get("name", col),
                "description": cfg.get("description", ""),
                "kind": "membership",
            }
    for cfg in similarity_configs:
        col = f'cluster_{cfg["code"]}'
        if col in df_cc.columns:
            additional_codes[col] = {
                "label": cfg.get("name", cfg.get("code", col)),
                "description": cfg.get("description", ""),
                "kind": "similarity",
            }

    if not additional_codes:
        return (
            '<section id="additional-clusters"><h2>Additional clusters</h2>'
            "<p>No additional cluster columns found.</p></section>"
        )

    parts = [
        '<section id="additional-clusters"><h2>Additional clusters</h2>',
        '<p class="similarity-desc">'
        "These clusters are <strong>not</strong> derived from the per-country index values above. "
        "They come from external classifications (e.g.&nbsp;World Bank income groups, GLOBE societal culture clusters) "
        "or from pairwise country similarity/distance matrices (e.g.&nbsp;Jeff M.&nbsp;Jones food-similarity and overall-similarity indices) "
        "that are clustered via agglomerative clustering."
        "</p>",
        '<div class="additional-clusters-grid">',
    ]

    for col, info in additional_codes.items():
        fig, _ = make_choropleth(df_cc, col, height=360)
        fig_html = pio.to_html(fig, full_html=False, include_plotlyjs="cdn", config={"responsive": True})
        label_esc = html_module.escape(info["label"])
        desc_esc = html_module.escape(info["description"])
        parts.append(
            f'<div class="additional-cluster-card">'
            f'<h3>{label_esc}</h3>'
            f'<p class="similarity-desc">{desc_esc}</p>'
            f'<div class="additional-cluster-map">{fig_html}</div>'
            f"</div>"
        )

    parts.append("</div></section>")
    return "\n".join(parts)


def build_country_cluster_report_context(
    modes: dict[str, dict],
    report_timestamp: str,
    author: str,
    *,
    report_path: Path | str | None = None,
    readme_path: Path | str | None = None,
    common_files: list[tuple[str, Path | str]] | None = None,
    corr_mat: pd.DataFrame | dict[str, pd.DataFrame] | None = None,
    df_corr_nonredundant: pd.DataFrame | dict[str, pd.DataFrame] | None = None,
    corr_kept_by_threshold: dict[float, list[str]] | dict[str, dict[float, list[str]]] | None = None,
    clusters_kept_by_threshold: dict[str, dict[float, list[str]]] | dict[str, dict[str, dict[float, list[str]]]] | None = None,
    df_clusters_nonredundant: pd.DataFrame | dict[str, pd.DataFrame] | None = None,
    zip_data_files: bool = False,
) -> dict[str, Any]:
    """
    Build the context dict for the country index cluster HTML report.

    Parameters
    ----------
    modes : dict[str, dict]
        Ordered dict keyed by mode name (e.g. ``"latest_year"``,
        ``"latest_full_year"``, ``"latest_available"``).  Each value is a
        dict with::

            "label"                  – display label for the radio button
            "df_countries_clustered" – DataFrame with ``cluster_*`` columns
            "df_latest"              – long-form filtered data
            "files"                  – list[(display_name, full_path)] for downloads

    common_files : list[(name, path)]
        Download files shared across modes (e.g. the parquet).
    zip_data_files : bool
        When True each download file is zipped individually.
    """
    import plotly.graph_objects as go

    report_path = Path(report_path) if report_path else Path(".")
    readme_path = Path(readme_path) if readme_path else None

    def _get(kw: Any, kind: str) -> Any:
        if isinstance(kw, dict) and kind in kw:
            return kw[kind]
        return kw

    # ── Filter to active modes (non-empty DataFrames) ─────────────────────
    _active: dict[str, dict] = {}
    for _mk, _md in modes.items():
        _cc = _md.get("df_countries_clustered")
        _dl = _md.get("df_latest")
        if _cc is not None and _dl is not None and len(_cc) > 0 and len(_dl) > 0:
            _active[_mk] = _md

    _base_key = next(iter(_active), None)
    _base_cc = _active[_base_key]["df_countries_clustered"] if _base_key else pd.DataFrame()
    _base_df = _active[_base_key]["df_latest"] if _base_key else pd.DataFrame()

    cluster_cols = [c for c in _base_cc.columns if c.startswith("cluster_")] if not _base_cc.empty else []
    code_to_name = (
        _base_df.drop_duplicates("index_code").set_index("index_code")["index_name"].to_dict()
        if not _base_df.empty and "index_code" in _base_df.columns and "index_name" in _base_df.columns
        else {}
    )

    # Source tables and metrics section
    source_tables = _build_source_tables(cluster_cols)
    metrics_section_html = _metrics_section_html(source_tables)

    # Bar plot and section
    def _build_bar_figure(
        _df_latest: pd.DataFrame,
        _df_countries_clustered: pd.DataFrame,
        _index_codes_ordered: list[str],
    ) -> tuple[go.Figure | None, list[str], list[str]]:
        """Build bar figure for one mode. Returns (fig, metric_names, metric_codes) or (None, [], [])."""
        bar_cols = ["country_id", "country_name", "country_code", "index_code", "index_value", "year"]
        if "is_country" in _df_latest.columns:
            bar_cols.append("is_country")
        _bar_df = _df_latest[[c for c in bar_cols if c in _df_latest.columns]].dropna(subset=["index_value"])
        if "is_country" in _bar_df.columns:
            _bar_df = _bar_df.query("is_country == True")
        _bar_df = _bar_df[_bar_df["index_code"].isin(_index_codes_ordered)]

        def _bar_colors_for_index(sub_slice: pd.DataFrame, index_code: str):
            cluster_col = f"cluster_{index_code}"
            if cluster_col not in _df_countries_clustered.columns:
                return None
            reset = _df_countries_clustered.reset_index()
            if "country_code" not in reset.columns:
                return None
            cluster_df = reset[["country_code", cluster_col]]
            merged = sub_slice.merge(cluster_df, on="country_code", how="left")
            col_vals = merged[cluster_col]
            col_numeric = pd.to_numeric(col_vals, errors="coerce")
            is_numeric = col_numeric.notna().all()
            if is_numeric:
                unique_ints = sorted(col_vals.dropna().unique().astype(int))
                category_order = [f"Cluster {v}" for v in unique_ints]
                cluster_cat = col_vals.apply(
                    lambda v: f"Cluster {int(v)}" if pd.notna(v) else None
                )
            else:
                cluster_cat = col_vals.astype(str)
                category_order = sorted(
                    c for c in cluster_cat.dropna().unique() if c != "nan"
                )
            if not category_order:
                return None
            n_clusters = len(category_order)
            use_extended = not is_numeric and n_clusters > 5
            color_sequence = _qualitative_colors_n(n_clusters, extended=use_extended)
            cluster_to_color = dict(zip(category_order, color_sequence))
            default_color = "#cccccc"
            return [
                cluster_to_color.get(c, default_color)
                if pd.notna(c) and str(c) != "nan"
                else default_color
                for c in cluster_cat
            ]

        bar_traces = []
        trace_index_to_metric = []
        for i, ic in enumerate(_index_codes_ordered):
            sub = _bar_df[_bar_df["index_code"] == ic].sort_values("index_value", ascending=True)
            if sub.empty:
                continue
            trace_index_to_metric.append(i)
            display_name = get_config_display_info(ic)["index_name"]
            bar_colors = _bar_colors_for_index(sub, ic)
            _year_col = sub["year"].fillna("").astype(str).replace(r"\.0$", "", regex=True)
            bar_kw: dict[str, Any] = dict(
                x=sub["index_value"].tolist(),
                y=sub["country_name"].tolist(),
                orientation="h",
                name=display_name,
                customdata=np.column_stack(
                    (sub["country_name"].astype(str), sub["index_value"].values, _year_col.values)
                ),
                hovertemplate="<b>%{customdata[0]}</b><br>Value: %{customdata[1]:.3f}<br>Year: %{customdata[2]}<extra></extra>",
                visible=(len(bar_traces) == 0),
            )
            if bar_colors is not None:
                bar_kw["marker"] = dict(color=bar_colors)
            bar_traces.append(go.Bar(**bar_kw))
        bar_metric_names: list[str] = []
        bar_metric_codes: list[str] = []
        for tr_idx in range(len(bar_traces)):
            i = trace_index_to_metric[tr_idx]
            bar_metric_names.append(get_config_display_info(_index_codes_ordered[i])["index_name"])
            bar_metric_codes.append(_index_codes_ordered[i])
        if not bar_traces:
            return None, [], []
        first_metric_name = bar_metric_names[0]
        fig_bar = go.Figure(
            data=bar_traces,
            layout=go.Layout(
                title=dict(text=first_metric_name),
                xaxis_title="Index value",
                yaxis_title="Country",
                height=max(
                    500,
                    min(
                        1200,
                        (_bar_df.groupby("index_code").size().max() * 14) if not _bar_df.empty else 500,
                    ),
                ),
                margin=dict(b=80, l=120),
                autosize=True,
            ),
        )
        return fig_bar, bar_metric_names, bar_metric_codes

    index_codes_ordered = [c.replace("cluster_", "") for c in cluster_cols]

    # ── Build bar figures for each active mode ────────────────────────────
    _mode_info: dict[str, dict] = {}
    for _mk, _md in _active.items():
        _cc = _md["df_countries_clustered"]
        _dl = _md["df_latest"]
        _cols = [c for c in _cc.columns if c.startswith("cluster_")]
        _codes = [c.replace("cluster_", "") for c in _cols]
        _fig, _names, _mcodes = _build_bar_figure(_dl, _cc, _codes)
        if _fig is None:
            continue
        _mode_info[_mk] = {
            "label": _md.get("label", _mk),
            "df_cc": _cc,
            "df_latest": _dl,
            "fig": _fig,
            "metric_names": _names,
            "metric_codes": _mcodes,
            "files": _md.get("files", []),
        }

    has_multiple_modes = len(_mode_info) >= 2

    # Unified metric list (intersection of all available modes)
    all_code_sets = [set(mi["metric_codes"]) for mi in _mode_info.values()]
    if all_code_sets:
        codes_set = set.intersection(*all_code_sets) if len(all_code_sets) > 1 else all_code_sets[0]
        reference_codes = next(iter(_mode_info.values()))["metric_codes"]
        unified_codes = [c for c in reference_codes if c in codes_set]
        unified_names = [get_config_display_info(c)["index_name"] for c in unified_codes]
    else:
        unified_codes = []
        unified_names = []

    # Build metadata JSON for each index (description, source, author, etc.)
    metadata_json = "{}"
    if unified_codes:
        import json as json_module
        _metadata: dict[str, dict[str, str]] = {}
        for ic in unified_codes:
            display_name = get_config_display_info(ic)["index_name"]
            meta = get_metric_metadata(ic, display_name, readme_path)
            _metadata[ic] = {
                "metric_name": html_module.escape(str(meta.get("metric_name", display_name))),
                "description": html_module.escape(str(meta.get("description", ""))),
                "author": html_module.escape(str(meta.get("author", ""))),
                "source": html_module.escape(str(meta.get("source", ""))),
                "period": html_module.escape(str(meta.get("period", ""))),
                "download_date": html_module.escape(str(meta.get("download_date", ""))),
            }
        metadata_json = json_module.dumps(_metadata)

    map_data_json = "{}"
    if _mode_info:
        import json as json_module
        _map_data: dict[str, dict[str, dict]] = {}
        for _mk, _mi in _mode_info.items():
            _map_data[_mk] = {}
            for ic in _mi["metric_codes"]:
                cluster_col = f"cluster_{ic}"
                if cluster_col not in _mi["df_cc"].columns:
                    continue
                f_map, _ = make_choropleth(_mi["df_cc"], cluster_col, height=500)
                _map_data[_mk][ic] = f_map.to_json()
        map_data_json = json_module.dumps(_map_data)

    data_mode_section_html = ""
    if has_multiple_modes:
        _radio_items = []
        _first = True
        for _mk, _mi in _mode_info.items():
            _checked = " checked" if _first else ""
            _radio_items.append(
                f'<label class="bar-mode-radio"><input type="radio" name="data-mode" '
                f'value="{_mk}"{_checked}> {_mi["label"]}</label>'
            )
            _first = False
        _default_mode = next(iter(_mode_info))

        data_mode_section_html = (
            '<section id="data-mode-section" class="data-mode-section">'
            '<div class="data-mode-divider"></div>'
            '<div id="data-mode-selector" class="data-mode-selector">'
            '<p class="bar-mode-label"><strong>Data mode:</strong></p>'
            '<div class="bar-mode-radios">'
            + "".join(_radio_items) +
            '</div></div>'
            '<p class="data-mode-desc">Choose how to select values per country: '
            '<strong>Latest year</strong> uses a single year for all countries, ensuring comparability. '
            '<strong>Fullest recent year</strong> picks, per metric, the year (among the k most recent) with the most country coverage. '
            '<strong>Latest available</strong> uses the most recent value for each country (years may differ across countries). '
            'This choice affects the bar chart, map, correlation, and similarity sections below.</p>'
            '<div class="data-mode-divider"></div>'
            '</section>'
        )

    # Build year labels per mode per index for display in bar chart titles
    def _compute_year_labels(df_mode: pd.DataFrame | None) -> dict[str, str]:
        """Return {index_code: year_label} from a mode-filtered DataFrame."""
        if df_mode is None or df_mode.empty or "year" not in df_mode.columns:
            return {}
        _df = df_mode.copy()
        _df["year"] = pd.to_numeric(_df["year"], errors="coerce")
        _df = _df[_df["year"].notna()]
        if _df.empty:
            return {}
        labels: dict[str, str] = {}
        for code, grp in _df.groupby("index_code"):
            ymin, ymax = int(grp["year"].min()), int(grp["year"].max())
            labels[code] = str(ymin) if ymin == ymax else f"{ymin}\u2013{ymax}"
        return labels

    import json as json_module
    _year_labels: dict[str, dict[str, str]] = {
        _mk: _compute_year_labels(_mi["df_latest"]) for _mk, _mi in _mode_info.items()
    }
    year_labels_json = json_module.dumps(_year_labels)

    def _compute_country_counts(df_mode: pd.DataFrame | None) -> dict[str, int]:
        """Return {index_code: country_count} from a mode-filtered DataFrame (countries only)."""
        if df_mode is None or df_mode.empty:
            return {}
        _df = df_mode.copy()
        if "is_country" in _df.columns:
            _df = _df[_df["is_country"] == True]
        _df = _df[_df["index_value"].notna()]
        return _df.groupby("index_code")["country_id"].nunique().to_dict()

    _country_counts: dict[str, dict[str, int]] = {
        _mk: _compute_country_counts(_mi["df_latest"]) for _mk, _mi in _mode_info.items()
    }
    country_counts_json = json_module.dumps(_country_counts)

    if _mode_info:
        select_html = _build_bar_metric_select(
            unified_names, unified_codes, select_id="bar-metric-select", use_code_as_value=True
        )
        include_plotlyjs = "cdn"
        _plotly_config = {"responsive": True}

        _plotlyjs_used = False
        def _bar_html(fig, label):
            nonlocal _plotlyjs_used
            if fig is None:
                return ""
            incl = include_plotlyjs if not _plotlyjs_used else False
            _plotlyjs_used = True
            return fig.to_html(full_html=False, include_plotlyjs=incl, config=_plotly_config)

        _default_mode = next(iter(_mode_info))

        bar_panels_html = []
        for _mk, _mi in _mode_info.items():
            display = "block" if _mk == _default_mode else "none"
            content = _bar_html(_mi["fig"], _mk)
            bar_panels_html.append(
                f'<div id="bar-panel-{_mk}" class="bar-mode-panel" style="display:{display}">{content}</div>'
            )

        parts = [
            '<section id="bar-section"><h2>Index distribution across countries</h2>',
            '<p>Select a metric from the dropdown. Hover a bar to see the full country name and value. '
            'Bars and map are colored by that metric\'s country clustering.</p>',
            select_html,
            '<div class="bar-map-row">',
            '<div class="bar-chart-cell"><div id="bar-chart-wrap" class="bar-plot-container">',
            *bar_panels_html,
            '</div></div>',
            '<div class="map-cell">'
            '<div id="choropleth-single" class="choropleth-single"></div>'
            '<div id="metric-info-box" class="metric-info-box"></div>'
            '</div>',
            '</div>',
            f'<script>window.REPORT_MAP_DATA={map_data_json};</script>',
            f'<script>window.REPORT_METADATA={metadata_json};</script>',
            f'<script>window.REPORT_YEAR_LABELS={year_labels_json};</script>',
            f'<script>window.REPORT_COUNTRY_COUNTS={country_counts_json};</script>',
        ]

        trace_map_json = __import__("json").dumps({
            _mk: {c: i for i, c in enumerate(_mi["metric_codes"])}
            for _mk, _mi in _mode_info.items()
        })

        _all_mode_keys_json = __import__("json").dumps(list(_mode_info.keys()))

        script_parts = [
            '<script>',
            f'var traceMap={trace_map_json};',
            f'var allModes={_all_mode_keys_json};',
            f'var currentMode="{_default_mode}";',
            'var currentMetric=document.getElementById("bar-metric-select")&&document.getElementById("bar-metric-select").value;',
            'function getBarDiv(){ var p=document.getElementById("bar-panel-"+currentMode); return p?p.querySelector(".plotly-graph-div"):null; }',
            'function getMapDiv(){ return document.getElementById("choropleth-single"); }',
            'function getYearLabel(code){ var yl=window.REPORT_YEAR_LABELS; if(!yl||!yl[currentMode]||!yl[currentMode][code])return ""; return yl[currentMode][code]; }',
            'function getCountryCount(code){ var cc=window.REPORT_COUNTRY_COUNTS; if(!cc||!cc[currentMode]||!cc[currentMode][code])return null; return cc[currentMode][code]; }',
            'function updateBar(){ var sel=document.getElementById("bar-metric-select"); if(!sel)return; var code=sel.options[sel.selectedIndex].value; var idx=traceMap[currentMode]&&traceMap[currentMode][code]; if(idx===undefined)idx=0; var cd=getBarDiv(); if(cd){ var n=cd.data.length; var vis=[]; for(var i=0;i<n;i++)vis.push(i===idx); Plotly.restyle(cd,{visible:vis}); var title=sel.options[sel.selectedIndex].text; var yr=getYearLabel(code); if(yr) title+=" ("+yr+")"; var nc=getCountryCount(code); if(nc!==null) title+=\'<br><span style="font-size:0.65em;font-weight:normal;color:#888">Countries: \'+nc+"</span>"; Plotly.relayout(cd,{"title.text":title}); } }',
            'var firstMap=true; function updateMap(){ var sel=document.getElementById("bar-metric-select"); if(!sel)return; var code=sel.options[sel.selectedIndex].value; var md=window.REPORT_MAP_DATA; if(!md||!md[currentMode]||!md[currentMode][code])return; var d=JSON.parse(md[currentMode][code]); var el=getMapDiv(); if(el&&d.data&&d.layout){ if(firstMap){ Plotly.newPlot(el,d.data,d.layout,{responsive:true}); firstMap=false; }else{ Plotly.react(el,d.data,d.layout); } } }',
            "function updateMetadata(){ var sel=document.getElementById('bar-metric-select'); var el=document.getElementById('metric-info-box'); if(!sel||!el)return; var code=sel.options[sel.selectedIndex].value; var md=window.REPORT_METADATA; if(!md||!md[code]){el.innerHTML='';return;} var m=md[code]; var h=''; if(m.metric_name) h+='<h4 class=\"metric-info-title\">'+m.metric_name+'</h4>'; if(m.description) h+='<p><strong>Description:</strong> '+m.description+'</p>'; h+='<p><strong>Author:</strong> '+(m.author||'\\u2014')+'</p>'; if(m.source) h+='<p><strong>Source:</strong> <a href=\"'+m.source+'\" target=\"_blank\" rel=\"noopener noreferrer\">'+m.source+'</a></p>'; else h+='<p><strong>Source:</strong> \\u2014</p>'; if(m.period) h+='<p><strong>Time range:</strong> '+m.period+'</p>'; h+='<p><strong>Download date:</strong> '+(m.download_date||'\\u2014')+'</p>'; el.innerHTML=h; }",
            'function resetThresholdRadios(){ '
            '["ari_"+currentMode,"nmi_"+currentMode,"corr_th_"+currentMode].forEach(function(prefix){ '
            'var name=prefix.indexOf("corr_")===0?prefix:prefix+"_th"; '
            'var radios=document.querySelectorAll("input[name=\'"+name+"\']"); '
            'if(!radios.length) return; '
            'radios.forEach(function(r){r.checked=false;}); '
            'radios[0].checked=true; radios[0].dispatchEvent(new Event("change")); '
            '}); }',
            'function onModeChange(){ currentMode=document.querySelector("input[name=data-mode]:checked").value; allModes.forEach(function(m){ var el=document.getElementById("bar-panel-"+m); if(el) el.style.display=m===currentMode?"block":"none"; }); updateBar(); updateMap(); updateMetadata(); ["correlation","similarity"].forEach(function(s){ allModes.forEach(function(m){ var p=document.getElementById("panel-"+s+"-"+m); if(p) p.style.display=m===currentMode?"block":"none"; }); }); resetThresholdRadios(); var cd=getBarDiv(); if(cd) Plotly.Plots.resize(cd); }',
            'function onMetricChange(){ updateBar(); updateMap(); updateMetadata(); }',
            'document.getElementById("bar-metric-select")&&document.getElementById("bar-metric-select").addEventListener("change",onMetricChange);',
            'document.querySelectorAll("input[name=data-mode]").forEach(function(r){ r.addEventListener("change",onModeChange); });',
            'document.addEventListener("DOMContentLoaded",function(){ updateBar(); updateMap(); updateMetadata(); var cd=getBarDiv(); if(cd) Plotly.Plots.resize(cd); });',
            '</script>',
        ]
        parts.append("".join(script_parts))
        parts.append("</section>")
        bar_section_html = "\n".join(parts)
    else:
        bar_section_html = (
            '<section id="bar-section"><h2>Index distribution across countries</h2>'
            '<p>No index values available. Run the notebook from the data-loading cells so that <code>df_latest</code> is in scope.</p></section>'
        )

    # Maps are now shown next to bar plot (single map updates with mode/metric)
    maps_html = ""

    def _build_sections_for_kind(kind: str, add_section_ids: bool = True, include_title: bool = True) -> tuple[str, str]:
        """Build correlation and similarity section HTML for a given mode (latest, latest_year, or latest_full_year).
        add_section_ids: when False, outer wrap provides ids (used when has_multiple_modes).
        include_title: when False, omit h2 from inner content to avoid duplicate titles."""
        df_cc = _mode_info[kind]["df_cc"]
        _cluster_cols = [c for c in df_cc.columns if c.startswith("cluster_")]
        _corr_mat = _get(corr_mat, kind)
        _df_corr_nr = _get(df_corr_nonredundant, kind)
        _corr_kept = _get(corr_kept_by_threshold, kind)
        _clusters_kept = _get(clusters_kept_by_threshold, kind)
        _df_clusters_nr = _get(df_clusters_nonredundant, kind)

        df_c = df_cc[_cluster_cols].dropna(how="any")
        n = len(_cluster_cols)
        ari_mat = np.eye(n)
        nmi_mat = np.eye(n)
        for i in range(n):
            for j in range(i + 1, n):
                ari = adjusted_rand_score(df_c.iloc[:, i], df_c.iloc[:, j])
                nmi = normalized_mutual_info_score(
                    df_c.iloc[:, i], df_c.iloc[:, j], average_method="arithmetic"
                )
                ari_mat[i, j] = ari_mat[j, i] = ari
                nmi_mat[i, j] = nmi_mat[j, i] = nmi
        short_names = [c.replace("cluster_", "") for c in _cluster_cols]
        ari_df = pd.DataFrame(ari_mat, index=short_names, columns=short_names)
        nmi_df = pd.DataFrame(nmi_mat, index=short_names, columns=short_names)
        similarity_ari_svg = heatmap_to_inline_svg(
            ari_df, "ARI", "Adjusted Rand Index (ARI) — 1 = same partition, 0 = random",
            figsize=(16, 16)
        )
        similarity_nmi_svg = heatmap_to_inline_svg(
            nmi_df, "NMI", "Normalized Mutual Information (NMI) — higher = more agreement",
            figsize=(16, 16)
        )

        if _df_clusters_nr is not None and hasattr(_df_clusters_nr, "columns") and "ARI" in _df_clusters_nr.columns and "NMI" in _df_clusters_nr.columns:
            _df_ari = _df_clusters_nr[["ARI"]].copy()
            _df_nmi = _df_clusters_nr[["NMI"]].copy()
        elif _clusters_kept and "ARI" in _clusters_kept and "NMI" in _clusters_kept:
            th_list_ari = list(_clusters_kept["ARI"].keys())
            th_list_nmi = list(_clusters_kept["NMI"].keys())
            _df_ari = pd.DataFrame(
                {"ARI": [len(_clusters_kept["ARI"][th]) for th in th_list_ari]},
                index=th_list_ari,
            )
            _df_ari.index.name = "ARI threshold"
            _df_nmi = pd.DataFrame(
                {"NMI": [len(_clusters_kept["NMI"][th]) for th in th_list_nmi]},
                index=th_list_nmi,
            )
            _df_nmi.index.name = "NMI threshold"
        else:
            from libs.country.redundancy import compute_cluster_redundancy
            _similarity_eval = {"ARI": {"df": ari_df, "threshold": 0.8}, "NMI": {"df": nmi_df, "threshold": 0.8}}
            _df_clusters_nr, _clusters_kept, _ = compute_cluster_redundancy(_similarity_eval, short_names)
            _df_ari = _df_clusters_nr[["ARI"]].copy()
            _df_nmi = _df_clusters_nr[["NMI"]].copy()

        _table_html: dict[str, str] = {"ARI": "", "NMI": ""}
        for eval_name, _df in [("ARI", _df_ari), ("NMI", _df_nmi)]:
            if _df is not None and not _df.empty:
                _df = _df.copy()
                _df.index = [f">= {th}" for th in _df.index]
                _df.index.name = f"{eval_name} threshold"
                _df.rename(columns={_df.columns[0]: "Metric groups kept"}, inplace=True)
                _df.columns.name = None
                _df.reset_index(inplace=True)
                _table_html[eval_name] = _df.to_html(classes="similarity-table", index=False, border=1)
            else:
                _table_html[eval_name] = "<p>Run the redundant-metrics cell.</p>"

        _desc_ari = "ARI measures agreement between two clusterings. ARI = 1 means identical partition; ARI ≈ 0 means random."
        _desc_nmi = "NMI measures how much knowing one metric's cluster reduces uncertainty about the other."
        _n_metrics = len(_cluster_cols)
        _intro_ari = f"Out of {_n_metrics} metrics, groups kept when removing redundant (ARI ≥ threshold)."
        _intro_nmi = f"Out of {_n_metrics} metrics, groups kept when removing redundant (NMI ≥ threshold)."
        _ari_method = f"ari_{kind}"
        _nmi_method = f"nmi_{kind}"
        if _n_metrics <= 2:
            _too_few_msg = (
                f'<p class="similarity-desc"><em>With only {_n_metrics} metric{"s" if _n_metrics != 1 else ""},'
                " threshold-based redundancy analysis is not applicable"
                " (need at least 3 metrics to identify redundant groups).</em></p>"
            )
            _table_html["ARI"] = ""
            _table_html["NMI"] = ""
            _intro_ari = ""
            _intro_nmi = ""
            _ari_kept_block = _too_few_msg
            _nmi_kept_block = _too_few_msg
        else:
            _ari_kept_block = _make_kept_radios_block(_ari_method, _clusters_kept["ARI"], code_to_name) if _clusters_kept and isinstance(_clusters_kept, dict) and "ARI" in _clusters_kept else ""
            _nmi_kept_block = _make_kept_radios_block(_nmi_method, _clusters_kept["NMI"], code_to_name) if _clusters_kept and isinstance(_clusters_kept, dict) and "NMI" in _clusters_kept else ""
        _table_title_ari = "Metric groups kept (ARI ≥ threshold)"
        _table_title_nmi = "Metric groups kept (NMI ≥ threshold)"

        _ari_id = "similarity-ari" if add_section_ids else f"similarity-ari-{kind}"
        _nmi_id = "similarity-nmi" if add_section_ids else f"similarity-nmi-{kind}"
        _sim_attrs = 'id="similarity-section" ' if add_section_ids else ""
        _sim_h2 = '<h2>Clusters similarity</h2>' if include_title else ''
        sim_html = (
            f'<section {_sim_attrs}class="similarity-panel-content">'
            f"{_sim_h2}"
            f'<h3 id="{_ari_id}">Adjusted Rand Index (ARI)</h3>'
            f'<p class="similarity-desc">{_desc_ari}</p>'
            '<div class="similarity-row">'
            f'<div class="similarity-fig">{similarity_ari_svg}</div>'
            f'<div class="similarity-table-wrap"><p><strong>{_table_title_ari}</strong></p><p class="similarity-desc">{_intro_ari}</p>{_table_html["ARI"]}{_ari_kept_block}</div>'
            "</div>"
            f'<h3 id="{_nmi_id}">Normalized Mutual Information (NMI)</h3>'
            f'<p class="similarity-desc">{_desc_nmi}</p>'
            '<div class="similarity-row">'
            f'<div class="similarity-fig">{similarity_nmi_svg}</div>'
            f'<div class="similarity-table-wrap"><p><strong>{_table_title_nmi}</strong></p><p class="similarity-desc">{_intro_nmi}</p>{_table_html["NMI"]}{_nmi_kept_block}</div>'
            "</div></section>"
        )

        corr_html = ""
        if _corr_mat is not None and _df_corr_nr is not None and _corr_kept is not None:
            corr_heatmap_svg = correlation_heatmap_to_inline_svg(_corr_mat)
            _df_corr = _df_corr_nr.copy()
            _df_corr.reset_index(inplace=True)
            _df_corr.columns.name = None
            corr_table_html = _df_corr.to_html(classes="similarity-table", index=False, border=1)
            _intro_corr = f"Out of {len(_corr_mat.columns)} indices, groups kept when |r| ≥ threshold."
            _corr_thresholds = list(_corr_kept.keys())
            _corr_radio_labels = []
            _corr_kept_divs = []
            for th in _corr_thresholds:
                th_safe = str(th).replace(".", "_")
                _corr_radio_labels.append(f'<label class="threshold-radio"><input type="radio" name="corr_th_{kind}" value="{th_safe}"> |r| &gt;= {th}</label>')
                kept = _corr_kept[th]
                list_items = "".join(f"<li>{html_module.escape(_display_label(x, code_to_name))}</li>" for x in kept)
                _corr_kept_divs.append(f'<div id="corr_kept_{kind}_{th_safe}" class="kept-list-content"><p><strong>Indices kept ({len(kept)}):</strong></p><ol>{list_items}</ol></div>')
            _corr_radios_html = '<p class="threshold-radios-label">Select threshold:</p><div class="threshold-radios">' + "".join(_corr_radio_labels) + "</div>"
            _corr_kept_divs_html = f'<div id="corr_kept_display_{kind}" class="kept-display"></div>' + "".join(_corr_kept_divs)
            _first_safe = str(_corr_thresholds[0]).replace(".", "_")
            _corr_kept_js = (
                f"<script>(function(){{ var d=document.getElementById('corr_kept_display_{kind}'); "
                f"var f=document.getElementById('corr_kept_{kind}_{_first_safe}'); if(d&&f) d.innerHTML=f.innerHTML; "
                f"document.querySelectorAll('input[name=corr_th_{kind}]').forEach(function(r){{ "
                f"r.addEventListener('change',function(){{ var el=document.getElementById('corr_kept_{kind}_'+this.value); "
                "if(d&&el) d.innerHTML=el.innerHTML; }); }); })();</script>"
            )
            _corr_h2 = '<h2>Index correlation</h2>' if include_title else ''
            corr_html = (
                '<div class="correlation-panel-content">'
                f"{_corr_h2}"
                "<p class=\"similarity-desc\">Pearson correlation between indices. Remove redundant when |r| ≥ threshold.</p>"
                '<div class="similarity-row">'
                f'<div class="similarity-fig">{corr_heatmap_svg}</div>'
                f'<div class="similarity-table-wrap"><p><strong>Index groups kept</strong></p><p class="similarity-desc">{_intro_corr}</p>{corr_table_html}{_corr_radios_html}<div class="kept-display-wrap">{_corr_kept_divs_html}</div>{_corr_kept_js}</div>'
                "</div></div>"
            )
        else:
            _corr_h2 = '<h2>Index correlation</h2>' if include_title else ''
            corr_html = f'<div class="correlation-panel-content">{_corr_h2}<p>Run the correlation cells to include this section.</p></div>'

        return corr_html, sim_html

    # Build sections for all active modes
    _active_mode_keys = list(_mode_info.keys())

    if len(_active_mode_keys) > 1:
        _default_mode_key = _active_mode_keys[0]

        corr_panels = []
        sim_panels = []
        for _mk in _active_mode_keys:
            corr_k, sim_k = _build_sections_for_kind(_mk, add_section_ids=False, include_title=False)
            display = "block" if _mk == _default_mode_key else "none"
            corr_panels.append(f'<div id="panel-correlation-{_mk}" class="mode-panel" style="display:{display}">{corr_k}</div>')
            sim_panels.append(f'<div id="panel-similarity-{_mk}" class="mode-panel" style="display:{display}">{sim_k}</div>')
        correlation_section_html = (
            '<section id="correlation-section"><h2>Index correlation</h2>'
            + "".join(corr_panels)
            + '</section>'
        )
        similarity_html = (
            '<section id="similarity-section"><h2>Clusters similarity</h2>'
            + "".join(sim_panels)
            + '</section>'
        )
    elif _active_mode_keys:
        corr_single, sim_single = _build_sections_for_kind(_active_mode_keys[0], add_section_ids=True)
        correlation_section_html = corr_single
        similarity_html = sim_single
    else:
        correlation_section_html = ""
        similarity_html = ""

    additional_clusters_html = _build_additional_clusters_section(
        _base_cc, get_membership_vectors(), get_similarity_matrices(),
    )

    # Data section
    _report_dir = Path(report_path).parent.parent.resolve()

    def _zip_files(files: list[tuple[str, Path | str]]) -> list[tuple[str, Path]]:
        zipped: list[tuple[str, Path]] = []
        for name, full_path in files:
            fp = Path(full_path)
            if fp.exists():
                zip_name = f"{name}.zip"
                zip_path = _report_dir / zip_name
                with zipfile.ZipFile(zip_path, "w", zipfile.ZIP_DEFLATED) as zf:
                    zf.write(fp, arcname=name)
                zipped.append((zip_name, zip_path))
        return zipped

    def _files_to_rows(files: list[tuple[str, Path | str]]) -> str:
        rows = []
        for name, full_path in files:
            full_path = Path(full_path)
            try:
                rel = full_path.relative_to(_report_dir)
            except ValueError:
                rel = name
            size_str = _fmt_size(full_path)
            rows.append(
                f'<tr><td><a href="{rel}">{html_module.escape(str(name))}</a></td><td>{size_str}</td>'
                f'<td><a href="{rel}" download class="download-btn">Download</a></td></tr>'
            )
        return "".join(rows)

    _data_groups: list[tuple[str, list[tuple[str, Path | str]]]] = []
    if common_files:
        _data_groups.append(("Common", list(common_files)))
    for _mk, _mi in _mode_info.items():
        _files = _mi.get("files", [])
        if _files:
            _data_groups.append((_mi["label"], list(_files)))

    if zip_data_files:
        _data_groups = [(label, _zip_files(files)) for label, files in _data_groups]
    group_parts = []
    for label, files in _data_groups:
        if not files:
            continue
        label_esc = html_module.escape(label)
        group_parts.append(
            f'<h3>{label_esc}</h3>'
            '<table class="data-files-table"><thead><tr><th>File</th><th>Size</th><th></th></tr></thead><tbody>'
            + _files_to_rows(files)
            + "</tbody></table>"
        )
    data_section_html = (
        '<section id="data-section"><h2>Data</h2>'
        + "".join(group_parts)
        + "</section>"
    )

    return {
        "title": "Country clusters by metric",
        "report_meta": f"Generated on {report_timestamp}" + (f" by {author}" if author else ""),
        "toc_html": TOC_HTML,
        "metrics_section_html": metrics_section_html,
        "data_mode_section_html": data_mode_section_html,
        "bar_section_html": bar_section_html,
        "correlation_section_html": correlation_section_html,
        "similarity_html": similarity_html,
        "additional_clusters_html": additional_clusters_html,
        "maps_html": maps_html,
        "data_section_html": data_section_html,
        "modal_html": MODAL_HTML,
        "modal_js": MODAL_JS,
    }
