import json
import os
from pathlib import Path

_model = None
_model_key = None

MODEL_CHOICES = ["tiny", "base", "small", "medium", "large-v3"]

_config_path = (
    Path(__file__).resolve().parents[2] / "data" / "config.json"
)


def _env_defaults():
    return {
        "model": os.environ.get("KARAOKE_WHISPER_MODEL", "medium"),
        "device": os.environ.get("KARAOKE_WHISPER_DEVICE", "cpu"),
        "compute_type": os.environ.get(
            "KARAOKE_WHISPER_COMPUTE_TYPE", "int8"
        ),
    }


_settings = _env_defaults()


def load_settings():
    """Overlay saved config (data/config.json) onto env defaults."""
    global _settings
    _settings = _env_defaults()
    try:
        saved = json.loads(_config_path.read_text())
        _settings.update(
            {k: v for k, v in saved.items() if k in _settings}
        )
    except (OSError, json.JSONDecodeError):
        pass


def save_settings():
    _config_path.parent.mkdir(parents=True, exist_ok=True)
    _config_path.write_text(json.dumps(_settings, indent=2))


def set_model(name):
    """Switch the Whisper model; takes effect on next transcription."""
    _settings["model"] = name
    save_settings()


def current_model():
    return _settings["model"]


def _get_model():
    """Lazily load the Whisper model (downloads on first use)."""
    global _model, _model_key
    key = (
        _settings["model"],
        _settings["device"],
        _settings["compute_type"],
    )
    if _model is not None and _model_key == key:
        return _model

    from faster_whisper import WhisperModel

    try:
        _model = WhisperModel(
            _settings["model"],
            device=_settings["device"],
            compute_type=_settings["compute_type"],
        )
    except Exception:
        if _settings["device"] == "cpu":
            raise
        _model = WhisperModel(
            _settings["model"], device="cpu", compute_type="int8"
        )
    _model_key = key
    return _model


def _collect_segments(model, path):
    from core.transliterate import romanize

    segments, _ = model.transcribe(str(path), word_timestamps=True)

    result = []
    for segment in segments:
        words = []
        for w in segment.words or []:
            text = w.word.strip()
            if not text:
                continue
            display, native = romanize(text)
            word = {"text": display, "start": round(w.start, 3)}
            if native is not None:
                word["native"] = native
            words.append(word)
        if words:
            result.append(
                {
                    "text": segment.text.strip(),
                    "start": round(segment.start, 3),
                    "words": words,
                }
            )
    return result


def transcribe_segments(path):
    """Transcribe an audio file into phrase-level segments.

    Returns a list of {"text", "start", "words"} dicts where `words`
    is a list of {"text", "start"} dicts with word-level timestamps.
    Falls back to CPU if the MPS backend fails mid-transcription.
    """
    global _model
    model = _get_model()
    try:
        return _collect_segments(model, path)
    except Exception:
        if getattr(model.model, "device", None) != "mps":
            raise
        from faster_whisper import WhisperModel

        _model = WhisperModel(
            _settings["model"], device="cpu", compute_type="int8"
        )
        return _collect_segments(_model, path)


def transcribe_words(path):
    """Flat list of {"text", "start"} dicts in chronological order."""
    return [
        word
        for segment in transcribe_segments(path)
        for word in segment["words"]
    ]


load_settings()
