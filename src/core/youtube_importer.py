import os
import re
import shutil
import subprocess
from pathlib import Path

import yt_dlp

try:
    import certifi
except ImportError:
    certifi = None

try:
    import imageio_ffmpeg
except ImportError:
    imageio_ffmpeg = None


def _ffmpeg_path():
    exe = shutil.which("ffmpeg")
    if exe:
        return exe
    if imageio_ffmpeg is not None:
        return imageio_ffmpeg.get_ffmpeg_exe()
    raise RuntimeError("ffmpeg not found on PATH")


def _sanitize(name):
    cleaned = re.sub(r"[^\w\- ]+", "", name).strip()
    return cleaned or "youtube-audio"


def search_videos(query, count=5):
    """Search YouTube and return [{"title", "url", "duration"}]."""

    if certifi is not None and not os.environ.get("SSL_CERT_FILE"):
        os.environ["SSL_CERT_FILE"] = certifi.where()

    ydl_opts = {
        "quiet": True,
        "no_warnings": True,
        "noplaylist": True,
        "extract_flat": True,
    }

    with yt_dlp.YoutubeDL(ydl_opts) as ydl:
        info = ydl.extract_info(f"ytsearch{count}:{query}", download=False)

    results = []
    for entry in (info or {}).get("entries", []) or []:
        url = entry.get("webpage_url") or entry.get("url") or ""
        video_id = entry.get("id")
        if video_id and "watch?v=" not in url:
            url = f"https://www.youtube.com/watch?v={video_id}"
        if not url:
            continue
        results.append(
            {
                "title": entry.get("title") or "Unknown",
                "url": url,
                "duration": entry.get("duration"),
            }
        )
    return results


def download_audio(url, work_dir, progress_cb=None):
    """Download the best audio stream for a YouTube URL and convert it
    to MP3 inside `work_dir`.

    `progress_cb` (optional) is called with a status string during
    download, e.g. "Downloading… 42%".

    Returns (mp3_path, title).
    """
    work_dir = Path(work_dir)

    # macOS framework Python often lacks a CA bundle; point SSL at
    # certifi's certificates so yt-dlp can verify HTTPS.
    if certifi is not None and not os.environ.get("SSL_CERT_FILE"):
        os.environ["SSL_CERT_FILE"] = certifi.where()

    def _hook(d):
        if progress_cb is None:
            return
        if d.get("status") == "downloading":
            total = d.get("total_bytes") or d.get("total_bytes_estimate")
            done = d.get("downloaded_bytes", 0)
            if total:
                progress_cb(f"Downloading… {int(done / total * 100)}%")
            else:
                progress_cb("Downloading…")
        elif d.get("status") == "finished":
            progress_cb("Converting audio…")

    ydl_opts = {
        "format": "bestaudio/best",
        "outtmpl": str(work_dir / "%(title)s.%(ext)s"),
        "noplaylist": True,
        "quiet": True,
        "no_warnings": True,
        "progress_hooks": [_hook],
    }

    with yt_dlp.YoutubeDL(ydl_opts) as ydl:
        info = ydl.extract_info(url, download=True)

    title = info.get("title") or "youtube-audio"
    src = Path(ydl.prepare_filename(info))

    mp3 = work_dir / f"{_sanitize(title)}.mp3"
    subprocess.run(
        [
            _ffmpeg_path(),
            "-y",
            "-i",
            str(src),
            "-vn",
            "-q:a",
            "2",
            str(mp3),
        ],
        check=True,
        capture_output=True,
    )

    return mp3, title
