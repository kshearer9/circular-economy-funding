"""
Network measures and tests shared by organisation_network.py and
full_data/author_network.py. Not runnable on its own.

Both tests compare average degree, the mean number of distinct partners each
member of the network has. Projects, not organisations or authors, are the
unit that gets shuffled, because everyone on a project joins the network
together and so cannot be treated as independent.
"""

from __future__ import annotations

from itertools import combinations

import networkx as nx
import numpy as np
import pandas as pd
from scipy import stats
from common import SECTORS

N_PERMUTATIONS = 10000
SEED = 20260830
CONFIDENCE = 0.95

# Average degree decides the verdict, density and % connected do not.
PRIMARY_METRIC = "avg_degree"
METRICS = ("pct_connected", "avg_degree", "density")


def build_network(groups) -> nx.Graph:
    """Link everyone who appears in the same group, weighted by the number of
    groups shared. Members with no partners are kept."""
    G = nx.Graph()
    for members in groups:
        G.add_nodes_from(members)
        for a, b in combinations(members, 2):
            if G.has_edge(a, b):
                G[a][b]["weight"] += 1
            else:
                G.add_edge(a, b, weight=1)
    return G


def network_stats(G: nx.Graph) -> dict:
    degrees = [d for _, d in G.degree()]
    n = len(degrees)
    return {
        "n_nodes": n,
        "pct_connected": round(100 * sum(d > 0 for d in degrees) / n, 1),
        "density": round(nx.density(G), 4),
        "avg_degree": round(sum(degrees) / n, 2),
    }


def _stats_from_groups(groups, codes: dict) -> dict:
    """Network statistics from an iterable of per-unit member lists, on integer
    codes and plain sets, since networkx is too slow to rebuild this often."""
    nodes, edges, linked = set(), set(), set()
    for members in groups:
        ids = sorted({codes[m] for m in members})
        nodes.update(ids)
        for a, b in combinations(ids, 2):
            edges.add((a, b))
            linked.add(a)
            linked.add(b)
    n, e = len(nodes), len(edges)
    return {
        "n_nodes": n,
        "pct_connected": 100 * len(linked) / n if n else 0.0,
        "avg_degree": 2 * e / n if n else 0.0,
        "density": 2 * e / (n * (n - 1)) if n > 1 else 0.0,
    }


def make_group_stats(groups_by_project: dict):
    """A function giving the network statistics for any set of projects.
    `groups_by_project` maps a project to {group key: members}. A group shared
    by several projects, such as a paper with two funders, counts once."""
    codes = {m: i for i, m in enumerate(
        {m for groups in groups_by_project.values()
         for members in groups.values() for m in members})}

    def group_stats(project_ids: set) -> dict:
        groups = {}
        for pid in project_ids:
            groups.update(groups_by_project.get(pid, {}))
        return _stats_from_groups(groups.values(), codes)

    return group_stats


def permutation_test(group_stats, sector_projects: dict, all_projects,
                     n_perm: int = N_PERMUTATIONS) -> dict:
    """One-sided permutation test that construction exceeds fashion, shuffling
    the sector labels across projects and rebuilding the network each time."""
    ft, cd = SECTORS
    observed = {key: group_stats(sector_projects[key]) for key in SECTORS}
    diff = {m: observed[cd][m] - observed[ft][m] for m in METRICS}

    project_ids = np.array(sorted(all_projects))
    n_ft = len(sector_projects[ft] & set(project_ids))
    rng = np.random.default_rng(SEED)
    hits = dict.fromkeys(METRICS, 0)
    for _ in range(n_perm):
        shuffled = rng.permutation(project_ids)
        a, b = group_stats(set(shuffled[:n_ft])), group_stats(set(shuffled[n_ft:]))
        for m in METRICS:
            hits[m] += b[m] - a[m] >= diff[m]

    return {"observed": observed, "diff": diff,
            "p": {m: (1 + hits[m]) / (n_perm + 1) for m in METRICS}}


def jackknife_lower_bound(group_stats, sector_projects: dict) -> dict:
    """One-sided lower bound on each difference, leaving out one project at a
    time. A bootstrap is not usable here, since drawing the same project twice
    adds nothing to the network."""
    ft, cd = SECTORS

    def difference(projects: dict) -> dict:
        a, b = group_stats(projects[ft]), group_stats(projects[cd])
        return {m: b[m] - a[m] for m in METRICS}

    full = difference(sector_projects)
    labelled = [(key, pid) for key in SECTORS for pid in sorted(sector_projects[key])]
    n = len(labelled)
    pseudo = {m: [] for m in METRICS}
    for key, pid in labelled:
        reduced = {**sector_projects, key: sector_projects[key] - {pid}}
        left_out = difference(reduced)
        for m in METRICS:
            pseudo[m].append(n * full[m] - (n - 1) * left_out[m])

    z = stats.norm.ppf(CONFIDENCE)
    result = {}
    for m in METRICS:
        se = np.std(pseudo[m], ddof=1) / np.sqrt(n)
        result[m] = {"lower": full[m] - z * se, "se": se}
    return result


def results_table(hypothesis: str, test: dict, jackknife: dict) -> pd.DataFrame:
    ft, cd = SECTORS
    return pd.DataFrame([{
        "Hypothesis": hypothesis,
        "Metric": m,
        SECTORS[ft]: round(test["observed"][ft][m], 4),
        SECTORS[cd]: round(test["observed"][cd][m], 4),
        "Observed Difference": round(test["diff"][m], 4),
        f"{CONFIDENCE:.0%} Lower Bound (one-sided)": round(jackknife[m]["lower"], 4),
        "Jackknife SE": round(jackknife[m]["se"], 4),
        "p (one-sided)": round(test["p"][m], 4),
        "Primary": m == PRIMARY_METRIC,
    } for m in METRICS])


def print_verdict(hypothesis: str, test: dict) -> None:
    diff, p = test["diff"][PRIMARY_METRIC], test["p"][PRIMARY_METRIC]
    verdict = "SUPPORTED" if diff > 0 and p < 0.05 else "NOT SUPPORTED"
    print(f"{hypothesis}: difference in average degree {diff:+.2f}, "
          f"p={p:.3f} => {verdict}")
