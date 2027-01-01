"""The black box surrogate, on a synthetic lens whose answer is known."""

import json

import numpy as np
import pytest

from evaluation_tools.blackbox import fit_blackbox, surrogate_file
from evaluation_tools.blackbox.fit_blackbox import (
    acceptance,
    box_length_mm,
    choose_order,
    edge_rays,
    largest,
    launched,
    own_field_angles_deg,
    reference_check,
    root_mean_square,
    zemax_blocked,
)
from evaluation_tools.blackbox.optiland_import import build_optic
from evaluation_tools.blackbox.ray_transfer import Clipping, Invariants, RayTransfer

RADIUS_MM, SINE = 5.0, 0.25
FOCAL_MM, THICKNESS_MM, APERTURE_MM = 50.0, 10.0, 4.0


def random_rays(count: int, seed: int) -> np.ndarray:
    """Rays (n, 4) uniform over the domain."""
    generator = np.random.default_rng(seed)
    radius = np.sqrt(generator.random((count, 2))) * [RADIUS_MM, SINE]
    angle = 2 * np.pi * generator.random((count, 2))
    x, y = radius * np.cos(angle), radius * np.sin(angle)
    return np.column_stack([x[:, 0], y[:, 0], x[:, 1], y[:, 1]])


def thin_lens(rays: np.ndarray) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    """A paraxial lens on the input plane, then ``THICKNESS_MM``, with an aperture behind it."""
    r, d = rays[:, :2], rays[:, 2:]
    d_out = d - r / FOCAL_MM
    r_out = r + THICKNESS_MM * d_out
    path = THICKNESS_MM - (r * r).sum(1) / (2 * FOCAL_MM)
    blocked = np.hypot(*r_out.T) > APERTURE_MM
    return np.hstack([r_out, d_out]), path, blocked


def synthetic() -> surrogate_file.Surrogate:
    """The surrogate fitted to the synthetic lens."""
    invariants = Invariants(RADIUS_MM, SINE)
    rays = random_rays(4000, 1)
    out, path, blocked = thin_lens(rays)
    transfer = RayTransfer(invariants, 2)
    transfer.fit(rays[~blocked], out[~blocked], path[~blocked])
    clipping = Clipping(invariants, 2)
    clipping.fit(rays, blocked)
    entry = surrogate_file.Wavelength(0.8, transfer, clipping, {})
    return surrogate_file.Surrogate(
        "synthetic", "full-prescription", {}, invariants, THICKNESS_MM, 0.0, 60.0, [entry]
    )


def test_a_written_file_traces_as_the_lens_does(tmp_path):
    synthetic().write(tmp_path / "lens.json")
    surrogate = surrogate_file.read(tmp_path / "lens.json")

    rays = random_rays(2000, 2)
    out, path, good = surrogate.trace(rays, 0.8)
    expected_out, expected_path, blocked = thin_lens(rays)

    assert np.mean(good == ~blocked) > 0.995
    np.testing.assert_allclose(out[good], expected_out[good], atol=1e-10)
    np.testing.assert_allclose(path[good], expected_path[good], atol=1e-10)
    assert np.isnan(out[~good]).all()


def test_paraxial_numbers_come_from_the_fit():
    paraxial = synthetic().paraxial(0.8)

    assert paraxial["effective_focal_length_mm"] == pytest.approx(FOCAL_MM)
    # A thin lens on the input plane: both principal planes and its image of that plane are there
    assert paraxial["rear_principal_plane_z_mm"] == pytest.approx(0.0, abs=1e-9)
    assert paraxial["front_principal_plane_z_mm"] == pytest.approx(0.0, abs=1e-9)
    assert paraxial["exit_pupil_z_mm"] == pytest.approx(0.0, abs=1e-9)


def test_rays_outside_the_domain_are_not_extrapolated():
    out, _, good = synthetic().trace(np.array([[RADIUS_MM * 1.01, 0.0, 0.0, 0.0]]), 0.8)

    assert not good[0]
    assert np.isnan(out).all()


def test_a_wavelength_the_file_lacks_is_refused():
    with pytest.raises(ValueError, match="no wavelength 0.9 um and cannot interpolate"):
        synthetic().trace(random_rays(2, 3), 0.9)


def test_another_file_is_refused(tmp_path):
    (tmp_path / "other.json").write_text('{"format": "something"}', encoding="utf-8")

    with pytest.raises(ValueError, match="not a blackbox-ray-transfer file"):
        surrogate_file.read(tmp_path / "other.json")


def test_box_length_from_the_same_ray_on_two_planes():
    at_box = {"y": 3.0, "m": -0.04, "n": 0.9992, "error": 0}
    after = {**at_box, "y": 3.0 - 0.04 / 0.9992 * 50.89}
    probe = {"found": {"box surface": 2, "ray agreement": {"by_field_and_pupil": {}}}}
    probe["found"]["ray agreement"]["by_field_and_pupil"] = {"2": [at_box], "3": [after]}

    assert box_length_mm(probe) == pytest.approx(50.89)


def test_the_length_of_boxes_that_are_one_lens_is_that_of_all_with_the_air_between():
    def ray(height):
        return [{"y": height, "m": -0.04, "n": 0.9992, "error": 0}]

    def further(length):
        return ray(3.0 - 0.04 / 0.9992 * length)

    traces = {"2": ray(3.0), "3": further(24.0), "4": ray(3.0), "5": further(75.9)}
    kinds = ["Standard", "Standard", "Black Box Lens", "Standard", "Black Box Lens", "Standard"]
    surfaces = [
        {"surface": number, "type": kind, "thickness": 0.5 if kind == "Standard" else None}
        for number, kind in enumerate(kinds)
    ]
    found = {
        "box span": [2, 4],
        "box surface": 2,
        "surfaces": surfaces,
        "ray agreement": {"by_field_and_pupil": traces},
    }

    assert box_length_mm({"found": found}) == pytest.approx(24.0 + 0.5 + 75.9)


def test_launched_rays_follow_zemax_field_angles():
    ray = launched(np.array([[0.0, 1.0, 0.5, 0.0]]), 4.0, 10.0)[0]

    angle = np.radians(10.0)
    np.testing.assert_allclose(ray, [2.0, 0.0, 0.0, np.sin(angle)], atol=1e-15)


def test_optiland_traces_real_rays_through_the_surrogate():
    surrogate = synthetic()
    optic = build_optic(surrogate, 4.0, [0.0, 3.0], 0.8)

    rays = optic.trace_generic(0.0, 1.0, np.array([0.0, 0.5]), np.array([0.5, 0.0]), 0.8)

    slope = np.radians(3.0)
    incoming = np.array([[0.0, 1.0, 0.0, np.sin(slope)], [1.0, 0.0, 0.0, np.sin(slope)]])
    out, _, _ = thin_lens(incoming)
    along = (surrogate.image_z_mm - THICKNESS_MM) / np.sqrt(1 - (out[:, 2:] ** 2).sum(1))
    np.testing.assert_allclose(rays.x, out[:, 0] + along * out[:, 2], atol=1e-9)
    np.testing.assert_allclose(rays.y, out[:, 1] + along * out[:, 3], atol=1e-9)
    np.testing.assert_allclose(optic.surfaces.y[2], out[:, 1], atol=1e-9)


def dispersive(count: int) -> surrogate_file.Surrogate:
    """The synthetic surrogate at ``count`` wavelengths, its numbers varying as 1 / um²."""
    surrogate = synthetic()
    base = surrogate.wavelengths[0]
    entries = []
    for um in np.linspace(0.7, 1.1, count):
        coefficients = {
            key: value * (1 + 0.01 / um**2) for key, value in base.transfer.coefficients.items()
        }
        transfer = RayTransfer(surrogate.invariants, base.transfer.order, coefficients)
        entries.append(surrogate_file.Wavelength(float(um), transfer, base.clipping, {}))
    surrogate.wavelengths = entries
    return surrogate


def test_a_wavelength_between_the_files_own_is_interpolated():
    surrogate = dispersive(surrogate_file.INTERPOLATION_FEWEST)

    found = surrogate.at(0.913).transfer.coefficients["path"]

    expected = synthetic().wavelengths[0].transfer.coefficients["path"] * (1 + 0.01 / 0.913**2)
    np.testing.assert_allclose(found, expected, rtol=1e-8, atol=1e-10)


@pytest.mark.parametrize("um", [0.65, 1.15])
def test_nothing_is_extrapolated_in_wavelength(um):
    with pytest.raises(ValueError, match="cannot interpolate"):
        dispersive(surrogate_file.INTERPOLATION_FEWEST).at(um)


def test_no_ray_is_blocked_far_from_every_blocked_ray_sampled():
    invariants = Invariants(RADIUS_MM, SINE)
    rays = random_rays(4000, 4)
    clipping = Clipping(invariants, 2)
    clipping.fit(rays, np.hypot(rays[:, 0], rays[:, 1]) > 4.0)
    clipping.coefficients = np.eye(len(clipping.coefficients))[0]  # F = 1 everywhere

    blocked = clipping.blocked(np.array([[0.1, 0.0, 0.0, 0.0], [4.5, 0.0, 0.0, 0.0]]))

    assert list(blocked) == [False, True]


def test_the_edge_of_the_domain_is_labelled_as_the_sampled_rays_around_it():
    """In the domain's corners, where few rays fall, a clipping polynomial once passed rays that
    every ray around them says are stopped."""
    invariants = Invariants(RADIUS_MM, SINE)
    rays = random_rays(20_000, 5)

    edge, blocked = edge_rays(invariants, rays, thin_lens(rays)[2])

    assert invariants.inside(edge).all()
    assert blocked.any() and not blocked.all()
    assert np.mean(blocked == thin_lens(edge)[2]) > 0.98
    outward_corner = np.isclose(edge[:, 2], SINE) & np.isclose(edge[:, 0], RADIUS_MM)
    assert outward_corner.any() and blocked[outward_corner].all()


def test_a_vignetted_ray_counts_as_blocked():
    # Zemax gives a ray vignetted by a surface aperture error 0 and that surface's number
    data = {"w1_fit_error": np.array([0, 6, 0, 0]), "w1_fit_vignette": np.array([0, 0, 3, 0])}
    np.testing.assert_array_equal(zemax_blocked(data, "w1_fit_"), [False, True, True, False])


def test_error_summaries_of_no_rays_are_zero_not_a_crash():
    assert largest(np.array([])) == 0.0 and root_mean_square(np.array([])) == 0.0
    assert largest(np.array([1.0, 3.0])) == 3.0
    assert root_mean_square(np.array([3.0, 4.0])) == pytest.approx(np.sqrt(12.5))


def test_the_check_against_zemaxs_reference_rays_runs_and_finds_the_lens_right():
    """It once stopped at ``largest`` (a field angle had taken the name of the function)."""
    surrogate = synthetic()
    pupil = np.array([[0.0, 0.0], [0.5, 0.0], [0.0, -0.8]])
    field_deg = 3.0
    sine = np.sin(np.radians(field_deg))
    rays = np.column_stack([RADIUS_MM * pupil, np.zeros(3), np.full(3, sine)])
    out, _, blocked = thin_lens(rays)
    to_image_mm = surrogate.image_z_mm - surrogate.output_plane_z_mm
    image = out[:, :2] + to_image_mm * out[:, 2:] / np.sqrt(1 - (out[:, 2:] ** 2).sum(1))[:, None]
    data = {
        "reference_pupil": pupil,
        "reference_w1_f1_x": image[:, 0],
        "reference_w1_f1_y": image[:, 1],
        "reference_w1_f1_error": blocked.astype(int),
        "reference_w1_f1_vignette": np.zeros(3, int),
    }
    info = {
        "settings_as_authored": {
            "aperture_type": "EntrancePupilDiameter",
            "aperture_value": 2 * RADIUS_MM,
            "fields": [{"x": 0.0, "y": field_deg}],
        },
        "surfaces": [],
        "reference": [{"wavelength": 1, "field": 1, "hy": 1.0, "um": 0.8}],
    }

    result = reference_check(surrogate, info, data)

    assert result["rays"] == 3 and result["rays_compared"] == int((~blocked).sum())
    assert result["image_max_mm"] < 1e-6
    assert result["rays_wrongly_passed_or_blocked"] == 0

    # The same rays as a wide field on x: a check that read only hy would launch them on the axis
    wide = {
        "reference_pupil": pupil[:, ::-1],
        "reference_wide_w1_f1_x": image[:, 1],
        "reference_wide_w1_f1_y": image[:, 0],
        "reference_wide_w1_f1_error": data["reference_w1_f1_error"],
        "reference_wide_w1_f1_vignette": data["reference_w1_f1_vignette"],
    }
    info["reference_wide"] = [{"wavelength": 1, "field": 1, "hx": 1.0, "hy": 0.0, "um": 0.8}]
    assert reference_check(surrogate, info, wide, "reference_wide")["image_max_mm"] < 1e-6

    # A ray vignetted behind the box's output plane (surface 2 here) did get through the box; one
    # vignetted there or before did not
    info["output_surface"] = 2
    wide["reference_wide_w1_f1_vignette"] = np.where(blocked, 0, [0, 4, 0])
    behind = reference_check(surrogate, info, wide, "reference_wide")
    assert behind["rays_wrongly_passed_or_blocked"] == 0
    assert (
        behind["rays_compared"] == int((~blocked).sum()) - 1
    )  # it has no image position to compare
    wide["reference_wide_w1_f1_vignette"] = np.where(blocked, 0, [0, 2, 0])
    before = reference_check(surrogate, info, wide, "reference_wide")
    assert before["rays_wrongly_passed_or_blocked"] == 1
    assert before["worst_cut_beam_percent"] == pytest.approx(100 / 3)
    assert before["rays_wrong_in_whole_beams"] == 0

    # The fit stops a ray (the last, at the rim) of a beam that Zemax passes whole
    at_rim = np.array([[0.0, 0.0], [0.5, 0.0], [0.0, 1.0]])
    whole = dict(data, reference_pupil=at_rim, reference_w1_f1_error=np.zeros(3, int))
    stopped = reference_check(surrogate, info, whole)
    assert stopped["rays_wrong_in_whole_beams"] == 1
    assert "worst_cut_beam_percent" not in stopped

    # Zemax gives no ray at all of a field whose chief ray is stopped: nothing to judge by
    wide["reference_wide_w1_f1_error"] = np.full(3, 6)
    none = reference_check(surrogate, info, wide, "reference_wide")
    assert none["rays"] == none["rays_wrongly_passed_or_blocked"] == 0
    assert none["fields_without_rays"] == 1


def test_a_few_rays_at_the_edge_may_be_wrong_only_where_the_lens_cuts_the_beam():
    """The Avocado's stop is as wide as its beam, so rays 0.006 mm from the edge failed its fit."""

    def failed(**reference):
        surrogate = synthetic()
        good = {"image_max_mm": 0.0, "path_max_waves": 0.0}
        for entry in surrogate.wavelengths:
            entry.fit_error = {"sampled": good}
        surrogate.source = {
            "zemax_reference_rays": {
                "image_max_mm": 0.0,
                "rays_compared": 900,
                "rays_wrongly_passed_or_blocked": 6,
            }
            | reference
        }
        return [row["name"] for row in acceptance(surrogate) if not row["ok"]]

    assert failed(rays_wrong_in_whole_beams=0, worst_cut_beam_percent=0.6) == []
    (name,) = failed(rays_wrong_in_whole_beams=0, worst_cut_beam_percent=5.0)
    assert "cuts the beam" in name
    (name,) = failed(rays_wrong_in_whole_beams=1, worst_cut_beam_percent=0.6)
    assert "passes the whole beam" in name
    (name,) = failed()  # not known where: none may be wrong
    assert "passes the whole beam" in name


def test_a_fit_fails_if_it_was_not_checked_or_its_edge_is_elsewhere():
    def failed(sampled=None, wide=None, reference=None):
        surrogate = synthetic()
        for entry in surrogate.wavelengths:
            entry.fit_error = {
                "sampled": {"image_max_mm": 0.0, "path_max_waves": 0.0} | (sampled or {})
            }
        checked = {"image_max_mm": 0.0, "rays_compared": 9, "rays_wrongly_passed_or_blocked": 0}
        surrogate.source = {"zemax_reference_rays": checked if reference is None else reference}
        if wide:
            surrogate.source["zemax_wide_reference_rays"] = {"image_max_mm": 0.0} | wide
        return [row["name"] for row in acceptance(surrogate) if not row["ok"]]

    assert failed() == []
    (name,) = failed(reference={})
    assert "missing" in name
    (name,) = failed(sampled={"image_max_mm": float("nan")})
    assert "image max" in name
    (name,) = failed(sampled={"rays": 100, "rays_wrongly_passed_or_blocked": 3})
    assert "wrongly passed or blocked" in name
    # One wide field that is wrong is not hidden by many that are right
    pooled = {"rays": 1000, "rays_wrongly_passed_or_blocked": 10, "worst_field_percent": 10.0}
    (name,) = failed(wide=pooled)
    assert "the worst field" in name


def test_the_files_own_fields_are_the_angles_zemax_was_given(tmp_path, monkeypatch):
    """TL200-2P2's image heights (mm) were once read as degrees, and FTH100-1064's reference
    fields as its file's single field on axis: both failed the check against Zemax's rays."""
    angles = {"field_type": "Angle", "fields": [{"x": 0.0, "y": 0.0}, {"x": 3.0, "y": 4.0}]}
    heights = {"field_type": "RealImageHeight", "fields": [{"x": 0.0, "y": 11.0}]}
    assert own_field_angles_deg({"settings_as_authored": angles}) == [0.0, 5.0]

    info = {"settings_as_authored": heights, "field_angles_deg": [3.2]}
    assert own_field_angles_deg(info) == [3.2]
    with pytest.raises(ValueError, match="no angles recorded"):
        own_field_angles_deg({"settings_as_authored": heights, "field_angles_deg": None})

    # Mirrors removed, sampled before the angles were recorded: from the design's settings
    (tmp_path / "scanner").mkdir()
    settings = {"own_fields": {"fields_y": [0, 14.14, 20]}}
    (tmp_path / "scanner" / "zemax_analyses.json").write_text(json.dumps(settings))
    monkeypatch.setattr(fit_blackbox, "DESIGNS", tmp_path)
    info = {
        "name": "scanner",
        "settings_as_authored": {"field_type": "Angle", "fields": [{"x": 0.0, "y": 0.0}]},
        "unfolded_before_box": {"surfaces_removed": 11},
        "field_angles_deg": None,
    }
    assert own_field_angles_deg(info) == [0.0, 14.14, 20.0]


def test_the_fit_checks_give_the_worst_error_over_the_wavelengths():
    from types import SimpleNamespace

    from evaluation_tools.blackbox.compare_zemax import fit_checks

    def entry(image_max: float, path_max: float) -> SimpleNamespace:
        error = {"image_max_mm": image_max, "path_max_waves": path_max, "rays": 5}
        return SimpleNamespace(fit_error={"sampled": error, "lens_file": error})

    surrogate = SimpleNamespace(
        wavelengths=[entry(1e-6, 4e-3), entry(3e-6, 2e-3)],
        source={"zemax_reference_rays": {"image_max_mm": 2e-6}},
    )

    checks = fit_checks(surrogate)

    assert checks["worst_held_out_rays"]["lens_file"] == {
        "image_max_mm": 3e-6,
        "path_max_waves": 4e-3,
    }
    assert checks["zemax_reference_rays"] == {"image_max_mm": 2e-6}
    assert "interpolation_leave_one_out" not in checks


def test_the_lowest_order_that_meets_the_path_target_is_chosen(monkeypatch):
    from types import SimpleNamespace

    from evaluation_tools.blackbox import fit_blackbox

    errors_by_order = {7: 4e-3, 9: 8e-4, 11: 5e-5}
    tried = []

    def fake_fit(data, number, um, invariants, info, order):
        tried.append(order)
        return SimpleNamespace(fit_error={"lens_file": {"path_max_waves": errors_by_order[order]}})

    monkeypatch.setattr(fit_blackbox, "fit_wavelength", fake_fit)
    info = {"wavelengths": [{"number": 1, "um": 0.8}, {"number": 2, "um": 0.9}]}

    _, choice = choose_order(None, None, info, orders=(7, 9, 11), target_waves=1e-3)

    assert choice["order"] == 9 and tried == [7, 7, 9, 9]  # no order above the first to pass
    assert choice["path_max_waves_by_order"] == {"7": 4e-3, "9": 8e-4}
    with pytest.raises(ValueError, match="no order up to 7"):
        choose_order(None, None, info, orders=(7,), target_waves=1e-3)
