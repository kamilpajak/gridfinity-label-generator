from catalog.views import SimplifiedViews, ThreadRun, side_segment, socket_pocket


def test_simplified_views_carry_no_thread_runs_unless_given():
    assert SimplifiedViews(front_part=None, side_part=None).side_threads == ()


def test_thread_run_has_no_inset_cap_unless_given():
    assert ThreadRun(z_from=-30.0, z_to=0.0, radius=5.0).max_inset is None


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
