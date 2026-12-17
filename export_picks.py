"""Build the browser's genre lists with the CLI's ranking and vote threshold."""
import json

from prepare_data import ROOT, OUT_CSV
from recommend import DEFAULT_MIN_VOTES, load_catalog, sort_movies, with_scores


def main():
    if not OUT_CSV.exists():
        raise SystemExit("Missing catalog. Run python prepare_data.py --download first.")
    catalog = load_catalog(OUT_CSV)
    eligible = catalog[catalog.numVotes >= DEFAULT_MIN_VOTES]
    movies = with_scores(eligible, catalog.averageRating.mean())
    movies["genre"] = movies.genres.str.split(",")
    ranked = sort_movies(movies).explode("genre")
    picks = {
        genre: json.loads(group.head(10).drop(columns="genre").to_json(orient="records"))
        for genre, group in ranked.groupby("genre")
    }
    if not picks:
        raise SystemExit("No movies meet the minimum vote threshold.")
    (ROOT / "src/picks.json").write_text(json.dumps(picks), encoding="utf-8")


if __name__ == "__main__":
    main()
