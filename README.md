# AURALIS — YouTube to MP3

Paste a YouTube URL, get a 192 kbps MP3. Flask + `yt-dlp` + `ffmpeg`.

## Run

```bash
brew install ffmpeg
python3 -m venv .venv && .venv/bin/pip install -r requirements.txt
.venv/bin/python app.py
```

Open http://127.0.0.1:5001.

## Cookies (avoid bot checks)

YouTube blocks unauthenticated traffic. The app defaults to Chrome cookies. Override:

```bash
YT_COOKIES_BROWSER=firefox .venv/bin/python app.py
YT_COOKIES_FILE=/path/to/cookies.txt .venv/bin/python app.py
```
