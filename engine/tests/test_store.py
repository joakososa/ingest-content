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
