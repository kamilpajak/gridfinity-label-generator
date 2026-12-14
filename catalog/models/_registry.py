"""Map family names to generator callables and dispatch."""
from catalog.models.washer import (
    flat_washer, spring_washer, helical_spring_washer, curved_washer,
    toothed_lock_washer, toothed_lock_washer_internal, countersunk_toothed_washer,
    square_washer, tab_washer, spherical_seating_washer, wave_washer,
)
from catalog.models.square_hole_washer import square_hole_washer
from catalog.models.wedge_lock_washer import wedge_lock_washer
from catalog.models.hex_nut import hex_nut
from catalog.models.flange_nut import flange_nut
from catalog.models.cap_nut import cap_nut
from catalog.models.castle_nut import castle_nut
from catalog.models.collar_nut import collar_nut
from catalog.models.square_nut import square_nut
from catalog.models.wing_nut import wing_nut
from catalog.models.lock_nut import lock_nut
from catalog.models.knurled_nut import knurled_nut
from catalog.models.slotted_round_nut import slotted_round_nut
from catalog.models.slotted_face_nut import slotted_face_nut
from catalog.models.cross_hole_nut import cross_hole_nut
from catalog.models.tslot_nut import tslot_nut
from catalog.models.retaining_ring import retaining_ring
from catalog.models.hex_bolt import hex_bolt
from catalog.models.socket_screw import socket_screw, socket_screw_views
from catalog.models.set_screw import set_screw, set_screw_views
from catalog.models.slotted_screw import slotted_screw, slotted_screw_views
from catalog.models.stud import stud
from catalog.models.carriage_bolt import carriage_bolt
from catalog.models.prism_head_bolt import prism_head_bolt
from catalog.models.hex_flange_bolt import hex_flange_bolt
from catalog.models.knurled_screw import knurled_screw
from catalog.models.wing_screw import wing_screw
from catalog.models.eye_bolt import eye_bolt
from catalog.models.t_head_bolt import t_head_bolt
from catalog.models.nib_bolt import nib_bolt
from catalog.models.shoulder_screw import shoulder_screw, shoulder_screw_views
from catalog.models.square_head_bolt import square_head_bolt
from catalog.models.turnbuckle_nut import turnbuckle_nut
from catalog.models.knurled_screw_high import knurled_screw_high
from catalog.views import SimplifiedViews

KNOWN_FAMILIES = {
    "flat_washer": flat_washer,
    "spring_washer": spring_washer,
    "helical_spring_washer": helical_spring_washer,
    "curved_washer": curved_washer,
    "toothed_lock_washer": toothed_lock_washer,
    "toothed_lock_washer_internal": toothed_lock_washer_internal,
    "countersunk_toothed_washer": countersunk_toothed_washer,
    "square_washer": square_washer,
    "tab_washer": tab_washer,
    "spherical_seating_washer": spherical_seating_washer,
    "wave_washer": wave_washer,
    "square_hole_washer": square_hole_washer,
    "wedge_lock_washer": wedge_lock_washer,
    "hex_nut": hex_nut,
    "flange_nut": flange_nut,
    "cap_nut": cap_nut,
    "castle_nut": castle_nut,
    "collar_nut": collar_nut,
    "square_nut": square_nut,
    "wing_nut": wing_nut,
    "lock_nut": lock_nut,
    "knurled_nut": knurled_nut,
    "slotted_round_nut": slotted_round_nut,
    "slotted_face_nut": slotted_face_nut,
    "cross_hole_nut": cross_hole_nut,
    "tslot_nut": tslot_nut,
    "retaining_ring": retaining_ring,
    "hex_bolt": hex_bolt,
    "socket_screw": socket_screw,
    "set_screw": set_screw,
    "slotted_screw": slotted_screw,
    "stud": stud,
    "carriage_bolt": carriage_bolt,
    "prism_head_bolt": prism_head_bolt,
    "hex_flange_bolt": hex_flange_bolt,
    "knurled_screw": knurled_screw,
    "wing_screw": wing_screw,
    "eye_bolt": eye_bolt,
    "t_head_bolt": t_head_bolt,
    "nib_bolt": nib_bolt,
    "shoulder_screw": shoulder_screw,
    "square_head_bolt": square_head_bolt,
    "turnbuckle_nut": turnbuckle_nut,
    "knurled_screw_high": knurled_screw_high,
}


def build_part(family: str, shape: dict):
    if family not in KNOWN_FAMILIES:
        raise ValueError(f"unknown family '{family}'")
    return KNOWN_FAMILIES[family](**shape)


THREADED_FAMILIES: frozenset[str] = frozenset({
    "cap_nut",
    "carriage_bolt",
    "castle_nut",
    "collar_nut",
    "cross_hole_nut",
    "eye_bolt",
    "flange_nut",
    "hex_bolt",
    "hex_flange_bolt",
    "hex_nut",
    "knurled_nut",
    "knurled_screw",
    "knurled_screw_high",
    "lock_nut",
    "nib_bolt",
    "prism_head_bolt",
    "set_screw",
    "shoulder_screw",
    "slotted_face_nut",
    "slotted_round_nut",
    "slotted_screw",
    "socket_screw",
    "square_head_bolt",
    "square_nut",
    "stud",
    "t_head_bolt",
    "tslot_nut",
    "turnbuckle_nut",
    "wing_nut",
    "wing_screw",
})

UNTHREADED_FAMILIES: frozenset[str] = frozenset({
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

# A threaded family belongs here once both of its views follow ISO 6410-3 Table 1.
READY_THREADED_FAMILIES: frozenset[str] = frozenset()


def is_ready(family: str) -> bool:
    """Whether the family's drawings are fit for the generated set."""
    if family not in KNOWN_FAMILIES:
        raise ValueError(f"unknown family '{family}'")
    if family in UNTHREADED_FAMILIES:
        return True
    if family in THREADED_FAMILIES:
        return family in READY_THREADED_FAMILIES
    raise ValueError(
        f"family '{family}' is in neither THREADED_FAMILIES nor UNTHREADED_FAMILIES"
    )


SIMPLIFIED_VIEWS = {
    "slotted_screw": slotted_screw_views,
    "socket_screw": socket_screw_views,
    "set_screw": set_screw_views,
    "shoulder_screw": shoulder_screw_views,
}


def simplified_views(family: str, shape: dict) -> SimplifiedViews | None:
    """The family's views in ISO 6410-3 simplified form, or None to project the part as is."""
    builder = SIMPLIFIED_VIEWS.get(family)
    return builder(**shape) if builder else None
