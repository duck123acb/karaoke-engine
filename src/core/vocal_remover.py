import subprocess
import tempfile
from pathlib import Path

from core.youtube_importer import _ffmpeg_path


class VocalRemover:
    """Quick vocal reduction using ffmpeg mid/side processing.

    Vocals are usually panned to the center of a stereo mix, so
    subtracting the left and right channels cancels them, leaving an
    instrumental-ish backing track. Instant and offline, but quality
    is worse than ML separation — best on older stereo mixes.
    """

    def __init__(self, song_manager):
        self.song_manager = song_manager

    def reduce_vocals(self, song):
        """Produce instrumental.mp3 for `song`. Returns updated song dict."""

        source = Path(song["folder"]) / song["original_audio"]
        if not source.exists():
            raise FileNotFoundError(source)

        with tempfile.TemporaryDirectory() as tmp:
            out = Path(tmp) / "instrumental.mp3"
            # Keep the side channel only: center (vocals) cancels out
            subprocess.run(
                [
                    _ffmpeg_path(), "-y", "-i", str(source),
                    "-af",
                    "pan=stereo|c0=0.5*FL-0.5*FR|c1=0.5*FR-0.5*FL",
                    "-vn", "-q:a", "2", str(out),
                ],
                check=True,
                capture_output=True,
            )
            updated = self.song_manager.set_instrumental_file(
                song["id"], str(out)
            )

        song["instrumental_audio"] = "instrumental.mp3"
        return updated or song
