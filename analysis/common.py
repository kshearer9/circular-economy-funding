"""
Definitions shared by the analysis scripts: paths, data loaders, sector labels
and colours, and the bar chart helpers. Not runnable on its own.
"""

from __future__ import annotations

import re
from pathlib import Path

import matplotlib

matplotlib.use("Agg")  # figures are saved to file, never shown

import matplotlib.pyplot as plt
import pandas as pd

# Baseline text sizes shared by every figure.
plt.rcParams.update({
    "font.size": 14,
    "axes.titlesize": 17,
    "axes.labelsize": 15,
    "xtick.labelsize": 13,
    "ytick.labelsize": 13,
    "legend.fontsize": 13,
    "figure.titlesize": 19,
})

REPO_ROOT = Path(__file__).resolve().parent.parent
DATA_DIR = REPO_ROOT / "data"
FIGURE_DIR = REPO_ROOT / "results" / "figures"
TABLE_DIR = REPO_ROOT / "results" / "tables"

SECTORS = {
    "fashion_textiles": "Fashion and Textiles",
    "construction_demolition": "Construction and Demolition",
}

# Fixed sector colours, identical across every figure.
SECTOR_COLOR = {
    "Fashion and Textiles": "#fe9f6d",
    "Construction and Demolition": "#251255",
}

BAR_EDGE_COLOR = "#2b2b2b"

# Display-only relabelling for long category names.
CATEGORY_DISPLAY_NAME = {
    "Department for Science, Innovation & Technology": "DSIT",
}

# Display-only relabelling for funder names, shared by the funder and discipline scripts.
FUNDER_DISPLAY_NAME = {
    "Horizon Europe Guarantee": "Horizon Europe",
}

# The publication subtypes counted as peer-reviewed, shared by the output and discipline scripts.
PEER_REVIEWED_SUBTYPES = {
    "article_or_review", "data_paper",
}


def _lighten(hex_color: str, amount: float) -> tuple[float, float, float]:
    """Blend a hex colour toward white by `amount` (0 = original, 1 = white)."""
    r, g, b = (int(hex_color[i:i + 2], 16) / 255 for i in (1, 3, 5))
    return (r + (1 - r) * amount, g + (1 - g) * amount, b + (1 - b) * amount)

# Lighter tint of each sector's colour, used for box plot fills.
BOX_COLOR = {label: _lighten(color, 0.35) for label, color in SECTOR_COLOR.items()}


def load_projects(key: str) -> pd.DataFrame:
    """One row per project in the sector."""
    projects = pd.read_csv(DATA_DIR / "projects.csv")
    return projects[projects.sector == key].reset_index(drop=True)


def load_organisations(key: str) -> pd.DataFrame:
    """One row per organisation named on each of the sector's projects."""
    organisations = pd.read_csv(DATA_DIR / "organisations.csv")
    return organisations[organisations.sector == key].reset_index(drop=True)


def load_outcomes(key: str) -> pd.DataFrame:
    """One row per outcome, rebuilt from the published counts. The individual
    records cannot be shared, but their type is all these scripts need."""
    counts = pd.read_csv(DATA_DIR / "outcome_counts.csv")
    counts = counts[counts.sector == key]
    return (counts.loc[counts.index.repeat(counts.n), ["type", "subtype", "is_output"]]
            .reset_index(drop=True))


def collapse_to_top_n(counts: pd.Series, n: int) -> pd.Series:
    """Keep the top n categories by combined total, fold the rest into 'Other'."""
    top = counts.head(n).index
    result = counts.copy()
    other_total = counts.drop(top).sum()
    result = result.loc[top]
    if other_total > 0:
        result["Other"] = other_total
    return result


def composition_table(shares: dict, category_col: str) -> pd.DataFrame:
    """Every category's N and % of that sector's total, one row per sector and
    category, at full detail rather than collapsed to top-N plus Other."""
    rows = []
    for label, counts in shares.items():
        total = counts.sum()
        for category, n in counts.sort_values(ascending=False).items():
            rows.append({
                "Sector": label,
                category_col: category,
                "N": int(n),
                "%": round(100 * n / total, 1),
            })
    return pd.DataFrame(rows)


def composition_figure(shares: dict, title: str, out_path: Path, xlabel: str,
                       collapse_n: int | None = None,
                       prettify_labels: bool = False,
                       width: float = 12.5) -> None:
    """Horizontal bar chart of a categorical column's composition, one pair of
    bars per category, from a {sector_label: value_counts} dict."""
    combined_order = (pd.concat(shares.values())
                      .groupby(level=0).sum()
                      .sort_values(ascending=False))
    if collapse_n is not None and len(combined_order) > collapse_n:
        keep = set(combined_order.head(collapse_n).index) | {"Other"}
        combined_order = collapse_to_top_n(combined_order, collapse_n)
    else:
        keep = None
    categories = list(combined_order.index)[::-1]  # largest at top
    if prettify_labels:
        # Only for snake_case values, grant_category is already readable.
        display_labels = [c if c == "Other" else c.replace("_", " ").title()
                          for c in categories]
    else:
        display_labels = categories
    display_labels = [CATEGORY_DISPLAY_NAME.get(c, c) for c in display_labels]

    fig, ax = plt.subplots(figsize=(width * 1.25,
                                    max(3.5, 0.45 * len(categories) + 1.5)))
    bar_height = 0.35
    y = range(len(categories))
    for i, (label, color) in enumerate(SECTOR_COLOR.items()):
        counts = shares[label]
        total = counts.sum()
        if keep is not None:
            other = counts[~counts.index.isin(keep - {"Other"})].sum()
            counts = counts[counts.index.isin(keep - {"Other"})]
            if other > 0:
                counts["Other"] = other
        pct = counts.reindex(categories, fill_value=0) / total * 100
        offset = bar_height / 2 * (1 if i == 0 else -1)
        ax.barh([yi + offset for yi in y], pct, height=bar_height,
               color=color, edgecolor=BAR_EDGE_COLOR, linewidth=0.6,
               label=label)

    ax.set_yticks(list(y))
    ax.set_yticklabels(display_labels, rotation=0, ha="right")
    ax.set_xlabel(xlabel)
    ax.set_title(title, fontsize=16)
    ax.legend(frameon=False, loc="lower right")
    ax.spines[["top", "right"]].set_visible(False)
    ax.grid(axis="x", color="#e5e5e0", linewidth=0.8, zorder=0)
    ax.set_axisbelow(True)
    fig.tight_layout()
    fig.savefig(out_path, dpi=200, bbox_inches="tight")
    plt.close(fig)

# Minor words kept lowercase when recasing organisation names.
_ORG_MINOR_WORDS = {
    "a", "an", "and", "as", "at", "but", "by", "for", "from", "in", "into",
    "nor", "of", "on", "onto", "or", "over", "per", "so", "the", "to",
    "up", "via", "with", "yet",
}

# Acronyms kept upper-case, extend if a re-run surfaces a new one.
ORG_ACRONYMS = {"uk", "plc", "ibm", "ecd", "llp", "isg", "nus", "tuv"}

_ORG_TOKEN_RE = re.compile(r"^([^A-Za-z0-9]*)([A-Za-z0-9]+)([^A-Za-z0-9]*)$")


def _format_org_piece(piece: str, force_capitalise: bool) -> str:
    match = _ORG_TOKEN_RE.match(piece)
    if not match:
        return piece  # pure punctuation, or a dotted abbreviation (P.L.C.)
    prefix, core, suffix = match.groups()
    lower = core.lower()
    if lower in ORG_ACRONYMS or len(core) == 1:
        return prefix + core.upper() + suffix
    if not force_capitalise and lower in _ORG_MINOR_WORDS:
        return prefix + lower + suffix
    return prefix + lower[:1].upper() + lower[1:] + suffix


def standardise_org_case(raw: str) -> str:
    """Recase an organisation name to one consistent headline style, changing
    letter case only. Splits on hyphens as well as spaces, so a hyphenated
    name is not left ALL CAPS."""
    if not isinstance(raw, str) or not raw.strip():
        return raw
    words = raw.strip().split(" ")
    split_words = [word.split("-") for word in words]
    flat = [(wi, pi) for wi, pieces in enumerate(split_words)
           for pi in range(len(pieces))]
    out = [pieces.copy() for pieces in split_words]
    for idx, (wi, pi) in enumerate(flat):
        force = idx == 0 or idx == len(flat) - 1
        out[wi][pi] = _format_org_piece(split_words[wi][pi], force)
    return " ".join("-".join(pieces) for pieces in out)
