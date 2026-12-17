"""
Where does the funding go? The organisations on each sector's projects, the
best funded among them, and a map of funding across the UK.

UKRI does not record how a project's funding is split between partners, so
each partner is credited with the full amount. The figures show relative
concentration, not what each organisation was paid.
"""

from __future__ import annotations

import json
from pathlib import Path

import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
from common import (
    BAR_EDGE_COLOR,
    DATA_DIR,
    FIGURE_DIR,
    SECTORS,
    SECTOR_COLOR,
    TABLE_DIR,
    load_organisations,
    load_projects,
)


def build_organisation_funding(organisations: pd.DataFrame,
                               projects: pd.DataFrame, label: str) -> pd.DataFrame:
    """Total funding per organisation with a known location."""
    mapped = organisations[organisations.lat.notna()].merge(
        projects[["project_id", "value_gbp"]], on="project_id", how="left")
    grouped = mapped.groupby(
        ["organisation_id", "organisation", "lat", "lon"], as_index=False
    ).agg(
        # min_count=1 so an organisation with no recorded value stays blank.
        total_funding_gbp=("value_gbp", lambda s: s.sum(min_count=1)),
        n_projects=("project_id", "nunique"),
    )
    grouped["Sector"] = label
    return grouped.rename(columns={"organisation": "Organisation"})


EARTH_RADIUS_M = 6_371_000
# Centre of the projection, close to the middle of the UK.
ORIGIN_LON, ORIGIN_LAT = -2.0, 54.0


def project_to_metres(lon, lat) -> tuple[np.ndarray, np.ndarray]:
    """Transverse Mercator projection, so the UK keeps its familiar shape."""
    lon = np.radians(np.asarray(lon, dtype=float) - ORIGIN_LON)
    lat = np.radians(np.asarray(lat, dtype=float))
    x = EARTH_RADIUS_M * np.arctanh(np.cos(lat) * np.sin(lon))
    y = EARTH_RADIUS_M * (np.arctan2(np.tan(lat), np.cos(lon))
                          - np.radians(ORIGIN_LAT))
    return x, y


# Circle area is proportional to funding, so £10M looks ten times £1M.
MARKER_AREA_PER_MILLION = 75
MARKER_MIN_AREA = 8
UNKNOWN_MARKER_AREA = 16


def marker_area(value):
    return np.maximum(np.asarray(value) / 1e6 * MARKER_AREA_PER_MILLION,
                      MARKER_MIN_AREA)


def _cluster_by_distance(x: np.ndarray, y: np.ndarray, radius_m: float) -> list[list[int]]:
    """Group point indices into clusters by pairwise distance, union-find over
    any pair within radius_m."""
    n = len(x)
    parent = list(range(n))

    def find(i):
        while parent[i] != i:
            parent[i] = parent[parent[i]]
            i = parent[i]
        return i

    def union(i, j):
        ri, rj = find(i), find(j)
        if ri != rj:
            parent[ri] = rj

    for i in range(n):
        dist = np.hypot(x - x[i], y - y[i])
        for j in np.where(dist <= radius_m)[0]:
            if j != i:
                union(i, int(j))

    clusters: dict[int, list[int]] = {}
    for i in range(n):
        clusters.setdefault(find(i), []).append(i)
    return list(clusters.values())


def _jitter_overlapping_points(df: pd.DataFrame, cluster_radius_m: float = 8_000,
                               jitter_radius_m: float = 10_000) -> pd.DataFrame:
    """Spread institutions within cluster_radius_m of each other evenly around
    a small circle, so overlapping circles do not read as a colour-intensity
    encoding. Deterministic, sorted by Organisation before clustering."""
    df = df.sort_values("Organisation").reset_index(drop=True)
    x, y = df.x.to_numpy(), df.y.to_numpy()
    jx, jy = x.copy(), y.copy()
    for members in _cluster_by_distance(x, y, cluster_radius_m):
        n = len(members)
        if n == 1:
            continue
        cx, cy = x[members].mean(), y[members].mean()
        for i, row_idx in enumerate(members):
            angle = 2 * np.pi * i / n
            jx[row_idx] = cx + jitter_radius_m * np.cos(angle)
            jy[row_idx] = cy + jitter_radius_m * np.sin(angle)
    df["x"], df["y"] = jx, jy
    return df


# Label positions relative to the circle centre, in points, tuned by eye.
LABEL_OFFSET = {
    "University of Southampton": (-30, -62),
    "University of Manchester": (-34, 22),
    "University of Ulster": (-6, 24),
    "University of Warwick": (30, 26),
}
DEFAULT_LABEL_OFFSET = (26, 14)


def _draw_uk(ax) -> None:
    with open(DATA_DIR / "uk_boundary.geojson", encoding="utf-8") as f:
        geometry = json.load(f)["features"][0]["geometry"]
    for polygon in geometry["coordinates"]:
        lon, lat = np.array(polygon[0]).T
        x, y = project_to_metres(lon, lat)
        ax.fill(x, y, facecolor="#f0ece4", edgecolor=BAR_EDGE_COLOR,
                linewidth=0.6, zorder=1)


def _draw_size_legend(ax) -> None:
    x, y = -395_000, 690_000
    ax.text(x - 25_000, y + 50_000, "Total funding", fontsize=13,
            fontweight="bold", color=BAR_EDGE_COLOR)
    for i, (millions, text) in enumerate(((0.5, "£0.5M"), (5, "£5M"), (12, "£12M"))):
        ax.scatter(x, y - i * 55_000, s=marker_area(millions * 1e6),
                   color="#999999", alpha=0.65, edgecolor=BAR_EDGE_COLOR,
                   linewidth=0.5, zorder=3)
        ax.text(x + 45_000, y - i * 55_000, text, fontsize=12, va="center",
                color=BAR_EDGE_COLOR)
    ax.scatter(x, y - 165_000, s=UNKNOWN_MARKER_AREA, facecolor="none",
               edgecolor="#6b6b6b", linewidth=1.2, zorder=3)
    ax.text(x + 45_000, y - 165_000, "Not recorded", fontsize=12, va="center",
            color=BAR_EDGE_COLOR)


def _draw_scalebar(ax, length_km: int = 100) -> None:
    x, y = 60_000, -480_000
    ax.plot([x, x + length_km * 1000], [y, y], color=BAR_EDGE_COLOR, linewidth=1.5)
    ax.text(x + length_km * 500, y + 9_000, f"{length_km} km", ha="center",
            fontsize=11, color=BAR_EDGE_COLOR)


def figure_funding_map(funding_by_sector: dict, out_path: Path) -> None:
    """One panel per sector, with a circle at each organisation's location."""
    fig, axes = plt.subplots(1, 2, figsize=(14, 11))
    for ax, (label, color) in zip(axes, SECTOR_COLOR.items()):
        _draw_uk(ax)
        df = funding_by_sector[label].copy()
        df["x"], df["y"] = project_to_metres(df.lon, df.lat)
        df = _jitter_overlapping_points(df)

        # Largest first, so smaller circles are drawn on top.
        known = df[df.total_funding_gbp.notna()].sort_values(
            "total_funding_gbp", ascending=False)
        unknown = df[df.total_funding_gbp.isna()]
        ax.scatter(known.x, known.y, s=marker_area(known.total_funding_gbp),
                   color=color, alpha=0.65, edgecolor=BAR_EDGE_COLOR,
                   linewidth=0.6, zorder=3)
        ax.scatter(unknown.x, unknown.y, s=UNKNOWN_MARKER_AREA,
                   facecolor="none", edgecolor="#6b6b6b", linewidth=1.2, zorder=3)

        for row in known.head(3).itertuples():
            dx, dy = LABEL_OFFSET.get(row.Organisation, DEFAULT_LABEL_OFFSET)
            ax.annotate(
                f"{row.Organisation}\n£{row.total_funding_gbp / 1e6:.1f}M",
                xy=(row.x, row.y), xytext=(dx, dy), textcoords="offset points",
                fontsize=11, color=BAR_EDGE_COLOR, va="center",
                ha="left" if dx >= 0 else "right", zorder=5,
                bbox=dict(boxstyle="round,pad=0.15", facecolor="white",
                          edgecolor="none", alpha=0.8),
                arrowprops=dict(arrowstyle="-", color=BAR_EDGE_COLOR, linewidth=0.6))

        ax.set_aspect("equal")
        ax.set_xlim(-470_000, 330_000)
        ax.set_ylim(-500_000, 790_000)
        ax.set_axis_off()
        ax.set_title(label, fontsize=16)
        _draw_scalebar(ax)
    _draw_size_legend(axes[0])
    fig.suptitle("Where circular economy research funding goes", fontsize=19, y=1.02)
    fig.tight_layout()
    fig.savefig(out_path, dpi=200, bbox_inches="tight")
    plt.close(fig)


def build_table_top_funded_organisations(funding_by_sector: dict,
                                         top_n: int = 15) -> pd.DataFrame:
    """Top institutions by total funding per sector, with the same
    coverage and attribution caveats as the map."""
    rows = []
    for label, df in funding_by_sector.items():
        ranked = df.sort_values("total_funding_gbp", ascending=False).head(top_n)
        for rank, row in enumerate(ranked.itertuples(), start=1):
            rows.append({
                "Sector": label, "Rank": rank, "Organisation": row.Organisation,
                "Total Funding (£)": round(row.total_funding_gbp),
                "N Projects": row.n_projects,
            })
    return pd.DataFrame(rows)


def main() -> None:
    FIGURE_DIR.mkdir(parents=True, exist_ok=True)
    TABLE_DIR.mkdir(parents=True, exist_ok=True)

    funding_by_sector = {}
    for key, label in SECTORS.items():
        organisations = load_organisations(key)
        funding_by_sector[label] = build_organisation_funding(
            organisations, load_projects(key), label)
        n_projects = organisations.project_id.nunique()
        n_mapped = organisations[organisations.lat.notna()].project_id.nunique()
        print(f"{label}: {organisations.organisation.nunique()} organisations, "
              f"{n_mapped} of {n_projects} projects mapped "
              f"({100 * n_mapped / n_projects:.0f}%)")

    figure_funding_map(funding_by_sector, FIGURE_DIR / "funding_map.png")
    build_table_top_funded_organisations(funding_by_sector).to_csv(
        TABLE_DIR / "top_funded_organisations.csv", index=False)
    print(f"Written to {FIGURE_DIR} and {TABLE_DIR}")


if __name__ == "__main__":
    main()
