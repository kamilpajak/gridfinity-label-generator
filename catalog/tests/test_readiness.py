import json
from pathlib import Path

import pytest


def test_every_family_is_classified():
    from catalog.models._registry import (
        KNOWN_FAMILIES, THREADED_FAMILIES, UNTHREADED_FAMILIES,
    )

    assert THREADED_FAMILIES.isdisjoint(UNTHREADED_FAMILIES)
    assert set(KNOWN_FAMILIES) == THREADED_FAMILIES | UNTHREADED_FAMILIES


def test_ready_threaded_families_are_threaded():
    from catalog.models._registry import READY_THREADED_FAMILIES, THREADED_FAMILIES

    assert READY_THREADED_FAMILIES <= THREADED_FAMILIES


def test_is_ready():
    from catalog.models._registry import is_ready

    assert is_ready("flat_washer") is True
    assert is_ready("retaining_ring") is True
    assert is_ready("hex_nut") is False
    assert is_ready("slotted_screw") is False
    with pytest.raises(ValueError):
        is_ready("no_such_family")


def test_is_ready_rejects_a_family_nobody_classified(monkeypatch):
    from catalog.models import _registry

    monkeypatch.setitem(_registry.KNOWN_FAMILIES, "threaded_rod", _registry.KNOWN_FAMILIES["stud"])

    with pytest.raises(ValueError, match="threaded_rod"):
        _registry.is_ready("threaded_rod")


def test_committed_manifest_matches_the_registry():
    from catalog.models._registry import is_ready

    root = Path(__file__).resolve().parents[2]
    standards = json.loads((root / "catalog/out/manifest.json").read_text())["standards"]

    stale = [
        key for key, entry in sorted(standards.items())
        if entry["ready"] is not is_ready(entry["family"])
    ]

    assert stale == []


def test_simplified_views_cover_the_slotted_socket_set_and_shoulder_screws():
    from catalog.models._registry import SIMPLIFIED_VIEWS

    assert set(SIMPLIFIED_VIEWS) == {"slotted_screw", "socket_screw", "set_screw", "shoulder_screw"}
