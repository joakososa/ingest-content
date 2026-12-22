"""ENG-04 (each processed video ends with a news card or a talk sheet and becomes ready), ENG-05 (an incomplete result,
or one with a timestamp beyond the video's duration, is not shown: the item stays pending and the report says why),
ENG-06 (the final report) and ENG-07 (processing again replaces the card or sheet without downloading again).

Tests are Given-When-Then. Fixtures are invented (conftest.py): no network.
"""

from __future__ import annotations

import json
from pathlib import Path

import jsonschema
import pytest

from engine import results, store
from engine.report import format_report
from engine.report import main as report_main
from engine.save_result import main as save_main
from engine.tests.conftest import (
    INVENTED_TRANSCRIPT,
    invented_metadata,
    invented_news_result,
    invented_talk_result,
)

VIDEO = "abcDEF12345"
NOW = "2026-12-18T16:30:00+00:00"


def pending_item(data_dir: Path, video_id: str = VIDEO, **meta) -> Path:
    """An invented pending item of a 90-second video."""
    store.create_item(data_dir, video_id, status=store.PENDING, origin="playlist", added_at="2026-12-18T15:00:00+00:00",
                      files={store.METADATA_FILE: json.dumps(invented_metadata(video_id, **meta)),
                             store.TRANSCRIPT_FILE: INVENTED_TRANSCRIPT.format(video_id=video_id)})
    return store.item_dir(data_dir, video_id)


def save(data_dir: Path, result: object, video_id: str = VIDEO) -> results.Outcome:
    return results.save_result(data_dir, video_id, result, now=lambda: NOW)


def result_file(data_dir: Path, video_id: str = VIDEO) -> Path:
    return store.item_dir(data_dir, video_id) / store.RESULT_FILE


# --- ENG-04: a valid result makes the item ready --------------------------------------------------------------------


@pytest.mark.parametrize("result", [invented_news_result(), invented_talk_result()], ids=["news", "talk"])
def test_ENG_04_a_valid_result_is_saved_and_the_item_becomes_ready(data_dir, result):
    # Given a pending item
    pending_item(data_dir)

    # When a valid news card or talk sheet is saved for it
    outcome = save(data_dir, result)

    # Then it is kept as the item's result and the item is ready, with when it was processed and no rejection
    assert outcome.accepted and outcome.reason is None
    assert json.loads(result_file(data_dir).read_text(encoding="utf-8")) == {**result, "written_at": NOW}
    item = store.read_item(data_dir, VIDEO)
    assert item["status"] == store.READY
    assert item["processed_at"] == NOW
    assert item["rejected_reason"] is None


def test_ENG_04_the_result_schema_is_a_valid_json_schema_and_takes_both_kinds():
    # Given the result schema of the engine
    schema = results.result_schema()

    # When it is checked as a JSON Schema and used on an invented card and sheet
    jsonschema.Draft202012Validator.check_schema(schema)

    # Then it is valid, and both pass
    assert results.check_result(invented_news_result(), duration=90) == []
    assert results.check_result(invented_talk_result(), duration=90) == []


# --- ENG-04: the engine dates the result, in Argentina time ---------------------------------------------------------


def test_ENG_04_the_engine_dates_the_result_when_it_keeps_it(data_dir):
    # Given a pending item and a result the subagent wrote without a date
    pending_item(data_dir)
    result = invented_news_result()
    del result["written_at"]

    # When it is saved
    outcome = save(data_dir, result)

    # Then it is kept with the moment it was saved, the same as the item's processed_at
    assert outcome.accepted
    kept = json.loads(result_file(data_dir).read_text(encoding="utf-8"))
    assert kept["written_at"] == NOW == store.read_item(data_dir, VIDEO)["processed_at"]


def test_ENG_04_a_date_written_by_the_subagent_is_replaced(data_dir):
    # Given a result whose subagent made up a date
    pending_item(data_dir)

    # When it is saved
    save(data_dir, invented_news_result(written_at="2030-01-01T00:00:00+00:00"))

    # Then the engine's date is kept instead
    assert json.loads(result_file(data_dir).read_text(encoding="utf-8"))["written_at"] == NOW


def test_ENG_04_the_engine_dates_in_argentina_time(data_dir):
    # Given a pending item
    pending_item(data_dir)

    # When a result is saved with the engine's own clock
    assert results.save_result(data_dir, VIDEO, invented_talk_result()).accepted

    # Then the date and processed_at are in Argentina time (UTC-03:00)
    kept = json.loads(result_file(data_dir).read_text(encoding="utf-8"))
    assert kept["written_at"].endswith("-03:00")
    assert store.read_item(data_dir, VIDEO)["processed_at"] == kept["written_at"]


# --- ENG-05: an incomplete or out-of-range result is not shown ------------------------------------------------------


def _without(result: dict, path: tuple) -> dict:
    copy = json.loads(json.dumps(result))
    target = copy
    for key in path[:-1]:
        target = target[key]
    del target[path[-1]]
    return copy


def _with(result: dict, path: tuple, value) -> dict:
    copy = json.loads(json.dumps(result))
    target = copy
    for key in path[:-1]:
        target = target[key]
    target[path[-1]] = value
    return copy


INCOMPLETE = [
    ("news without summary", _without(invented_news_result(), ("summary",))),
    ("news with a blank summary", _with(invented_news_result(), ("summary",), "  ")),
    ("news without facts", _with(invented_news_result(), ("facts",), [])),
    ("news fact without time", _without(invented_news_result(), ("facts", 0, "t"))),
    ("talk without thesis", _without(invented_talk_result(), ("thesis",))),
    ("talk without speakers", _with(invented_talk_result(), ("speakers",), [])),
    ("talk of an unknown type", _with(invented_talk_result(), ("talk_type",), "podcast")),
    ("talk without sections", _with(invented_talk_result(), ("sections",), [])),
    ("talk section without its paragraph", _without(invented_talk_result(), ("sections", 1, "short"))),
    ("talk without quality", _without(invented_talk_result(), ("quality",))),
    ("talk quality without ads", _without(invented_talk_result(), ("quality", "ads"))),
    ("unknown kind", _with(invented_news_result(), ("kind",), "meme")),
    ("time as text", _with(invented_news_result(), ("facts", 0, "t"), "0:00")),
    ("negative time", _with(invented_news_result(), ("facts", 0, "t"), -1)),
    ("not an object", ["una lista"]),
]


def test_ENG_04_a_sheet_from_before_talk_v3_with_long_versions_is_still_valid():
    # Given a sheet like the ones already kept, with a longer version of a section
    result = _with(invented_talk_result(), ("sections", 0, "long"), "Un párrafo más largo, con más.")

    # When it is checked
    # Then it is still a valid result
    assert results.check_result(result, duration=90) == []


@pytest.mark.parametrize("result", [r for _, r in INCOMPLETE], ids=[name for name, _ in INCOMPLETE])
def test_ENG_05_an_incomplete_result_is_not_saved_and_the_item_stays_pending_with_the_reason(data_dir, result):
    # Given a pending item
    folder = pending_item(data_dir)

    # When an incomplete result is saved for it
    outcome = save(data_dir, result)

    # Then it is refused with a reason in Spanish, nothing is kept, and the item stays pending with that reason
    assert not outcome.accepted
    assert outcome.reason and "resultado" in outcome.reason
    assert not (folder / store.RESULT_FILE).exists()
    item = store.read_item(data_dir, VIDEO)
    assert item["status"] == store.PENDING
    assert item["rejected_reason"] == outcome.reason


@pytest.mark.parametrize("path", [("facts", 1, "t")], ids=["news fact"])
def test_ENG_05_a_news_card_with_a_timestamp_beyond_the_duration_is_not_saved(data_dir, path):
    # Given a pending item of a 90-second video
    pending_item(data_dir)

    # When a news card with a fact at second 91 is saved
    outcome = save(data_dir, _with(invented_news_result(), path, 91))

    # Then it is refused, naming the second and the duration, and the item stays pending
    assert not outcome.accepted
    assert "91" in outcome.reason and "90" in outcome.reason
    assert store.read_item(data_dir, VIDEO)["status"] == store.PENDING


@pytest.mark.parametrize("path", [("sections", 1, "t"), ("quality", "ads", 0, "t")], ids=["section", "ad"])
def test_ENG_05_a_talk_sheet_with_a_timestamp_beyond_the_duration_is_not_saved(data_dir, path):
    # Given a pending item of a 90-second video
    pending_item(data_dir)

    # When a talk sheet with a timestamp at second 300 is saved
    outcome = save(data_dir, _with(invented_talk_result(), path, 300))

    # Then it is refused and the item stays pending
    assert not outcome.accepted
    assert "300" in outcome.reason
    assert not result_file(data_dir).exists()


def test_ENG_05_a_timestamp_at_the_last_second_is_within_the_duration(data_dir):
    # Given a pending item of a 90-second video
    pending_item(data_dir)

    # When a news card with a fact at second 90 is saved
    outcome = save(data_dir, _with(invented_news_result(), ("facts", 1, "t"), 90))

    # Then it is accepted
    assert outcome.accepted


def test_ENG_05_a_result_file_that_is_not_json_is_not_saved(data_dir, tmp_path, capsys):
    # Given a pending item and a result file that is not JSON
    pending_item(data_dir)
    broken = tmp_path / "resultado.json"
    broken.write_text("{ esto no es json", encoding="utf-8")

    # When it is saved with the command
    code = save_main([VIDEO, str(broken), "--data", str(data_dir)])

    # Then the command says why, the item stays pending, and the run can go on
    assert code == 1
    assert "no es JSON" in capsys.readouterr().out
    assert store.read_item(data_dir, VIDEO)["status"] == store.PENDING


def test_ENG_04_the_command_saves_a_result_file(data_dir, tmp_path, capsys):
    # Given a pending item and a valid result file written by a subagent
    pending_item(data_dir)
    written = tmp_path / "resultado.json"
    written.write_text(json.dumps(invented_talk_result(), ensure_ascii=False), encoding="utf-8")

    # When it is saved with the command
    code = save_main([VIDEO, str(written), "--data", str(data_dir)])

    # Then the item is ready and the command says so
    assert code == 0
    assert "listo" in capsys.readouterr().out
    assert store.read_item(data_dir, VIDEO)["status"] == store.READY


# --- ENG-07: processing again ---------------------------------------------------------------------------------------


def test_ENG_07_processing_again_replaces_the_result_and_leaves_the_transcript_and_metadata(data_dir):
    # Given a ready item
    folder = pending_item(data_dir)
    assert save(data_dir, invented_news_result()).accepted
    before = {name: (folder / name).read_bytes() for name in (store.METADATA_FILE, store.TRANSCRIPT_FILE)}

    # When it is processed again, now as a talk
    outcome = save(data_dir, invented_talk_result())

    # Then the new result replaces the old one, and the metadata and transcript are untouched
    assert outcome.accepted
    assert json.loads(result_file(data_dir).read_text(encoding="utf-8"))["kind"] == "talk"
    assert {name: (folder / name).read_bytes() for name in before} == before
    assert store.read_item(data_dir, VIDEO)["status"] == store.READY


def test_ENG_07_a_new_result_that_is_refused_keeps_the_previous_one(data_dir):
    # Given a ready item
    pending_item(data_dir)
    assert save(data_dir, invented_news_result()).accepted
    previous = result_file(data_dir).read_bytes()

    # When it is processed again and the new result is incomplete
    outcome = save(data_dir, _without(invented_talk_result(), ("thesis",)))

    # Then the previous card stays and the item stays ready, with the reason of the refusal
    assert not outcome.accepted
    assert result_file(data_dir).read_bytes() == previous
    item = store.read_item(data_dir, VIDEO)
    assert item["status"] == store.READY
    assert item["rejected_reason"] == outcome.reason


def test_ENG_07_an_accepted_result_clears_an_earlier_refusal(data_dir):
    # Given a pending item whose first result was refused
    pending_item(data_dir)
    assert not save(data_dir, _without(invented_news_result(), ("summary",))).accepted

    # When a valid result is saved
    assert save(data_dir, invented_news_result()).accepted

    # Then the refusal is gone
    assert store.read_item(data_dir, VIDEO)["rejected_reason"] is None


def test_ENG_06_a_failed_item_takes_no_result(data_dir):
    # Given a failed item
    store.create_item(data_dir, VIDEO, status=store.FAILED, origin="playlist", added_at="2026-12-18T15:00:00+00:00",
                      reason="el video es privado", files={})
    before = store.read_item(data_dir, VIDEO)

    # When a result is saved for it
    outcome = save(data_dir, invented_news_result())

    # Then it is refused and the item is unchanged
    assert not outcome.accepted
    assert "falló" in outcome.reason
    assert store.read_item(data_dir, VIDEO) == before
    assert not result_file(data_dir).exists()


def test_ENG_04_an_item_written_before_the_result_fields_existed_takes_a_result(data_dir):
    # Given a pending item whose record was written before contract 1.2.0 (no processed_at, no rejected_reason)
    folder = pending_item(data_dir)
    record = json.loads((folder / store.ITEM_FILE).read_text(encoding="utf-8"))
    del record["processed_at"], record["rejected_reason"]
    (folder / store.ITEM_FILE).write_text(json.dumps(record), encoding="utf-8")

    # When a valid result is saved for it
    outcome = save(data_dir, invented_news_result())

    # Then it becomes ready and its record gains both fields
    assert outcome.accepted
    written = json.loads((folder / store.ITEM_FILE).read_text(encoding="utf-8"))
    assert written["status"] == store.READY and written["processed_at"] == NOW and written["rejected_reason"] is None


def test_ENG_05_a_video_that_is_not_in_the_inbox_takes_no_result(data_dir):
    # Given an empty inbox
    # When a result is saved for a video that is not in it
    outcome = save(data_dir, invented_news_result())

    # Then it is refused and nothing is created
    assert not outcome.accepted
    assert not store.has_item(data_dir, VIDEO)


# --- ENG-06: the final report ---------------------------------------------------------------------------------------


def test_ENG_06_the_report_says_how_many_were_processed_refused_and_failed_and_why(data_dir):
    # Given a run over four items: one ready, one refused, one failed, and one more pending item left in the inbox
    ready, refused, failed, left = "ready000001", "refused0001", "failed00001", "left0000001"
    for video_id in (ready, refused, left):
        pending_item(data_dir, video_id)
    store.create_item(data_dir, failed, status=store.FAILED, origin="playlist", added_at="2026-12-18T15:00:00+00:00",
                      reason="el video es privado", files={})
    save(data_dir, invented_news_result(), ready)
    refusal = save(data_dir, _with(invented_news_result(), ("facts", 0, "t"), 500), refused).reason

    # When the report of the run is written
    text = format_report(data_dir, [ready, refused, failed])

    # Then it says, in Spanish, how many are ready, refused and failed, why, and how many are still pending
    assert "1 listo" in text
    assert "1 rechazado" in text
    assert "1 fallido" in text
    assert f"{refused}: {refusal}" in text
    assert f"{failed}: el video es privado" in text
    assert "2 pendientes en el inbox" in text


def test_ENG_06_the_report_command_prints_the_report(data_dir, capsys):
    # Given a processed item
    pending_item(data_dir)
    save(data_dir, invented_talk_result())

    # When the report command is run for it
    code = report_main([VIDEO, "--data", str(data_dir)])

    # Then it prints the report
    assert code == 0
    assert "1 listo" in capsys.readouterr().out
