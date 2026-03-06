import matplotlib.pyplot as plt
import seaborn as sns
import pandas as pd

def plot_metric_distribution(df, index_code, topk=None, hue=None, palette=None):
    dem = df[df["index_code"] == index_code].copy()
    dem = dem.sort_values("index_value", ascending=False)
    index_name = dem["index_name"].iloc[0]
    if topk is not None:
        dem = dem.head(topk)

    fig, ax = plt.subplots(figsize=(10, 8))
    if hue is not None and hue in dem.columns:
        unique_vals = dem[hue].dropna().unique()
        n = len(unique_vals)
        colors = sns.color_palette(palette or "husl", n_colors=n)
        val_to_color = dict(zip(unique_vals, colors))
        bar_colors = [val_to_color.get(v, (0.7, 0.7, 0.7)) for v in dem[hue]]
        ax.barh(dem["country_name"], dem["index_value"], color=bar_colors, alpha=0.8)
    else:
        ax.barh(dem["country_name"], dem["index_value"], color="steelblue", alpha=0.8)
    prefix = f'Top {topk} c' if topk is not None else 'C'
    ax.set_title(f"{prefix}ountries by {index_name}")
    ax.set_xlabel(index_name)
    ax.invert_yaxis()
    plt.tight_layout()
    plt.show()
    plt.close()

def plot_metric_timeseries(df, index_code, countries=None):
    # Timeseries: Democracy Index for a few countries
    dem_ts = df[df["index_code"] == index_code]
    index_name = dem_ts["index_name"].iloc[0]
    countries = ["Germany", "France", "United States", "United Kingdom", "Brazil"] if countries is None else countries
    dem_ts = dem_ts[dem_ts["country_name"].isin(countries)]
    dem_ts = dem_ts.sort_values("year")

    fig, ax = plt.subplots(figsize=(10, 5))
    for c in countries:
        sub = dem_ts[dem_ts["country_name"] == c]
        if not sub.empty:
            ax.plot(sub["year"], sub["index_value"], marker="o", label=c)
    ax.set_xlabel("Year")
    ax.set_ylabel(index_name)
    ax.set_title(f"{index_name} over time")
    ax.legend()
    ax.grid(True, alpha=0.3)
    plt.tight_layout()
    plt.show()