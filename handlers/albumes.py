from telegram import Update
from telegram.ext import ContextTypes

from db import get_db
from utils import esc

_LINKS = [
    ("spotify_url", "Spotify"),
    ("youtube_url", "YouTube"),
    ("wikipedia_url", "Wikipedia"),
    ("musicbrainz_url", "MusicBrainz"),
    ("discogs_url", "Discogs"),
    ("rateyourmusic_url", "RYM"),
    ("bandcamp_url", "Bandcamp"),
]

_SQL = """
    SELECT al.*, a.name AS artist_name,
           aa.user_score   AS aoty_user,
           aa.critic_score AS aoty_critic,
           aa.aoty_url,
           am.metascore,
           am.num_critics  AS meta_critics,
           am.metacritic_url
    FROM albums al
    JOIN artists a ON al.artist_id = a.id
    LEFT JOIN album_aoty aa ON aa.album_id = al.id
    LEFT JOIN album_metacritic am ON am.album_id = al.id
    WHERE al.name LIKE ?
    ORDER BY al.year DESC
    LIMIT 6
"""

_SQL_LABEL = """
    SELECT l.name
    FROM label_release_relationships lrr
    JOIN labels l ON lrr.label_id = l.id
    WHERE lrr.album_id = ? AND l.name != '[no label]'
    ORDER BY lrr.begin_date
    LIMIT 3
"""

_SQL_REVIEWS_COUNT = """
    SELECT COUNT(*) AS n FROM feeds
    WHERE entity_type = 'album' AND entity_id = ?
"""


def _format_album(row, label_names: list[str], review_count: int) -> str:
    lines = [
        f"<b>{esc(row['name'])}</b>",
        f"<i>{esc(row['artist_name'])}</i>",
    ]
    meta = []
    if row["year"]:
        meta.append(str(row["year"])[:4])
    if row["genre"]:
        meta.append(esc(row["genre"]))
    if label_names:
        meta.append(esc(", ".join(label_names)))
    elif row["label"]:
        meta.append(esc(row["label"]))
    if row["total_tracks"]:
        meta.append(f"{row['total_tracks']} pistas")
    if meta:
        lines.append(" · ".join(meta))

    if row["producers"]:
        lines.append(f"Producido por: {esc(row['producers'])}")

    # Scores
    scores = []
    if row["aoty_user"] is not None:
        aoty = f'<a href="{esc(row["aoty_url"])}">AOTY</a>' if row["aoty_url"] else "AOTY"
        scores.append(f"{aoty}: {row['aoty_user']}/100 (usuarios)")
    if row["aoty_critic"] is not None:
        scores.append(f"AOTY críticos: {row['aoty_critic']}/100")
    if row["metascore"] is not None:
        meta_link = f'<a href="{esc(row["metacritic_url"])}">Metacritic</a>' if row["metacritic_url"] else "Metacritic"
        scores.append(f"{meta_link}: {row['metascore']} ({row['meta_critics']} críticos)")
    if scores:
        lines.append(" · ".join(scores))

    if review_count:
        lines.append(f"Reseñas: {review_count} (usa /reviews {esc(row['name'])})")

    links = [
        f'<a href="{esc(row[field])}">{lbl}</a>'
        for field, lbl in _LINKS
        if row[field]
    ]
    if links:
        lines.append(" · ".join(links))
    return "\n".join(lines)


async def cmd_album(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    if not context.args:
        await update.effective_message.reply_text("Uso: /album <nombre>")
        return
    query = " ".join(context.args)
    with get_db() as conn:
        rows = conn.execute(_SQL, (f"%{query}%",)).fetchall()
        if not rows:
            await update.effective_message.reply_text(f"No se encontró ningún álbum para «{query}».")
            return
        if len(rows) == 1:
            album_id = rows[0]["id"]
            label_names = [r["name"] for r in conn.execute(_SQL_LABEL, (album_id,)).fetchall()]
            review_count = conn.execute(_SQL_REVIEWS_COUNT, (album_id,)).fetchone()["n"]
            await update.effective_message.reply_html(_format_album(rows[0], label_names, review_count))
            return

    lines = [f"<b>{len(rows)} álbumes encontrados para «{esc(query)}»:</b>"]
    for r in rows:
        year = f" ({str(r['year'])[:4]})" if r["year"] else ""
        lines.append(f"• {esc(r['name'])}{year} — {esc(r['artist_name'])}")
    lines.append("\nUsa un nombre más específico para ver detalles.")
    await update.effective_message.reply_html("\n".join(lines))
