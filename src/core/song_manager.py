import json
import re
import shutil
import time
from pathlib import Path


class SongManager:
    """Manages song folders under data/songs/.

    Each song gets its own folder containing the original audio file
    and a song.json metadata file.
    """

    SUPPORTED_EXTENSIONS = {".mp3", ".wav"}

    def __init__(self, data_dir=None):
        self.data_dir = (
            Path(data_dir)
            if data_dir
            else Path(__file__).resolve().parents[2] / "data" / "songs"
        )
        self.data_dir.mkdir(parents=True, exist_ok=True)

    def import_song(self, filepath):
        """Copy an audio file into a new song folder and return its metadata dict."""
        source = Path(filepath)
        if source.suffix.lower() not in self.SUPPORTED_EXTENSIONS:
            raise ValueError(f"Unsupported audio format: {source.suffix}")
        if not source.exists():
            raise FileNotFoundError(source)

        song_dir = self._unique_song_dir(source.stem)
        song_dir.mkdir(parents=True)

        audio_name = f"original{source.suffix.lower()}"
        shutil.copy2(source, song_dir / audio_name)

        song = {
            "id": song_dir.name,
            "name": source.stem,
            "folder": str(song_dir),
            "original_audio": audio_name,
            "instrumental_audio": None,
            "has_lyrics": False,
            "lyric_offset": 0.0,
            "created_at": time.time(),
        }
        self._write_metadata(song_dir, song)
        return self._with_paths(song)

    def load_all(self):
        """Return metadata dicts for every song folder, sorted by name."""
        songs = []
        for song_dir in sorted(self.data_dir.iterdir()):
            metadata = song_dir / "song.json"
            if not song_dir.is_dir() or not metadata.exists():
                continue
            try:
                song = json.loads(metadata.read_text())
            except (json.JSONDecodeError, OSError):
                continue
            songs.append(self._with_paths(song))
        return sorted(songs, key=lambda s: s["name"].lower())

    def get_song(self, song_id):
        """Load a single song by folder name."""
        metadata = self.data_dir / song_id / "song.json"
        if not metadata.exists():
            return None
        song = json.loads(metadata.read_text())
        return self._with_paths(song)

    def import_youtube(self, url, progress_cb=None):
        """Download audio from a YouTube URL into a new song folder.

        `progress_cb` (optional) receives status strings during download.
        Returns the same song dict shape as import_song().
        """
        import tempfile

        from core.youtube_importer import download_audio

        with tempfile.TemporaryDirectory() as tmp:
            mp3_path, _title = download_audio(url, tmp, progress_cb)
            return self.import_song(str(mp3_path))

    def set_instrumental_file(self, song_id, src_path):
        """Copy an audio file into the song folder as instrumental.mp3
        and record it in the song's metadata. Returns updated song dict."""
        song = self.get_song(song_id)
        if song is None:
            return None
        dest = Path(song["folder"]) / "instrumental.mp3"
        shutil.copy2(src_path, dest)
        song["instrumental_audio"] = "instrumental.mp3"
        self.save_song(song)
        return song

    def delete_song(self, song_id):
        """Permanently delete a song folder and all its contents."""
        song_dir = self.data_dir / song_id
        if not song_dir.is_dir():
            return False
        shutil.rmtree(song_dir)
        return True

    def save_song(self, song):
        """Write metadata back to disk, stripping derived path fields."""
        song_dir = Path(song["folder"])
        clean = {k: v for k, v in song.items() if k not in ("path",)}
        self._write_metadata(song_dir, clean)

    @staticmethod
    def _write_metadata(song_dir, song):
        (song_dir / "song.json").write_text(
            json.dumps(song, indent=2, ensure_ascii=False)
        )

    @staticmethod
    def _with_paths(song):
        """Add derived fields: 'path' (original audio) and 'folder'."""
        folder = Path(song["folder"])
        song = dict(song)
        song["folder"] = str(folder)
        song["path"] = str(folder / song["original_audio"])
        return song

    def _unique_song_dir(self, name):
        """Return a non-existing folder name derived from the song name."""
        slug = re.sub(r"[^\w\-]+", "-", name).strip("-").lower() or "song"
        candidate = self.data_dir / slug
        counter = 2
        while candidate.exists():
            candidate = self.data_dir / f"{slug}-{counter}"
            counter += 1
        return candidate
