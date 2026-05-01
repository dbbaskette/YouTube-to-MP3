import os
import re
import threading
import time
import uuid
from pathlib import Path

from flask import Flask, abort, jsonify, render_template, request, send_file
import yt_dlp

app = Flask(__name__)

ROOT = Path(__file__).parent
DOWNLOADS = ROOT / "downloads"
DOWNLOADS.mkdir(exist_ok=True)

COOKIES_BROWSER = os.environ.get("YT_COOKIES_BROWSER", "chrome").strip().lower() or None
COOKIES_FILE = os.environ.get("YT_COOKIES_FILE", "").strip() or None

YOUTUBE_RE = re.compile(
    r"^https?://(www\.|m\.|music\.)?(youtube\.com/(watch|shorts/|embed/|live/)|youtu\.be/)",
    re.IGNORECASE,
)

jobs: dict[str, dict] = {}
jobs_lock = threading.Lock()


def update_job(job_id: str, **fields) -> None:
    with jobs_lock:
        if job_id in jobs:
            jobs[job_id].update(fields)


def get_job(job_id: str) -> dict | None:
    with jobs_lock:
        job = jobs.get(job_id)
        return dict(job) if job else None


def run_conversion(job_id: str, url: str) -> None:
    out_dir = DOWNLOADS / job_id
    out_dir.mkdir(exist_ok=True)

    def progress_hook(d):
        status = d.get("status")
        if status == "downloading":
            total = d.get("total_bytes") or d.get("total_bytes_estimate") or 0
            downloaded = d.get("downloaded_bytes", 0)
            pct = (downloaded / total * 100) if total else 0
            update_job(
                job_id,
                stage="fetching",
                progress=round(pct, 1),
                title=d.get("info_dict", {}).get("title") or "",
            )
        elif status == "finished":
            update_job(job_id, stage="encoding", progress=100)

    ydl_opts = {
        "format": "bestaudio/best",
        "postprocessors": [
            {
                "key": "FFmpegExtractAudio",
                "preferredcodec": "mp3",
                "preferredquality": "192",
            }
        ],
        "outtmpl": str(out_dir / "%(title)s.%(ext)s"),
        "progress_hooks": [progress_hook],
        "quiet": True,
        "no_warnings": True,
        "noplaylist": True,
        "extractor_args": {"youtube": {"player_client": ["web", "ios", "android"]}},
    }
    if COOKIES_FILE:
        ydl_opts["cookiefile"] = COOKIES_FILE
    elif COOKIES_BROWSER:
        ydl_opts["cookiesfrombrowser"] = (COOKIES_BROWSER,)

    try:
        update_job(job_id, stage="probing", progress=0)
        with yt_dlp.YoutubeDL(ydl_opts) as ydl:
            info = ydl.extract_info(url, download=True)
            title = info.get("title") or "audio"
            duration = info.get("duration") or 0
            uploader = info.get("uploader") or ""

        mp3 = next(out_dir.glob("*.mp3"), None)
        if not mp3:
            update_job(job_id, stage="error", error="conversion produced no mp3")
            return

        update_job(
            job_id,
            stage="ready",
            progress=100,
            title=title,
            uploader=uploader,
            duration=duration,
            file=str(mp3),
            size=mp3.stat().st_size,
            finished_at=time.time(),
        )
    except Exception as exc:
        update_job(job_id, stage="error", error=str(exc))


@app.route("/")
def index():
    return render_template("index.html")


@app.post("/convert")
def convert():
    payload = request.get_json(silent=True) or {}
    url = (payload.get("url") or "").strip()
    if not url or not YOUTUBE_RE.match(url):
        return jsonify({"error": "Provide a valid YouTube URL"}), 400

    job_id = uuid.uuid4().hex[:12]
    with jobs_lock:
        jobs[job_id] = {
            "stage": "queued",
            "progress": 0,
            "title": "",
            "started_at": time.time(),
        }

    threading.Thread(target=run_conversion, args=(job_id, url), daemon=True).start()
    return jsonify({"job_id": job_id})


@app.get("/status/<job_id>")
def status(job_id):
    job = get_job(job_id)
    if not job:
        return jsonify({"error": "unknown job"}), 404
    public = {k: v for k, v in job.items() if k != "file"}
    return jsonify(public)


@app.get("/download/<job_id>")
def download(job_id):
    job = get_job(job_id)
    if not job or job.get("stage") != "ready":
        abort(404)
    safe_title = re.sub(r"[^\w\s.-]", "", job["title"]).strip() or "audio"
    return send_file(
        job["file"],
        as_attachment=True,
        download_name=f"{safe_title}.mp3",
        mimetype="audio/mpeg",
    )


if __name__ == "__main__":
    app.run(host="127.0.0.1", port=5001, debug=False)
