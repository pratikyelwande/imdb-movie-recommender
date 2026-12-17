# IMDb Genre Movie Recommender

Enter a genre and get five movies released between 1990 and 2026, ranked using IMDb ratings and vote counts. Each result includes the year, genres, IMDb rating, number of votes, adjusted score and a link to the movie.

Use the browser interface or the terminal. It uses a local CSV and works offline once the catalog is ready. Everyone using the same catalog and filters gets the same results. No account, database or model training is required.

## Quick start

Run these commands from the project root. The project has been tested with Python 3.12.

```bash
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
```

On Windows PowerShell, use `py -3.12 -m venv .venv` and activate with `.\.venv\Scripts\Activate.ps1`.

**Skip the download if `data/movies_1990_2026.csv` already exists.** A fresh Git checkout excludes the datasets. To build the catalog, download and process the two [IMDb non-commercial datasets](https://developer.imdb.com/non-commercial-datasets/).

```bash
python prepare_data.py --download
```

### Browser interface

With Node.js and npm installed, run these commands from the repository root after preparing Python and the catalog.

```bash
npm ci
npm run dev
```

Open [localhost:3000](http://localhost:3000), choose a genre and click **Show picks**. The Next.js frontend uses React and TypeScript. Before development or production builds, `export_picks.py` generates up to ten recommendations per genre from the local catalog. Restart the dev server after refreshing the CSV. Keep this data local.

For a production build, run `npm run build` followed by `npm start`.

### Terminal interface

Start the picker and enter a genre such as `Thriller`, `Comedy` or `sci fi` at the prompt.

```bash
python recommend.py
```

## Example results

Running `python recommend.py --genre Thriller --top 3` on the December 17, 2026 snapshot returned these movies.

| Movie | IMDb rating | Votes | Adjusted score |
| --- | ---: | ---: | ---: |
| [Inception (2010)](https://www.imdb.com/title/tt1375666/) | 8.8 | 2,898,381 | 8.80 |
| [Fight Club (1999)](https://www.imdb.com/title/tt0137523/) | 8.8 | 2,692,565 | 8.80 |
| [Kill Bill: The Whole Bloody Affair (2004)](https://www.imdb.com/title/tt6019206/) | 8.7 | 73,619 | 8.62 |

To find recent comedies under two hours or see the ten most-voted science fiction movies, try these commands.

```bash
python recommend.py --genre Comedy --from-year 2020 --max-minutes 119
python recommend.py --genre Sci-Fi --sort most-voted --top 10
python recommend.py --help
```

## How ranking works

The picker matches an exact genre tag and requires at least 1,000 votes by default. It pulls each rating toward the catalog average, with a stronger adjustment for movies with fewer votes. At 2,500 votes, the movie rating and catalog average carry equal weight.

This adjustment matters because 98.4% of movies rated 9.0 or higher in the sample snapshot had fewer than 1,000 votes. The adjusted score is specific to this project. See the [formula, filter reference and sample output](docs/methodology.md).

## Technologies

| Technology | Role |
| --- | --- |
| Python and argparse | Interactive prompt, command-line filters and sorting |
| pandas | Clean IMDb files, join ratings, filter titles and calculate scores |
| Seaborn and Matplotlib | Generate charts for the analysis report |
| unittest and GitHub Actions | Run automated checks locally and on pushes and pull requests |

## Project structure

```text
.
├── src/app/               # Next.js movie picker and health endpoint
├── export_picks.py        # Prepare genre lists for the browser
├── recommend.py           # Terminal interface and ranking
├── prepare_data.py        # Download, clean and validate IMDb data
├── analyze.py             # Generate the report and charts
├── requirements.txt       # Python dependencies
├── data/                  # Local catalog, metadata and raw downloads (ignored)
├── docs/methodology.md    # Data preparation, scoring and CLI reference
├── reports/
│   ├── report.md          # Snapshot findings
│   └── figures/           # Four generated PNG charts
├── tests/                 # Unit and catalog tests
├── .github/workflows/     # Automated Python tests
└── extras/nextjs-starter/ # Archived database files
```

## Analysis and tests

```bash
python analyze.py
python -m unittest discover -s tests -v
```

Analysis regenerates the [report](reports/report.md) and four charts from the local catalog. The tests use small fixtures and skip catalog-specific checks when the CSV is absent.

![Movie ratings plotted against IMDb vote counts](reports/figures/3_rating_vs_votes.png)

## Data usage

The [IMDb datasets](https://developer.imdb.com/non-commercial-datasets/) are provided for personal, non-commercial use under IMDb's terms. Keep raw downloads and catalog exports out of Git. Ratings, vote counts and rankings can change when you refresh the data.
