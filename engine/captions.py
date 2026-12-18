"""Captions → transcript, without network: the original language, the caption track, the transcript file.

Copied from the prototype's `scripts/fetch_transcript.py` (Ingest-AI) and adapted (ADR-0016, Engine: Claude Code on
Joaquin's PC with Python scripts). Its language detection is kept. Its track choice is narrowed by ENG-02 (each
video is processed from what is said in its original language, never from an automatic translation): only captions
in the original language are used (the creator's first, then YouTube's automatic captions of the original audio).
The prototype's preferred languages, its "translate" option and its last resort (an automatic translation, with a
warning) are gone: a video with no captions in its original language fails (ENG-06).
"""

from __future__ import annotations

PARAGRAPH_SECONDS = 30  # how often a paragraph is cut, with its timestamp
ORIGINAL_LANG_PREFERENCE = 10  # the value yt-dlp gives the original audio track


def base_lang(code: str | None) -> str | None:
    return code.split("-")[0].lower() if code else None


# --- Original language and caption track -------------------------------------------------------------------------


def detect_original_language(info: dict) -> tuple[str | None, str]:
    """Returns (language, how it was detected).

    `info["language"]` is not reliable: with automatic dubbing it may hold a dubbed track's language. In order of
    trust:
    1. the audio track yt-dlp marks as original (language_preference = 10)
    2. if YouTube made automatic captions for a single audio track ("xx-orig"), that language
    3. info["language"]
    4. the subtitles the creator uploaded (ENG-10; Joaquin, 2026-12-18: a transcript by the creator, even a translation, is
       better than none; never an automatic translation): a single language is taken as it is; among several, the
       one the title and description are written in, else English, else the first in alphabetical order
    """
    for f in info.get("formats") or []:
        if f.get("acodec") not in (None, "none") and f.get("language") \
                and f.get("language_preference") == ORIGINAL_LANG_PREFERENCE:
            return base_lang(f["language"]), "pista de audio original"

    orig_keys = [k for k in (info.get("automatic_captions") or {}) if k.endswith("-orig")]
    if len(orig_keys) == 1:
        return base_lang(orig_keys[0][: -len("-orig")]), "única pista de subtítulos automáticos original"

    if info.get("language"):
        return base_lang(info["language"]), "campo language de YouTube (poco confiable)"

    creator = sorted({base_lang(k) for k in (info.get("subtitles") or {}) if k != "live_chat"})
    if len(creator) == 1:
        return creator[0], "única pista de subtítulos subida por el creador"
    if creator:
        guess = _language_of_text(f"{info.get('title') or ''}\n{(info.get('description') or '')[:500]}", creator)
        if guess:
            return guess, "idioma del título y la descripción, entre las pistas subidas por el creador"
        if "en" in creator:
            return "en", "inglés, entre varias pistas subidas por el creador"
        return creator[0], "primera de varias pistas subidas por el creador"

    return None, "YouTube no dice el idioma del video"


TEXT_LANGUAGE_MIN_PROBABILITY = 0.9


def _language_of_text(text: str, candidates: list[str]) -> str | None:
    """The candidate language `text` is written in, or None when it is not clear. Offline (langdetect), limited to
    the candidates so a short title is not taken for a close language (Spanish for Portuguese), and seeded so the
    same text always gives the same answer."""
    from langdetect import DetectorFactory, LangDetectException, detector_factory

    if not text.strip():
        return None
    DetectorFactory.seed = 0
    detector_factory.init_factory()
    try:
        detector = detector_factory._factory.create()
        known = set(detector_factory._factory.langlist)
        priors = {lang: 1.0 for lang in candidates if lang in known}
        if not priors:
            return None
        detector.set_prior_map(priors)
        detector.append(text)
        best = detector.get_probabilities()[0]
    except LangDetectException:
        return None
    lang = base_lang(best.lang)
    return lang if lang in candidates and best.prob >= TEXT_LANGUAGE_MIN_PROBABILITY else None


def pick_caption_track(info: dict, original: str | None) -> tuple[str, str, str] | None:
    """Returns (kind, key, url) of the json3 caption track in the original language, or None (ENG-02).

    1. captions uploaded by the creator in the original language ("en", "en-US"…)
    2. YouTube's automatic captions of the original audio ("en-orig")
    Never an automatic translation, and never captions in another language, even uploaded by the creator.
    """
    if not original:
        return None
    manual = info.get("subtitles") or {}
    auto = info.get("automatic_captions") or {}

    def json3_url(tracks: list[dict]) -> str | None:
        for t in tracks or []:
            if t.get("ext") == "json3" and t.get("url"):
                return t["url"]
        return None

    for key in sorted(manual, key=lambda k: (k != original, k)):
        if key == original or key.startswith(original + "-"):
            url = json3_url(manual[key])
            if url:
                return "manual", key, url

    url = json3_url(auto.get(f"{original}-orig", []))
    if url:
        return "auto", f"{original}-orig", url
    return None


def caption_diagnostics(info: dict) -> dict:
    """What YouTube offered, kept in the metadata to understand a wrong choice later."""
    audio = sorted({
        (f.get("language"), f.get("language_preference"))
        for f in info.get("formats") or []
        if f.get("acodec") not in (None, "none") and f.get("language")
    }, key=lambda x: (-(x[1] if x[1] is not None else -99), x[0] or ""))
    return {
        "info_language": info.get("language"),
        "audio_tracks": [{"language": lang, "preference": pref} for lang, pref in audio],
        "manual_keys": sorted(info.get("subtitles") or {}),
        "auto_orig_keys": sorted(k for k in (info.get("automatic_captions") or {}) if k.endswith("-orig")),
    }


# --- Transcript ------------------------------------------------------------------------------------------------------


def parse_json3(data: dict) -> list[tuple[float, str]]:
    """YouTube's json3 captions as [(start second, text)], without empty events."""
    segments: list[tuple[float, str]] = []
    for ev in data.get("events", []):
        segs = ev.get("segs")
        if not segs:
            continue
        text = " ".join("".join(s.get("utf8", "") for s in segs).replace("\n", " ").split())
        if text:
            segments.append((ev.get("tStartMs", 0) / 1000.0, text))
    return segments


def fmt_ts(seconds: float) -> str:
    s = int(seconds)
    h, rem = divmod(s, 3600)
    m, sec = divmod(rem, 60)
    return f"{h}:{m:02d}:{sec:02d}" if h else f"{m:02d}:{sec:02d}"


def build_transcript(segments: list[tuple[float, str]], chapters: list[dict] | None) -> str:
    """Groups the segments in paragraphs of ~PARAGRAPH_SECONDS, each with its timestamp, under chapter headings."""
    chapters = sorted(chapters or [], key=lambda c: c.get("start_time", 0))
    lines: list[str] = []
    ch_idx = -1
    para_start: float | None = None
    para_words: list[str] = []

    def flush():
        nonlocal para_start, para_words
        if para_words:
            lines.append(f"[{fmt_ts(para_start)}] {' '.join(para_words)}")
            lines.append("")
        para_start, para_words = None, []

    for start, text in segments:
        new_ch = ch_idx
        while new_ch + 1 < len(chapters) and start >= chapters[new_ch + 1].get("start_time", 0):
            new_ch += 1
        if new_ch != ch_idx:
            flush()
            ch_idx = new_ch
            ch = chapters[ch_idx]
            lines.append(f"## [{fmt_ts(ch.get('start_time', 0))}] {ch.get('title', '').strip()}")
            lines.append("")

        if para_start is not None and start - para_start >= PARAGRAPH_SECONDS:
            flush()
        if para_start is None:
            para_start = start
        para_words.append(text)

    flush()
    return "\n".join(lines).rstrip() + "\n"


def render_markdown(meta: dict, body: str) -> str:
    """The transcript file: a header with the video's data, a `---` line, then the body."""
    cap = meta.get("captions", {})
    header = [
        f"# {meta.get('title', '')}",
        "",
        f"- Canal: {meta.get('channel') or ''}",
        f"- URL: {meta.get('url', '')}",
        f"- Publicado: {meta.get('upload_date') or ''}",
        f"- Duración: {fmt_ts(meta.get('duration') or 0)}",
        f"- Subtítulos: {cap.get('kind', '')} ({cap.get('key', '')}), idioma original: {cap.get('original_language')}",
        "",
        "---",
        "",
        "",
    ]
    return "\n".join(header) + body
