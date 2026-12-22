from faster_whisper import WhisperModel


_model = None


def _get_model():
    """Lazily load the Whisper model (downloads ~150MB on first use)."""
    global _model
    if _model is None:
        _model = WhisperModel("base", device="cpu", compute_type="int8")
    return _model


def transcribe_words(path):
    """Transcribe an audio file and return word-level timestamps.

    Returns a list of {"text": str, "start": float} dicts in
    chronological order.
    """
    model = _get_model()
    segments, _ = model.transcribe(str(path), word_timestamps=True)

    words = []
    for segment in segments:
        for word in segment.words or []:
            text = word.word.strip()
            if text:
                words.append({"text": text, "start": round(word.start, 3)})
    return words
