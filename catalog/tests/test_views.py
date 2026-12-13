from catalog.views import side_segment, socket_pocket


def _unordered(segments):
    return sorted(tuple(sorted(segment)) for segment in segments)


def test_socket_pocket_is_two_flanks_and_a_floor():
    pocket = socket_pocket(2.0, 3.0, lambda x: 5.0)

    assert _unordered(pocket) == _unordered([
        side_segment(3.0, 2.0, 5.0, 2.0),
        side_segment(3.0, -2.0, 5.0, -2.0),
        side_segment(3.0, -2.0, 3.0, 2.0),
    ])


def test_socket_pocket_flanks_end_on_the_surface_at_the_flank():
    pocket = socket_pocket(2.0, 3.0, lambda x: 10.0 - x)

    flank_tops = sorted(-min(a[0], b[0]) for a, b in pocket if a[1] == b[1])
    assert flank_tops == [8.0, 8.0]
