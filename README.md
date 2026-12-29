# bot_infomusic

Bot de Telegram para consultar una base de datos musical (la de [music-fuzzy](https://github.com/volteret4/mfuz)): artistas, discos, letras, reseñas, sellos y conciertos.

**[Instalación](#instalación)** · **[Uso](#uso)** · [Documentación](https://volteret4.github.io/docs/proyectos/bot_infomusic/)

## Instalación

Necesitas Docker, un bot de [@BotFather](https://t.me/BotFather), una base `musica_local.sqlite` y [sops](https://github.com/getsops/sops) con una clave age: el token se lee de un fichero cifrado.

```bash
git clone https://github.com/volteret4/bot_infomusic.git && cd bot_infomusic
```

Crea `.encrypted.env` con sops y pon dentro `TELEGRAM_BOT_TOKEN`. Después arranca con tus rutas:

```bash
DB_PATH=/ruta/a/musica_local.sqlite ENCRYPTED_ENV="$PWD/.encrypted.env" AGE_KEY_FILE=~/.config/sops/age/keys.txt docker compose up -d --build
```

## Uso

Escribe al bot en Telegram:

| Orden | Qué da |
|---|---|
| `/artista <nombre>` | Ficha del artista |
| `/album <nombre>` | Ficha del disco, con notas y sello |
| `/cancion <título>`, `/letra <texto>` | Canciones y letras |
| `/buscar <texto>` | Búsqueda general |
| `/reviews <disco o artista>` | Reseñas de prensa |
| `/sello <nombre>` | Discos de un sello |
| `/conciertos <artista>` | Conciertos en setlist.fm |
| `/stats`, `/top [n]`, `/nuevos [n]` | Resumen de la colección |
