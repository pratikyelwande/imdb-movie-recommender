# Report: IMDb genre recommender (1990–2026)

Snapshot: IMDb noncommercial datasets downloaded **2026-12-17**. Every number below comes from that
snapshot; re-running `prepare_data.py` and `analyze.py` on a newer download will change them.
This is a data-driven ranking of movie-level averages. It is not a trained model and says nothing
about personalization accuracy.

## Key numbers

- Catalog rows (rated movies, 1990–2026, non-adult, ≥1 genre): **239,206**
- Rows for the latest year (2026): **7,417**, of which **934** have ≥1,000 votes.
  Coverage for 2026 depends on the snapshot date and which titles IMDb lists and has ratings for.
- Median vote count across the catalog: **74** votes
- Titles meeting the 1,000-vote threshold: **37,652** (15.7% of the catalog)
- Catalog mean rating C: **6.207**

## Figures

1. `reports/figures/1_movies_by_decade.png`: movies by release decade.
   1990s: 25,642, 2000s: 47,175, 2010s: 94,702, 2020–2026 (partial): 71,687.
   The 2020–2026 bucket spans only seven years (and the newest titles are still collecting ratings), so it is labelled
   partial. It holds 30.0% of the catalog; the smallest bucket
   is 1990s (10.7%), so that era is the least represented.
2. `reports/figures/2_movies_by_genre.png`: movies per genre tag. A multi-genre movie counts in each tag, so the
   total (413,783) exceeds the number of movies (239,206). Largest tags:
   Drama (102,535), Comedy (55,627), Documentary (54,260), Thriller (25,485), Action (24,848). Smallest:
   News (680), Reality-TV (98), Talk-Show (29), Game-Show (3).
3. `reports/figures/3_rating_vs_votes.png`: rating vs vote count (log x, random sample, seed 42), with the
   1,000-vote line. 84.3% of the catalog is under the threshold.
   Of the 4,255 movies rated 9.0 or higher, **98.4%** have fewer than
   1,000 votes, and 94.9% of the 26,286 rated 8.0 or higher do.
   The highest raw ratings are mostly based on very few votes.
4. `reports/figures/4_ranking_change_by_genre.png`: median votes of each genre's top five under raw-rating order vs
   adjusted-score order (both on the ≥1,000-vote pool). Across 22 genres with at least five qualifying
   titles, the lists differ in 21 and are identical in 1. Average overlap is 1.5 of 5.
   The adjusted top five has equal or higher median votes in 22 of 22 genres.
   Median of the per-genre median votes: 2,748 (raw order) vs
   99,388 (adjusted order), so the 1,000-vote threshold alone still lets
   barely-qualifying titles reach the top of a raw-rating list.

## Raw rating vs adjusted score for three genres

Baseline = top five by raw IMDb rating among titles with ≥1,000 votes (ties: votes, then IMDb ID).

### Thriller

**Adjusted top five (m = 2,500)**

| # | Title | IMDb rating | IMDb votes | Adjusted score |
|---:|---|---:|---:|---:|
| 1 | Inception (2010) | 8.8 | 2,898,381 | 8.80 |
| 2 | Fight Club (1999) | 8.8 | 2,692,565 | 8.80 |
| 3 | Kill Bill: The Whole Bloody Affair (2004) | 8.7 | 73,619 | 8.62 |
| 4 | Mirror Game (2016) | 8.8 | 31,255 | 8.61 |
| 5 | The Departed (2006) | 8.5 | 1,594,950 | 8.50 |

**Raw IMDb-rating top five (same ≥1,000-vote pool)**

| # | Title | IMDb rating | IMDb votes | Adjusted score |
|---:|---|---:|---:|---:|
| 1 | Dashami (2026) | 9.9 | 1,012 | 7.27 |
| 2 | In Medias Res (2011) | 9.8 | 1,180 | 7.36 |
| 3 | Manjar (2026) | 9.5 | 2,465 | 7.84 |
| 4 | The Breaking News (2026) | 9.3 | 1,839 | 7.52 |
| 5 | Maya Lady (2026) | 9.2 | 2,041 | 7.55 |

Overlap: 0 of 5. Rank changes:

- Inception (2010), 8.8 from 2,898,381 votes: adjusted #1, not in the raw top five
- Fight Club (1999), 8.8 from 2,692,565 votes: adjusted #2, not in the raw top five
- Kill Bill: The Whole Bloody Affair (2004), 8.7 from 73,619 votes: adjusted #3, not in the raw top five
- Mirror Game (2016), 8.8 from 31,255 votes: adjusted #4, not in the raw top five
- The Departed (2006), 8.5 from 1,594,950 votes: adjusted #5, not in the raw top five
- Dashami (2026), 9.9 from 1,012 votes: raw #1 → dropped out of adjusted top five
- In Medias Res (2011), 9.8 from 1,180 votes: raw #2 → dropped out of adjusted top five
- Manjar (2026), 9.5 from 2,465 votes: raw #3 → dropped out of adjusted top five
- The Breaking News (2026), 9.3 from 1,839 votes: raw #4 → dropped out of adjusted top five
- Maya Lady (2026), 9.2 from 2,041 votes: raw #5 → dropped out of adjusted top five

### Comedy

**Adjusted top five (m = 2,500)**

| # | Title | IMDb rating | IMDb votes | Adjusted score |
|---:|---|---:|---:|---:|
| 1 | Life Is Beautiful (1997) | 8.6 | 829,934 | 8.59 |
| 2 | Om Ka Hari (2026) | 9.7 | 5,042 | 8.54 |
| 3 | You Can See Everything (2026) | 8.6 | 91,606 | 8.54 |
| 4 | The Intouchables (2011) | 8.5 | 1,051,740 | 8.49 |
| 5 | 777 Charlie (2022) | 8.6 | 49,285 | 8.48 |

**Raw IMDb-rating top five (same ≥1,000-vote pool)**

| # | Title | IMDb rating | IMDb votes | Adjusted score |
|---:|---|---:|---:|---:|
| 1 | 321 (Love Marriage vs Arranged) (2026) | 9.8 | 1,076 | 7.29 |
| 2 | Om Ka Hari (2026) | 9.7 | 5,042 | 8.54 |
| 3 | G.O.A.T (2026) | 9.7 | 1,075 | 7.26 |
| 4 | Tutt Paini English Ne (2026) | 9.6 | 1,038 | 7.20 |
| 5 | Ruff and Tuff Kanya (2026) | 9.4 | 2,293 | 7.73 |

Overlap: 1 of 5. Rank changes:

- Life Is Beautiful (1997), 8.6 from 829,934 votes: adjusted #1, not in the raw top five
- You Can See Everything (2026), 8.6 from 91,606 votes: adjusted #3, not in the raw top five
- The Intouchables (2011), 8.5 from 1,051,740 votes: adjusted #4, not in the raw top five
- 777 Charlie (2022), 8.6 from 49,285 votes: adjusted #5, not in the raw top five
- 321 (Love Marriage vs Arranged) (2026), 9.8 from 1,076 votes: raw #1 → dropped out of adjusted top five
- G.O.A.T (2026), 9.7 from 1,075 votes: raw #3 → dropped out of adjusted top five
- Tutt Paini English Ne (2026), 9.6 from 1,038 votes: raw #4 → dropped out of adjusted top five
- Ruff and Tuff Kanya (2026), 9.4 from 2,293 votes: raw #5 → dropped out of adjusted top five

### Sci-Fi

**Adjusted top five (m = 2,500)**

| # | Title | IMDb rating | IMDb votes | Adjusted score |
|---:|---|---:|---:|---:|
| 1 | Inception (2010) | 8.8 | 2,898,381 | 8.80 |
| 2 | Interstellar (2014) | 8.7 | 2,646,195 | 8.70 |
| 3 | The Matrix (1999) | 8.7 | 2,300,263 | 8.70 |
| 4 | Terminator 2: Judgment Day (1991) | 8.6 | 1,314,229 | 8.60 |
| 5 | The Prestige (2006) | 8.5 | 1,647,728 | 8.50 |

**Raw IMDb-rating top five (same ≥1,000-vote pool)**

| # | Title | IMDb rating | IMDb votes | Adjusted score |
|---:|---|---:|---:|---:|
| 1 | Lambodhara 2.0 (2026) | 9.2 | 1,021 | 7.08 |
| 2 | Inception (2010) | 8.8 | 2,898,381 | 8.80 |
| 3 | Interstellar (2014) | 8.7 | 2,646,195 | 8.70 |
| 4 | The Matrix (1999) | 8.7 | 2,300,263 | 8.70 |
| 5 | Terminator 2: Judgment Day (1991) | 8.6 | 1,314,229 | 8.60 |

Overlap: 4 of 5. Rank changes:

- Inception (2010), 8.8 from 2,898,381 votes: raw #2 → adjusted #1
- Interstellar (2014), 8.7 from 2,646,195 votes: raw #3 → adjusted #2
- The Matrix (1999), 8.7 from 2,300,263 votes: raw #4 → adjusted #3
- Terminator 2: Judgment Day (1991), 8.6 from 1,314,229 votes: raw #5 → adjusted #4
- The Prestige (2006), 8.5 from 1,647,728 votes: adjusted #5, not in the raw top five
- Lambodhara 2.0 (2026), 9.2 from 1,021 votes: raw #1 → dropped out of adjusted top five

## Does the conclusion depend on the prior strength?

| Genre | Prior m | Overlap (of 5) | Median votes, raw top 5 | Median votes, adjusted top 5 |
|---|---:|---:|---:|---:|
| Thriller | 500 | 1 | 1,839 | 31,255 |
| Thriller | 1,000 | 0 | 1,839 | 73,619 |
| Thriller | 2,500 | 0 | 1,839 | 1,594,950 |
| Thriller | 10,000 | 0 | 1,839 | 1,594,950 |
| Comedy | 500 | 2 | 1,076 | 5,042 |
| Comedy | 1,000 | 1 | 1,076 | 6,670 |
| Comedy | 2,500 | 1 | 1,076 | 91,606 |
| Comedy | 10,000 | 0 | 1,076 | 829,934 |
| Sci-Fi | 500 | 4 | 2,300,263 | 2,300,263 |
| Sci-Fi | 1,000 | 4 | 2,300,263 | 2,300,263 |
| Sci-Fi | 2,500 | 4 | 2,300,263 | 2,300,263 |
| Sci-Fi | 10,000 | 4 | 2,300,263 | 2,300,263 |

Larger m pulls low-vote titles harder toward C, so the adjusted list leans toward titles with more votes.
Smaller m behaves more like the raw order. Read the table for how much each genre's list moves.

## Limits

- IMDb's files give movie-level averages only; there are no individual ratings, views, reviews, streaming
  availability or dub-language data. Votes are rating votes, not views.
- The 1,000-vote threshold and m = 2,500 are design choices, not IMDb rules.
- No claim is made about improved personalization accuracy. A small human check can show whether the lists
  feel useful; it cannot prove general accuracy. For personalization, evaluate a model on MovieLens ratings as a
  separate experiment.
