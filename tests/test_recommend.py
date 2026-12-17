"""Run from the project root:  python -m unittest discover -s tests -v"""
import gzip
import sys
import tempfile
import unittest
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

import recommend as rc  # noqa: E402
from prepare_data import MAX_YEAR, MIN_YEAR, OUT_CSV, build_catalog, quality_checks  # noqa: E402


def make_df(rows):
    df = pd.DataFrame(rows, columns=["tconst", "primaryTitle", "startYear", "runtimeMinutes", "genres", "averageRating", "numVotes"])
    df["startYear"] = df["startYear"].astype("Int64")
    return df


TINY = make_df(
    [
        ("tt0000001", "A", 2000, 100, "Crime,Drama,Thriller", 8.0, 10000),
        ("tt0000002", "B", 2010, None, "Thriller", 9.3, 1100),
        ("tt0000003", "C", 2015, 150, "Drama", 9.9, 50000),
        ("tt0000004", "D", 2020, 90, "Sci-Fi,Thriller", 8.4, 50000),
        ("tt0000005", "E", 2005, 110, "Thriller", 9.9, 50),  # below the vote threshold
        ("tt0000006", "F", 1995, 95, "Thriller", 8.0, 10000),  # ties with A
        ("tt0000007", "G", 2012, 100, "Film-Noir,Thriller", 7.0, 3000),
    ]
)
GENRES = rc.valid_genres(TINY)


class FormulaTests(unittest.TestCase):
    def test_example_from_spec(self):
        self.assertAlmostEqual(rc.adjusted_score(9.3, 1100, 6.5, 2500), 7.36, places=2)
        self.assertAlmostEqual(rc.adjusted_score(8.4, 50000, 6.5, 2500), 8.31, places=2)

    def test_exact_value(self):
        self.assertAlmostEqual(rc.adjusted_score(8.0, 2500, 6.0, 2500), 7.0)

    def test_zero_votes_gives_catalog_mean(self):
        self.assertAlmostEqual(rc.adjusted_score(10, 0, 6.2, 2500), 6.2)


class GenreTests(unittest.TestCase):
    def test_case_and_space_variants_match(self):
        for text in ["Thriller", "thriller", "  THRILLER  ", "thrillers"]:
            self.assertEqual(rc.resolve_genre(text, GENRES), "Thriller")

    def test_sci_fi_variants(self):
        for text in ["Sci-Fi", "sci fi", "scifi", "Science Fiction", "sci_fi"]:
            self.assertEqual(rc.resolve_genre(text, GENRES), "Sci-Fi")

    def test_unknown_and_empty(self):
        self.assertIsNone(rc.resolve_genre("not a genre", GENRES))
        self.assertIsNone(rc.resolve_genre("   ", GENRES))

    def test_alias_to_genre_missing_from_data_is_unknown(self):
        self.assertIsNone(rc.resolve_genre("documentary", GENRES))

    def test_exact_tag_match_not_substring(self):
        self.assertTrue(rc.has_genre(TINY, "Thriller").iloc[0])
        self.assertFalse(rc.has_genre(TINY, "Thriller").iloc[2])  # Drama only
        self.assertEqual(rc.has_genre(make_df([("tt1", "x", 2000, 90, "Thrillers", 5.0, 5000)]), "Thriller").sum(), 0)


class FilterAndSortTests(unittest.TestCase):
    def run_rec(self, genre="Thriller", **kw):
        kw.setdefault("top", 10)
        return rc.recommend(TINY, genre, catalog_mean=6.5, **kw)

    def test_every_result_matches_genre(self):
        out = self.run_rec()
        self.assertTrue(all("Thriller" in g.split(",") for g in out["genres"]))
        self.assertNotIn("tt0000003", set(out["tconst"]))

    def test_vote_threshold_applies(self):
        self.assertNotIn("tt0000005", set(self.run_rec()["tconst"]))
        self.assertIn("tt0000005", set(self.run_rec(min_votes=10)["tconst"]))

    def test_tie_break_votes_then_id(self):
        # A and F have the same rating and votes -> ID ascending
        out = list(self.run_rec(sort="recommended")["tconst"])
        self.assertLess(out.index("tt0000001"), out.index("tt0000006"))
        # same score, different votes: more votes first
        d = make_df([("tt9", "x", 2000, 90, "Drama", 7.0, 2000), ("tt1", "y", 2000, 90, "Drama", 7.0, 3000)])
        d["score"] = 7.0
        self.assertEqual(list(rc.sort_movies(d, "recommended")["tconst"]), ["tt1", "tt9"])

    def test_recommended_order(self):
        out = list(self.run_rec()["tconst"])
        self.assertEqual(out[0], "tt0000004")  # 8.4 with 50k votes beats 9.3 with 1.1k
        self.assertEqual(out[-1], "tt0000007")  # 7.0 with 3k votes scores lowest (~6.77)
        self.assertLess(out.index("tt0000002"), out.index("tt0000007"))

    def test_highest_rated_uses_rating(self):
        self.assertEqual(self.run_rec(sort="highest-rated")["tconst"].iloc[0], "tt0000002")

    def test_most_voted_uses_votes_not_rating(self):
        out = self.run_rec(sort="most-voted")
        self.assertEqual(out["tconst"].iloc[0], "tt0000004")
        self.assertEqual(list(out["numVotes"]), sorted(out["numVotes"], reverse=True))

    def test_newest_and_oldest(self):
        self.assertEqual(self.run_rec(sort="newest")["startYear"].iloc[0], 2020)
        self.assertEqual(self.run_rec(sort="oldest")["startYear"].iloc[0], 1995)

    def test_year_range_inclusive(self):
        out = self.run_rec(from_year=2010, to_year=2020)
        self.assertEqual(set(out["startYear"]), {2010, 2012, 2020})

    def test_min_rating_uses_original_rating(self):
        out = self.run_rec(min_rating=8.4)
        self.assertEqual(set(out["tconst"]), {"tt0000002", "tt0000004"})  # adjusted score of B is only ~7.4

    def test_missing_runtime_kept_unless_max_minutes(self):
        self.assertIn("tt0000002", set(self.run_rec()["tconst"]))
        self.assertNotIn("tt0000002", set(self.run_rec(max_minutes=120)["tconst"]))
        self.assertNotIn("tt0000004", set(self.run_rec(max_minutes=60)["tconst"]))

    def test_top_limits_results(self):
        self.assertEqual(len(self.run_rec(top=2)), 2)
        self.assertLessEqual(len(self.run_rec(top=50)), 50)

    def test_never_more_than_top_with_thousands_of_matches(self):
        n = 5000
        big = make_df([(f"tt{i:07d}", f"M{i}", 2000, 100, "Thriller", 5 + (i % 40) / 10, 2000 + i) for i in range(n)])
        self.assertEqual(len(rc.recommend(big, "Thriller", catalog_mean=6.0)), 5)

    def test_fewer_than_five_returned_as_is(self):
        out = self.run_rec(genre="Film-Noir")
        self.assertEqual(len(out), 1)

    def test_other_genre_never_fills_list(self):
        self.assertEqual(len(self.run_rec(genre="Sci-Fi")), 1)


class CliTests(unittest.TestCase):
    def parse(self, *argv):
        p = rc.build_parser()
        a = p.parse_args(list(argv))
        rc.validate_args(p, a)
        return a

    def test_defaults(self):
        a = self.parse()
        self.assertEqual((a.from_year, a.to_year, a.min_votes, a.top, a.sort), (1990, 2026, 1000, 5, "recommended"))

    def test_invalid_year_range(self):
        for argv in (["--from-year", "2020", "--to-year", "2010"], ["--from-year", "1980"], ["--to-year", "2030"]):
            with self.assertRaises(SystemExit):
                self.parse(*argv)

    def test_other_invalid_values(self):
        for argv in (["--top", "0"], ["--min-rating", "11"], ["--max-minutes", "0"], ["--sort", "most-viewed"]):
            with self.assertRaises(SystemExit):
                self.parse(*argv)

    def test_vote_label_is_not_views(self):
        a = self.parse("--sort", "most-voted")
        text = rc.format_results(rc.recommend(TINY, "Thriller", catalog_mean=6.5, sort="most-voted"), "Thriller", a, 4)
        self.assertIn("IMDb votes", text)
        self.assertNotIn("viewed", text.lower())
        self.assertIn("https://www.imdb.com/title/tt0000004/", text)


class PrepareTests(unittest.TestCase):
    def test_build_catalog_filters(self):
        basics = [
            "tconst\ttitleType\tprimaryTitle\toriginalTitle\tisAdult\tstartYear\tendYear\truntimeMinutes\tgenres",
            "tt1\tmovie\tKeep\tKeep\t0\t2000\t\\N\t\\N\tThriller",  # missing runtime is OK
            "tt2\ttvSeries\tSeries\tSeries\t0\t2000\t\\N\t30\tDrama",
            "tt3\tmovie\tOld\tOld\t0\t1989\t\\N\t90\tDrama",
            "tt4\tmovie\tFuture\tFuture\t0\t2027\t\\N\t90\tDrama",
            "tt5\tmovie\tAdult\tAdult\t1\t2000\t\\N\t90\tDrama",
            "tt6\tmovie\tNoGenre\tNoGenre\t0\t2000\t\\N\t90\t\\N",
            "tt7\tmovie\tNoRating\tNoRating\t0\t2000\t\\N\t90\tDrama",
            'tt8\tmovie\tSay "Hi"\tSay "Hi"\t0\t2026\t\\N\t90\tComedy',
            "tt9\tmovie\tNone\tNone\t0\t1990\t\\N\t90\tDrama",
        ]
        ratings = [
            "tconst\taverageRating\tnumVotes",
            "tt1\t7.0\t100",
            "tt3\t7.0\t100",
            "tt4\t7.0\t100",
            "tt5\t7.0\t100",
            "tt6\t7.0\t100",
            "tt8\t8.0\t200",
            "tt9\t5.0\t10",
        ]
        with tempfile.TemporaryDirectory() as d:
            bp, rp = Path(d) / "b.tsv.gz", Path(d) / "r.tsv.gz"
            with gzip.open(bp, "wt", encoding="utf-8") as f:
                f.write("\n".join(basics) + "\n")
            with gzip.open(rp, "wt", encoding="utf-8") as f:
                f.write("\n".join(ratings) + "\n")
            df, counts = build_catalog(bp, rp, chunksize=3)
        self.assertEqual(sorted(df["tconst"]), ["tt1", "tt8", "tt9"])
        self.assertTrue(pd.isna(df.set_index("tconst").loc["tt1", "runtimeMinutes"]))
        self.assertIn("None", set(df["primaryTitle"]))  # not mangled into NaN
        self.assertIn('Say "Hi"', set(df["primaryTitle"]))
        self.assertEqual(counts["FINAL catalog rows"], 3)
        self.assertEqual(quality_checks(df), [])


@unittest.skipUnless(OUT_CSV.exists(), "run prepare_data.py first")
class RealDataTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.df = rc.load_catalog(OUT_CSV)
        cls.valid = rc.valid_genres(cls.df)

    def test_data_rules(self):
        df = self.df
        self.assertTrue(df["tconst"].is_unique)
        self.assertTrue(df["startYear"].between(MIN_YEAR, MAX_YEAR).all())
        self.assertTrue(df["averageRating"].between(1, 10).all())
        self.assertTrue((df["numVotes"] > 0).all())
        self.assertTrue(df["genres"].notna().all())

    def test_same_results_for_spellings(self):
        results = []
        for text in ["Thriller", "thriller", "  thriller "]:
            g = rc.resolve_genre(text, self.valid)
            results.append(list(rc.recommend(self.df, g)["tconst"]))
        self.assertEqual(results[0], results[1])
        self.assertEqual(results[1], results[2])
        self.assertEqual(len(results[0]), 5)

    def test_sci_fi_spellings(self):
        self.assertEqual(rc.resolve_genre("sci fi", self.valid), rc.resolve_genre("Sci-Fi", self.valid))

    def test_invalid_genre(self):
        self.assertIsNone(rc.resolve_genre("zzz", self.valid))
        self.assertIn("Thriller", self.valid)

    def test_real_results_match_genre_and_threshold(self):
        out = rc.recommend(self.df, "Thriller", top=50)
        self.assertEqual(len(out), 50)
        self.assertTrue(all("Thriller" in g.split(",") for g in out["genres"]))
        self.assertTrue((out["numVotes"] >= 1000).all())


if __name__ == "__main__":
    unittest.main()
