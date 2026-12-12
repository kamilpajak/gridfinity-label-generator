import pytest

EXPECTED_UNTHREADED = frozenset({
    "countersunk_toothed_washer",
    "curved_washer",
    "flat_washer",
    "helical_spring_washer",
    "retaining_ring",
    "spherical_seating_washer",
    "spring_washer",
    "square_hole_washer",
    "square_washer",
    "tab_washer",
    "toothed_lock_washer",
    "toothed_lock_washer_internal",
    "wave_washer",
    "wedge_lock_washer",
})


def test_every_family_is_classified():
    from catalog.models._registry import KNOWN_FAMILIES, THREADED_FAMILIES

    assert THREADED_FAMILIES.isdisjoint(EXPECTED_UNTHREADED)
    assert set(KNOWN_FAMILIES) == THREADED_FAMILIES | EXPECTED_UNTHREADED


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
