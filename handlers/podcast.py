import logging
import os
import re

import requests
from telegram import InlineKeyboardButton, InlineKeyboardMarkup, Update
from telegram.ext import (
    CallbackQueryHandler,
    CommandHandler,
    ContextTypes,
    ConversationHandler,
    MessageHandler,
    filters,
)

log = logging.getLogger(__name__)

PODCAST_API_URL = os.environ.get('PODCAST_API_URL', 'http://localhost:5000')

ASK_VOICE, ASK_LANG, ASK_YT = range(3)

_VOICES = [
    ('es-ES-AlvaroNeural', 'Álvaro (ES)'),
    ('es-ES-ElviraNeural', 'Elvira (ES)'),
    ('es-MX-JorgeNeural', 'Jorge (MX)'),
    ('es-MX-DaliaNeural', 'Dalia (MX)'),
    ('en-US-GuyNeural', 'Guy (EN)'),
    ('en-US-JennyNeural', 'Jenny (EN)'),
]

_LANGS = [
    ('auto', '🤖 Auto-detectar'),
    ('es', '🇪🇸 Español'),
    ('en', '🇬🇧 English'),
    ('fr', '🇫🇷 Français'),
    ('de', '🇩🇪 Deutsch'),
    ('pt', '🇵🇹 Português'),
]


def _voice_kb():
    rows = []
    for i in range(0, len(_VOICES), 2):
        rows.append([InlineKeyboardButton(v[1], callback_data=f'pv:{v[0]}') for v in _VOICES[i:i+2]])
    return InlineKeyboardMarkup(rows)


def _lang_kb():
    rows = []
    for i in range(0, len(_LANGS), 2):
        rows.append([InlineKeyboardButton(l[1], callback_data=f'pl:{l[0]}') for l in _LANGS[i:i+2]])
    return InlineKeyboardMarkup(rows)


def _yt_kb():
    return InlineKeyboardMarkup([[
        InlineKeyboardButton('✅ Sí, incluir YouTube', callback_data='pyt:yes'),
        InlineKeyboardButton('❌ No', callback_data='pyt:no'),
    ]])


async def cmd_podcast(update: Update, context: ContextTypes.DEFAULT_TYPE) -> int:
    """Entry via /podcast <url> or plain URL message."""
    msg = update.effective_message

    url = None
    if context.args:
        url = context.args[0]
    elif msg.text:
        m = re.search(r'https?://\S+', msg.text)
        if m:
            url = m.group(0).rstrip(')')  # strip trailing ) from markdown

    if not url:
        await msg.reply_text('Envíame la URL del artículo.\nEjemplo: /podcast https://example.com/articulo')
        return ConversationHandler.END

    context.user_data['p_url'] = url
    await msg.reply_text(
        f'🎙 <b>Artículo a convertir</b>\n<code>{url[:100]}</code>\n\nElige la voz TTS:',
        parse_mode='HTML',
        reply_markup=_voice_kb(),
    )
    return ASK_VOICE


async def cb_voice(update: Update, context: ContextTypes.DEFAULT_TYPE) -> int:
    q = update.callback_query
    await q.answer()
    voice = q.data.split(':', 1)[1]
    context.user_data['p_voice'] = voice
    label = next(v[1] for v in _VOICES if v[0] == voice)
    await q.edit_message_text(
        f'🎤 Voz: <b>{label}</b>\n\nElige el idioma del artículo:',
        parse_mode='HTML',
        reply_markup=_lang_kb(),
    )
    return ASK_LANG


async def cb_lang(update: Update, context: ContextTypes.DEFAULT_TYPE) -> int:
    q = update.callback_query
    await q.answer()
    lang = q.data.split(':', 1)[1]
    context.user_data['p_lang'] = lang
    label = next(l[1] for l in _LANGS if l[0] == lang)
    await q.edit_message_text(
        f'🌍 Idioma: <b>{label}</b>\n\n¿Incluir audio de vídeos de YouTube embebidos?',
        parse_mode='HTML',
        reply_markup=_yt_kb(),
    )
    return ASK_YT


async def cb_yt(update: Update, context: ContextTypes.DEFAULT_TYPE) -> int:
    q = update.callback_query
    await q.answer()
    include_yt = q.data == 'pyt:yes'

    url   = context.user_data.get('p_url', '')
    voice = context.user_data.get('p_voice', 'es-ES-AlvaroNeural')
    lang  = context.user_data.get('p_lang', 'auto')
    voice_label = next((v[1] for v in _VOICES if v[0] == voice), voice)
    lang_label  = next((l[1] for l in _LANGS  if l[0] == lang),  lang)

    await q.edit_message_text(
        f'⏳ <b>Enviando a conversión…</b>\n\n'
        f'<code>{url[:100]}</code>\n'
        f'Voz: {voice_label} · Idioma: {lang_label} · YouTube: {"Sí" if include_yt else "No"}',
        parse_mode='HTML',
    )

    try:
        resp = requests.post(
            f'{PODCAST_API_URL}/api/convert-url',
            json={'url': url, 'voice': voice, 'language': lang, 'include_youtube': include_yt},
            timeout=10,
        )
        try:
            data = resp.json()
        except ValueError:
            log.error("Non-JSON response from podcast API (HTTP %s): %s", resp.status_code, resp.text[:500])
            await q.message.reply_text(
                f'❌ El servidor devolvió HTTP {resp.status_code} (no JSON).\n'
                f'Comprueba que el servidor tiene el endpoint /api/convert-url '
                f'y está actualizado/reiniciado.'
            )
            return ConversationHandler.END
        if data.get('success'):
            pos = data.get('queue_position', 1)
            msg = '✅ Conversión iniciada. El episodio estará en el podcast en unos minutos.'
            if pos and pos > 1:
                msg = f'✅ Añadido a la cola (posición {pos}). Se procesará cuando termine la conversión actual.'
            await q.message.reply_text(msg)
        else:
            await q.message.reply_text(f'❌ Error del servidor: {data.get("error", "desconocido")}')
    except requests.exceptions.ConnectionError:
        log.error("Podcast API unreachable at %s", PODCAST_API_URL)
        await q.message.reply_text(
            f'❌ No se puede conectar con el servidor ({PODCAST_API_URL}).\n'
            f'¿Está corriendo el servicio podcast-tts-web?'
        )
    except Exception as e:
        log.exception("Error calling podcast API")
        await q.message.reply_text(f'❌ Error inesperado: {e}')

    context.user_data.clear()
    return ConversationHandler.END


async def cmd_cancel(update: Update, context: ContextTypes.DEFAULT_TYPE) -> int:
    context.user_data.clear()
    await update.effective_message.reply_text('❌ Cancelado.')
    return ConversationHandler.END


def build_handler() -> ConversationHandler:
    return ConversationHandler(
        entry_points=[
            CommandHandler('podcast', cmd_podcast),
            MessageHandler(
                filters.TEXT & filters.Regex(r'https?://') & ~filters.COMMAND,
                cmd_podcast,
            ),
        ],
        states={
            ASK_VOICE: [CallbackQueryHandler(cb_voice, pattern=r'^pv:')],
            ASK_LANG:  [CallbackQueryHandler(cb_lang,  pattern=r'^pl:')],
            ASK_YT:    [CallbackQueryHandler(cb_yt,    pattern=r'^pyt:')],
        },
        fallbacks=[CommandHandler('cancel', cmd_cancel)],
        per_chat=True,
        per_user=True,
        per_message=False,  # callbacks tracked per-user/chat, not per-message (fine for personal bot)
    )
