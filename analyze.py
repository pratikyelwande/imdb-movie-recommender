#!/usr/bin/env python3
"""Seaborn analysis of the prepared catalog. Run after prepare_data.py.

    python analyze.py

Writes PNGs to reports/figures/ and a write-up with the real numbers from this
snapshot to reports/report.md. No notebook or GUI needed.
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

import matplotlib

matplotlib.use("Agg")  # headless: save PNGs only
import matplotlib.pyplot as plt  # noqa: E402
import pandas as pd  # noqa: E402
import seaborn as sns  # noqa: E402

from prepare_data import META_JSON, OUT_CSV  # noqa: E402
from recommend import (  # noqa: E402
    DEFAULT_MIN_VOTES,
    DEFAULT_PRIOR_STRENGTH,
    adjusted_score,
    genre_list,
    load_catalog,
    sort_movies,
    valid_genres,
)

ROOT = Path(__file__).resolve().parent
FIG_DIR = ROOT / "reports" / "figures"
REPORT_MD = ROOT / "reports" / "report.md"
SEED = 42
BASELINE_GENRES = ["Thriller", "Comedy", "Sci-Fi"]
PRIOR_STRENGTHS = [500, 1000, 2500, 10000]
TOP_N = 5

sns.set_theme(style="whitegrid", context="notebook")


def decade_bucket(year: int) -> str:
    if year >= 2020:
        return "2020–2026 (partial)"
    return f"{year // 10 * 10}s"


def exploded(df: pd.DataFrame) -> pd.DataFrame:
    out = df[["tconst", "genres"]].copy()
    out["genre"] = out["genres"].apply(genre_list)
    return out.explode("genre").dropna(subset=["genre"])


def top_lists(df: pd.DataFrame, genre: str, mean: float, m: float, top: int = TOP_N):
    """(raw-rating top, adjusted-score top) among titles with >= 1,000 votes in `genre`."""
    pool = df[df["genres"].apply(lambda s: genre in genre_list(s)) & (df["numVotes"] >= DEFAULT_MIN_VOTES)].copy()
    pool["score"] = adjusted_score(pool["averageRating"].astype(float), pool["numVotes"].astype(float), mean, m)
    raw = sort_movies(pool, "highest-rated").head(top)
    adj = sort_movies(pool, "recommended").head(top)
    return raw, adj


# ----------------------------------------------------------------------------- #
# Figures
# ----------------------------------------------------------------------------- #
def fig_decades(df: pd.DataFrame) -> pd.DataFrame:
    order = ["1990s", "2000s", "2010s", "2020–2026 (partial)"]
    d = df.assign(decade=df["startYear"].astype(int).map(decade_bucket))
    fig, ax = plt.subplots(figsize=(8, 5))
    sns.countplot(data=d, x="decade", order=order, color=sns.color_palette()[0], ax=ax)
    for c in ax.containers:
        ax.bar_label(c, fmt="{:,.0f}", padding=2)
    ax.set_title("Rated movies by release decade")
    ax.set_xlabel("Release decade (2020–2026 bucket covers only 7 years)")
    ax.set_ylabel("Movies in catalog")
    fig.tight_layout()
    fig.savefig(FIG_DIR / "1_movies_by_decade.png", dpi=150)
    plt.close(fig)
    return d["decade"].value_counts().reindex(order).to_frame("movies")


def fig_genres(df: pd.DataFrame) -> pd.Series:
    counts = exploded(df)["genre"].value_counts()
    fig, ax = plt.subplots(figsize=(8, 8))
    sns.barplot(x=counts.values, y=counts.index, color=sns.color_palette()[2], ax=ax)
    for c in ax.containers:
        ax.bar_label(c, fmt="{:,.0f}", padding=2, fontsize=8)
    ax.set_title("Movies per genre tag (multi-genre movies count in every tag)")
    ax.set_xlabel("Movies tagged")
    ax.set_ylabel("")
    fig.tight_layout()
    fig.savefig(FIG_DIR / "2_movies_by_genre.png", dpi=150)
    plt.close(fig)
    return counts


def fig_scatter(df: pd.DataFrame) -> dict:
    sample = df.sample(n=min(25_000, len(df)), random_state=SEED)
    fig, ax = plt.subplots(figsize=(9, 6))
    sns.scatterplot(data=sample, x="numVotes", y="averageRating", s=6, alpha=0.25, linewidth=0, ax=ax)
    ax.set_xscale("log")
    ax.axvline(DEFAULT_MIN_VOTES, color="crimson", linestyle="--", label=f"{DEFAULT_MIN_VOTES:,}-vote threshold")
    ax.set_title(f"IMDb rating vs vote count (random sample of {len(sample):,}, seed {SEED})")
    ax.set_xlabel("IMDb votes (log scale)")
    ax.set_ylabel("IMDb average rating")
    ax.legend(loc="lower right")
    fig.tight_layout()
    fig.savefig(FIG_DIR / "3_rating_vs_votes.png", dpi=150)
    plt.close(fig)

    top_raw = df[df["averageRating"] >= 9.0]
    return {
        "n_9plus": len(top_raw),
        "share_9plus_under_threshold": float((top_raw["numVotes"] < DEFAULT_MIN_VOTES).mean()) if len(top_raw) else float("nan"),
        "n_8plus": int((df["averageRating"] >= 8.0).sum()),
        "share_8plus_under_threshold": float((df[df["averageRating"] >= 8.0]["numVotes"] < DEFAULT_MIN_VOTES).mean()),
        "share_all_under_threshold": float((df["numVotes"] < DEFAULT_MIN_VOTES).mean()),
    }


def fig_ranking_change(df: pd.DataFrame, mean: float) -> pd.DataFrame:
    rows = []
    for genre in valid_genres(df):
        raw, adj = top_lists(df, genre, mean, DEFAULT_PRIOR_STRENGTH)
        if len(raw) < TOP_N:
            continue  # not enough qualifying titles to compare top-five lists
        rows.append(
            {
                "genre": genre,
                "Raw IMDb rating order": float(raw["numVotes"].astype(float).median()),
                "Adjusted score order": float(adj["numVotes"].astype(float).median()),
                "overlap": len(set(raw["tconst"]) & set(adj["tconst"])),
                "same_order": list(raw["tconst"]) == list(adj["tconst"]),
            }
        )
    res = pd.DataFrame(rows)
    res["lift"] = res["Adjusted score order"] / res["Raw IMDb rating order"]
    res = res.sort_values("genre")
    long = res.melt(
        id_vars="genre",
        value_vars=["Raw IMDb rating order", "Adjusted score order"],
        var_name="Top-five ordering",
        value_name="Median votes in top five",
    )
    fig, ax = plt.subplots(figsize=(9, 9))
    sns.barplot(data=long, y="genre", x="Median votes in top five", hue="Top-five ordering", ax=ax)
    ax.set_xscale("log")
    ax.set_title("Vote support of each genre's top five\n(raw IMDb rating order vs adjusted score order, ≥1,000 votes)")
    ax.set_ylabel("")
    ax.set_xlabel("Median IMDb votes of the five titles (log scale)")
    fig.tight_layout()
    fig.savefig(FIG_DIR / "4_ranking_change_by_genre.png", dpi=150)
    plt.close(fig)
    return res


# ----------------------------------------------------------------------------- #
# Baseline comparison and report
# ----------------------------------------------------------------------------- #
def rank_changes(raw: pd.DataFrame, adj: pd.DataFrame) -> list[str]:
    raw_rank = {t: i for i, t in enumerate(raw["tconst"], 1)}
    lines = []
    for i, row in enumerate(adj.itertuples(index=False), 1):
        r = raw_rank.get(row.tconst)
        label = f"{row.primaryTitle} ({int(row.startYear)}), {row.averageRating:.1f} from {int(row.numVotes):,} votes"
        if r is None:
            lines.append(f"- {label}: adjusted #{i}, not in the raw top five")
        elif r != i:
            lines.append(f"- {label}: raw #{r} → adjusted #{i}")
    dropped = [row for row in raw.itertuples(index=False) if row.tconst not in set(adj["tconst"])]
    for row in dropped:
        lines.append(
            f"- {row.primaryTitle} ({int(row.startYear)}), {row.averageRating:.1f} from {int(row.numVotes):,} votes: "
            f"raw #{raw_rank[row.tconst]} → dropped out of adjusted top five"
        )
    return lines


def baseline_table(df: pd.DataFrame, mean: float) -> tuple[str, dict]:
    out = [
        "| Genre | Prior m | Overlap (of 5) | Median votes, raw top 5 | Median votes, adjusted top 5 |",
        "|---|---:|---:|---:|---:|",
    ]
    info = {}
    for genre in BASELINE_GENRES:
        for m in PRIOR_STRENGTHS:
            raw, adj = top_lists(df, genre, mean, m)
            overlap = len(set(raw["tconst"]) & set(adj["tconst"]))
            mr, ma = raw["numVotes"].astype(float).median(), adj["numVotes"].astype(float).median()
            out.append(f"| {genre} | {m:,} | {overlap} | {mr:,.0f} | {ma:,.0f} |")
            info[(genre, m)] = (overlap, mr, ma)
    return "\n".join(out), info


def top_table(frame: pd.DataFrame) -> str:
    lines = ["| # | Title | IMDb rating | IMDb votes | Adjusted score |", "|---:|---|---:|---:|---:|"]
    for i, r in enumerate(frame.itertuples(index=False), 1):
        lines.append(f"| {i} | {r.primaryTitle} ({int(r.startYear)}) | {r.averageRating:.1f} | {int(r.numVotes):,} | {r.score:.2f} |")
    return "\n".join(lines)


def write_report(df, mean, decades, genre_counts, scatter, change) -> None:
    meta = json.loads(META_JSON.read_text()) if META_JSON.exists() else {}
    date = meta.get("download_date", "unknown")
    latest = int(df["startYear"].max())
    n_latest = int((df["startYear"] == latest).sum())
    n_latest_1k = int(((df["startYear"] == latest) & (df["numVotes"] >= DEFAULT_MIN_VOTES)).sum())
    median_votes = float(df["numVotes"].median())
    n_qualified = int((df["numVotes"] >= DEFAULT_MIN_VOTES).sum())

    table, info = baseline_table(df, mean)
    sections = []
    for genre in BASELINE_GENRES:
        raw, adj = top_lists(df, genre, mean, DEFAULT_PRIOR_STRENGTH)
        changes = rank_changes(raw, adj)
        sections.append(
            f"### {genre}\n\n**Adjusted top five (m = {DEFAULT_PRIOR_STRENGTH:,})**\n\n{top_table(adj)}\n\n"
            f"**Raw IMDb-rating top five (same ≥1,000-vote pool)**\n\n{top_table(raw)}\n\n"
            f"Overlap: {len(set(raw['tconst']) & set(adj['tconst']))} of 5. Rank changes:\n\n"
            + ("\n".join(changes) if changes else "- None: both orderings give the identical list.")
        )

    n_genres = len(change)
    n_identical = int(change["same_order"].sum())
    n_changed = n_genres - n_identical
    higher = int((change["Adjusted score order"] >= change["Raw IMDb rating order"]).sum())
    avg_overlap = change["overlap"].mean()

    md = f"""# Report: IMDb genre recommender (1990–2026)

Snapshot: IMDb noncommercial datasets downloaded **{date}**. Every number below comes from that
snapshot; re-running `prepare_data.py` and `analyze.py` on a newer download will change them.
This is a data-driven ranking of movie-level averages. It is not a trained model and says nothing
about personalization accuracy.

## Key numbers

- Catalog rows (rated movies, 1990–{latest}, non-adult, ≥1 genre): **{len(df):,}**
- Rows for the latest year ({latest}): **{n_latest:,}**, of which **{n_latest_1k:,}** have ≥{DEFAULT_MIN_VOTES:,} votes.
  Coverage for {latest} depends on the snapshot date and which titles IMDb lists and has ratings for.
- Median vote count across the catalog: **{median_votes:,.0f}** votes
- Titles meeting the {DEFAULT_MIN_VOTES:,}-vote threshold: **{n_qualified:,}** ({n_qualified / len(df):.1%} of the catalog)
- Catalog mean rating C: **{mean:.3f}**

## Figures

1. `reports/figures/1_movies_by_decade.png`: movies by release decade.
   {", ".join(f"{k}: {int(v):,}" for k, v in decades["movies"].items())}.
   The 2020–2026 bucket spans only seven years (and the newest titles are still collecting ratings), so it is labelled
   partial. It holds {decades.loc["2020–2026 (partial)", "movies"] / len(df):.1%} of the catalog; the smallest bucket
   is {decades["movies"].idxmin()} ({decades["movies"].min() / len(df):.1%}), so that era is the least represented.
2. `reports/figures/2_movies_by_genre.png`: movies per genre tag. A multi-genre movie counts in each tag, so the
   total ({int(genre_counts.sum()):,}) exceeds the number of movies ({len(df):,}). Largest tags:
   {", ".join(f"{g} ({int(n):,})" for g, n in genre_counts.head(5).items())}. Smallest:
   {", ".join(f"{g} ({int(n):,})" for g, n in genre_counts.tail(4).items())}.
3. `reports/figures/3_rating_vs_votes.png`: rating vs vote count (log x, random sample, seed {SEED}), with the
   {DEFAULT_MIN_VOTES:,}-vote line. {scatter['share_all_under_threshold']:.1%} of the catalog is under the threshold.
   Of the {scatter['n_9plus']:,} movies rated 9.0 or higher, **{scatter['share_9plus_under_threshold']:.1%}** have fewer than
   {DEFAULT_MIN_VOTES:,} votes, and {scatter['share_8plus_under_threshold']:.1%} of the {scatter['n_8plus']:,} rated 8.0 or higher do.
   The highest raw ratings are mostly based on very few votes.
4. `reports/figures/4_ranking_change_by_genre.png`: median votes of each genre's top five under raw-rating order vs
   adjusted-score order (both on the ≥{DEFAULT_MIN_VOTES:,}-vote pool). Across {n_genres} genres with at least five qualifying
   titles, the lists differ in {n_changed} and are identical in {n_identical}. Average overlap is {avg_overlap:.1f} of 5.
   The adjusted top five has equal or higher median votes in {higher} of {n_genres} genres.
   Median of the per-genre median votes: {change["Raw IMDb rating order"].median():,.0f} (raw order) vs
   {change["Adjusted score order"].median():,.0f} (adjusted order), so the 1,000-vote threshold alone still lets
   barely-qualifying titles reach the top of a raw-rating list.

## Raw rating vs adjusted score for three genres

Baseline = top five by raw IMDb rating among titles with ≥{DEFAULT_MIN_VOTES:,} votes (ties: votes, then IMDb ID).

{(chr(10) * 2).join(sections)}

## Does the conclusion depend on the prior strength?

{table}

Larger m pulls low-vote titles harder toward C, so the adjusted list leans toward titles with more votes.
Smaller m behaves more like the raw order. Read the table for how much each genre's list moves.

## Limits

- IMDb's files give movie-level averages only; there are no individual ratings, views, reviews, streaming
  availability or dub-language data. Votes are rating votes, not views.
- The 1,000-vote threshold and m = {DEFAULT_PRIOR_STRENGTH:,} are design choices, not IMDb rules.
- No claim is made about improved personalization accuracy. A small human check can show whether the lists
  feel useful; it cannot prove general accuracy. For personalization, evaluate a model on MovieLens ratings as a
  separate experiment.
"""
    REPORT_MD.write_text(md)


def main() -> int:
    if not OUT_CSV.exists():
        print(f"Missing {OUT_CSV}. Run prepare_data.py first.", file=sys.stderr)
        return 1
    FIG_DIR.mkdir(parents=True, exist_ok=True)
    df = load_catalog(OUT_CSV)
    mean = float(df["averageRating"].mean())

    decades = fig_decades(df)
    genre_counts = fig_genres(df)
    scatter = fig_scatter(df)
    change = fig_ranking_change(df, mean)
    write_report(df, mean, decades, genre_counts, scatter, change)
    print(f"Saved figures to {FIG_DIR}")
    print(f"Wrote {REPORT_MD}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
