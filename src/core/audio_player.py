import array
import threading

import miniaudio


class AudioPlayer:
    """Audio playback backed by miniaudio.

    The file is decoded once to PCM in memory, then streamed to the
    output device through a generator. Play/pause/seek/position are
    all handled in Python, so seeking works for every supported
    format (MP3, WAV, OGG, FLAC, ...).

    Poll `position` (e.g. with a QTimer) for progress display.
    """

    _SAMPLE_RATE = 44100
    _NCHANNELS = 2
    _OUTPUT_FORMAT = miniaudio.SampleFormat.SIGNED16

    def __init__(self):
        self._sound = None       # miniaudio.DecodedSoundFile
        self._device = None      # miniaudio.PlaybackDevice
        self._state = "stopped"  # "stopped" | "playing" | "paused"
        self._pos_frames = 0     # read cursor; frozen while paused
        self._pause = threading.Event()
        self._volume = 1.0
        # Preallocated silence for paused playback
        self._silence = array.array("h", [0]) * (65536 * self._NCHANNELS)

    def load(self, path):
        """Decode an audio file. Stops any currently playing track first."""
        self.stop()
        self._sound = miniaudio.decode_file(str(path))
        self._pos_frames = 0
        self._state = "stopped"

    def play(self):
        if self._sound is None:
            return
        if self._state == "paused":
            self._pause.clear()
            self._state = "playing"
            return
        self._pos_frames = 0
        self._pause.clear()
        self._state = "playing"
        self._start_device()

    def pause(self):
        if self._state == "playing":
            self._pause.set()
            self._state = "paused"

    def resume(self):
        if self._state == "paused":
            self._pause.clear()
            self._state = "playing"

    def stop(self):
        self._state = "stopped"
        self._pos_frames = 0
        self._pause.set()
        if self._device is not None:
            self._device.stop()

    def seek(self, seconds):
        """Jump to a position in seconds. Works in any state."""
        if self._sound is None:
            return False
        frames = int(seconds * self._sound.sample_rate)
        self._pos_frames = max(0, min(frames, self._sound.num_frames))
        return True

    def set_volume(self, level):
        """Set volume, 0.0 (silent) to 1.0 (full)."""
        self._volume = max(0.0, min(1.0, level))
        if self._device is not None:
            self._device.set_master_volume(self._volume)

    @property
    def position(self):
        """Current playback position in seconds."""
        if self._sound is None:
            return 0.0
        return self._pos_frames / self._sound.sample_rate

    @property
    def is_playing(self):
        return self._state == "playing"

    @property
    def is_paused(self):
        return self._state == "paused"

    @property
    def duration(self):
        """Track length in seconds, or None if no file is loaded."""
        return self._sound.duration if self._sound else None

    # -- internals -------------------------------------------------

    def _start_device(self):
        if self._device is None:
            self._device = miniaudio.PlaybackDevice(
                output_format=self._OUTPUT_FORMAT,
                nchannels=self._NCHANNELS,
                sample_rate=self._SAMPLE_RATE,
                buffersize_msec=200,
            )
            self._device.set_master_volume(self._volume)

        stream = self._callback_generator()
        next(stream)  # prime the generator
        self._device.start(stream)

    def _callback_generator(self):
        """Yields PCM chunks for the audio device.

        Each send(n) from the device requests n frames; we return
        exactly n frames of audio (or silence while paused) without
        advancing the read cursor.
        """
        samples = self._sound.samples
        nchannels = self._sound.nchannels
        total_frames = self._sound.num_frames

        request = yield array.array("h")  # priming yield

        while True:
            n = request if request else 1024
            # Read the shared cursor each chunk so seek() takes effect
            pos = self._pos_frames
            if self._pause.is_set():
                chunk = self._silence[: n * nchannels]
            elif pos >= total_frames:
                # Natural end of track
                self._state = "stopped"
                self._pos_frames = 0
                return
            else:
                end = min(pos + n, total_frames)
                chunk = samples[pos * nchannels : end * nchannels]
                self._pos_frames = end
            request = yield chunk
