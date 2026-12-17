import picks from "@/picks.json";

export default async function Home({ searchParams }: {
  searchParams: Promise<{ genre?: string }>
}) {
  const requested = (await searchParams).genre;
  const genres = Object.keys(picks);
  const genre = genres.find(g => g === requested) ??
    genres.find(g => g === "Thriller") ?? genres[0];
  const films = picks[genre as keyof typeof picks];

  return <main>
    <header><strong><span>◩</span> Framepick</strong><small>1990 — 2026</small></header>
    <section>
      <small>THE GENRE GUIDE</small>
      <h1>Find your next film<span>.</span></h1>
      <form action="/">
        <select name="genre" aria-label="Movie genre" defaultValue={genre} key={genre}>
          {genres.map(g => <option key={g}>{g}</option>)}
        </select>
        <button>Show picks →</button>
      </form>
    </section>
    <div className="caption"><h2>{genre} picks</h2><small>1,000+ votes · Ranked by adjusted score</small></div>
    <ol>
      {films.map((film,i) => <li key={film.tconst}>
        <a href={`https://www.imdb.com/title/${film.tconst}/`} target="_blank" rel="noopener noreferrer">
          <b>{String(i+1).padStart(2,"0")}</b>
          <div><strong>{film.primaryTitle}</strong>
            <p>{film.startYear}{film.runtimeMinutes ? ` · ${film.runtimeMinutes} min` : ""} · {film.genres.split(",").join(", ")}</p>
          </div>
          <div className="rating"><span>★</span> {film.averageRating.toFixed(1)} IMDb
            <p>{film.numVotes.toLocaleString("en-US")} votes</p>
          </div>
          <span>↗</span>
        </a>
      </li>)}
    </ol>
  </main>;
}
