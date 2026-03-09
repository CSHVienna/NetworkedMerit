"""
Build context dict for the country index cluster HTML report.
Separates report logic (what to include, section content) from the template (layout).
"""

from __future__ import annotations

import html as html_module
from collections import defaultdict
from pathlib import Path
from typing import Any

import numpy as np
import pandas as pd
from sklearn.metrics import adjusted_rand_score, normalized_mutual_info_score

from libs.country.config import get_country_indices, get_similarity_matrices
from libs.country.readme_metadata import display_label as _display_label_fn, get_config_display_info, get_metric_metadata
from libs.visuals.country import (
    _qualitative_colors_n,
    correlation_heatmap_to_inline_svg,
    heatmap_to_inline_svg,
    make_choropleth,
)

SOURCE_LABELS: dict[str, tuple[str, str]] = {
    "our_world_in_data": (
        "Our World in Data",
        "Global development and democracy indices (EIU, V-Dem via OWID).",
    ),
    "corruption_data": (
        "Corruption Data Hub",
        "Press freedom and transparency indices (data.integritywatch).",
    ),
    "jeff_jones": (
        "Jeff M. Jones",
        "Country indices on conservatism and population diversity.",
    ),
    "cultural": (
        "Hofstede Insights",
        "Cultural dimensions (Power Distance, Individualism, etc.).",
    ),
    "numbeo": (
        "Numbeo",
        "User-contributed quality of life and cost-of-living indices.",
    ),
    "WJP": (
        "World Justice Project",
        "Rule of law index and factor scores.",
    ),
    "similarity": (
        "Similarity matrices",
        "Pairwise country similarity/distance matrices.",
    ),
}

TOC_HTML = """
<nav class="toc">
  <h2>Contents</h2>
  <ul>
    <li><a href="#metrics-by-source">Indices by source</a></li>
    <li><a href="#bar-section">Indices distributions</a></li>
    <li><a href="#correlation-section">Indices correlation (r)</a></li>
    <li><a href="#similarity-ari">Clusters similarity (ARI)</a></li>
    <li><a href="#similarity-nmi">Clusters similarity (NMI)</a></li>
    <li><a href="#maps-section">Clustered countries by index</a></li>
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
    path = entry.get("path", "")
    if "our_world_in_data" in path:
        return "our_world_in_data"
    if "corruption_data" in path:
        return "corruption_data"
    if "jeff_jones" in path:
        return "jeff_jones"
    if "cultural" in path:
        return "cultural"
    if "numbeo" in path:
        return "numbeo"
    if "WJP" in path:
        return "WJP"
    if "GLOBE" in path:
        return "GLOBE"
    return "other"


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
    for key in ["our_world_in_data", "corruption_data", "jeff_jones", "cultural", "numbeo", "WJP", "GLOBE"]:
        entries = by_key.get(key, [])
        if not entries:
            continue
        label, src_desc = SOURCE_LABELS.get(key, (key.replace("_", " ").title(), ""))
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
        label, src_desc = SOURCE_LABELS["similarity"]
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


def build_country_cluster_report_context(
    df_countries_clustered: pd.DataFrame,
    df_latest: pd.DataFrame,
    report_timestamp: str,
    author: str,
    *,
    report_path: Path | str | None = None,
    readme_path: Path | str | None = None,
    corr_mat: pd.DataFrame | None = None,
    df_corr_nonredundant: pd.DataFrame | None = None,
    corr_kept_by_threshold: dict[float, list[str]] | None = None,
    clusters_kept_by_threshold: dict[str, dict[float, list[str]]] | None = None,
    df_clusters_nonredundant: pd.DataFrame | None = None,
    data_files: list[tuple[str, Path | str]] | None = None,
) -> dict[str, Any]:
    """
    Build the context dict for the country index cluster HTML report.
    All HTML sections are built here; the template only does variable substitution.
    """
    import plotly.graph_objects as go

    report_path = Path(report_path) if report_path else Path(".")
    readme_path = Path(readme_path) if readme_path else None
    cluster_cols = [c for c in df_countries_clustered.columns if c.startswith("cluster_")]
    code_to_name = (
        df_latest.drop_duplicates("index_code").set_index("index_code")["index_name"].to_dict()
        if "index_code" in df_latest.columns and "index_name" in df_latest.columns
        else {}
    )

    # Source tables and metrics section
    source_tables = _build_source_tables(cluster_cols)
    metrics_section_html = _metrics_section_html(source_tables)

    # Bar plot and section
    index_codes_ordered = [c.replace("cluster_", "") for c in cluster_cols]
    bar_cols = ["country_id", "country_name", "country_code", "index_code", "index_value"]
    if "is_country" in df_latest.columns:
        bar_cols.append("is_country")
    bar_df = df_latest[[c for c in bar_cols if c in df_latest.columns]].dropna(subset=["index_value"])
    if "is_country" in bar_df.columns:
        bar_df = bar_df.query("is_country == True")
    bar_df = bar_df[bar_df["index_code"].isin(index_codes_ordered)]

    def _bar_colors_for_index(sub_slice: pd.DataFrame, index_code: str):
        """Return list of colors for each bar using this index's clustering (same logic as choropleths)."""
        cluster_col = f"cluster_{index_code}"
        if cluster_col not in df_countries_clustered.columns:
            return None
        reset = df_countries_clustered.reset_index()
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
    for i, ic in enumerate(index_codes_ordered):
        sub = bar_df[bar_df["index_code"] == ic].sort_values("index_value", ascending=True)
        if sub.empty:
            continue
        trace_index_to_metric.append(i)
        display_name = get_config_display_info(ic)["index_name"]
        bar_colors = _bar_colors_for_index(sub, ic)
        bar_kw: dict[str, Any] = dict(
            x=sub["index_value"].tolist(),
            y=sub["country_name"].tolist(),
            orientation="h",
            name=display_name,
            customdata=np.column_stack(
                (sub["country_name"].astype(str), sub["index_value"].values)
            ),
            hovertemplate="<b>%{customdata[0]}</b><br>Value: %{customdata[1]:.3f}<extra></extra>",
            visible=(len(bar_traces) == 0),
        )
        if bar_colors is not None:
            bar_kw["marker"] = dict(color=bar_colors)
        bar_traces.append(go.Bar(**bar_kw))
    n_bar_traces = len(bar_traces)
    bar_dropdown_buttons = []
    for tr_idx in range(n_bar_traces):
        i = trace_index_to_metric[tr_idx]
        display_name = get_config_display_info(index_codes_ordered[i])["index_name"]
        bar_dropdown_buttons.append(
            dict(
                label=display_name,
                method="update",
                args=[
                    {"visible": [j == tr_idx for j in range(n_bar_traces)]},
                    {"title.text": display_name},
                ],
            )
        )
    first_metric_name = (
        get_config_display_info(index_codes_ordered[trace_index_to_metric[0]])["index_name"]
        if bar_traces
        else "Index value by country"
    )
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
                    (bar_df.groupby("index_code").size().max() * 14) if not bar_df.empty else 500,
                ),
            ),
            margin=dict(b=80, l=120),
            updatemenus=[
                dict(
                    type="dropdown",
                    direction="down",
                    active=0,
                    x=0.0,
                    y=1.12,
                    xanchor="left",
                    yanchor="top",
                    buttons=bar_dropdown_buttons,
                )
            ],
        ),
    )
    has_bar_plot = bool(bar_traces)
    if has_bar_plot:
        bar_section_html = (
            '<section id="bar-section"><h2>Index distribution across countries</h2>'
            '<p>Select a metric from the dropdown. Hover a bar to see the full country name and value. '
            'Bars are colored by that metric\'s country clustering (same clusters as in the maps below).</p>'
            f'<div class="bar-plot-container">{fig_bar.to_html(full_html=False, include_plotlyjs="cdn")}</div></section>'
        )
    else:
        bar_section_html = (
            '<section id="bar-section"><h2>Index distribution across countries</h2>'
            '<p>No index values available. Run the notebook from the data-loading cells so that <code>df_latest</code> is in scope.</p></section>'
        )

    # Choropleth maps
    html_parts = []
    for i, cluster_col in enumerate(cluster_cols):
        f, metric_display_name = make_choropleth(df_countries_clustered, cluster_col)
        frag = f.to_html(
            full_html=False,
            include_plotlyjs="cdn" if (i == 0 and not has_bar_plot) else False,
        )
        index_code = cluster_col.replace("cluster_", "")
        meta = get_metric_metadata(index_code, metric_display_name, readme_path)
        m_name = html_module.escape(meta["metric_name"])
        author_esc = html_module.escape(meta["author"])
        source = html_module.escape(meta["source"])
        period = html_module.escape(meta["period"])
        download = html_module.escape(meta["download_date"])
        desc = html_module.escape(meta.get("description", ""))
        html_parts.append(
            '<div class="grid-item">'
            f'<div class="metric-title" data-metric-name="{m_name}" data-description="{desc}" data-author="{author_esc}" '
            f'data-source="{source}" data-period="{period}" data-download-date="{download}" '
            f'role="button" tabindex="0" title="Click for metric info">{m_name}</div>'
            f"{frag}"
            "</div>"
        )
    maps_html = (
        '<section id="maps-section"><h2>Clustered countries by metric</h2>'
        f'<div id="choropleth-maps" class="grid">{"".join(html_parts)}</div></section>'
    )

    # ARI / NMI matrices and similarity section
    df_c = df_countries_clustered[cluster_cols].dropna(how="any")
    n = len(cluster_cols)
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
    short_names = [c.replace("cluster_", "") for c in cluster_cols]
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

    # Threshold tables for ARI/NMI: use provided data or compute from ari_df/nmi_df so tables are never empty
    if df_clusters_nonredundant is not None and "ARI" in df_clusters_nonredundant.columns and "NMI" in df_clusters_nonredundant.columns:
        _df_ari = df_clusters_nonredundant[["ARI"]].copy()
        _df_nmi = df_clusters_nonredundant[["NMI"]].copy()
    elif clusters_kept_by_threshold and "ARI" in clusters_kept_by_threshold and "NMI" in clusters_kept_by_threshold:
        th_list_ari = list(clusters_kept_by_threshold["ARI"].keys())
        th_list_nmi = list(clusters_kept_by_threshold["NMI"].keys())
        _df_ari = pd.DataFrame(
            {"ARI": [len(clusters_kept_by_threshold["ARI"][th]) for th in th_list_ari]},
            index=th_list_ari,
        )
        _df_ari.index.name = "ARI threshold"
        _df_nmi = pd.DataFrame(
            {"NMI": [len(clusters_kept_by_threshold["NMI"][th]) for th in th_list_nmi]},
            index=th_list_nmi,
        )
        _df_nmi.index.name = "NMI threshold"
    else:
        # Compute from ari_df/nmi_df so the report always has tables
        from libs.country.redundancy import compute_cluster_redundancy
        _similarity_eval = {
            "ARI": {"df": ari_df, "threshold": 0.8},
            "NMI": {"df": nmi_df, "threshold": 0.8},
        }
        _df_clusters_nonredundant, clusters_kept_by_threshold, _ = compute_cluster_redundancy(
            _similarity_eval, short_names
        )
        _df_ari = _df_clusters_nonredundant[["ARI"]].copy()
        _df_nmi = _df_clusters_nonredundant[["NMI"]].copy()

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
            _table_html[eval_name] = "<p>Run the redundant-metrics cell to see the threshold table.</p>"

    _desc_ari = (
        "ARI measures agreement between two clusterings (i.e., to what extent they are producing the exact same groups of countries). "
        "ARI = 1 means the two metrics partition countries identically; ARI ≈ 0 means no more agreement than random. "
        "High ARI for a pair suggests one metric may be redundant."
    )
    _desc_nmi = (
        "NMI measures how much knowing one metric's cluster reduces uncertainty about the other. "
        "Higher NMI means more consistent (e.g., similar) grouping across the two metrics; low NMI means largely independent partitions. "
        "High NMI for a pair suggests redundancy."
    )
    _n_metrics = len(cluster_cols)
    _intro_ari = (
        f"Out of {_n_metrics} metrics, the table below shows how many distinct metric groups remain when we "
        "remove 'redundant' metrics with ARI ≥ threshold (higher threshold → fewer groups removed or more metrics kept)."
    )
    _intro_nmi = (
        f"Out of {_n_metrics} metrics, the table below shows how many distinct metric groups remain when we "
        "remove 'redundant' metrics with NMI ≥ threshold (higher threshold → fewer groups removed or more metrics kept)."
    )
    _table_title_ari = "Metric groups kept (removed redundant clusters when ARI ≥ threshold)"
    _table_title_nmi = "Metric groups kept (removed redundant clusters when NMI ≥ threshold)"

    _ari_kept_block = ""
    _nmi_kept_block = ""
    if clusters_kept_by_threshold:
        if "ARI" in clusters_kept_by_threshold:
            _ari_kept_block = _make_kept_radios_block(
                "ari", clusters_kept_by_threshold["ARI"], code_to_name
            )
        if "NMI" in clusters_kept_by_threshold:
            _nmi_kept_block = _make_kept_radios_block(
                "nmi", clusters_kept_by_threshold["NMI"], code_to_name
            )

    similarity_html = (
        '<section id="similarity-section">'
        "<h2>Clusters similarity</h2>"
        "<p class=\"similarity-desc\">For each index we clustered countries (same number of clusters per index (5), using that index's values or a distance matrix). The heatmaps and tables below compare these clusterings across indices: ARI and NMI measure how often two indices put the same countries in the same group. Clustered countries are shown on the maps at the bottom of this report.</p>"
        '<h3 id="similarity-ari">Adjusted Rand Index (ARI)</h3>'
        f'<p class="similarity-desc">{_desc_ari}</p>'
        '<div class="similarity-row">'
        f'<div class="similarity-fig">{similarity_ari_svg}</div>'
        f'<div class="similarity-table-wrap"><p><strong>{_table_title_ari}</strong></p><p class="similarity-desc">{_intro_ari}</p>{_table_html["ARI"]}{_ari_kept_block}</div>'
        "</div>"
        '<h3 id="similarity-nmi">Normalized Mutual Information (NMI)</h3>'
        f'<p class="similarity-desc">{_desc_nmi}</p>'
        '<div class="similarity-row">'
        f'<div class="similarity-fig">{similarity_nmi_svg}</div>'
        f'<div class="similarity-table-wrap"><p><strong>{_table_title_nmi}</strong></p><p class="similarity-desc">{_intro_nmi}</p>{_table_html["NMI"]}{_nmi_kept_block}</div>'
        "</div>"
        "</section>"
    )

    # Correlation section
    if (
        corr_mat is not None
        and df_corr_nonredundant is not None
        and corr_kept_by_threshold is not None
    ):
        correlation_heatmap_svg = correlation_heatmap_to_inline_svg(corr_mat)
        _df_corr = df_corr_nonredundant.copy()
        _df_corr.reset_index(inplace=True)
        _df_corr.columns.name = None
        correlation_table_html = _df_corr.to_html(
            classes="similarity-table", index=False, border=1
        )
        _intro_corr = (
            f"Out of {len(corr_mat.columns)} indices, the table shows how many distinct index groups remain "
            "when we remove redundant indices with |r| ≥ threshold (pairwise complete observations)."
        )
        _table_title_corr = "Index groups kept (remove redundant when |r| ≥ threshold)"
        _corr_thresholds = list(corr_kept_by_threshold.keys())
        _corr_radio_labels = []
        _corr_kept_divs = []
        for th in _corr_thresholds:
            th_safe = str(th).replace(".", "_")
            _corr_radio_labels.append(
                f'<label class="threshold-radio"><input type="radio" name="corr_th" value="{th_safe}"> |r| &gt;= {th}</label>'
            )
            kept = corr_kept_by_threshold[th]
            list_items = "".join(
                f"<li>{html_module.escape(_display_label(x, code_to_name))}</li>" for x in kept
            )
            _corr_kept_divs.append(
                f'<div id="corr_kept_{th_safe}" class="kept-list-content">'
                f'<p><strong>Indices kept ({len(kept)}):</strong></p><ol>{list_items}</ol></div>'
            )
        _corr_radios_html = (
            '<p class="threshold-radios-label">Select threshold to show indices kept:</p><div class="threshold-radios">'
            + "".join(_corr_radio_labels)
            + "</div>"
        )
        _corr_kept_divs_html = (
            '<div id="corr_kept_display" class="kept-display"></div>' + "".join(_corr_kept_divs)
        )
        _first_safe = str(_corr_thresholds[0]).replace(".", "_")
        _corr_kept_js = (
            "<script>(function(){ var d=document.getElementById('corr_kept_display'); "
            f"var f=document.getElementById('corr_kept_{_first_safe}'); if(d&&f) d.innerHTML=f.innerHTML; "
            "document.querySelectorAll('input[name=corr_th]').forEach(function(r){ "
            "r.addEventListener('change',function(){ var el=document.getElementById('corr_kept_'+this.value); "
            "if(d&&el) d.innerHTML=el.innerHTML; }); }); "
            f'var fr=document.querySelector("input[name=corr_th][value=\'{_first_safe}\']"); if(fr) fr.checked=true; '
            '})();</script>'
        )
        correlation_section_html = (
            '<section id="correlation-section">'
            "<h2>Index correlation</h2>"
            "<p class=\"similarity-desc\">Pearson correlation between indices (pairwise complete). Remove redundant indices when |r| ≥ threshold (i.e. abs(r) ≥ threshold; r in [-1, 1]). High |r| suggests redundancy.</p>"
            '<div class="similarity-row">'
            f'<div class="similarity-fig">{correlation_heatmap_svg}</div>'
            f'<div class="similarity-table-wrap"><p><strong>{_table_title_corr}</strong></p><p class="similarity-desc">{_intro_corr}</p>{correlation_table_html}{_corr_radios_html}<div class="kept-display-wrap">{_corr_kept_divs_html}</div>{_corr_kept_js}</div>'
            "</div>"
            "</section>"
        )
    else:
        correlation_section_html = (
            '<section id="correlation-section"><h2>Index correlation</h2>'
            "<p>Run the correlation cells (after <code>df_latest_pivoted</code>) to include this section.</p>"
            "</section>"
        )

    # Data section
    _report_dir = Path(report_path).parent.resolve()
    if data_files is None:
        data_files = []
    _data_rows = []
    for name, full_path in data_files:
        full_path = Path(full_path)
        try:
            rel = full_path.relative_to(_report_dir)
        except ValueError:
            rel = name
        size_str = _fmt_size(full_path)
        _data_rows.append(
            f'<tr><td><a href="{rel}">{name}</a></td><td>{size_str}</td>'
            f'<td><a href="{rel}" download class="download-btn">Download</a></td></tr>'
        )
    data_section_html = (
        '<section id="data-section"><h2>Data</h2>'
        '<table class="data-files-table"><thead><tr><th>File</th><th>Size</th><th></th></tr></thead><tbody>'
        + "".join(_data_rows)
        + "</tbody></table></section>"
    )

    return {
        "title": "Country clusters by metric",
        "report_meta": f"Generated on {report_timestamp} by {author}",
        "toc_html": TOC_HTML,
        "metrics_section_html": metrics_section_html,
        "bar_section_html": bar_section_html,
        "correlation_section_html": correlation_section_html,
        "similarity_html": similarity_html,
        "maps_html": maps_html,
        "data_section_html": data_section_html,
        "modal_html": MODAL_HTML,
        "modal_js": MODAL_JS,
    }
