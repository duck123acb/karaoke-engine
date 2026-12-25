import difflib
import json
import re
from pathlib import Path


class LyricsManager:
    """Loads and saves synchronized lyrics for a song.

    lyrics.json lives inside the song's folder and has the shape:

        {
          "lines": [
            {"words": [{"text": "Hello", "time": 1.25}, ...]},
            ...
          ]
        }

    `time` is the timestamp (seconds) at which the word is sung, or
    null until the sync step assigns it.
    """

    FILENAME = "lyrics.json"

    @staticmethod
    def _path(song):
        return Path(song["folder"]) / LyricsManager.FILENAME

    @classmethod
    def load(cls, song):
        """Return the lyrics dict for a song, or an empty structure."""
        path = cls._path(song)
        if not path.exists():
            return cls.empty()
        try:
            data = json.loads(path.read_text())
        except (json.JSONDecodeError, OSError):
            return cls.empty()
        if not isinstance(data, dict) or "lines" not in data:
            return cls.empty()
        return data

    @classmethod
    def save(cls, song, lyrics):
        """Write the lyrics dict to the song's folder."""
        cls._path(song).write_text(
            json.dumps(lyrics, indent=2, ensure_ascii=False)
        )

    @staticmethod
    def empty():
        return {"lines": []}

    @staticmethod
    def to_text(lyrics):
        """Render lyrics as plain text, one lyric line per text line."""
        lines = []
        for line in lyrics.get("lines", []):
            words = [w.get("text", "") for w in line.get("words", [])]
            lines.append(" ".join(words))
        return "\n".join(lines)

    @classmethod
    def from_text(cls, text, previous=None):
        """Build a lyrics dict from plain text (one line per lyric line).

        Words are split on whitespace and get time=None. If `previous`
        lyrics are given, timestamps are carried over for words that
        still appear in the same order.
        """
        old_times = cls._timed_words(previous) if previous else []
        old_lookup = {}
        for text_, time_ in old_times:
            old_lookup.setdefault(text_, []).append(time_)

        lines = []
        for raw_line in text.splitlines():
            words = []
            for word_text in raw_line.split():
                time_ = None
                if word_text in old_lookup and old_lookup[word_text]:
                    time_ = old_lookup[word_text].pop(0)
                words.append({"text": word_text, "time": time_})
            if words:
                lines.append({"words": words})
        return {"lines": lines}

    @staticmethod
    def _timed_words(lyrics):
        """Flatten lyrics to an ordered list of (text, time) pairs."""
        pairs = []
        for line in lyrics.get("lines", []):
            for word in line.get("words", []):
                pairs.append((word.get("text", ""), word.get("time")))
        return pairs

    @classmethod
    def align_times(cls, lyrics, heard_words):
        """Assign timestamps to lyric words from a transcription.

        `heard_words` is a list of {"text", "start"} dicts (e.g. from
        core.transcriber.transcribe_words). Lyric words are matched to
        heard words by normalized text using sequence alignment;
        unmatched words get interpolated timestamps. Mutates and
        returns `lyrics`.
        """
        flat = [
            word
            for line in lyrics.get("lines", [])
            for word in line.get("words", [])
        ]
        if not flat or not heard_words:
            return lyrics

        from core.transliterate import romanize

        heard_texts = [
            cls._normalize(romanize(w["text"])[0]) for w in heard_words
        ]
        lyric_texts = [
            cls._normalize(romanize(w["text"])[0]) for w in flat
        ]

        matcher = difflib.SequenceMatcher(
            None, lyric_texts, heard_texts, autojunk=False
        )

        times = [None] * len(flat)
        for block in matcher.get_matching_blocks():
            for k in range(block.size):
                times[block.a + k] = heard_words[block.b + k]["start"]

        # Interpolate unmatched words between timed anchors
        anchored = [i for i, t in enumerate(times) if t is not None]
        if not anchored:
            return lyrics

        first, last = anchored[0], anchored[-1]

        # Words before the first match take its timestamp
        for i in range(first):
            times[i] = times[first]
        # Words after the last match take its timestamp
        for i in range(last + 1, len(flat)):
            times[i] = times[last]
        # Evenly distribute words inside each gap between anchors
        for a_i in range(len(anchored) - 1):
            start_i, end_i = anchored[a_i], anchored[a_i + 1]
            t0, t1 = times[start_i], times[end_i]
            span = end_i - start_i
            for i in range(start_i + 1, end_i):
                times[i] = round(t0 + (t1 - t0) * (i - start_i) / span, 3)

        for word, t in zip(flat, times):
            word["time"] = t
        return lyrics

    @staticmethod
    def from_transcript(segments):
        """Build a lyrics dict directly from transcription segments.

        Each segment becomes a lyric line; word timestamps come from
        the transcription. Used for auto-generated lyrics (e.g.
        YouTube imports).
        """
        lines = []
        for segment in segments:
            words = []
            for w in segment.get("words", []):
                word = {"text": w["text"], "time": w["start"]}
                if w.get("native") is not None:
                    word["native"] = w["native"]
                words.append(word)
            if words:
                lines.append({"words": words})
        return {"lines": lines}

    @staticmethod
    def _normalize(text):
        """Lowercase and strip punctuation for fuzzy matching."""
        return re.sub(r"[^\w\s']", "", text.lower()).strip()
