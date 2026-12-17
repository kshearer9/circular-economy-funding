"""
How big is each sector? Projects, outputs, funding and duration, and whether
construction and demolition has the greater research volume (H1a projects,
H1b outputs).
"""

from __future__ import annotations

import pandas as pd
from scipy import stats
from statsmodels.stats.rates import confint_poisson_2indep, test_poisson_2indep
from common import (
    SECTORS,
    TABLE_DIR,
    load_outcomes,
    load_projects,
)


def date_range(projects: pd.DataFrame) -> str:
    starts = pd.to_datetime(projects.start_date, errors="coerce")
    ends = pd.to_datetime(projects.end_date, errors="coerce")
    if starts.isna().all() or ends.isna().all():
        return "unknown"
    return f"{starts.min():%Y}–{ends.max():%Y}"


def build_sectoral_summary(by_sector: dict) -> pd.DataFrame:
    rows = []
    for key, label in SECTORS.items():
        projects, outcomes = by_sector[key]
        funded = projects[projects.funding_available == 1]
        rows.append({
            "Sector": label,
            "N Projects": len(projects),
            "N Outputs": int((outcomes.is_output == 1).sum()),
            "Date Range": date_range(projects),
            "Total Funding (£)": int(funded.value_gbp.sum()),
        })
    return pd.DataFrame(rows)


def print_duration_stats(by_sector: dict) -> None:
    """Mean and median project duration per sector, printed rather than
    tabled."""
    print("Project duration (months):")
    for key, label in SECTORS.items():
        projects, _ = by_sector[key]
        mean = projects.duration_months.mean()
        median = projects.duration_months.median()
        print(f"  {label}: mean = {mean:.1f}, median = {median:.1f}")


def build_volume_comparison(by_sector: dict) -> pd.DataFrame:
    """Project and output volume per sector, the counts H1a/H1b are tested
    on."""
    rows = []
    for key, label in SECTORS.items():
        projects, outcomes = by_sector[key]
        n_projects = len(projects)
        n_outputs = int((outcomes.is_output == 1).sum())
        rows.append({
            "Sector": label,
            "N Projects": n_projects,
            "N Outputs": n_outputs,
            "Outputs per Project": round(n_outputs / n_projects, 2),
        })
    return pd.DataFrame(rows)


def test_hypothesis(n_a: int, n_b: int) -> dict:
    """Exact binomial test against a 50/50 split and a two-sample Poisson rate
    test with a 95% CI, both one-sided. n_a is fashion, n_b is construction,
    and effect sizes are expressed as construction relative to fashion."""
    binom_p = stats.binomtest(n_b, n_a + n_b, p=0.5,
                              alternative="greater").pvalue
    rate_result = test_poisson_2indep(count1=n_b, exposure1=1,
                                      count2=n_a, exposure2=1,
                                      method="score", alternative="larger")
    ci = confint_poisson_2indep(count1=n_b, exposure1=1, count2=n_a,
                                exposure2=1, method="score")
    return {
        "n_a": n_a, "n_b": n_b,
        "pct_diff": (n_b - n_a) / n_a * 100,
        "binom_p": binom_p,
        "rate_ratio": rate_result.ratio,
        "rate_ratio_ci": ci,
        "rate_p": rate_result.pvalue,
    }


def build_hypothesis_results(volume_comparison: pd.DataFrame, label_a: str,
                    label_b: str) -> pd.DataFrame:
    """H1a/H1b results, supported where the rate ratio exceeds 1 in the
    predicted direction and p < 0.05."""
    by_label = volume_comparison.set_index("Sector")
    rows = []
    for hyp, measure, count_col in [
        ("H1a", "Projects", "N Projects"),
        ("H1b", "Outputs", "N Outputs"),
    ]:
        result = test_hypothesis(int(by_label.loc[label_a, count_col]),
                                 int(by_label.loc[label_b, count_col]))
        supported = result["rate_p"] < 0.05 and result["rate_ratio"] > 1
        ci_lo, ci_hi = result["rate_ratio_ci"]
        rows.append({
            "Hyp.": hyp,
            "Measure": measure,
            "F&T (n)": result["n_a"],
            "C&D (n)": result["n_b"],
            "% Diff.": f"{result['pct_diff']:.1f}%",
            "Rate Ratio [95% CI]": f"{result['rate_ratio']:.2f} "
                                   f"[{ci_lo:.2f}, {ci_hi:.2f}]",
            "p": f"{result['rate_p']:.3g}",
            "Binomial p": f"{result['binom_p']:.3g}",
            "Supported?": "Yes" if supported else "No",
        })
    return pd.DataFrame(rows)


def main() -> None:
    TABLE_DIR.mkdir(parents=True, exist_ok=True)
    by_sector = {key: (load_projects(key), load_outcomes(key)) for key in SECTORS}

    sectoral_summary = build_sectoral_summary(by_sector)
    sectoral_summary_path = TABLE_DIR / "sector_summary.csv"
    sectoral_summary.to_csv(sectoral_summary_path, index=False)

    print_duration_stats(by_sector)

    label_a, label_b = SECTORS["fashion_textiles"], SECTORS["construction_demolition"]

    volume_comparison = build_volume_comparison(by_sector)
    volume_comparison_path = TABLE_DIR / "volume_comparison.csv"
    volume_comparison.to_csv(volume_comparison_path, index=False)

    hypothesis_results = build_hypothesis_results(volume_comparison, label_a, label_b)
    hypothesis_results_path = TABLE_DIR / "volume_tests.csv"
    hypothesis_results.to_csv(hypothesis_results_path, index=False)
    print("\nH1a/H1b: construction and demolition has greater research volume "
          "than fashion and textiles")
    for _, row in hypothesis_results.iterrows():
        supported = "SUPPORTED" if row["Supported?"] == "Yes" else "NOT SUPPORTED"
        print(f"  {row['Hyp.']} ({row['Measure']}): rate ratio "
              f"{row['Rate Ratio [95% CI]']}, p={row['p']} => {supported}")

    print(f"\nWritten to {TABLE_DIR}")


if __name__ == "__main__":
    main()
