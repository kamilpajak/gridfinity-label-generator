from catalog.build_catalog import _load_dimensions
from catalog.qa import print_test_variants


def test_print_test_renders_a_simplified_family_with_its_served_views(tmp_path, monkeypatch):
    entries = _load_dimensions("catalog/dimensions")
    calls = []
    monkeypatch.setattr(print_test_variants, "_load_dimensions", lambda _dir: entries)
    monkeypatch.setattr(print_test_variants, "render_two_views",
                        lambda *args, **kwargs: calls.append(kwargs))
    monkeypatch.setattr(print_test_variants, "STANDARDS", ("din84",))
    monkeypatch.setattr(print_test_variants, "FACTORS", (1.0,))
    monkeypatch.chdir(tmp_path)

    print_test_variants.main()

    assert [call.get("views") is not None for call in calls] == [True]
