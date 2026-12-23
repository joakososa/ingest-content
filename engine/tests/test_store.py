"""ENG-06 (a video that cannot be saved does not stop the run) at the level of the item store: on Windows a folder
that was just written can be held for a moment (antivirus, search indexer), so moving it into place is retried.

Tests are Given-When-Then. Fixtures are invented: no network.
"""

from __future__ import annotations

from pathlib import Path

import pytest

from engine import store

VIDEO = "vid00000001"


def held_for(times: int, calls: list):
    """A rename that is refused `times` times (like Windows' WinError 5), then works."""

    def rename(src: Path, dst: Path) -> None:
        calls.append((src, dst))
        if len(calls) <= times:
            raise PermissionError(5, "Acceso denegado")
        src.rename(dst)

    return rename


def create(data_dir: Path) -> None:
    store.create_item(data_dir, VIDEO, status=store.FAILED, origin="playlist", added_at="2026-12-18T15:00:00+00:00",
                      reason="una razón inventada", files={})


def test_CAP_06_a_failed_item_is_replaced_by_its_new_attempt(data_dir):
    # Given a failed item
    create(data_dir)

    # When its video is tried again and now works
    store.create_item(data_dir, VIDEO, status=store.PENDING, origin="share", added_at="2026-12-22T15:00:00+00:00",
                      files={"transcript.md": "[00:00] texto inventado"}, replace_failed=True)

    # Then only the new attempt is there
    item = store.read_item(data_dir, VIDEO)
    assert (item["status"], item["origin"], item["reason"]) == (store.PENDING, "share", None)
    assert [p.name for p in store.items_dir(data_dir).iterdir()] == [VIDEO]


def test_CAP_06_a_failed_item_stays_if_its_new_attempt_cannot_be_saved(data_dir, monkeypatch):
    # Given a failed item, and a system that lets it be put aside but not the new one be put in its place
    create(data_dir)
    real = store._rename

    def refuse_the_new_one(src: Path, dst: Path) -> None:
        if src.name.startswith(".new-"):
            raise PermissionError(5, "Acceso denegado")
        real(src, dst)

    monkeypatch.setattr(store, "_rename", refuse_the_new_one)
    monkeypatch.setattr(store, "_pause", lambda seconds: None)

    # When its video is tried again
    with pytest.raises(PermissionError):
        store.create_item(data_dir, VIDEO, status=store.PENDING, origin="share", added_at="2026-12-22T15:00:00+00:00",
                          files={}, replace_failed=True)

    # Then the failed item is where it was, and nothing is left aside
    assert store.read_item(data_dir, VIDEO)["status"] == store.FAILED
    assert [p.name for p in store.items_dir(data_dir).iterdir()] == [VIDEO]


@pytest.mark.parametrize("status", [store.PENDING, store.READY])
def test_CAP_06_an_item_that_did_not_fail_is_never_replaced(data_dir, status):
    # Given an item that did not fail
    store.create_item(data_dir, VIDEO, status=status, origin="playlist", added_at="2026-12-18T15:00:00+00:00", files={})

    # When a new attempt tries to replace it
    # Then it is refused
    with pytest.raises(FileExistsError):
        store.create_item(data_dir, VIDEO, status=store.PENDING, origin="share", added_at="2026-12-22T15:00:00+00:00",
                          files={}, replace_failed=True)


def test_ENG_06_a_new_item_folder_held_for_a_moment_is_moved_into_place_on_a_later_try(data_dir, monkeypatch):
    # Given a system that refuses to move the new folder twice and then lets it go
    calls, pauses = [], []
    monkeypatch.setattr(store, "_rename", held_for(2, calls))
    monkeypatch.setattr(store, "_pause", pauses.append)

    # When an item is created
    create(data_dir)

    # Then it is in place after the third try, with a short pause before each retry, and nothing is left aside
    assert store.has_item(data_dir, VIDEO)
    assert len(calls) == 3
    assert len(pauses) == 2 and all(0 < p <= 1 for p in pauses)
    assert [p.name for p in store.items_dir(data_dir).iterdir()] == [VIDEO]


def test_ENG_06_a_new_item_folder_that_stays_held_raises_and_leaves_nothing(data_dir, monkeypatch):
    # Given a system that never lets the new folder be moved
    calls = []
    monkeypatch.setattr(store, "_rename", held_for(1000, calls))
    monkeypatch.setattr(store, "_pause", lambda seconds: None)

    # When an item is created
    # Then it gives up after a few tries with the system's error, and leaves neither the item nor half a folder
    with pytest.raises(PermissionError):
        create(data_dir)
    assert 1 < len(calls) <= 10
    assert not store.has_item(data_dir, VIDEO)
    assert list(store.items_dir(data_dir).iterdir()) == []
