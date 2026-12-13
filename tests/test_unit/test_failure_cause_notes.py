"""The causes the ray-by-ray and footprint rows name (raycrafter #325, rays beyond the aperture)."""

from evaluation_tools.failure_causes import ISSUE, cause_of
from evaluation_tools.pages.footprint_section import beyond_aperture_note
from evaluation_tools.pages.raycrafter_rows import mirrored_pupil, paired_ray_rows


def field(position_mm: float, zemax: float, raycrafter: float) -> dict:
    """A field entry with the numbers ``mirrored_pupil`` reads."""
    return {
        "field": 1.0,
        "rays_compared": 10,
        "ray_position_worst_difference_mm": position_mm,
        "ray_slope_worst_difference": 1e-4,
        "divergence_urad_through": {"zemax": zemax, "raycrafter": raycrafter},
    }


def test_mirrored_pupil_needs_far_rays_and_the_same_divergence():
    assert mirrored_pupil([field(14.4, 46.04, 46.04)])
    assert not mirrored_pupil([field(14.4, 46.04, 50.0)])  # divergence differs: not a relabelling
    assert not mirrored_pupil([field(1e-6, 46.04, 46.04)])  # the rays agree
    assert not mirrored_pupil([{"ray_position_worst_difference_mm": 14.4}])  # no divergence given


def test_ray_row_names_the_issue_only_with_the_signature():
    mirrored = paired_ray_rows([field(14.4, 46.04, 46.04)], {"surfaces": []})
    plain = paired_ray_rows([field(14.4, 46.04, 50.0)], {"surfaces": []})
    assert cause_of(mirrored[0]) == (ISSUE, "raycrafter #325")
    assert cause_of(plain[0])[1] == ""


def entry(ours: float, theirs: float) -> dict:
    """A footprint entry with a 6.2 mm aperture."""
    return {
        "raycrafter": {"aperture_diameter_mm": 6.2},
        "raycrafter_compared": {"max_radius_mm": ours},
        "zemax": {"max_radius_mm": theirs},
    }


def test_beyond_aperture_note_needs_ours_beyond_and_theirs_within():
    assert "different rays" in beyond_aperture_note(entry(3.1634, 2.9058))
    assert beyond_aperture_note(entry(3.0, 2.9)) == ""
    assert beyond_aperture_note(entry(3.2, 3.15)) == ""
