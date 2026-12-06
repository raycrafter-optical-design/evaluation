"""Fields given as real image heights: their beam angles, and RayCrafter's rays at Zemax's points.

Review of round 8: the evaluation turned US005899585's real image heights into angles by the
paraxial tangent rule, so its field scans were compared up to 0.7 deg apart (8.0 mm at 16.30 deg,
where the beam that lands there is at 15.63) and its RMS spot "failed" by 6.4 %.
"""

from pathlib import Path

import numpy as np
import pytest

from evaluation_tools.from_zemax import compare_raycrafter
from evaluation_tools.from_zemax import zemax_reference as zemax
from evaluation_tools.from_zemax.extra_fields import read_extra_fields
from evaluation_tools.from_zemax.image_height_angles import stopped_at_pupil_points
from evaluation_tools.pages.zemax_run_raycrafter import zemax_onset_of_stopping

US = Path(__file__).parents[2] / "designs" / "from_zemax" / "US005899585_Example01P"


@pytest.fixture(scope="module")
def us_bench():
    """US005899585 as RayCrafter imports it, its Zemax folder and the field that is swept."""
    bench, _ = compare_raycrafter.open_bench(US)
    folder = zemax.reference_folder(US) / compare_raycrafter.system_of(US)
    return bench, folder, 0  # field 0: on the axis, at the primary wavelength


def test_a_real_image_height_needs_raycrafters_chief_ray(us_bench):
    _, folder, _ = us_bench
    with pytest.raises(ValueError, match="real image height"):
        compare_raycrafter.angle_of_field(folder)


def test_real_image_heights_are_the_angles_whose_chief_ray_lands_there(us_bench):
    bench, folder, index = us_bench
    to_angle = compare_raycrafter.angle_of_field(folder, bench, index)
    fields, angles = compare_raycrafter.beam_angles_deg(folder)

    # The file's own fields: Zemax's angles, from its chief ray in object space.
    assert to_angle(fields) == pytest.approx(angles, abs=1e-6)
    # Between them the tangent rule is wrong by up to 0.7 deg: 8.0 mm is 15.63 deg, not 16.30.
    assert to_angle([8.0])[0] == pytest.approx(15.628, abs=1e-3)
    assert to_angle([-8.0])[0] == pytest.approx(-15.628, abs=1e-3)


def test_raycrafter_stops_the_rays_zemax_stops_at_its_extra_fields(us_bench):
    bench, folder, index = us_bench
    to_angle = compare_raycrafter.angle_of_field(folder, bench, index)
    for extra in read_extra_fields(folder):
        rays = extra["rays"]
        ours = stopped_at_pupil_points(
            bench, index, float(to_angle([extra["field"]])[0]), rays["px"], rays["py"]
        )
        assert np.array_equal(ours, rays["vignetteCode"] != 0), extra["field"]


def test_the_onset_note_says_where_each_program_starts_to_stop_rays():
    extras = [
        {"angle_deg": 15.63, "zemax_rays_stopped": 0, "zemax_rays_traced": 331},
        {"angle_deg": 16.20, "zemax_rays_stopped": 5, "zemax_rays_traced": 331},
    ]
    same = [{**entry, "rays_stopped_in_one_program_only": 0} for entry in extras]
    note = zemax_onset_of_stopping(same, 16.197)
    assert "first rays at 16.20 deg (5 of 331), none at 15.63 deg" in note
    assert "the very same rays at every one" in note
    assert "compared below 16.20 deg" in note
    differ = [{**entry, "rays_stopped_in_one_program_only": 2} for entry in extras]
    assert "4 rays that Zemax does not" in zemax_onset_of_stopping(differ, None)
