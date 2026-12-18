"""Contract test of the local item store against docs/contracts/local-store.odcs.yaml (ADR-0014): the file is valid
ODCS, the engine writes items as the contract says, and it accepts exactly the metadata the contract allows.

Tests are Given-When-Then. Fixtures are invented (conftest.py).
"""

from __future__ import annotations

import json
from datetime import datetime
from functools import cache
from pathlib import Path

import jsonschema
import pytest
import yaml

from engine import results, store
from engine.import_prototype import check_folder, import_prototype
from engine.load_playlist import load_playlist
from engine.tests.conftest import (
    FakeYouTube,
    invented_info,
    invented_metadata,
    invented_news_result,
    invented_talk_result,
)
from engine.youtube import YouTubeError

REPO = Path(__file__).resolve().parents[2]
CONTRACT_FILE = REPO / "docs" / "contracts" / "local-store.odcs.yaml"
ODCS_SCHEMA_FILE = Path(__file__).resolve().parent / "schemas" / "odcs-json-schema-v3.2.0.json"

VIDEO = "abcDEF12345"

_JSON_TYPES = {"string": "string", "integer": "integer", "number": "number", "boolean": "boolean",
               "array": "array", "object": "object"}
_FORMATS = jsonschema.FormatChecker(formats=())


@_FORMATS.checks("date-time", raises=ValueError)
def _is_date_time_with_offset(value: object) -> bool:
    if not isinstance(value, str):
        return True
    return datetime.fromisoformat(value).tzinfo is not None


@cache
def contract() -> dict:
    return yaml.safe_load(CONTRACT_FILE.read_text(encoding="utf-8"))


def schema_object(name: str) -> dict:
    return next(o for o in contract()["schema"] if o["name"] == name)


def as_json_schema(name: str, *, exact: bool) -> dict:
    """The contract's object as a JSON Schema: types, required (non-null), enums and logicalTypeOptions."""
    properties, required = {}, []
    for prop in schema_object(name).get("properties", []):
        json_type = _JSON_TYPES[prop["logicalType"]]
        rule: dict = {"type": json_type if prop.get("required") else [json_type, "null"]}
        if "enum" in prop:
            rule["enum"] = [e["value"] for e in prop["enum"]]
        rule.update(prop.get("logicalTypeOptions", {}))
        properties[prop["name"]] = rule
        if prop.get("required"):
            required.append(prop["name"])
    return {"type": "object", "properties": properties, "required": required, "additionalProperties": not exact}


def contract_errors(name: str, value: object, *, exact: bool) -> list[str]:
    validator = jsonschema.Draft202012Validator(as_json_schema(name, exact=exact), format_checker=_FORMATS)
    return [f"{list(e.absolute_path)}: {e.message}" for e in validator.iter_errors(value)]


def file_presence_errors(folder: Path) -> list[str]:
    """Checks an item folder against each object's `filePresence` for the item's status."""
    status = json.loads((folder / store.ITEM_FILE).read_text(encoding="utf-8"))["status"]
    present = {p.name for p in folder.iterdir()}
    errors = []
    for obj in item_objects():
        rule = presence(obj)
        name = obj["physicalName"]
        if status in rule["requiredWhen"] and name not in present:
            errors.append(f"{name} missing for a {status} item")
        if name in present and status not in rule["allowedWhen"]:
            errors.append(f"{name} not allowed for a {status} item")
    known = {o["physicalName"] for o in item_objects()}
    errors += [f"{name} is not in the contract" for name in sorted(present - known)]
    return errors


def presence(obj: dict) -> dict:
    return next(c["value"] for c in obj["customProperties"] if c["property"] == "filePresence")


def item_objects() -> list[dict]:
    """The contract's objects that are files of an item folder (those with a `filePresence` rule)."""
    return [o for o in contract()["schema"] if any(c["property"] == "filePresence" for c in o["customProperties"])]


def metadata_properties(required: bool) -> list[dict]:
    return [p for p in schema_object("metadata")["properties"] if bool(p.get("required")) == required]


def _breaking_value(prop: dict):
    """A value of the right type that breaks the property's options (blank text, zero seconds)."""
    return 0 if prop["logicalType"] == "integer" else ""


def _wrong_type_value(prop: dict):
    return "90" if prop["logicalType"] == "integer" else 90


# --- The contract itself --------------------------------------------------------------------------------------------


def test_the_contract_is_valid_odcs_v3_2_0():
    # Given the contract file and the official ODCS JSON Schema
    odcs = json.loads(ODCS_SCHEMA_FILE.read_text(encoding="utf-8"))

    # When the file is validated
    errors = [e.message for e in jsonschema.Draft201909Validator(odcs).iter_errors(contract())]

    # Then it has no errors
    assert errors == []


# --- What the engine writes -----------------------------------------------------------------------------------------


def test_an_item_folder_holds_exactly_the_files_of_the_contract(prototype, data_dir):
    # Given a video imported from the prototype
    prototype.add_video(VIDEO)
    import_prototype(prototype.root, data_dir)

    # When its folder is listed
    files = sorted(p.name for p in store.item_dir(data_dir, VIDEO).iterdir())

    # Then it has the files the contract requires for a pending item, named as the contract says, and nothing else
    assert files == sorted(o["physicalName"] for o in item_objects() if "pending" in presence(o)["requiredWhen"])
    assert (store.ITEM_FILE, store.METADATA_FILE, store.TRANSCRIPT_FILE, store.RESULT_FILE) == tuple(
        schema_object(n)["physicalName"] for n in ("item", "metadata", "transcript", "result"))


def test_item_json_written_by_the_engine_matches_the_contract(prototype, data_dir):
    # Given a video imported from the prototype
    prototype.add_video(VIDEO)
    import_prototype(prototype.root, data_dir)

    # When its item.json is read
    item = store.read_item(data_dir, VIDEO)

    # Then it has every field of the contract and no other, each with the contract's type, values and format
    assert sorted(item) == sorted(p["name"] for p in schema_object("item")["properties"])
    assert contract_errors("item", item, exact=True) == []
    # and its key is the folder's name, and `reason` is null because it did not fail
    assert item["video_id"] == store.item_dir(data_dir, VIDEO).name
    assert (item["reason"] is None) == (item["status"] != "failed")


def test_an_item_added_from_a_playlist_matches_the_contract(data_dir):
    # Given a video added from a playlist
    load_playlist("https://www.youtube.com/playlist?list=PL_inventada", 1, data_dir, FakeYouTube(video_ids=[VIDEO]),
                  sleep=lambda s: None)
    folder = store.item_dir(data_dir, VIDEO)

    # When its files are read
    item = store.read_item(data_dir, VIDEO)
    meta = json.loads((folder / store.METADATA_FILE).read_text(encoding="utf-8"))

    # Then it has the contract's files, its record matches the contract exactly and its metadata matches it too
    assert file_presence_errors(folder) == []
    assert contract_errors("item", item, exact=True) == []
    assert item["origin"] == "playlist"
    assert contract_errors("metadata", meta, exact=False) == []


def test_every_object_of_the_contract_says_when_its_file_is_present():
    # Given the contract's objects
    # When their file-presence rules are read
    rules = {o["physicalName"]: presence(o) for o in item_objects()}

    # Then each names statuses from the item's list, and a required file is always allowed
    status = next(p for p in schema_object("item")["properties"] if p["name"] == "status")
    statuses = {e["value"] for e in status["enum"]}
    for name, rule in rules.items():
        assert set(rule["requiredWhen"]) <= set(rule["allowedWhen"]) <= statuses, name


def test_items_written_by_the_engine_hold_the_files_the_contract_allows(prototype, data_dir):
    # Given items written by the engine in every way it can: imported, added, failed with metadata, failed without
    prototype.add_video(VIDEO)
    import_prototype(prototype.root, data_dir)
    added, no_captions, private = "added000001", "nocaptions1", "private0001"
    youtube = FakeYouTube(video_ids=[private, no_captions, added], infos={
        no_captions: invented_info(no_captions, auto_orig=False, translations=("es",)),
        private: YouTubeError("ERROR: [youtube] x: Private video")})
    load_playlist("https://www.youtube.com/playlist?list=PL_inventada", 3, data_dir, youtube, sleep=lambda s: None)

    # When each folder is checked against the contract's file-presence rules, its record and its metadata
    for video_id in (VIDEO, added, no_captions, private):
        folder = store.item_dir(data_dir, video_id)
        item = store.read_item(data_dir, video_id)

        # Then every folder holds the files its status requires and no other, and what it holds matches the contract
        assert file_presence_errors(folder) == [], video_id
        assert contract_errors("item", item, exact=True) == [], video_id
        assert (item["reason"] is None) == (item["status"] != "failed"), video_id
        if (folder / store.METADATA_FILE).exists():
            meta = json.loads((folder / store.METADATA_FILE).read_text(encoding="utf-8"))
            assert contract_errors("metadata", meta, exact=False) == [], video_id
    # and both kinds of failed items were covered
    assert (store.item_dir(data_dir, no_captions) / store.METADATA_FILE).exists()
    assert not (store.item_dir(data_dir, private) / store.METADATA_FILE).exists()


def test_the_file_presence_check_finds_a_folder_that_breaks_it(tmp_path):
    # Given a failed item that has a transcript, and a pending item without one
    failed, pending = tmp_path / "failed", tmp_path / "pending"
    for folder, status, files in ((failed, "failed", ["transcript.md"]), (pending, "pending", ["metadata.json"])):
        folder.mkdir()
        (folder / "item.json").write_text(json.dumps({"status": status}), encoding="utf-8")
        for name in files:
            (folder / name).write_text("x", encoding="utf-8")

    # When they are checked
    # Then both are refused (so the test above would catch an engine that wrote them)
    assert file_presence_errors(failed) == ["transcript.md not allowed for a failed item"]
    assert file_presence_errors(pending) == ["transcript.md missing for a pending item"]


@pytest.mark.parametrize("field,value", [
    ("status", "listo"), ("origin", "otro"), ("video_id", "corto"), ("added_at", "ayer"),
    ("added_at", "2026-12-01T14:31:56"), ("reason", 3), ("extra", "x"),
])
def test_the_item_contract_refuses_values_outside_it(field, value):
    # Given a valid item record
    item = {"video_id": VIDEO, "status": "pending", "added_at": "2026-12-01T14:31:56+00:00",
            "origin": "prototype", "reason": None}
    assert contract_errors("item", item, exact=True) == []

    # When one field gets a value the contract does not allow
    item[field] = value

    # Then the contract check finds it (so the test above would catch an engine that wrote it)
    assert contract_errors("item", item, exact=True) != []


# --- What the engine accepts ----------------------------------------------------------------------------------------


def test_the_invented_metadata_of_the_tests_matches_the_contract():
    # Given the metadata the tests use as a valid video
    # When it is checked against the contract
    # Then it matches, so the other tests start from valid metadata
    assert contract_errors("metadata", invented_metadata(VIDEO), exact=False) == []


@pytest.mark.parametrize("prop", metadata_properties(required=True), ids=lambda p: p["name"])
def test_the_engine_refuses_metadata_without_a_required_field_of_the_contract(prototype, prop):
    # Given a prototype video whose metadata lacks one field the contract requires
    meta = invented_metadata(VIDEO)
    del meta[prop["name"]]
    folder = prototype.add_video(VIDEO, metadata=meta)

    # When the engine checks it
    problem = check_folder(folder)

    # Then it refuses it, as the contract does
    assert problem
    assert contract_errors("metadata", meta, exact=False) != []


_BROKEN_REQUIRED = [(p, case, value) for p in metadata_properties(required=True)
                    for case, value in (("blank or zero", _breaking_value(p)), ("wrong type", _wrong_type_value(p)))]


@pytest.mark.parametrize("prop,case,value", _BROKEN_REQUIRED, ids=[f"{p['name']}: {c}" for p, c, _ in _BROKEN_REQUIRED])
def test_the_engine_refuses_a_required_field_that_breaks_the_contract(prototype, prop, case, value):
    # Given a prototype video whose metadata has one required field blank, zero or of the wrong type
    meta = invented_metadata(VIDEO, **{prop["name"]: value})
    folder = prototype.add_video(VIDEO, metadata=meta)

    # When the engine checks it
    problem = check_folder(folder)

    # Then both the engine and the contract refuse it
    assert problem
    assert contract_errors("metadata", meta, exact=False) != []


@pytest.mark.parametrize("prop", metadata_properties(required=False), ids=lambda p: p["name"])
def test_the_engine_accepts_metadata_without_an_optional_field_of_the_contract(prototype, prop):
    # Given a prototype video whose metadata lacks one field the contract makes optional
    meta = invented_metadata(VIDEO)
    del meta[prop["name"]]
    folder = prototype.add_video(VIDEO, metadata=meta)

    # When the engine checks it
    problem = check_folder(folder)

    # Then it accepts it, as the contract does
    assert problem is None
    assert contract_errors("metadata", meta, exact=False) == []


def test_the_engine_accepts_metadata_with_fields_the_contract_does_not_list(prototype):
    # Given a prototype video whose metadata has a field the contract does not list
    folder = prototype.add_video(VIDEO, metadata=invented_metadata(VIDEO, view_count=12))

    # When the engine checks it
    # Then it accepts it ("other fields may appear and are ignored by readers")
    assert check_folder(folder) is None


def test_the_engine_refuses_a_transcript_without_timestamps_as_the_contract_says(prototype):
    # Given a prototype video whose transcript has no `[mm:ss]` timestamp
    folder = prototype.add_video(VIDEO, transcript="# Título\n\n---\n\nTexto sin marcas.\n")

    # When the engine checks it
    # Then it refuses it ("it has at least one timestamp")
    assert check_folder(folder)


# --- The result of a processed item (plan row 3d) -------------------------------------------------------------------


@pytest.mark.parametrize("result", [invented_news_result(), invented_talk_result()], ids=["news", "talk"])
def test_a_ready_item_written_by_the_engine_matches_the_contract(data_dir, result):
    # Given an item added from a playlist, processed with a valid result
    load_playlist("https://www.youtube.com/playlist?list=PL_inventada", 1, data_dir, FakeYouTube(video_ids=[VIDEO]),
                  sleep=lambda s: None)
    assert results.save_result(data_dir, VIDEO, result, now=lambda: "2026-12-18T16:30:00+00:00").accepted
    folder = store.item_dir(data_dir, VIDEO)

    # When its files are read
    item = store.read_item(data_dir, VIDEO)
    saved = json.loads((folder / store.RESULT_FILE).read_text(encoding="utf-8"))

    # Then the folder holds the files of a ready item, its record matches the contract exactly, and so does its result
    assert item["status"] == "ready"
    assert file_presence_errors(folder) == []
    assert contract_errors("item", item, exact=True) == []
    assert contract_errors("result", saved, exact=True) == []


def test_the_result_schema_of_the_engine_has_the_fields_of_the_contract():
    # Given the contract's result object and the engine's JSON Schema of results
    in_contract = {p["name"] for p in schema_object("result")["properties"]}

    # When the schema's top-level fields are listed
    in_schema = set(results.result_schema()["properties"])

    # Then they are the same fields
    assert in_schema == in_contract


def test_a_result_the_contract_refuses_is_refused_by_the_engine(data_dir):
    # Given a result without a field the contract requires
    result = invented_news_result()
    required = [p["name"] for p in schema_object("result")["properties"] if p.get("required")]
    del result[required[0]]

    # When the contract and the engine check it
    # Then both refuse it
    assert contract_errors("result", result, exact=True) != []
    assert results.check_result(result, duration=90) != []
