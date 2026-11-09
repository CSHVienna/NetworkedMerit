import matplotlib.pyplot as plt
import matplotlib.transforms as transforms
from matplotlib.colors import to_rgb
from matplotlib.lines import Line2D


GROUP_COLORS = {
    "Relational signals": "#1f6db5",
    "In-group signals": "#e41e32",
    "Achievement signals": "#169b3a",
}

ORDERED_DOMAINS = [
    "Relational signals",
    "In-group signals",
    "Achievement signals",
]

# Keys must match the "signal" values in the data (the CSV).
ORDERED_SIGNALS = {
    "Relational signals": [
        "Broker advantages",
        "Chaperone effects",
        "Guilt by association",
    ],
    "In-group signals": [
        "Gender homophily",
        "Location homophily",
    ],
    "Achievement signals": [
        "Institutional prestige",
        "Seniority",
        "Cumulative advantage",
    ],
}

# Display names for signals (data key -> label). Anything not listed here
# falls back to the data key itself.
SIGNAL_LABELS = {
    "Broker advantages": "Broker advantage",
    "Chaperone effects": "Chaperone effect",
    "Guilt by association": "Guilt-by-association",
    "Cumulative advantage": "Rich-get-richer",
}


def _normalize(df):
    """Accept either the internal wide format (domain/signal/level/ame/ci_low/
    ci_high) or the fig2.csv format (label_text/AME/lower/upper/is_header/y_id)
    and return a dataframe with the internal columns.

    fig2.csv has no domain column and interleaves signal-group headers
    (is_header==TRUE) with their levels, ordered top-to-bottom by y_id. We
    forward-fill the signal from each header row and derive the domain from the
    ORDERED_SIGNALS map.
    """
    if "is_header" not in df.columns:
        return df

    signal_to_domain = {
        signal: domain
        for domain, signals in ORDERED_SIGNALS.items()
        for signal in signals
    }

    df = df.sort_values("y_id", ascending=False)

    def _is_true(v):
        return v is True or str(v).strip().upper() == "TRUE"

    rows = []
    current_signal = None
    for _, r in df.iterrows():
        if _is_true(r["is_header"]):
            current_signal = r["label_text"]
            continue
        rows.append(
            {
                "domain": signal_to_domain.get(current_signal),
                "signal": current_signal,
                "level": r["label_text"],
                "ame": r["AME"],
                "ci_low": r["lower"],
                "ci_high": r["upper"],
            }
        )

    import pandas as pd

    return pd.DataFrame(rows)


def _tint(color, alpha):
    """Blend a color toward white to get a very light tint."""
    r, g, b = to_rgb(color)
    return (
        r + (1.0 - r) * (1.0 - alpha),
        g + (1.0 - g) * (1.0 - alpha),
        b + (1.0 - b) * (1.0 - alpha),
    )


def plot_ame_forest(
    df,
    figsize=(9, 10),
    xlim=(-0.32, 0.32),
    save_path=None,
    group_label_align="center",
    group_legend=False,
):
    """group_label_align: "center" or "top" vertical placement of group names.
    group_legend: if True, hide the left group-name column and show the groups
    as a 3-column legend on top instead."""
    df = _normalize(df)

    fig, ax = plt.subplots(figsize=figsize)

    rows = []
    group_headers = []
    subgroup_headers = []

    y = 0

    for domain in ORDERED_DOMAINS:
        group_start = y
        first_row_y = None
        last_row_y = None
        stripe = 0  # zebra index, reset per group

        for signal in ORDERED_SIGNALS[domain]:
            subgroup_headers.append((y, domain, signal))
            y += 0.9

            sub = df[(df["domain"] == domain) & (df["signal"] == signal)]

            for _, r in sub.iterrows():
                rows.append((y, r, stripe))
                stripe += 1
                if first_row_y is None:
                    first_row_y = y
                last_row_y = y
                y += 1.0

            y += 0.45

        # Vertical anchor for the group label: centred over the rows, or
        # aligned to the first (top) row.
        if first_row_y is None:
            label_y = group_start
        elif group_label_align == "top":
            label_y = first_row_y
        else:
            label_y = (first_row_y + last_row_y) / 2.0
        group_headers.append((label_y, domain))

        y += 1.25

    # --- zebra striping: alternating light group-colour / white rows -------
    for yy, r, stripe in rows:
        if stripe % 2 == 0:
            band = _tint(GROUP_COLORS[r["domain"]], 0.05)
            ax.axhspan(
                yy - 0.5,
                yy + 0.5,
                color=band,
                zorder=0,
                linewidth=0,
            )

    yticks = []
    ylabels = []

    for yy, r, _ in rows:
        color = GROUP_COLORS[r["domain"]]
        ame = r["ame"]

        ax.errorbar(
            ame,
            yy,
            xerr=[[ame - r["ci_low"]], [r["ci_high"] - ame]],
            fmt="o",
            color=color,
            ecolor=color,
            markersize=6,
            elinewidth=1.8,
            capsize=3,
            zorder=3,
        )

        yticks.append(yy)
        ylabels.append(r["level"])

    # subtle zero reference line
    ax.axvline(0, color="0.55", linewidth=0.9, zorder=1)

    ax.set_yticks(yticks)
    ax.set_yticklabels(ylabels, fontsize=10.5, ha="right")

    label_transform = transforms.blended_transform_factory(
        ax.transAxes,
        ax.transData,
    )

    # Group names: either a left column, or a 3-column legend on top.
    if group_legend:
        handles = [
            Line2D(
                [0], [0],
                marker="o",
                linestyle="none",
                color=GROUP_COLORS[domain],
                markersize=8,
                label=domain,
            )
            for domain in ORDERED_DOMAINS
        ]
        legend = ax.legend(
            handles=handles,
            ncol=3,
            loc="lower center",
            bbox_to_anchor=(0.5, 1.0),
            frameon=False,
            handletextpad=0.4,
            columnspacing=1.6,
            fontsize=12,
        )
        for text, domain in zip(legend.get_texts(), ORDERED_DOMAINS):
            text.set_color(GROUP_COLORS[domain])
            text.set_fontweight("bold")
    else:
        # Column 1 (far left): group name, multi-line, right aligned, centred
        # over the group and clear of the level labels.
        for yy, domain in group_headers:
            ax.text(
                -0.55,
                yy,
                domain.replace(" ", "\n"),
                transform=label_transform,
                color=GROUP_COLORS[domain],
                fontsize=13,
                fontweight="bold",
                ha="right",
                va="center",
                linespacing=1.1,
                clip_on=False,
            )

    # Signal name: bold sub-header, right aligned flush above its levels.
    for yy, domain, signal in subgroup_headers:
        ax.text(
            -0.01,
            yy,
            SIGNAL_LABELS.get(signal, signal),
            transform=label_transform,
            color=GROUP_COLORS[domain],
            fontsize=10.5,
            fontweight="bold",
            ha="right",
            va="center",
            clip_on=False,
        )

    ax.set_xlim(*xlim)
    ax.set_xlabel("AME: change in probability of selection", fontsize=12.5)
    ax.invert_yaxis()

    for spine in ["top", "right", "left"]:
        ax.spines[spine].set_visible(False)

    ax.spines["bottom"].set_alpha(0.45)
    ax.tick_params(axis="y", length=0)
    ax.tick_params(axis="x", labelsize=10.5)

    # Without the left group column the labels need less room; leave space
    # on top for the legend.
    left = 0.34 if group_legend else 0.52
    top = 0.94 if group_legend else 0.98
    fig.subplots_adjust(left=left, right=0.98, bottom=0.08, top=top)

    if save_path:
        fig.savefig(save_path, dpi=300, bbox_inches="tight")

    return fig, ax
