#!/usr/bin/env python3
"""Build the local movie catalog (1990-2026) from IMDb's noncommercial datasets.

Usage:
    python prepare_data.py --download      # fetch the two files, then build
    python prepare_data.py                 # build from files already in data/raw/

Inputs  (data/raw/):  title.basics.tsv.gz, title.ratings.tsv.gz
Outputs (data/):      movies_1990_2026.csv, metadata.json, prepare_report.txt

Official dataset page: https://developer.imdb.com/non-commercial-datasets/
"""
from __future__ import annotations

import argparse
import csv
import datetime as dt
import json
import sys
import urllib.request
from pathlib import Path

import pandas as pd

MIN_YEAR = 1990
MAX_YEAR = 2026

ROOT = Path(__file__).resolve().parent
RAW_DIR = ROOT / "data" / "raw"
OUT_CSV = ROOT / "data" / "movies_1990_2026.csv"
META_JSON = ROOT / "data" / "metadata.json"
REPORT_TXT = ROOT / "data" / "prepare_report.txt"

BASE_URL = "https://datasets.imdbws.com/"
BASICS_NAME = "title.basics.tsv.gz"
RATINGS_NAME = "title.ratings.tsv.gz"

OUTPUT_COLUMNS = [
    "tconst",
    "primaryTitle",
    "startYear",
    "runtimeMinutes",
    "genres",
    "averageRating",
    "numVotes",
]

# Shared read options. IMDb uses \N for missing values; titles may contain quote
# characters, so quoting must be disabled. keep_default_na=False stops titles
# such as "None" or "NA" from being turned into NaN.
READ_KWARGS = dict(
    sep="\t",
    na_values=["\\N"],
    keep_default_na=False,
    quoting=csv.QUOTE_NONE,
    dtype=str,
    encoding="utf-8",
)


def download(raw_dir: Path = RAW_DIR) -> str:
    """Download both files and record the UTC download date."""
    raw_dir.mkdir(parents=True, exist_ok=True)
    for name in (BASICS_NAME, RATINGS_NAME):
        url = BASE_URL + name
        dest = raw_dir / name
        print(f"Downloading {url} ...")
        urllib.request.urlretrieve(url, dest)
        print(f"  saved {dest} ({dest.stat().st_size / 1e6:.1f} MB)")
    date = dt.datetime.now(dt.timezone.utc).date().isoformat()
    (raw_dir / "DOWNLOAD_DATE.txt").write_text(date + "\n")
    return date


def download_date(raw_dir: Path = RAW_DIR) -> str:
    marker = raw_dir / "DOWNLOAD_DATE.txt"
    if marker.exists():
        return marker.read_text().strip()
    ratings = raw_dir / RATINGS_NAME
    if ratings.exists():  # fall back to the file's modification time
        ts = dt.datetime.fromtimestamp(ratings.stat().st_mtime, dt.timezone.utc)
        return ts.date().isoformat() + " (file mtime; run --download to record exactly)"
    return "unknown"


def load_ratings(path: Path, counts: dict) -> pd.DataFrame:
    ratings = pd.read_csv(path, **READ_KWARGS)
    counts["ratings rows read"] = len(ratings)
    ratings["averageRating"] = pd.to_numeric(ratings["averageRating"], errors="coerce")
    ratings["numVotes"] = pd.to_numeric(ratings["numVotes"], errors="coerce")
    dupes = int(ratings["tconst"].duplicated().sum())
    counts["ratings duplicate IDs dropped"] = dupes
    if dupes:
        ratings = ratings.drop_duplicates("tconst", keep="first")
    return ratings


def build_catalog(
    basics_path: Path,
    ratings_path: Path,
    chunksize: int = 500_000,
    include_adult: bool = False,
    min_year: int = MIN_YEAR,
    max_year: int = MAX_YEAR,
) -> tuple[pd.DataFrame, dict]:
    """Return (catalog, ordered counts of rows kept/lost at each filter)."""
    counts: dict[str, int] = {}
    ratings = load_ratings(ratings_path, counts)

    steps = [
        "basics rows read",
        "titleType == movie",
        f"year {min_year}-{max_year}",
        "not adult" if not include_adult else "adult titles kept",
        "has at least one genre",
        "joined with a ratings row",
        "rating numeric and within 1-10",
        "vote count > 0",
    ]
    totals = {s: 0 for s in steps}
    kept_parts = []
    cols = ["tconst", "titleType", "primaryTitle", "isAdult", "startYear", "runtimeMinutes", "genres"]

    reader = pd.read_csv(basics_path, usecols=cols, chunksize=chunksize, **READ_KWARGS)
    for chunk in reader:
        totals[steps[0]] += len(chunk)

        chunk = chunk[chunk["titleType"] == "movie"]
        totals[steps[1]] += len(chunk)

        chunk = chunk.copy()
        chunk["startYear"] = pd.to_numeric(chunk["startYear"], errors="coerce")
        chunk["runtimeMinutes"] = pd.to_numeric(chunk["runtimeMinutes"], errors="coerce")
        chunk["isAdult"] = pd.to_numeric(chunk["isAdult"], errors="coerce")
        chunk = chunk[chunk["startYear"].between(min_year, max_year)]
        totals[steps[2]] += len(chunk)

        if not include_adult:
            chunk = chunk[chunk["isAdult"] != 1]
        totals[steps[3]] += len(chunk)

        chunk = chunk[chunk["genres"].notna() & (chunk["genres"].str.strip() != "")]
        totals[steps[4]] += len(chunk)

        chunk = chunk.merge(ratings, on="tconst", how="inner")
        totals[steps[5]] += len(chunk)

        chunk = chunk[chunk["averageRating"].between(1, 10)]
        totals[steps[6]] += len(chunk)

        chunk = chunk[chunk["numVotes"] > 0]
        totals[steps[7]] += len(chunk)

        kept_parts.append(chunk)

    counts.update(totals)
    df = pd.concat(kept_parts, ignore_index=True) if kept_parts else pd.DataFrame(columns=cols)

    dupes = int(df["tconst"].duplicated().sum())
    counts["basics duplicate IDs dropped"] = dupes
    if dupes:
        df = df.drop_duplicates("tconst", keep="first")
    counts["FINAL catalog rows"] = len(df)

    df["startYear"] = df["startYear"].astype("Int64")
    df["runtimeMinutes"] = df["runtimeMinutes"].round().astype("Int64")
    df["numVotes"] = df["numVotes"].astype("Int64")
    df["genres"] = df["genres"].str.strip()
    df = df[OUTPUT_COLUMNS].sort_values("tconst").reset_index(drop=True)
    return df, counts


def quality_checks(df: pd.DataFrame) -> list[str]:
    """Return a list of human-readable problems (empty list = all good)."""
    problems = []
    if df["tconst"].duplicated().any():
        problems.append("duplicate tconst values")
    if not df["averageRating"].between(1, 10).all():
        problems.append("ratings outside 1-10")
    if not (df["numVotes"] > 0).all():
        problems.append("non-positive vote counts")
    if not df["startYear"].between(MIN_YEAR, MAX_YEAR).all():
        problems.append("years outside range")
    for col in ("tconst", "primaryTitle", "startYear", "genres", "averageRating", "numVotes"):
        n = int(df[col].isna().sum())
        if n:
            problems.append(f"{n} missing values in {col}")
    return problems


def format_report(df: pd.DataFrame, counts: dict, date: str, problems: list[str]) -> str:
    lines = [f"IMDb snapshot downloaded: {date}", "", "Rows at each step", "-----------------"]
    prev = None
    for key, val in counts.items():
        if prev is not None and key in _STEP_KEYS and val != prev:
            lines.append(f"{key:<42}{val:>12,}   (lost {prev - val:,})")
        else:
            lines.append(f"{key:<42}{val:>12,}")
        if key in _STEP_KEYS:
            prev = val
    lines += ["", "Missing values in final catalog", "-------------------------------"]
    for col in OUTPUT_COLUMNS:
        lines.append(f"{col:<20}{int(df[col].isna().sum()):>10,}")
    lines += ["", "Data checks: " + ("all passed" if not problems else "; ".join(problems))]
    lines += ["", "Movies per release year", "-----------------------"]
    for year, n in df["startYear"].value_counts().sort_index().items():
        lines.append(f"{int(year)}  {n:>7,}")
    return "\n".join(lines)


_STEP_KEYS = {
    "basics rows read",
    "titleType == movie",
    f"year {MIN_YEAR}-{MAX_YEAR}",
    "not adult",
    "adult titles kept",
    "has at least one genre",
    "joined with a ratings row",
    "rating numeric and within 1-10",
    "vote count > 0",
}


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Build data/movies_1990_2026.csv from IMDb datasets.")
    parser.add_argument("--download", action="store_true", help="download the IMDb files first")
    parser.add_argument("--include-adult", action="store_true", help="keep adult titles (excluded by default)")
    parser.add_argument("--chunksize", type=int, default=500_000, help="rows per chunk for title.basics")
    args = parser.parse_args(argv)

    date = download() if args.download else download_date()
    basics, ratings = RAW_DIR / BASICS_NAME, RAW_DIR / RATINGS_NAME
    for p in (basics, ratings):
        if not p.exists():
            print(f"Missing {p}. Run: python prepare_data.py --download", file=sys.stderr)
            return 1

    df, counts = build_catalog(basics, ratings, args.chunksize, args.include_adult)
    problems = quality_checks(df)

    OUT_CSV.parent.mkdir(parents=True, exist_ok=True)
    df.to_csv(OUT_CSV, index=False)
    report = format_report(df, counts, date, problems)
    REPORT_TXT.write_text(report + "\n")
    META_JSON.write_text(
        json.dumps(
            {"download_date": date, "rows": len(df), "counts": counts, "include_adult": args.include_adult},
            indent=2,
        )
        + "\n"
    )
    print(report)
    print(f"\nWrote {OUT_CSV} ({len(df):,} rows)")
    return 1 if problems else 0


if __name__ == "__main__":
    sys.exit(main())
