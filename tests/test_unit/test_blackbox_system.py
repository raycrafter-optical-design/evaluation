"""A black-box design's Zemax system rebuilt in Optiland (``surrogate_system``), and the
apodization weighting the comparison with Zemax uses, on a synthetic lens."""

from __future__ import annotations

import csv
import json
from pathlib import Path

import numpy as np
import pytest
from test_blackbox_surrogate import synthetic

from evaluation_tools.blackbox import surrogate_system
from evaluation_tools.blackbox.optiland_import import build_optic
from evaluation_tools.from_zemax import (
    compare_optiland,
    compare_optiland_wavefront,
    zemax_reference,
)

# The synthetic lens: input plane at 0, output plane at 10 mm, image at 60 mm (as in its file).
# Zemax-like surfaces: object, stop (input plane), a dummy, the box, output plane, image.
SURFACE_Z_MM = {1: 0.0, 2: 3.0, 3: 5.0, 4: 10.0, 5: 60.0}
BOX = 3


def zemax_folder(
    tmp_path: Path,
    apodization: str = "Uniform",
    image_z_mm: float = 60.0,
    apertures: dict[int, tuple[str, float]] | None = None,
) -> Path:
    """A system folder as ``make_zemax_reference.py`` writes it, for the synthetic lens.

    ``apertures`` maps a surface number to its Zemax aperture type and semi-diameter (mm).
    """
    folder = tmp_path / "own_fields"
    folder.mkdir()
    types = {BOX: "Black Box Lens"}
    surfaces = [
        {"surface": number, "type": types.get(number, "Standard"), "is_stop": number == 1}
        for number in range(6)
    ]
    for number, (kind, semi_diameter_mm) in (apertures or {}).items():
        surfaces[number].update(aperture_type=kind, semi_diameter_mm=semi_diameter_mm)
    description = {
        "aperture_type": "EntrancePupilDiameter",
        "aperture_value": 4.0,
        "field_type": "Angle",
        "fields": [{"x": 0.0, "y": 0.0}, {"x": 0.0, "y": 5.0}],
        "wavelengths_um": [{"wavelength": 0.8, "primary": True}],
        "apodization": apodization,
        "apodization_factor": 1.0 if apodization == "Gaussian" else 0.0,
        "surfaces": surfaces,
    }
    (folder / "system.json").write_text(json.dumps(description), encoding="utf-8")
    positions = {**SURFACE_Z_MM, 5: image_z_mm}
    with (folder / "surfaces.csv").open("w", newline="", encoding="utf-8") as handle:
        writer = csv.DictWriter(
            handle, ["field", "surface", "global_x_mm", "global_y_mm", "global_z_mm"]
        )
        writer.writeheader()
        for field in (1, 2):
            for number, z in positions.items():
                writer.writerow(
                    {
                        "field": field,
                        "surface": number,
                        "global_x_mm": 0,
                        "global_y_mm": 0,
                        "global_z_mm": z,
                    }
                )
    return folder


def image_points(optic, hy: float, px: np.ndarray, py: np.ndarray) -> np.ndarray:
    """Where rays of one field land on the last surface."""
    optic.trace_generic(np.zeros_like(px), np.zeros_like(px) + hy, px, py, 0.8)
    return np.column_stack([optic.surfaces.x[-1], optic.surfaces.y[-1]])


def test_the_box_traces_the_same_from_where_zemax_puts_it(tmp_path):
    surrogate = synthetic()
    rebuilt = surrogate_system.build_like_zemax(surrogate, zemax_folder(tmp_path))
    alone = build_optic(surrogate, 4.0, [0.0, 5.0], 0.8)  # the box on the input plane
    assert len(rebuilt.surfaces) == 6

    angle = np.linspace(0, 2 * np.pi, 13)
    px, py = 0.9 * np.cos(angle), 0.9 * np.sin(angle)
    for hy in (0.0, 1.0):
        np.testing.assert_allclose(
            image_points(rebuilt, hy, px, py), image_points(alone, hy, px, py), atol=1e-9
        )


def test_two_boxes_taken_as_one_are_traced_by_one_surrogate_with_the_beams_zemax_aims(tmp_path):
    """The stop inside is 4 mm behind surface 1 as seen from the front, so the 5 degree beam crosses
    surface 1 that much below its middle."""
    folder = zemax_folder(tmp_path)
    description = json.loads((folder / "system.json").read_text(encoding="utf-8"))
    description["surfaces"][2]["type"] = "Black Box Lens"  # the first box; the second is BOX
    (folder / "system.json").write_text(json.dumps(description), encoding="utf-8")
    height_mm = -4.0 * np.tan(np.radians(5.0))
    with (folder / "surfaces.csv").open(encoding="utf-8") as handle:
        rows = list(csv.DictReader(handle))
    with (folder / "surfaces.csv").open("w", newline="", encoding="utf-8") as handle:
        extra = ["field_y_deg", "chief_X", "chief_Y", "chief_L", "chief_M", "max_radius_mm"]
        writer = csv.DictWriter(handle, [*rows[0], *extra])
        writer.writeheader()
        for row in rows:
            off_axis = row["field"] == "2"
            values = [5.0, 0, height_mm, 0, 0.0872, 2.4] if off_axis else [0.0, 0, 0, 0, 0, 2.0]
            writer.writerow(row | dict(zip(extra, values, strict=True)))

    surrogate = synthetic()
    with pytest.raises(ValueError, match="expected one black box"):
        surrogate_system.build_like_zemax(surrogate, folder)
    rebuilt = surrogate_system.build_like_zemax(surrogate, folder, as_one=[2, BOX])

    px, py = np.array([0.0, 0.3, 0.0]), np.array([0.0, 0.0, -0.5])
    sine = np.sin(np.radians(5.0))
    launched = np.column_stack([2 * px, 2 * py + height_mm, 0 * px, 0 * px + sine])
    out, _, good = surrogate.trace(launched, 0.8)
    assert good.all()
    along = 50.0 / np.sqrt(1 - (out[:, 2:] ** 2).sum(1))
    expected = out[:, :2] + along[:, None] * out[:, 2:]
    np.testing.assert_allclose(image_points(rebuilt, 1.0, px, py), expected, atol=1e-9)


def test_a_system_that_does_not_fit_the_surrogate_is_refused(tmp_path):
    with pytest.raises(ValueError, match="image"):
        surrogate_system.build_like_zemax(synthetic(), zemax_folder(tmp_path, image_z_mm=61.0))


def passed(optic, hy: float, px: np.ndarray, py: np.ndarray) -> np.ndarray:
    """Which rays of one field reach the last surface."""
    optic.trace_generic(np.zeros_like(px), np.zeros_like(px) + hy, px, py, 0.8)
    return optic.surfaces.intensity[-1] > 0


def test_a_floating_aperture_after_the_box_blocks_rays(tmp_path):
    radius = np.linspace(0, 1, 21)
    px, py = radius, np.zeros_like(radius)
    surrogate = synthetic()
    open_dir, stopped_dir = tmp_path / "open", tmp_path / "stopped"
    open_dir.mkdir()
    stopped_dir.mkdir()
    # The box's own aperture is the surrogate's clipping, so it is not added again
    unclipped = surrogate_system.build_like_zemax(
        surrogate, zemax_folder(open_dir, apertures={BOX: ("CircularAperture", 0.01)})
    )
    assert passed(unclipped, 0.0, px, py).all()

    # A floating aperture on the output plane (surface 4) at the median ray height there
    at_output_mm = np.abs(unclipped.surfaces.x[4])
    limit_mm = float(np.median(at_output_mm))
    stopped = surrogate_system.build_like_zemax(
        surrogate, zemax_folder(stopped_dir, apertures={4: ("FloatingAperture", limit_mm)})
    )
    reached = passed(stopped, 0.0, px, py)
    np.testing.assert_array_equal(reached, at_output_mm <= limit_mm)
    assert 0 < reached.sum() < len(px)


def with_lens_behind_the_box(folder: Path, output_plane_z_mm: float = 10.0) -> Path:
    """The synthetic system with a glass lens inserted between the output plane and the image
    (#34), as Zemax records it: front at 20 mm (radius 50 mm, N-BK7), back at 25 mm, image at
    100 mm."""
    description = json.loads((folder / "system.json").read_text(encoding="utf-8"))
    image = description["surfaces"].pop()
    lens = [
        {
            "surface": 5,
            "type": "Standard",
            "is_stop": False,
            "radius_mm": 50.0,
            "conic": 0.0,
            "material": "N-BK7",
            "material_catalogue": "SCHOTT.AGF",
        },
        {"surface": 6, "type": "Standard", "is_stop": False, "radius_mm": None, "material": ""},
    ]
    description["surfaces"] += [*lens, image | {"surface": 7}]
    (folder / "system.json").write_text(json.dumps(description), encoding="utf-8")
    positions = {**SURFACE_Z_MM, 4: output_plane_z_mm, 5: 20.0, 6: 25.0, 7: 100.0}
    rows = [
        {"field": field, "surface": number, "global_x_mm": 0, "global_y_mm": 0, "global_z_mm": z}
        for field in (1, 2)
        for number, z in positions.items()
    ]
    with (folder / "surfaces.csv").open("w", newline="", encoding="utf-8") as handle:
        writer = csv.DictWriter(handle, list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)
    return folder


def test_a_lens_inserted_behind_the_box_is_built_from_zemaxs_record(tmp_path):
    folder = with_lens_behind_the_box(zemax_folder(tmp_path))
    with pytest.raises(ValueError, match="image"):  # unless the design says lenses were added
        surrogate_system.build_like_zemax(synthetic(), folder)
    optic = surrogate_system.build_like_zemax(synthetic(), folder, lenses_inserted=True)
    front, back = optic.surfaces[5], optic.surfaces[6]
    assert float(front.geometry.radius) == 50.0 and np.isinf(float(back.geometry.radius))
    assert float(np.ravel(front.material_post.n(0.8))[0]) == pytest.approx(1.5108, abs=1e-3)
    assert float(optic.surfaces[4].thickness) == 10.0  # output plane to the lens

    moved = tmp_path / "moved"
    moved.mkdir()
    with pytest.raises(ValueError, match="output plane"):
        surrogate_system.build_like_zemax(
            synthetic(),
            with_lens_behind_the_box(zemax_folder(moved), output_plane_z_mm=11.0),
            lenses_inserted=True,
        )


def test_an_aperture_whose_radii_are_not_recorded_is_refused(tmp_path):
    folder = zemax_folder(tmp_path, apertures={4: ("CircularAperture", 5.0)})
    with pytest.raises(ValueError, match="CircularAperture"):
        surrogate_system.build_like_zemax(synthetic(), folder)


def test_zemax_gaussian_apodization_becomes_the_same_intensity():
    # Zemax's factor 1: intensity exp(-2 r**2), so 1/e**2 at the rim
    sigma = surrogate_system.gaussian_sigma(1.0)
    assert sigma == pytest.approx(0.5)
    assert np.exp(-1.0 / (2 * sigma**2)) == pytest.approx(np.exp(-2.0))


def test_the_strehl_reference_of_a_perfect_gaussian_pupil(tmp_path):
    optic = surrogate_system.build_like_zemax(
        synthetic(), zemax_folder(tmp_path, apodization="Gaussian")
    )
    # mean amplitude exp(-r**2) over the unit disc is 1 - 1/e
    expected = (1 - np.exp(-1.0)) ** 2
    reference = compare_optiland_wavefront.apodization_strehl_reference(optic)
    assert reference == pytest.approx(expected, rel=2e-3)


def test_the_strehl_reference_leaves_out_the_rays_that_are_stopped(tmp_path):
    """The mean amplitude is over the lit pupil: a stopped, weak edge raises it (FTH100-1064)."""
    folder = zemax_folder(tmp_path, "Gaussian", apertures={4: ("FloatingAperture", 1.0)})
    optic = surrogate_system.build_like_zemax(synthetic(), folder)
    steps = np.linspace(-1.0, 1.0, compare_optiland_wavefront.APODIZATION_GRID_POINTS)
    px, py = (axis.ravel() for axis in np.meshgrid(steps, steps))
    inside = px**2 + py**2 <= 1.0
    px, py = px[inside], py[inside]
    lit = passed(optic, 0.0, px, py)
    assert 0 < lit.sum() < lit.size

    expected = np.mean(np.exp(-(px[lit] ** 2 + py[lit] ** 2))) ** 2
    reference = compare_optiland_wavefront.apodization_strehl_reference(optic, 0.0)
    assert reference == pytest.approx(expected, rel=1e-6)
    assert reference > (1 - np.exp(-1.0)) ** 2 + 0.01


def test_rms_spot_is_weighted_by_the_apodization_and_unchanged_without(tmp_path):
    uniform_dir, gaussian_dir = tmp_path / "uniform", tmp_path / "gaussian"
    uniform_dir.mkdir()
    gaussian_dir.mkdir()
    uniform = surrogate_system.build_like_zemax(synthetic(), zemax_folder(uniform_dir))
    gaussian = surrogate_system.build_like_zemax(
        synthetic(), zemax_folder(gaussian_dir, apodization="Gaussian")
    )
    assert compare_optiland_wavefront.apodization_strehl_reference(uniform) == 1.0

    quadrature = compare_optiland.QUADRATURE
    px, py, weight = quadrature["px"], quadrature["py"], quadrature["weight"]
    x, y = image_points(uniform, 1.0, px, py).T

    def rms(weights: np.ndarray) -> float:
        weights = weights / weights.sum()
        return float(np.sqrt(weights @ ((x - weights @ x) ** 2 + (y - weights @ y) ** 2)))

    assert compare_optiland.rms_spot(uniform, 1.0) == pytest.approx(rms(weight), rel=1e-12)
    intensity = np.exp(-2.0 * (px**2 + py**2))
    assert compare_optiland.rms_spot(gaussian, 1.0) == pytest.approx(
        rms(weight * intensity), rel=1e-9
    )


def rays_table(path: Path, rows: list[tuple[float, ...]]) -> Path:
    """A ``rays_at_image.csv`` of rays (error code, vignette code), all at one field."""
    names = ["field", *zemax_reference.RAY_COLUMNS[:-1], "ErrorCode", "vignetteCode"]
    lines = [",".join(names)]
    lines += [",".join(["1"] + ["0.5"] * 9 + [str(value) for value in row]) for row in rows]
    path.write_text("\n".join(lines) + "\n")
    return path


def test_a_ray_zemax_lost_in_the_box_does_not_reach_the_image(tmp_path):
    """A black box gives an error, not a vignette code for an aperture, for the rays its rims stop;
    FTH100-1064's 73 at 20 deg were once compared as rays at the image."""
    path = rays_table(tmp_path / "rays_at_image.csv", [(0, 0), (6, 1), (0, 3)])
    rays = zemax_reference.rays_by(path, "field")[1.0]
    np.testing.assert_array_equal(rays["reaches_image"], [True, False, True])


def test_an_rms_of_exactly_zero_is_a_failed_operand(tmp_path):
    path = tmp_path / "field_scan.csv"
    path.write_text(
        "field_y_deg,rms_spot_centroid_mm,rms_wavefront_centroid_waves\n"
        "0.0,0.0,0.01\n16.0,0.006,0.08\n17.0,0.0,0.0\n"
    )
    rows = zemax_reference.field_scan(path)
    assert [np.isnan(row["rms_spot_centroid_mm"]) for row in rows] == [False, False, True]
    assert rows[2]["field_y_deg"] == 17.0


def test_the_axis_of_a_curve_is_read_from_its_label(tmp_path):
    """Zemax draws distortion against the angle where the fields are image heights (TL200-2P2)."""
    path = tmp_path / "curves.csv"
    for label, in_degrees in (("  Y Angle (deg)", True), ("  Y Height", False)):
        path.write_text(f"plot,description,curve,x_label,x,y\n0,a,Distortion,{label},0.0,0.0\n")
        assert zemax_reference.axis_in_degrees(path) is in_degrees


@pytest.mark.parametrize("stopped_by, left_out", [(0, True), (2, True), (4, False)])
def test_a_rectangle_at_the_image_is_left_out_only_if_it_stops_no_ray(
    tmp_path, stopped_by, left_out
):
    rays_table(tmp_path / "rays_at_image.csv", [(0, 0), (0, stopped_by)])
    image = {"surface": 4, "aperture_type": "RectangularAperture"}
    assert surrogate_system.image_aperture_stops_nothing(tmp_path, image) is left_out
    round_one = {"surface": 4, "aperture_type": "CircularAperture"}
    assert not surrogate_system.image_aperture_stops_nothing(tmp_path, round_one)
