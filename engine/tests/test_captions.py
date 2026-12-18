"""ENG-02 and ENG-10 (creator subtitles when YouTube does not say the language). ENG-02 (each video is processed from what is said in its original language, never from an automatic translation,
even with dubbed audio): choosing the caption track and building the transcript, as ADR-0016 (Engine: Claude Code on
Joaquin's PC with Python scripts) keeps them from the prototype.

Tests are Given-When-Then. Fixtures are invented (conftest.py): yt-dlp-shaped info, no network.
"""

from __future__ import annotations

from engine import captions, store
from engine.tests.conftest import caption_url, invented_info

VIDEO = "abcDEF12345"


# --- Original language ----------------------------------------------------------------------------------------------


def test_ENG_02_the_original_language_is_the_audio_track_youtube_marks_as_original():
    # Given an English video dubbed into Spanish and German, whose `language` field says Spanish
    info = invented_info(VIDEO, original="en", dubbed=("es", "de"), info_language="es")

    # When its original language is detected
    language, how = captions.detect_original_language(info)

    # Then it is English, taken from the audio track marked as original
    assert language == "en"
    assert how


def test_ENG_02_without_a_marked_audio_track_the_only_original_captions_give_the_language():
    # Given a video with no audio track marked as original, but automatic captions of only one original audio
    info = invented_info(VIDEO, original="pt", mark_original_audio=False, info_language="es")

    # When its original language is detected
    language, _ = captions.detect_original_language(info)

    # Then it is the language of those original captions
    assert language == "pt"


def test_ENG_02_as_a_last_resort_the_language_field_of_youtube_is_used():
    # Given a video with no audio track marked as original and no original automatic captions
    info = invented_info(VIDEO, original="en", mark_original_audio=False, auto_orig=False, info_language="en")

    # When its original language is detected
    language, _ = captions.detect_original_language(info)

    # Then YouTube's `language` field is used
    assert language == "en"


def no_language_signal(manual: tuple[str, ...], **overrides) -> dict:
    """A video where YouTube says nothing about the language: no audio language, no original automatic captions, no
    `language` field; only the subtitles the creator uploaded."""
    return invented_info(VIDEO, original="en", manual=manual, auto_orig=False,
                         formats=[{"acodec": "none", "vcodec": "avc1"}, {"acodec": "opus"}], language=None,
                         **overrides)


def test_ENG_10_with_no_other_signal_a_single_track_by_the_creator_gives_the_language():
    # Given a video where YouTube does not say its language, with a single subtitle track uploaded by the creator
    info = no_language_signal(manual=("en-US",))

    # When its original language is detected and the caption track is chosen
    language, how = captions.detect_original_language(info)
    track = captions.pick_caption_track(info, language)

    # Then the language is that track's, and that track is used
    assert language == "en"
    assert "creador" in how
    assert track is not None and track[:2] == ("manual", "en-US")


def test_ENG_10_with_tracks_by_the_creator_in_several_languages_the_one_in_the_language_of_the_title_is_used():
    # Given a video where YouTube does not say its language, with creator subtitles in English and Spanish,
    # and a title and description written in Spanish
    info = no_language_signal(manual=("en", "es"), title="Una charla inventada sobre cómo se cocina el pan casero",
                              description="En este video inventado explicamos paso a paso cómo hacer pan en casa, "
                                          "con harina, agua, sal y mucha paciencia.")

    # When its original language is detected and the caption track is chosen
    language, how = captions.detect_original_language(info)
    track = captions.pick_caption_track(info, language)

    # Then it is Spanish, and the creator's Spanish track is used
    assert language == "es"
    assert "título" in how
    assert track is not None and track[:2] == ("manual", "es")


def test_ENG_10_with_tracks_by_the_creator_in_several_languages_none_like_the_title_english_is_used():
    # Given creator subtitles in Spanish and English, and a title and description in German
    info = no_language_signal(manual=("es", "en"), title="Ein erfundener Vortrag über das Backen von Brot",
                              description="In diesem erfundenen Video erklären wir Schritt für Schritt, wie man "
                                          "zu Hause Brot backt.")

    # When its original language is detected
    language, _ = captions.detect_original_language(info)

    # Then English is used
    assert language == "en"


def test_ENG_10_with_tracks_by_the_creator_in_several_languages_none_like_the_title_nor_english_the_first_is_used():
    # Given creator subtitles in French and Spanish, and a title and description in German
    info = no_language_signal(manual=("fr", "es"), title="Ein erfundener Vortrag über das Backen von Brot",
                              description="In diesem erfundenen Video erklären wir Schritt für Schritt, wie man "
                                          "zu Hause Brot backt.")

    # When its original language is detected
    language, _ = captions.detect_original_language(info)

    # Then a track is still used (the first, in a fixed order), since any transcript is better than none
    assert language == "es"


def test_ENG_10_with_no_signal_and_no_tracks_by_the_creator_the_language_stays_unknown():
    # Given a video where YouTube says nothing about the language and the creator uploaded no subtitles
    info = no_language_signal(manual=())

    # When its original language is detected
    language, _ = captions.detect_original_language(info)

    # Then it stays unknown, so the video fails (ENG-06) instead of using an automatic translation
    assert language is None


def test_ENG_10_the_language_field_comes_before_a_single_track_by_the_creator():
    # Given a video whose `language` field says Spanish, with a single subtitle track uploaded by the creator in English
    info = invented_info(VIDEO, original="es", manual=("en",), auto_orig=False, mark_original_audio=False,
                         info_language="es")

    # When its original language is detected
    language, _ = captions.detect_original_language(info)

    # Then YouTube's field wins, so the English track (a translation by the creator) is not used
    assert language == "es"


# --- Choosing the caption track -------------------------------------------------------------------------------------


def test_ENG_02_a_dubbed_video_uses_the_captions_of_its_original_audio():
    # Given an English video dubbed into Spanish, with original captions and a Spanish automatic translation
    info = invented_info(VIDEO, original="en", dubbed=("es",), translations=("es",), info_language="es")

    # When the caption track is chosen
    track = captions.pick_caption_track(info, "en")

    # Then it is the automatic captions of the original English audio
    assert track == ("auto", "en-orig", caption_url(VIDEO, "en-orig"))


def test_ENG_02_captions_by_the_creator_in_the_original_language_come_first():
    # Given a video with captions uploaded by the creator and automatic ones, both in the original language
    info = invented_info(VIDEO, original="es", manual=("es",))

    # When the caption track is chosen
    track = captions.pick_caption_track(info, "es")

    # Then the creator's captions are used
    assert track == ("manual", "es", caption_url(VIDEO, "es"))


def test_ENG_02_captions_by_the_creator_with_a_region_are_in_the_original_language():
    # Given an English video whose creator uploaded `en-US` captions
    info = invented_info(VIDEO, original="en", manual=("en-US",), auto_orig=False)

    # When the caption track is chosen
    track = captions.pick_caption_track(info, "en")

    # Then those captions are used
    assert track == ("manual", "en-US", caption_url(VIDEO, "en-US"))


def test_ENG_02_never_uses_captions_in_another_language_even_if_the_creator_uploaded_them():
    # Given a Portuguese video with creator captions in English (a translation) and original Portuguese captions
    info = invented_info(VIDEO, original="pt", manual=("en", "es"))

    # When the caption track is chosen
    track = captions.pick_caption_track(info, "pt")

    # Then the Portuguese original is used, not the translations
    assert track == ("auto", "pt-orig", caption_url(VIDEO, "pt-orig"))


def test_ENG_02_never_uses_an_automatic_translation():
    # Given an English video whose only captions are YouTube's automatic translations to Spanish and English
    info = invented_info(VIDEO, original="en", auto_orig=False, translations=("es", "en"))

    # When the caption track is chosen
    track = captions.pick_caption_track(info, "en")

    # Then there is none: a translation is never used, even one into the original language's code
    assert track is None


def test_ENG_02_with_an_unknown_original_language_no_track_is_chosen():
    # Given a video whose original language could not be detected
    info = invented_info(VIDEO, original="en", manual=("en",))

    # When the caption track is chosen without a language
    # Then there is none (guessing could pick a translation)
    assert captions.pick_caption_track(info, None) is None


# --- Building the transcript ----------------------------------------------------------------------------------------


def test_the_captions_become_paragraphs_of_about_30_seconds_with_their_timestamp():
    # Given captions split in short events
    raw = {"events": [
        {"tStartMs": 0, "segs": [{"utf8": "Hola"}, {"utf8": " a todos."}]},
        {"tStartMs": 12_000, "segs": [{"utf8": "Seguimos\ncon"}, {"utf8": " esto."}]},
        {"tStartMs": 20_000},
        {"tStartMs": 25_000, "segs": [{"utf8": "  "}]},
        {"tStartMs": 31_000, "segs": [{"utf8": "Otro párrafo."}]},
        {"tStartMs": 3_725_000, "segs": [{"utf8": "Pasada la hora."}]},
    ]}

    # When they are parsed and the transcript is built
    body = captions.build_transcript(captions.parse_json3(raw), chapters=[])

    # Then each paragraph starts with its timestamp, `[h:mm:ss]` past one hour, and empty events are dropped
    assert body == ("[00:00] Hola a todos. Seguimos con esto.\n\n"
                    "[00:31] Otro párrafo.\n\n"
                    "[1:02:05] Pasada la hora.\n")


def test_chapters_become_headings_with_their_timestamp():
    # Given captions across two chapters
    segments = [(0.0, "Intro."), (65.0, "Tema uno.")]
    chapters = [{"start_time": 60.0, "title": "Tema uno ", "end_time": 90.0},
                {"start_time": 0.0, "title": "Intro", "end_time": 60.0}]

    # When the transcript is built
    body = captions.build_transcript(segments, chapters)

    # Then each chapter starts with `## [mm:ss] <title>`
    assert body == "## [00:00] Intro\n\n[00:00] Intro.\n\n## [01:00] Tema uno\n\n[01:05] Tema uno.\n"


def test_the_transcript_file_has_the_video_header_and_follows_the_contract():
    # Given a video's metadata and its transcript body
    meta = {"title": "Título inventado", "channel": "Canal de prueba", "url": "https://www.youtube.com/watch?v=x",
            "upload_date": "20261120", "duration": 95,
            "captions": {"kind": "auto", "key": "en-orig", "original_language": "en"}}

    # When the transcript file is rendered
    text = captions.render_markdown(meta, "[00:00] Hola.\n")

    # Then it has the header, the `---` line and the body, and the store accepts it as a transcript
    assert text.startswith("# Título inventado\n\n- Canal: Canal de prueba\n")
    assert "- Duración: 01:35\n" in text
    assert "- Subtítulos: auto (en-orig), idioma original: en\n" in text
    assert text.endswith("---\n\n[00:00] Hola.\n")
    assert store.check_transcript(text) is None
