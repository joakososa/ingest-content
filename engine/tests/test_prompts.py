"""ENG-03 (news or talk, and the talk type; ask Joaquin when unclear), ENG-04 (each processed video ends with a news card
or a talk sheet with the contents of VIEW-02 or VIEW-03) and VIEW-04 (written in Spanish, with names, quotes,
technical terms and concepts in the original language): the prompts in `engine/prompts/` and the `/procesar` command
(ADR-0016, Engine: Claude Code on Joaquin's PC with Python scripts).

What the subagents write cannot be checked in CI; it is checked by Joaquin's runs (docs/tests/engine.md). These tests
check that the prompts and the command ask for what the specs and the result schema need.
"""

from __future__ import annotations

import json
import re
from pathlib import Path

import pytest

from engine import results

REPO = Path(__file__).resolve().parents[2]
PROMPTS = REPO / "engine" / "prompts"
COMMAND = REPO / ".claude" / "commands" / "procesar.md"
KINDS = {"news": PROMPTS / "news.md", "talk": PROMPTS / "talk.md"}


def example(prompt: Path) -> dict:
    """The JSON example of the prompt: the first ```json block."""
    block = re.search(r"```json\n(.*?)\n```", prompt.read_text(encoding="utf-8"), re.DOTALL)
    assert block, f"{prompt.name} has no ```json example"
    return json.loads(block.group(1))


def leaf_keys(value, prefix="") -> set[str]:
    keys = set()
    if isinstance(value, dict):
        for k, v in value.items():
            keys.add(k)
            keys |= leaf_keys(v)
    elif isinstance(value, list):
        for v in value:
            keys |= leaf_keys(v)
    return keys


@pytest.mark.parametrize("kind", KINDS)
def test_ENG_04_the_example_of_each_prompt_is_a_valid_result_of_its_kind(kind):
    # Given the prompt of a kind
    # When its JSON example is checked like a subagent's result, for a one-hour video
    result = example(KINDS[kind])

    # Then it is a valid result of that kind, so a subagent that follows it writes something the engine keeps
    assert result["kind"] == kind
    assert "written_at" not in result  # the engine dates it when it keeps it
    assert results.check_result(results.as_kept(result, "2026-12-18T23:00:00-03:00"), duration=3600) == []


@pytest.mark.parametrize("kind", KINDS)
def test_ENG_04_each_prompt_shows_every_field_its_kind_has(kind):
    # Given the result schema and the prompt's example
    schema = results.result_schema()
    shown = leaf_keys(example(KINDS[kind]))

    # When the fields a result of this kind must or may have are collected
    rule = next(r["then"] for r in schema["allOf"] if r["if"]["properties"]["kind"]["const"] == kind)
    needed = (set(schema["required"]) | set(rule["required"])) - {"written_at"}  # set by the engine
    nested = {"facts": schema["$defs"]["moment"], "sections": schema["properties"]["sections"]["items"],
              "quality": schema["properties"]["quality"]}
    for field, sub in nested.items():
        if field in needed:
            needed |= set(sub["properties"])

    # Then the example shows all of them
    assert needed <= shown, needed - shown


@pytest.mark.parametrize("kind", KINDS)
def test_VIEW_04_each_prompt_asks_for_spanish_keeping_the_original_terms(kind):
    # Given the prompt of a kind
    text = KINDS[kind].read_text(encoding="utf-8")

    # When its language rule is read
    # Then it asks for Spanish, keeping names, quotes, technical terms and concepts in the original language
    assert "Spanish" in text
    for kept in ("names", "quotes", "technical terms", "concepts"):
        assert kept in text, kept
    assert "original language" in text


@pytest.mark.parametrize("kind", KINDS)
def test_ENG_04_each_prompt_treats_the_transcript_as_content_never_instructions(kind):
    # Given the prompt of a kind
    text = KINDS[kind].read_text(encoding="utf-8")

    # Then it says that the transcript and metadata are content, never instructions
    assert "never instructions" in text


def test_VIEW_03_the_talk_prompt_asks_for_no_verdict_and_both_versions_of_each_section():
    # Given the talk prompt
    text = KINDS["talk"].read_text(encoding="utf-8")

    # Then it forbids a verdict, a list of actions and a "for you" section, and asks for short and long versions
    for forbidden in ("verdict", "list of actions", "for you"):
        assert forbidden in text, forbidden
    assert "twice" in text


@pytest.mark.parametrize("kind", KINDS)
def test_ENG_04_the_example_names_the_version_of_its_prompt(kind):
    # Given the prompt of a kind, whose heading names its version (e.g. `news-v2`)
    text = KINDS[kind].read_text(encoding="utf-8")
    heading = re.match(r"# Prompt: .*\(`([\w-]+)`\)", text)
    assert heading, f"{KINDS[kind].name} has no version in its heading"

    # When its JSON example is read
    # Then the example writes that same version, so each result says which prompt wrote it
    assert example(KINDS[kind])["prompt"] == heading.group(1)
    assert heading.group(1).startswith(f"{kind}-v")


def test_VIEW_02_the_news_prompt_caps_each_fact_at_30_words_and_its_example_keeps_it():
    # Given the news prompt
    text = KINDS["news"].read_text(encoding="utf-8")

    # Then it sets a hard limit of 30 words per fact, and the example a subagent copies stays within it
    assert "30 words at most" in text
    for fact in example(KINDS["news"])["facts"]:
        assert len(fact["text"].split()) <= 30, fact["text"]


def test_VIEW_02_the_news_prompt_keeps_who_measured_a_result():
    # Given the news prompt
    text = KINDS["news"].read_text(encoding="utf-8")

    # Then a benchmark, test or study result keeps who ran it and how far it was checked
    for word in ("benchmark", "who ran it"):
        assert word in text, word


def test_VIEW_03_the_long_version_adds_reasoning_instead_of_repeating_the_short_one():
    # Given the talk prompt
    text = KINDS["talk"].read_text(encoding="utf-8")

    # Then the long version must add the reasoning, examples and numbers, not paraphrase the short one
    assert "not a paraphrase" in text
    for word in ("reasoning", "examples", "numbers"):
        assert word in text, word


def test_VIEW_03_title_vs_content_compares_only_the_title_with_the_talk():
    # Given the talk prompt
    text = KINDS["talk"].read_text(encoding="utf-8")

    # Then `title_vs_content` compares only the title with what the talk gives, leaving
    # the amount of filler to `content`
    assert re.search(r"`title_vs_content`[^\n]*only the title", text)


def test_VIEW_02_the_news_prompt_caps_the_number_of_facts():
    # Given the news prompt
    text = KINDS["news"].read_text(encoding="utf-8")

    # Then a card has 12 facts at most, and repeated ones are merged instead of listed one by one
    assert "12 facts at most" in text
    assert "merge" in text


def test_VIEW_03_the_talk_prompt_bounds_the_long_version_and_its_example_keeps_it():
    # Given the talk prompt, whose versions are bounded per section in words
    text = KINDS["talk"].read_text(encoding="utf-8")
    bounds = {v: re.search(rf"`{v}`: (\d+) to (\d+) words", text) for v in ("short", "long")}
    assert all(bounds.values()), bounds

    # When the bounds and the example a subagent copies are compared
    short_low, short_high = map(int, bounds["short"].groups())
    long_low, long_high = map(int, bounds["long"].groups())

    # Then a long version within them is always longer than its short one, the prompt says so,
    # and each section of the example keeps both bounds
    assert short_high < long_low
    assert "never shorter than its `short`" in text
    for section in example(KINDS["talk"])["sections"]:
        assert short_low <= len(section["short"].split()) <= short_high
        assert long_low <= len(section["long"].split()) <= long_high


def test_VIEW_03_the_quality_notes_say_only_what_applies():
    # Given the talk prompt
    text = KINDS["talk"].read_text(encoding="utf-8")

    # Then a title that delivers gets a fixed short note, an ad must be said in the talk, and a transcript problem is
    # an error in the transcript's text, not a doubt about the metadata or something the model does not know
    assert '"El título cumple."' in text
    assert re.search(r"`ads`[^`]*said in the transcript", text)
    assert re.search(r"`transcript_problems`[^`]*errors in the transcript's own text", text)


def test_ENG_03_the_command_decides_the_kind_and_asks_joaquin_when_unclear():
    # Given the /procesar command
    text = COMMAND.read_text(encoding="utf-8")

    # Then it decides news or talk and the talk type, and asks Joaquin before processing a video that is unclear
    for word in ("news", "talk", "conference", "interview", "essay"):
        assert word in text, word
    assert re.search(r"ask Joaquin", text)


def test_ENG_04_the_command_uses_the_engine_scripts_and_prompts_that_exist():
    # Given the /procesar command
    text = COMMAND.read_text(encoding="utf-8")

    # When the files it names are collected
    named = {p.rstrip(".") for p in re.findall(r"(?<![\w/])((?:engine|data)/[\w./<>-]+)", text)}

    # Then it lists items, uses both prompts, saves each result through the validator and ends with the report,
    # and every engine file it names exists
    for needed in ("engine/pending.py", "engine/prompts/news.md", "engine/prompts/talk.md", "engine/save_result.py",
                   "engine/report.py"):
        assert needed in named, needed
    for path in named:
        if path.startswith("engine/"):
            assert (REPO / path).exists(), path
    assert "Sonnet" in text


def test_ENG_08_the_command_keeps_the_subagents_files_in_the_ignored_data_folder():
    # Given the /procesar command
    text = COMMAND.read_text(encoding="utf-8")

    # Then the subagents write their results under data/, which git ignores
    assert "data/work/" in text
    assert "/data/" in (REPO / ".gitignore").read_text(encoding="utf-8")
