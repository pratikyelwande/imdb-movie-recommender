#!/usr/bin/env python3
"""Ask for one genre, print top movies (1990-2026) ranked from IMDb ratings + votes.

    python recommend.py
    python recommend.py --min-rating 7.5 --sort most-voted
    python recommend.py --from-year 2010 --max-minutes 120 --sort newest --top 10

The default flow asks exactly one question ("Genre: "). Everything else is an
optional flag. This is a data-driven ranking, not a trained ML model.
"""
from __future__ import annotations

import argparse
import re
import sys
from pathlib import Path

import pandas as pd

from prepare_data import MAX_YEAR, MIN_YEAR, OUT_CSV

DEFAULT_MIN_VOTES = 1000
DEFAULT_PRIOR_STRENGTH = 2500  # "m" in the score formula
DEFAULT_TOP = 5
SORT_CHOICES = ["recommended", "highest-rated", "most-voted", "newest", "oldest"]

# Common spellings -> IMDb genre tag. Keys are in normalized form (see normalize_text).
GENRE_ALIASES = {
    "sci fi": "Sci-Fi",
    "scifi": "Sci-Fi",
    "sf": "Sci-Fi",
    "science fiction": "Sci-Fi",
    "sci-fi": "Sci-Fi",
    "film noir": "Film-Noir",
    "noir": "Film-Noir",
    "doc": "Documentary",
    "documentaries": "Documentary",
    "docu": "Documentary",
    "thrillers": "Thriller",
    "comedies": "Comedy",
    "dramas": "Drama",
    "horrors": "Horror",
    "romantic": "Romance",
    "musicals": "Musical",
    "mysteries": "Mystery",
    "westerns": "Western",
    "biography": "Biography",
    "bio": "Biography",
    "biopic": "Biography",
    "animated": "Animation",
    "cartoon": "Animation",
    "kids": "Family",
    "action adventure": None,  # ambiguous: two genres, not one -> treated as unknown
}


# --------------------------------------------------------------------------- #
# Core logic (pure functions, covered by tests/test_recommend.py)
# --------------------------------------------------------------------------- #
def normalize_text(text: str) -> str:
    """Trim, lowercase, turn '-' and '_' into spaces, collapse whitespace."""
    return re.sub(r"\s+", " ", re.sub(r"[-_]+", " ", str(text))).strip().lower()


def genre_list(genres_field) -> list[str]:
    if genres_field is None or (isinstance(genres_field, float) and pd.isna(genres_field)):
        return []
    return [g.strip() for g in str(genres_field).split(",") if g.strip()]


def valid_genres(df: pd.DataFrame) -> list[str]:
    """Sorted list of genre tags that actually occur in the local data."""
    tags = df["genres"].str.split(",").explode().str.strip()
    return sorted(t for t in tags.dropna().unique() if t)


def resolve_genre(user_text: str, valid: list[str]) -> str | None:
    """Map free text such as 'thriller' or 'sci fi' to an exact IMDb tag, or None."""
    key = normalize_text(user_text)
    if not key:
        return None
    by_key = {normalize_text(g): g for g in valid}
    by_key.update({k.replace(" ", ""): g for k, g in list(by_key.items())})
    if key in by_key:
        return by_key[key]
    if key.replace(" ", "") in by_key:
        return by_key[key.replace(" ", "")]
    alias = GENRE_ALIASES.get(key, GENRE_ALIASES.get(key.replace(" ", "")))
    if alias and alias in valid:
        return alias
    return None


def adjusted_score(rating, votes, catalog_mean, prior_strength=DEFAULT_PRIOR_STRENGTH):
    """score = (v*R + m*C) / (v + m).  Works on scalars or pandas Series."""
    return (votes * rating + prior_strength * catalog_mean) / (votes + prior_strength)


def with_scores(df: pd.DataFrame, catalog_mean: float, prior_strength: float = DEFAULT_PRIOR_STRENGTH) -> pd.DataFrame:
    out = df.copy()
    out["score"] = adjusted_score(
        out["averageRating"].astype(float), out["numVotes"].astype(float), catalog_mean, prior_strength
    )
    return out


def has_genre(df: pd.DataFrame, genre: str) -> pd.Series:
    """Exact tag match on the comma-separated genre field (Drama never matches Thriller)."""
    return df["genres"].apply(lambda s: genre in genre_list(s))


def apply_filters(
    df: pd.DataFrame,
    genre: str,
    from_year: int = MIN_YEAR,
    to_year: int = MAX_YEAR,
    min_rating: float | None = None,
    min_votes: int = DEFAULT_MIN_VOTES,
    max_minutes: int | None = None,
) -> pd.DataFrame:
    """Filter using the ORIGINAL IMDb rating/votes (never the adjusted score)."""
    mask = has_genre(df, genre)
    mask &= df["startYear"].between(from_year, to_year)
    mask &= df["numVotes"] >= min_votes
    if min_rating is not None:
        mask &= df["averageRating"] >= min_rating
    if max_minutes is not None:  # unknown runtimes are excluded only when this is active
        mask &= df["runtimeMinutes"].notna() & (df["runtimeMinutes"] <= max_minutes)
    return df[mask]


def sort_movies(df: pd.DataFrame, sort: str = "recommended") -> pd.DataFrame:
    """Deterministic ordering. Ties -> more votes -> IMDb ID (ascending)."""
    if sort not in SORT_CHOICES:
        raise ValueError(f"unknown sort {sort!r}")
    d = df.copy()
    d["_score"] = d["score"].round(9) if "score" in d else 0.0
    keys = {
        "recommended": (["_score", "numVotes", "tconst"], [False, False, True]),
        "highest-rated": (["averageRating", "numVotes", "tconst"], [False, False, True]),
        "most-voted": (["numVotes", "tconst"], [False, True]),
        "newest": (["startYear", "numVotes", "tconst"], [False, False, True]),
        "oldest": (["startYear", "numVotes", "tconst"], [True, False, True]),
    }[sort]
    return d.sort_values(keys[0], ascending=keys[1], kind="mergesort").drop(columns="_score")


def recommend(
    df: pd.DataFrame,
    genre: str,
    top: int = DEFAULT_TOP,
    sort: str = "recommended",
    prior_strength: float = DEFAULT_PRIOR_STRENGTH,
    catalog_mean: float | None = None,
    **filters,
) -> pd.DataFrame:
    """Return at most `top` rows for an already-resolved genre tag."""
    if catalog_mean is None:
        catalog_mean = float(df["averageRating"].mean())
    matched = apply_filters(df, genre, **filters)
    matched = with_scores(matched, catalog_mean, prior_strength)
    return sort_movies(matched, sort).head(top)


def explain_empty(df: pd.DataFrame, genre: str, args) -> str:
    """Say which filter removed everything, step by step (never silently relax)."""
    n_genre = int(has_genre(df, genre).sum())
    lines = [f"No {genre} movies qualify with the current settings."]
    lines.append(f"  - {n_genre:,} movies in the catalog are tagged {genre}.")
    steps = [
        (f"released {args.from_year}-{args.to_year}", dict(min_votes=0)),
        (f"with at least {args.min_votes:,} IMDb votes", dict(min_votes=args.min_votes)),
    ]
    if args.min_rating is not None:
        steps.append((f"with IMDb rating >= {args.min_rating}", dict(min_votes=args.min_votes, min_rating=args.min_rating)))
    if args.max_minutes is not None:
        steps.append(
            (
                f"with a known runtime <= {args.max_minutes} min",
                dict(min_votes=args.min_votes, min_rating=args.min_rating, max_minutes=args.max_minutes),
            )
        )
    for label, extra in steps:
        n = len(apply_filters(df, genre, args.from_year, args.to_year, **extra))
        lines.append(f"  - {n:,} remain {label}.")
    lines.append("The vote threshold and other filters were not relaxed. Loosen them with the flags below if you want:")
    lines.append("  --min-votes N   --min-rating X   --from-year Y   --to-year Y   --max-minutes N")
    return "\n".join(lines)


# --------------------------------------------------------------------------- #
# Presentation
# --------------------------------------------------------------------------- #
def active_filters_text(args) -> str:
    parts = [f"years {args.from_year}-{args.to_year}", f"IMDb votes >= {args.min_votes:,}"]
    if args.min_rating is not None:
        parts.append(f"IMDb rating >= {args.min_rating}")
    if args.max_minutes is not None:
        parts.append(f"runtime <= {args.max_minutes} min (unknown runtimes excluded)")
    return "; ".join(parts)


SORT_LABELS = {
    "recommended": "recommended (vote-adjusted score)",
    "highest-rated": "highest-rated (IMDb average rating)",
    "most-voted": "most-voted (IMDb vote count)",
    "newest": "newest (release year)",
    "oldest": "oldest (release year)",
}


def truncate(text: str, width: int) -> str:
    return text if len(text) <= width else text[: width - 1] + "…"


def format_results(results: pd.DataFrame, genre: str, args, n_matches: int) -> str:
    title = f"Top {len(results)} {genre} movies ({args.from_year}–{args.to_year})"
    if len(results) < args.top:
        title += f"  [only {len(results)} qualified]"
    lines = [
        "",
        title,
        f"Sort:    {SORT_LABELS[args.sort]}",
        f"Filters: {active_filters_text(args)}",
        f"Matches: {n_matches:,} movies qualify; showing {len(results)}",
        "",
    ]
    header = f"{'Rank':<5} {'Movie (Year)':<46} {'IMDb rating':>11} {'IMDb votes':>11} {'Ranking score':>14}"
    lines += [header, "-" * len(header)]
    for rank, row in enumerate(results.itertuples(index=False), start=1):
        name = f"{truncate(row.primaryTitle, 40)} ({int(row.startYear)})"
        lines.append(
            f"{rank:<5} {name:<46} {row.averageRating:>11.1f} {int(row.numVotes):>11,} {row.score:>14.2f}"
        )
        others = [g for g in genre_list(row.genres) if g != genre]
        lines.append(f"      Genres: {row.genres}" + ("" if others else " (no other genres)"))
        lines.append(f"      https://www.imdb.com/title/{row.tconst}/")
    lines.append("")
    note = (
        "Ranking score = (v*R + m*C)/(v + m), m=%s, C=catalog mean rating. "
        "Votes are IMDb rating votes, not views." % f"{args.prior_strength:,.0f}"
    )
    lines.append(note)
    if args.sort != "recommended":
        lines.append(f"Order above follows '{args.sort}'; the Ranking score is shown for reference.")
    return "\n".join(lines)


# --------------------------------------------------------------------------- #
# CLI
# --------------------------------------------------------------------------- #
def build_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(
        description="Prompts for one genre and prints top-rated movies (1990-2026) from local IMDb data.",
        epilog="Vote counts are IMDb rating votes; they are not views. IMDb's public files have no "
        "reviews, views, streaming availability or dub languages.",
    )
    p.add_argument("--from-year", type=int, default=MIN_YEAR, help=f"first release year, {MIN_YEAR}-{MAX_YEAR} (default {MIN_YEAR})")
    p.add_argument("--to-year", type=int, default=MAX_YEAR, help=f"last release year, {MIN_YEAR}-{MAX_YEAR} (default {MAX_YEAR})")
    p.add_argument("--min-rating", type=float, default=None, help="minimum ORIGINAL IMDb rating (1-10)")
    p.add_argument("--min-votes", type=int, default=DEFAULT_MIN_VOTES, help=f"minimum IMDb votes (default {DEFAULT_MIN_VOTES})")
    p.add_argument("--max-minutes", type=int, default=None, help="maximum runtime; unknown runtimes are excluded when set")
    p.add_argument("--top", type=int, default=DEFAULT_TOP, help=f"number of results (default {DEFAULT_TOP})")
    p.add_argument("--sort", choices=SORT_CHOICES, default="recommended", help="ordering (default recommended)")
    p.add_argument("--prior-strength", type=float, default=DEFAULT_PRIOR_STRENGTH, help=f"m in the score formula (default {DEFAULT_PRIOR_STRENGTH})")
    p.add_argument("--data", type=Path, default=OUT_CSV, help="path to the prepared catalog CSV")
    p.add_argument("--genre", default=None, help="skip the prompt (for scripts/tests); normal use is to type it at the prompt")
    return p


def validate_args(parser: argparse.ArgumentParser, a: argparse.Namespace) -> None:
    for name in ("from_year", "to_year"):
        if not MIN_YEAR <= getattr(a, name) <= MAX_YEAR:
            parser.error(f"--{name.replace('_', '-')} must be between {MIN_YEAR} and {MAX_YEAR}")
    if a.from_year > a.to_year:
        parser.error(f"--from-year ({a.from_year}) cannot be after --to-year ({a.to_year})")
    if a.min_rating is not None and not 1 <= a.min_rating <= 10:
        parser.error("--min-rating must be between 1 and 10")
    if a.min_votes < 0:
        parser.error("--min-votes cannot be negative")
    if a.max_minutes is not None and a.max_minutes <= 0:
        parser.error("--max-minutes must be positive")
    if a.top < 1:
        parser.error("--top must be at least 1")
    if a.prior_strength < 0:
        parser.error("--prior-strength cannot be negative")


def load_catalog(path: Path) -> pd.DataFrame:
    df = pd.read_csv(path, dtype={"tconst": str, "primaryTitle": str, "genres": str})
    df["startYear"] = pd.to_numeric(df["startYear"], errors="coerce").astype("Int64")
    df["runtimeMinutes"] = pd.to_numeric(df["runtimeMinutes"], errors="coerce")
    return df


def main(argv: list[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    validate_args(parser, args)

    if not args.data.exists():
        print(f"Catalog not found: {args.data}\nBuild it first with: python prepare_data.py --download", file=sys.stderr)
        return 1
    df = load_catalog(args.data)
    valid = valid_genres(df)

    if args.genre is not None:
        raw = args.genre
    else:
        try:
            raw = input("Genre: ")
        except EOFError:
            print("\nNo genre entered.", file=sys.stderr)
            return 1

    genre = resolve_genre(raw, valid)
    if genre is None:
        shown = raw.strip() or "(empty)"
        print(f"\nUnknown genre: {shown}")
        print("Valid genres in the local data:")
        print("  " + ", ".join(valid))
        return 2

    catalog_mean = float(df["averageRating"].mean())
    matched = apply_filters(df, genre, args.from_year, args.to_year, args.min_rating, args.min_votes, args.max_minutes)
    if matched.empty:
        print("\n" + explain_empty(df, genre, args))
        return 0
    results = recommend(
        df,
        genre,
        top=args.top,
        sort=args.sort,
        prior_strength=args.prior_strength,
        catalog_mean=catalog_mean,
        from_year=args.from_year,
        to_year=args.to_year,
        min_rating=args.min_rating,
        min_votes=args.min_votes,
        max_minutes=args.max_minutes,
    )
    print(format_results(results, genre, args, len(matched)))
    return 0


if __name__ == "__main__":
    sys.exit(main())
