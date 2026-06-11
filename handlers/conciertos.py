import json

from telegram import Update
from telegram.ext import ContextTypes

from db import get_db
from utils import esc

_SQL_CONCERTS = """
    SELECT sf.eventDate, sf.venue_name, sf.city_name, sf.country_name,
           sf.country_code, sf.tour, sf.sets, sf.url
    FROM artists_setlistfm sf
    JOIN artists a ON sf.artist_id = a.id
    WHERE a.name LIKE ?
    ORDER BY sf.eventDate DESC
    LIMIT 12
"""

_SQL_STATS = """
    SELECT COUNT(*) AS total,
           COUNT(DISTINCT sf.country_code) AS paises,
           MIN(sf.eventDate) AS primero,
           MAX(sf.eventDate) AS ultimo
    FROM artists_setlistfm sf
    JOIN artists a ON sf.artist_id = a.id
    WHERE a.name LIKE ?
"""


def _parse_songs(sets_json: str) -> list[str]:
    try:
        data = json.loads(sets_json) if sets_json else {}
        songs = []
        for s in data.get("set", []):
            for song in s.get("song", []):
                name = song.get("name", "").strip()
                if name:
                    songs.append(name)
        return songs
    except (json.JSONDecodeError, TypeError):
        return []


def _fmt_date(d: str) -> str:
    """'31-10-2009' → '2009-10-31'"""
    if not d or len(d) < 10:
        return d or ""
    parts = d.split("-")
    if len(parts) == 3:
        return f"{parts[2]}-{parts[1]}-{parts[0]}"
    return d


async def cmd_conciertos(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    if not context.args:
        await update.effective_message.reply_text("Uso: /conciertos <artista>")
        return
    query = " ".join(context.args)
    pattern = f"%{query}%"
    with get_db() as conn:
        stats = conn.execute(_SQL_STATS, (pattern,)).fetchone()
        rows = conn.execute(_SQL_CONCERTS, (pattern,)).fetchall()

    if not rows:
        await update.effective_message.reply_text(f"No se encontraron conciertos para «{query}».")
        return

    lines = [
        f"<b>Conciertos de {esc(query)}</b>",
        f"Total registrados: {stats['total']} · Países: {stats['paises']}",
        f"Rango: {_fmt_date(stats['primero'])} → {_fmt_date(stats['ultimo'])}",
        "",
        "<b>Últimos conciertos:</b>",
    ]
    for r in rows:
        date = _fmt_date(r["eventDate"])
        venue = esc(r["venue_name"] or "")
        city = esc(r["city_name"] or "")
        country = esc(r["country_name"] or "")
        location = ", ".join(filter(None, [venue, city, country]))
        songs = _parse_songs(r["sets"])
        tour = f" <i>[{esc(r['tour'])}]</i>" if r["tour"] else ""
        line = f"<code>{date}</code>  {location}{tour}"
        if songs:
            line += f"\n  ↳ {esc(', '.join(songs[:6]))}"
            if len(songs) > 6:
                line += f" +{len(songs)-6} más"
        lines.append(line)

    await update.effective_message.reply_html("\n".join(lines))
