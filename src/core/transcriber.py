_model = None


def _get_model():
    """Lazily load the Whisper model (downloads ~150MB on first use)."""
    global _model
    if _model is None:
        from faster_whisper import WhisperModel

        _model = WhisperModel("base", device="cpu", compute_type="int8")
    return _model


def transcribe_segments(path):
    """Transcribe an audio file into phrase-level segments.

    Returns a list of {"text", "start", "words"} dicts where `words`
    is a list of {"text", "start"} dicts with word-level timestamps.
    """
    model = _get_model()
    segments, _ = model.transcribe(str(path), word_timestamps=True)

    result = []
    for segment in segments:
        words = [
            {"text": w.word.strip(), "start": round(w.start, 3)}
            for w in (segment.words or [])
            if w.word.strip()
        ]
        if words:
            result.append(
                {
                    "text": segment.text.strip(),
                    "start": round(segment.start, 3),
                    "words": words,
                }
            )
    return result


def transcribe_words(path):
    """Flat list of {"text", "start"} dicts in chronological order."""
    return [
        word
        for segment in transcribe_segments(path)
        for word in segment["words"]
    ]
