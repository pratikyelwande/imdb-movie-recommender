import picks from "@/picks.json";

export function GET() {
  const genres = Object.keys(picks).length;
  return Response.json({ ok: genres > 0, genres }, { status: genres ? 200 : 503 });
}
