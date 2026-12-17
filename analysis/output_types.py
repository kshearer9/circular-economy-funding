"""
What does the research produce? Every output sorted into peer-reviewed, grey
literature or other, and whether fashion and textiles produces the greater
share of grey literature (H4), tested with a one-sided Fisher exact test and
Cramer's V as effect size.

The classification rules are set out in docs/output_classification.md.
"""

from __future__ import annotations

from pathlib import Path

import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
from scipy import stats
from common import (
    BAR_EDGE_COLOR,
    FIGURE_DIR,
    PEER_REVIEWED_SUBTYPES,
    SECTORS,
    SECTOR_COLOR,
    TABLE_DIR,
    load_outcomes,
)

# Whole types that are never documents, dropped rather than classed as grey.
NON_LITERATURE_TYPES = {
    "spinout", "software_and_technical_product", "product",
    "intellectual_property", "database_or_model", "research_material",
    "artistic_and_creative_product", "other",
}

# Subtypes carved back in, each named in Adams et al. (2017) Table 1.
LITERATURE_SUBTYPE_EXCEPTIONS = {
    "artistic_and_creative_product": {"film_video_or_animation"},
    "database_or_model": {"dataset"},
    "intellectual_property": {"intellectual_property"},
}

# Subtypes excluded within a type that mixes documents and non-documents.
NON_LITERATURE_SUBTYPES = {
    "publication": {"erratum", "retracted_article"},
    "policy_influence": {
        "advisory_committee", "guideline_committee", "professional_practice",
        "training", "policy_citation",
    },
}


# is_output == 0 subtypes promoted to grey literature.
PROMOTED_NON_OUTPUT_SUBTYPES = {
    "dissemination": {
        "talk_or_presentation", "broadcast",
        "magazine_newsletter_or_online_publication",
        "website_blog_social_media", "press_release_conference_or_response",
    },
}

# Display-only grouping, an unlisted pair falls back to its type name.
CATEGORY_GROUPS = {
    ("publication", "article_or_review"): "Journal Articles and Reviews",
    ("publication", "conference_proceedings_paper_abstract_or_review"): "Conference Papers and Abstracts",
    ("publication", "data_paper"): "Data Papers",
    ("dissemination", "talk_or_presentation"): "Talks and Presentations",
    ("dissemination", "broadcast"): "Broadcast Media",
    ("dissemination", "magazine_newsletter_or_online_publication"): "Magazines and Newsletters",
    ("dissemination", "website_blog_social_media"): "Blogs and Social Media",
    ("dissemination", "press_release_conference_or_response"): "Press Releases and Media Responses",
    ("artistic_and_creative_product", "film_video_or_animation"): "Broadcast Media",
    ("publication", "book"): "Books and Book Chapters",
    ("publication", "book_chapter"): "Books and Book Chapters",
    ("publication", "edited_book"): "Books and Book Chapters",
    ("publication", "working_paper"): "Working Papers and Preprints",
    ("publication", "preprint"): "Working Papers and Preprints",
    ("publication", "report"): "Reports",
    ("policy_influence", "consultation_or_review_contribution"): "Policy Documents",
    ("policy_influence", "circular_rapid_advice_or_letter"): "Policy Documents",
    ("publication", "thesis"): "Theses",
    ("publication", "editorial"): "Other Publication Types",
    ("publication", "note"): "Other Publication Types",
    ("publication", "manual"): "Other Publication Types",
    ("publication", "other"): "Other Publication Types",
    ("database_or_model", "dataset"): "Datasets",
    ("intellectual_property", "intellectual_property"): "Patents",
}

# Same display-only grouping for the records classified Other.
OTHER_CATEGORY_GROUPS = {
    ("database_or_model", "model_or_algorithm"): "Models and Analysis Techniques",
    ("database_or_model", "data_analysis_technique"): "Models and Analysis Techniques",
    ("artistic_and_creative_product", "artefact"): "Creative and Artistic Products",
    ("artistic_and_creative_product", "artwork"): "Creative and Artistic Products",
    ("artistic_and_creative_product", "image"): "Creative and Artistic Products",
    ("artistic_and_creative_product", "creative_writing"): "Creative and Artistic Products",
    ("artistic_and_creative_product", "exhibition"): "Creative and Artistic Products",
    ("research_material", "research_infrastructure"): "Research Materials and Infrastructure",
    ("research_material", "assay_or_reagent"): "Research Materials and Infrastructure",
    ("software_and_technical_product", "software"): "Software and Technical Products",
    ("software_and_technical_product", "technique_or_technology"): "Software and Technical Products",
    ("software_and_technical_product", "web_application"): "Software and Technical Products",
    ("software_and_technical_product", "engineering"): "Software and Technical Products",
    ("software_and_technical_product", "material_or_compound"): "Software and Technical Products",
    ("policy_influence", "advisory_committee"): "Non-Documentary Policy Activities",
    ("policy_influence", "guideline_committee"): "Non-Documentary Policy Activities",
    ("policy_influence", "professional_practice"): "Non-Documentary Policy Activities",
    ("policy_influence", "training"): "Non-Documentary Policy Activities",
    ("policy_influence", "policy_citation"): "Non-Documentary Policy Activities",
    ("spinout", "spinout"): "Spinouts",
    ("product", "medical_device"): "Physical Products",
    ("publication", "erratum"): "Corrections and Retractions",
    ("publication", "retracted_article"): "Corrections and Retractions",
    ("other", "other"): "Other",
    ("other", "correction"): "Other",
}


# Display only, the raw values stay snake_case in the classification logic.
_MINOR_WORDS = {
    "a", "an", "and", "as", "at", "but", "by", "for", "from", "in",
    "into", "nor", "of", "on", "onto", "or", "over", "per", "so", "the",
    "to", "up", "via", "with", "yet",
}


def _prettify(label: str) -> str:
    """snake_case to Headline Case, keeping minor words lowercase unless
    first."""
    words = label.split("_")
    return " ".join(
        w if i > 0 and w in _MINOR_WORDS else w.capitalize()
        for i, w in enumerate(words)
    )


def _is_excluded_subtype(outputs: pd.DataFrame) -> pd.Series:
    excluded = pd.Series(False, index=outputs.index)
    for type_, subtypes in NON_LITERATURE_SUBTYPES.items():
        excluded |= (outputs.type == type_) & outputs.subtype.isin(subtypes)
    return excluded


def _is_carved_out_subtype(outputs: pd.DataFrame) -> pd.Series:
    carved = pd.Series(False, index=outputs.index)
    for type_, subtypes in LITERATURE_SUBTYPE_EXCEPTIONS.items():
        carved |= (outputs.type == type_) & outputs.subtype.isin(subtypes)
    return carved


def _is_promoted_non_output(outcomes: pd.DataFrame) -> pd.Series:
    promoted = pd.Series(False, index=outcomes.index)
    for type_, subtypes in PROMOTED_NON_OUTPUT_SUBTYPES.items():
        promoted |= (outcomes.type == type_) & outcomes.subtype.isin(subtypes)
    return promoted


def load_population(key: str) -> pd.DataFrame:
    """The population, every is_output == 1 record plus the
    promoted dissemination subtypes. Every table and figure uses it."""
    outcomes = load_outcomes(key)
    return outcomes[(outcomes.is_output == 1) | _is_promoted_non_output(outcomes)]


def load_outputs(key: str) -> pd.DataFrame:
    outputs = load_population(key)
    is_excluded_type = (outputs.type.isin(NON_LITERATURE_TYPES)
                        & ~_is_carved_out_subtype(outputs))
    outputs = outputs[~is_excluded_type]
    return outputs[~_is_excluded_subtype(outputs)]


def classify(outputs: pd.DataFrame) -> pd.Series:
    is_peer_reviewed = ((outputs.type == "publication")
                        & outputs.subtype.isin(PEER_REVIEWED_SUBTYPES))
    return np.where(is_peer_reviewed, "Peer-reviewed", "Grey Literature")


def _category_classification(category: str) -> str:
    """Peer-reviewed where any (type, subtype) pair mapping to the category is,
    Other where the category comes from OTHER_CATEGORY_GROUPS, and Grey
    Literature otherwise."""
    for (type_, subtype), cat in CATEGORY_GROUPS.items():
        if cat == category and type_ == "publication" and subtype in PEER_REVIEWED_SUBTYPES:
            return "Peer-reviewed"
    if category in OTHER_CATEGORY_GROUPS.values():
        return "Other"
    return "Grey Literature"


def build_category_by_sector_table() -> pd.DataFrame:
    """One row per category, with n and % of each sector's full output base so
    all three classifications share a denominator. Grouped by classification,
    each block sorted by combined N. Feeds the sector-comparison figure."""
    label_a, label_b = SECTORS["fashion_textiles"], SECTORS["construction_demolition"]
    totals = {}
    counts_by_sector = {}
    for key, label in SECTORS.items():
        population = load_population(key)
        totals[label] = len(population)

        outputs = load_outputs(key)
        pairs = list(outputs[["type", "subtype"]].itertuples(index=False, name=None))
        categories = [CATEGORY_GROUPS.get(p, _prettify(p[0])) for p in pairs]

        is_excluded_type = (population.type.isin(NON_LITERATURE_TYPES)
                            & ~_is_carved_out_subtype(population))
        other = population[is_excluded_type | _is_excluded_subtype(population)]
        other_pairs = list(other[["type", "subtype"]].itertuples(index=False, name=None))
        other_categories = [OTHER_CATEGORY_GROUPS.get(p, _prettify(p[0])) for p in other_pairs]

        counts_by_sector[label] = pd.Series(categories + other_categories).value_counts()

    all_categories = set(counts_by_sector[label_a].index) | set(counts_by_sector[label_b].index)
    rows = []
    for category in all_categories:
        row = {"Classification": _category_classification(category), "Category": category}
        for label in (label_a, label_b):
            n = int(counts_by_sector[label].get(category, 0))
            row[f"{label} (n)"] = n
            row[f"{label} (%)"] = round(100 * n / totals[label], 2)
        rows.append(row)

    table = pd.DataFrame(rows)
    table["_combined"] = table[f"{label_a} (n)"] + table[f"{label_b} (n)"]
    class_order = {"Peer-reviewed": 0, "Grey Literature": 1, "Other": 2}
    table["_class_order"] = table.Classification.map(class_order)
    table = table.sort_values(["_class_order", "_combined"], ascending=[True, False])
    return table.drop(columns=["_combined", "_class_order"]).reset_index(drop=True)


def figure_category_by_sector(table: pd.DataFrame, out_path: Path) -> None:
    """Horizontal grouped bar, one row per category and sector pairs side by
    side, as % of each sector's full output base. The three classifications
    are drawn as separate labelled blocks, Other at the bottom."""
    label_a, label_b = SECTORS["fashion_textiles"], SECTORS["construction_demolition"]
    # Reversed within each block, so the largest category sits at its top.
    pr_categories = table[table.Classification == "Peer-reviewed"].Category.tolist()[::-1]
    grey_categories = table[table.Classification == "Grey Literature"].Category.tolist()[::-1]
    other_categories = table[table.Classification == "Other"].Category.tolist()[::-1]
    categories = other_categories + grey_categories + pr_categories

    indexed = table.set_index("Category")
    fig, ax = plt.subplots(figsize=(16, max(3.5, 0.42 * len(categories) + 1.5)))
    bar_height = 0.35
    y = range(len(categories))
    colors_by_label = {
        label_a: SECTOR_COLOR[label_a], label_b: SECTOR_COLOR[label_b],
    }
    for i, label in enumerate((label_a, label_b)):
        pct = [indexed.loc[c, f"{label} (%)"] for c in categories]
        offset = bar_height / 2 * (1 if i == 0 else -1)
        ax.barh([yi + offset for yi in y], pct, height=bar_height,
               color=colors_by_label[label], edgecolor=BAR_EDGE_COLOR,
               linewidth=0.6, label=label)

    # Dividers and labels between the three blocks.
    other_top = len(other_categories) - 0.5
    grey_top = other_top + len(grey_categories)
    ax.axhline(other_top, color=BAR_EDGE_COLOR, linewidth=0.8)
    ax.axhline(grey_top, color=BAR_EDGE_COLOR, linewidth=0.8)
    ax.axhspan(-0.5, other_top, color="#efece6", zorder=0)
    ax.axhspan(grey_top, len(categories) - 0.5, color="#f0ece4", zorder=0)
    max_pct = max(indexed[[f"{label_a} (%)", f"{label_b} (%)"]].values.max(), 1)
    ax.text(max_pct * 1.01, len(categories) - 0.6, "PEER-REVIEWED", fontsize=13,
           fontweight="bold", color="#6b6b6b", ha="right", va="top")
    ax.text(max_pct * 1.01, grey_top - 0.1, "GREY LITERATURE", fontsize=13,
           fontweight="bold", color="#6b6b6b", ha="right", va="top")
    ax.text(max_pct * 1.01, other_top - 0.1, "OTHER (NOT LITERATURE)", fontsize=13,
           fontweight="bold", color="#6b6b6b", ha="right", va="top")

    ax.set_yticks(list(y))
    ax.set_yticklabels(categories, rotation=0, ha="right", fontsize=15)
    ax.set_xlabel("% of sector's total outputs", fontsize=15)
    ax.set_title("Output Category Composition by Sector", fontsize=19)
    ax.tick_params(axis="x", labelsize=14)
    ax.legend(frameon=False, loc="lower right", fontsize=14)
    ax.spines[["top", "right"]].set_visible(False)
    ax.grid(axis="x", color="#e5e5e0", linewidth=0.8, zorder=0)
    ax.set_axisbelow(True)
    ax.set_ylim(-0.5, len(categories) - 0.5)
    fig.tight_layout()
    fig.savefig(out_path, dpi=200, bbox_inches="tight")
    plt.close(fig)


def build_full_composition_table() -> pd.DataFrame:
    """n and % for all three classifications per sector, over the full
    population rather than the literature records alone."""
    rows = []
    for key, label in SECTORS.items():
        raw = load_population(key)
        is_other = ((raw.type.isin(NON_LITERATURE_TYPES) & ~_is_carved_out_subtype(raw))
                   | _is_excluded_subtype(raw))
        literature = raw[~is_other]
        is_pr = classify(literature) == "Peer-reviewed"
        n_pr = int(is_pr.sum())
        n_grey = int((~is_pr).sum())
        n_other = int(is_other.sum())
        total = n_pr + n_grey + n_other
        rows.append({
            "Sector": label,
            "Peer-reviewed (n)": n_pr,
            "Peer-reviewed (%)": round(100 * n_pr / total, 1),
            "Grey Literature (n)": n_grey,
            "Grey Literature (%)": round(100 * n_grey / total, 1),
            "Other (n)": n_other,
            "Other (%)": round(100 * n_other / total, 1),
            "Total": total,
        })
    return pd.DataFrame(rows)


def build_subtype_table() -> pd.DataFrame:
    """Every (type, subtype) pair present, classified, with N and % of that
    sector's total outputs. The full audit trail behind the three-way split."""
    raw_by_sector = {key: load_population(key) for key in SECTORS}

    def classification_for(type_: str, subtype: str) -> str:
        if (type_ in NON_LITERATURE_TYPES
                and subtype not in LITERATURE_SUBTYPE_EXCEPTIONS.get(type_, set())):
            return "Other"
        if type_ in NON_LITERATURE_SUBTYPES and subtype in NON_LITERATURE_SUBTYPES[type_]:
            return "Other"
        if type_ == "publication" and subtype in PEER_REVIEWED_SUBTYPES:
            return "Peer-reviewed"
        return "Grey Literature"

    rows = []
    all_pairs = set()
    for raw in raw_by_sector.values():
        all_pairs.update(raw[["type", "subtype"]].itertuples(index=False, name=None))

    for type_, subtype in sorted(all_pairs):
        row = {
            "Classification": classification_for(type_, subtype),
            "Type": _prettify(type_),
            "Subtype": _prettify(subtype),
        }
        for key, label in SECTORS.items():
            raw = raw_by_sector[key]
            n = int(((raw.type == type_) & (raw.subtype == subtype)).sum())
            row[f"{label} (n)"] = n
            row[f"{label} (%)"] = round(100 * n / len(raw), 2) if n else 0.0
        rows.append(row)

    class_order = {"Peer-reviewed": 0, "Grey Literature": 1, "Other": 2}
    label_a, label_b = SECTORS["fashion_textiles"], SECTORS["construction_demolition"]
    table = pd.DataFrame(rows)
    table["_sort"] = table.Classification.map(class_order)
    table = table.sort_values(
        ["_sort", f"{label_a} (n)", f"{label_b} (n)"],
        ascending=[True, False, False]
    ).drop(columns="_sort").reset_index(drop=True)
    return table


def build_output_type_contingency(by_sector: dict) -> tuple[pd.DataFrame, pd.DataFrame]:
    """Returns (display table with n/%, raw contingency table for the
    chi-square test)."""
    rows = []
    contingency = []
    for key, label in SECTORS.items():
        classes = classify(by_sector[key])
        n_pr = int((classes == "Peer-reviewed").sum())
        n_grey = int((classes == "Grey Literature").sum())
        total = n_pr + n_grey
        rows.append({
            "Sector": label,
            "Peer-reviewed (n)": n_pr,
            "Peer-reviewed (%)": round(100 * n_pr / total, 1),
            "Grey Literature (n)": n_grey,
            "Grey Literature (%)": round(100 * n_grey / total, 1),
            "Total": total,
        })
        contingency.append([n_pr, n_grey])
    display = pd.DataFrame(rows)
    raw = pd.DataFrame(contingency, index=list(SECTORS.values()),
                       columns=["Peer-reviewed", "Grey Literature"])
    return display, raw


def test_h4(contingency: pd.DataFrame, label_a: str, label_b: str) -> dict:
    """One-sided Fisher exact test with Cramer's V as effect size. Chi-square
    is computed only to derive V, which needs its statistic."""
    # Grey literature first, so an odds ratio above 1 is H4's direction.
    oriented = [[contingency.loc[label_a, "Grey Literature"],
                 contingency.loc[label_a, "Peer-reviewed"]],
                [contingency.loc[label_b, "Grey Literature"],
                 contingency.loc[label_b, "Peer-reviewed"]]]
    odds_ratio, p = stats.fisher_exact(oriented, alternative="greater")

    chi2, _, dof, expected = stats.chi2_contingency(contingency.values)
    n = contingency.values.sum()
    cramers_v = np.sqrt(chi2 / n)  # min(rows-1, cols-1) = 1 for a 2x2 table

    share_a = contingency.loc[label_a, "Grey Literature"] / contingency.loc[label_a].sum()
    share_b = contingency.loc[label_b, "Grey Literature"] / contingency.loc[label_b].sum()
    return {
        "chi2": chi2, "dof": dof, "p_value": p, "odds_ratio": odds_ratio,
        "cramers_v": cramers_v,
        "grey_share_a": share_a, "grey_share_b": share_b,
    }


def print_h4_result(result: dict, label_a: str, label_b: str) -> None:
    print(f"\nH4: {label_a} generates a greater proportion of grey literature "
          f"than {label_b}")
    print(f"  Grey literature share: {label_a}={result['grey_share_a']:.1%}, "
          f"{label_b}={result['grey_share_b']:.1%}")
    print(f"  Fisher exact p={result['p_value']:.4g}, "
          f"OR={result['odds_ratio']:.3f}")
    print(f"  Cramer's V={result['cramers_v']:.3f}")
    supported = (result["p_value"] < 0.05
                and result["grey_share_a"] > result["grey_share_b"])
    print(f"  => {'SUPPORTED' if supported else 'NOT SUPPORTED'} at alpha=0.05")


def main() -> None:
    FIGURE_DIR.mkdir(parents=True, exist_ok=True)
    TABLE_DIR.mkdir(parents=True, exist_ok=True)

    build_full_composition_table().to_csv(
        TABLE_DIR / "output_composition.csv", index=False)
    build_subtype_table().to_csv(
        TABLE_DIR / "output_subtypes.csv", index=False)

    category_by_sector = build_category_by_sector_table()
    category_by_sector.to_csv(TABLE_DIR / "output_categories.csv", index=False)
    figure_category_by_sector(category_by_sector, FIGURE_DIR / "output_types.png")

    label_a = SECTORS["fashion_textiles"]
    label_b = SECTORS["construction_demolition"]
    by_sector = {key: load_outputs(key) for key in SECTORS}
    display, contingency = build_output_type_contingency(by_sector)
    display.to_csv(TABLE_DIR / "grey_literature.csv", index=False)
    print_h4_result(test_h4(contingency, label_a, label_b), label_a, label_b)

    print(f"\nWritten to {FIGURE_DIR} and {TABLE_DIR}")


if __name__ == "__main__":
    main()
