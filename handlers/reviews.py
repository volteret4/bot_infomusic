from telegram import Update
from telegram.ext import ContextTypes

from db import get_db
from utils import esc, truncate

_SQL_BY_ALBUM = """
    SELECT f.post_title, f.feed_name, f.post_date, f.content, f.post_url, f.origen,
           al.name AS album_name, a.name AS artist_name
    FROM feeds f
    JOIN albums al ON f.entity_id = al.id AND f.entity_type = 'album'
    JOIN artists a ON al.artist_id = a.id
    WHERE al.name LIKE ? OR a.name LIKE ?
    ORDER BY f.post_date DESC
    LIMIT 6
"""

_ORIGEN_LABELS = {
    "review_anydecentmusic": "",
    "review_aoty": "AOTY",
    "review_metacritic": "Metacritic",
}


def _format_review(row) -> str:
    origen = _ORIGEN_LABELS.get(row["origen"], row["origen"])
    source = f"{esc(row['feed_name'])}" + (f" [{origen}]" if origen else "")
    date = str(row["post_date"] or "")[:10]
    header = (
        f"<b>{esc(row['post_title'])}</b>\n"
        f"{source}  <code>{date}</code>\n"
        f"<i>{esc(row['artist_name'])} — {esc(row['album_name'])}</i>\n\n"
    )
    body = esc(truncate(row["content"] or "", 600))
    link = f'\n\n<a href="{esc(row["post_url"])}">Leer completo</a>' if row["post_url"] else ""
    return header + body + link


async def cmd_reviews(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    if not context.args:
        await update.effective_message.reply_text("Uso: /reviews <álbum o artista>")
        return
    query = " ".join(context.args)
    pattern = f"%{query}%"
    with get_db() as conn:
        rows = conn.execute(_SQL_BY_ALBUM, (pattern, pattern)).fetchall()
    if not rows:
        await update.effective_message.reply_text(f"No hay reseñas para «{query}».")
        return
    # Header showing total
    await update.effective_message.reply_html(
        f"<b>{len(rows)} reseña(s) para «{esc(query)}»</b>"
    )
    for row in rows:
        await update.effective_message.reply_html(_format_review(row))
