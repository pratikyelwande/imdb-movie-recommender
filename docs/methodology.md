# Catalog preparation and ranking

Run commands from the [project root](../README.md).

## Data source and download date

Official page: <https://developer.imdb.com/non-commercial-datasets/>

- <https://datasets.imdbws.com/title.basics.tsv.gz>
- <https://datasets.imdbws.com/title.ratings.tsv.gz>

The data is for personal, noncommercial use under IMDb's terms. **Raw and processed files are not in this
repository** (`data/` is git-ignored). `prepare_data.py --download` writes the UTC download date to
`data/raw/DOWNLOAD_DATE.txt` and `data/metadata.json`. The snapshot used for the numbers in this README and in
`reports/report.md` was downloaded **2026-12-17**.

## What `prepare_data.py` does

- Reads `title.basics` in chunks with pandas. `\N` is treated as missing, and quote characters in titles are left alone.
- Converts year and runtime to numbers. Keeps `titleType == "movie"` with a start year of 1990–2026 inclusive.
- Excludes adult titles (`isAdult == 1`) unless `--include-adult` is passed.
- Joins on the unique `tconst`. Keeps titles with a numeric rating from 1–10, more than 0 votes and at least one genre.
  Missing runtime does not drop a movie.
- Writes `data/movies_1990_2026.csv` with `tconst, primaryTitle, startYear, runtimeMinutes, genres, averageRating, numVotes`.
- Checks for duplicate IDs, invalid ratings and missing fields. Prints the rows lost at each filter and the counts per
  year (also saved in `data/prepare_report.txt`). Coverage of 2026 depends on the snapshot and what IMDb has rated.

Snapshot result: 13,075,277 basics rows → 763,986 movies → 436,782 in 1990–2026 → 433,925 non-adult →
407,123 with a genre → **239,206** with a rating (the final catalog).

## How ranking works

1. The input is trimmed and case-insensitive, and `-`/`_` count as spaces. `sci fi`, `scifi`, `science fiction`
   and `Sci-Fi` all map to `Sci-Fi`. Plurals such as `thrillers` also work.
2. The filter is an **exact tag match** on the comma-separated genres. `Crime,Drama,Thriller` matches Thriller;
   `Drama` does not. A different genre never fills the list.
3. A **minimum of 1,000 votes** (a design choice, not an IMDb rule). If nothing qualifies, the program says which
   filter removed the titles. It does not quietly lower the threshold.
4. Adjusted score, with R = IMDb rating, v = votes, C = mean rating of the cleaned catalog and m = 2,500:

   `score = (v × R + m × C) / (v + m)`

   This pulls ratings with few votes toward the catalog average. It is this project's score, not IMDb's formula.
5. Sort by score, then votes, then IMDb ID. The IMDb rating, vote count and link are printed beside the score.

### Optional flags (the prompt stays a single question)

| Flag | Meaning |
|---|---|
| `--from-year 2010 --to-year 2026` | Inclusive, limited to 1990–2026. |
| `--min-rating 7.5` | Filters on the **original** IMDb rating, not the adjusted score. |
| `--min-votes 1000` | Filters on IMDb votes (default 1,000). |
| `--max-minutes 120` | Excludes unknown runtimes only when this flag is used. |
| `--top 10` | Number of results (default 5). Fewer are shown if fewer match. |
| `--sort` | `recommended` (default), `highest-rated`, `most-voted`, `newest`, `oldest`. Ties: votes (desc), then IMDb ID. |
| `--prior-strength` | `m` in the formula, for experiments (default 2500). |
| `--genre` | Skips the prompt, for scripts and tests only. |

```bash
python recommend.py --min-rating 7.5 --sort most-voted
python recommend.py --from-year 2010 --max-minutes 120 --sort newest --top 10
```

"IMDb votes" and "most-voted" count **rating votes**. They are not views. The public files contain no written
reviews, review counts, views, streaming availability or dub languages, so those filters are not offered and
aren't inferred from votes, genre or original language. Each result links to its IMDb page, where reviews can be read.

## Real output

`printf 'Thriller\n' | python recommend.py` on the 2026-12-17 snapshot:

```text
Top 5 Thriller movies (1990–2026)
Sort:    recommended (vote-adjusted score)
Filters: years 1990-2026; IMDb votes >= 1,000
Matches: 6,451 movies qualify; showing 5

Rank  Movie (Year)                                   IMDb rating  IMDb votes  Ranking score
-------------------------------------------------------------------------------------------
1     Inception (2010)                                       8.8   2,898,381           8.80
      Genres: Adventure,Sci-Fi,Thriller
      https://www.imdb.com/title/tt1375666/
2     Fight Club (1999)                                      8.8   2,692,565           8.80
      Genres: Crime,Drama,Thriller
      https://www.imdb.com/title/tt0137523/
3     Kill Bill: The Whole Bloody Affair (2004)              8.7      73,619           8.62
      Genres: Action,Crime,Thriller
      https://www.imdb.com/title/tt6019206/
4     Mirror Game (2016)                                     8.8      31,255           8.61
      Genres: Crime,Mystery,Thriller
      https://www.imdb.com/title/tt5354160/
5     The Departed (2006)                                    8.5   1,594,950           8.50
      Genres: Crime,Drama,Thriller
      https://www.imdb.com/title/tt0407887/

Ranking score = (v*R + m*C)/(v + m), m=2,500, C=catalog mean rating. Votes are IMDb rating votes, not views.
```

Several 9+ rated titles are absent from this list because they have only a few thousand votes. See the report below.

## Analysis (Seaborn)

`python analyze.py` saves four PNGs to `reports/figures/` and writes `reports/report.md`. The report gives the
catalog row count, 2026 counts, the median vote count, titles whose rank changed, a raw-vs-adjusted comparison
for Thriller, Comedy and Sci-Fi, and a prior-strength sensitivity table.

Findings on this snapshot (see the [full report](../reports/report.md)):

- The catalog has 239,206 movies. The median movie has only 74 votes, and just 15.7% reach 1,000 votes.
- 2026 has 7,417 rated movies; 934 of them have at least 1,000 votes.
- 98.4% of movies rated 9.0 or higher have fewer than 1,000 votes.
- For Thriller, the raw-rating top five (9.2–9.9 rated, about 1,000–2,500 votes each) shares **no title** with the
  adjusted top five. Fight Club, Inception and The Departed enter, and "Dashami (2026)" (9.9, 1,012 votes) drops out.
- In Sci-Fi the lists mostly agree (4 of 5 overlap), so the adjustment changes little there.

Figures: `1_movies_by_decade.png`, `2_movies_by_genre.png`, `3_rating_vs_votes.png`, `4_ranking_change_by_genre.png`.

## Tests

`python -m unittest discover -s tests -v` covers:

- the formula, the vote threshold and tie-breaking on a tiny made-up dataset;
- the five-result cap with thousands of matches;
- spelling variants and aliases, exact-tag matching, and unknown genres;
- combined filters, invalid year ranges, missing runtimes, and `most-voted` sorting by votes rather than rating;
- the cleaning pipeline on small made-up IMDb-style files;
- data rules on the real catalog, when it exists.

## Limits

- Averages are movie-level, so there is no personalization. A small human check can show whether the lists feel
  useful; it can't prove general accuracy.
- The 1,000-vote threshold and m = 2,500 are design choices.
- Later extension: train and evaluate a MovieLens model on individual ratings as a separate experiment,
  leaving this one-genre interface unchanged.

