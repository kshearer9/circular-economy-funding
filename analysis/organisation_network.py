"""
Do organisations collaborate more in construction and demolition than in
fashion and textiles (H3a)? Organisations are linked when they work on the same
funded project, and the test rebuilds that network 10,000 times.
"""

from __future__ import annotations

import networkx as nx
import pandas as pd
from common import SECTORS, TABLE_DIR, load_organisations
from network_tests import (
    build_network,
    jackknife_lower_bound,
    make_group_stats,
    network_stats,
    permutation_test,
    print_verdict,
    results_table,
)

HYPOTHESIS = "H3a (organisation network)"


def organisations_by_project(organisations: pd.DataFrame) -> dict:
    return {pid: list(group.organisation.unique())
            for pid, group in organisations.groupby("project_id")}


# Legal endings stripped for display.
_LEGAL_SUFFIXES = ("P.L.C.", "Limited", "PLC", "Ltd")


def _strip_legal_suffix(name: str) -> str:
    for suffix in _LEGAL_SUFFIXES:
        if name.endswith(" " + suffix):
            return name[: -(len(suffix) + 1)]
    return name


def top_connected_organisations(networks: dict, top_n: int = 10) -> pd.DataFrame:
    """The organisations with the most partners in each sector."""
    rows = []
    for label, G in networks.items():
        connected = G.subgraph([n for n in G if G.degree(n) > 0])
        betweenness = nx.betweenness_centrality(connected)
        # Name as the final tie-break, so ties rank the same way every run.
        ranked = sorted(connected, key=lambda n: (
            -connected.degree(n), -connected.degree(n, weight="weight"), n))
        for rank, name in enumerate(ranked[:top_n], start=1):
            rows.append({
                "Sector": label, "Rank": rank,
                "Organisation": _strip_legal_suffix(name),
                "Partners": connected.degree(name),
                "Betweenness Centrality": round(betweenness[name], 4),
            })
    return pd.DataFrame(rows)


def main() -> None:
    TABLE_DIR.mkdir(parents=True, exist_ok=True)
    by_sector = {key: organisations_by_project(load_organisations(key))
                 for key in SECTORS}
    networks = {SECTORS[key]: build_network(projects.values())
                for key, projects in by_sector.items()}

    metrics = pd.DataFrame([{
        "Sector": label,
        "N Organisations": s["n_nodes"],
        "Connected (%)": s["pct_connected"],
        "Network Density": s["density"],
        "Avg Degree": s["avg_degree"],
        "Largest Project (organisations)": max(map(len, by_sector[key].values())),
    } for key, label in SECTORS.items() for s in [network_stats(networks[label])]])
    metrics.to_csv(TABLE_DIR / "organisation_network.csv", index=False)
    top_connected_organisations(networks).to_csv(
        TABLE_DIR / "most_connected_organisations.csv", index=False)

    # Projects in both sectors are left out of the test, because a shuffle has
    # to put each project in one sector or the other.
    ft, cd = SECTORS
    shared = set(by_sector[ft]) & set(by_sector[cd])
    sector_projects = {key: set(by_sector[key]) - shared for key in SECTORS}
    groups = {pid: {pid: members} for key in SECTORS
              for pid, members in by_sector[key].items() if pid not in shared}

    group_stats = make_group_stats(groups)
    test = permutation_test(group_stats, sector_projects, groups)
    jackknife = jackknife_lower_bound(group_stats, sector_projects)
    results_table(HYPOTHESIS, test, jackknife).to_csv(
        TABLE_DIR / "organisation_network_test.csv", index=False)
    print_verdict(HYPOTHESIS, test)
    print(f"Written to {TABLE_DIR}")


if __name__ == "__main__":
    main()
