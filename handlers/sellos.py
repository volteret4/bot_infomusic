import json

from telegram import Update
from telegram.ext import ContextTypes

from db import get_db
from utils import esc

_SQL_LABEL = """
    SELECT l.*, COUNT(DISTINCT lrr.album_id) AS n_albums
    FROM labels l
    LEFT JOIN label_release_relationships lrr ON lrr.label_id = l.id
    WHERE l.name LIKE ?
    GROUP BY l.id
    ORDER BY l.name
    LIMIT 6
"""

_SQL_LABEL_ALBUMS = """
    SELECT al.name AS album_name, a.name AS artist_name, al.year
    FROM label_release_relationships lrr
    JOIN albums al ON lrr.album_id = al.id
    JOIN artists a ON al.artist_id = a.id
    WHERE lrr.label_id = ?
    ORDER BY al.year DESC
    LIMIT 10
"""

_LINK_FIELDS = [
    ("discogs_url", "Discogs"),
    ("bandcamp_url", "Bandcamp"),
    ("wikipedia_url", "Wikipedia"),
    ("lastfm_url", "Last.fm"),
    ("official_website", "Web"),
]


def _format_label(row, albums) -> str:
    lines = [f"<b>{esc(row['name'])}</b>"]
    meta = []
    if row["country"]:
        meta.append(row["country"])
    if row["founded_year"]:
        meta.append(f"fundado {row['founded_year']}")
    if row["mb_type"]:
        meta.append(esc(row["mb_type"]))
    if meta:
        lines.append(" · ".join(meta))
    if row["n_albums"]:
        lines.append(f"Álbumes en colección: {row['n_albums']}")

    # Social links from JSON
    links = [
        f'<a href="{esc(row[field])}">{lbl}</a>'
        for field, lbl in _LINK_FIELDS
        if row[field]
    ]
    if row["social_links"]:
        try:
            for s in json.loads(row["social_links"]):
                url = s.get("url", "")
                if "spotify" in url:
                    links.append(f'<a href="{esc(url)}">Spotify</a>')
                elif "instagram" in url:
                    links.append(f'<a href="{esc(url)}">Instagram</a>')
        except (json.JSONDecodeError, TypeError):
            pass
    if links:
        lines.append(" · ".join(links))

    if albums:
        lines.append("\n<b>Álbumes recientes:</b>")
        for al in albums:
            year = f" ({str(al['year'])[:4]})" if al["year"] else ""
            lines.append(f"• {esc(al['album_name'])}{year} — {esc(al['artist_name'])}")

    return "\n".join(lines)


async def cmd_sello(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    if not context.args:
        await update.effective_message.reply_text("Uso: /sello <nombre>")
        return
    query = " ".join(context.args)
    with get_db() as conn:
        rows = conn.execute(_SQL_LABEL, (f"%{query}%",)).fetchall()
        if not rows:
            await update.effective_message.reply_text(f"No se encontró ningún sello para «{query}».")
            return
        if len(rows) == 1:
            albums = conn.execute(_SQL_LABEL_ALBUMS, (rows[0]["id"],)).fetchall()
            await update.effective_message.reply_html(_format_label(rows[0], albums))
            return
    lines = [f"<b>{len(rows)} sellos para «{esc(query)}»:</b>"]
    for r in rows:
        year = f" ({r['founded_year']})" if r["founded_year"] else ""
        country = f" [{r['country']}]" if r["country"] else ""
        lines.append(f"• {esc(r['name'])}{year}{country} ({r['n_albums']} álbumes)")
    lines.append("\nUsa un nombre más específico para ver detalles.")
    await update.effective_message.reply_html("\n".join(lines))
