"""RayCrafter's scanned fields against Zemax's configurations (raycrafter #387), checked on
Zemax output made from RayCrafter's own rays, so that only the pairing is tested."""

import csv
import json
import shutil

import numpy as np
import pytest
from raycrafter import Bench

from evaluation_tools.from_raycrafter import scan_configurations
from evaluation_tools.from_raycrafter.image_rays import drawn_rays
from evaluation_tools.from_zemax.zemax_settings import EACH_CONFIGURATION, find_design
from evaluation_tools.pages.raycrafter_rows import scan_configuration_rows

DESIGN = "galvo_mid_path_4f"
RINGS = 4
# One mirror: Zemax's z at the image points against the light (``folds.parity``).
SYSTEM = {
    "afocal_image_space": False,
    "surfaces": [
        {"material": "", "index": 1.0, "radius_mm": None},
        {"material": "MIRROR", "index": -1.0, "radius_mm": None},
        {"material": "", "index": 1.0, "radius_mm": None},
    ],
}


def write_csv(path, rows):
    with path.open("w", newline="", encoding="utf-8") as stream:
        writer = csv.DictWriter(stream, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)


# The scanner relay: two mirrors, so Zemax's z at the image points along the light again, and
# the light leaves collimated (Afocal Image Space).
AFOCAL_DESIGN = "scanner_relay_4f_ideal"
AFOCAL_SYSTEM = {
    "afocal_image_space": True,
    "surfaces": [
        {"material": "", "index": 1.0, "radius_mm": None},
        {"material": "MIRROR", "index": -1.0, "radius_mm": None},
        {"material": "MIRROR", "index": 1.0, "radius_mm": None},
        {"material": "", "index": 1.0, "radius_mm": None},
    ],
}
# With Afocal Image Space Zemax's rays end on its exit pupil, this far in front of the image
EXIT_PUPIL_TO_IMAGE_MM = 7.0


def zemax_run_from_raycrafter(
    design_dir, order, beam_deg=(0.0, 0.0, 0.0, 0.0, 0.0), system=SYSTEM, design=DESIGN
):
    """Zemax output of every configuration made from RayCrafter's own numbers and rays, with
    configuration ``n`` holding RayCrafter's scan point ``order[n - 1]`` and its beam at
    ``beam_deg[n - 1]`` (y). With an afocal ``system`` the rays end on an exit pupil in front
    of the image and the RMS spot is RayCrafter's divergence, as an angle in mrad."""
    bench = Bench(empty=True)
    bench.load_project(design_dir / f"{design}.raycrafter")
    spots, chiefs = bench.spots(rings=RINGS), bench.summary().chief_ray_image_mm
    afocal = system["afocal_image_space"]
    # Zemax's z points against the light after an odd number of mirrors; x and y do not.
    mirrors = sum(surface["material"] == "MIRROR" for surface in system["surfaces"])
    z_sign = -1 if mirrors % 2 else 1
    numbers, rays = [], []
    for configuration, index in enumerate(order, start=1):
        label = {
            "configuration": configuration,
            "field": 1,
            "field_x_deg": 0,
            "field_y_deg": beam_deg[configuration - 1],
        }
        spot = (
            {"rms_spot_centroid_afocal_units": bench.collimation(index).divergence_urad / 1000}
            if afocal
            else {"rms_spot_centroid_mm": spots[index].rms_radius}
        )
        numbers.append(
            {
                **label,
                "chief_x_mm": chiefs[index][0],
                "chief_y_mm": chiefs[index][1],
                **spot,
            }
        )
        for x, y, slope_x, slope_y in drawn_rays(spots[index]):
            back_mm = EXIT_PUPIL_TO_IMAGE_MM if afocal else 0.0
            norm = np.sqrt(1 + slope_x**2 + slope_y**2)
            rays.append(
                {
                    **label,
                    "px": 0.0,
                    "py": 0.0,
                    "X": x - back_mm * slope_x,
                    "Y": y - back_mm * slope_y,
                    "Z": -back_mm * z_sign,
                    "L": slope_x / norm,
                    "M": slope_y / norm,
                    "N": z_sign / norm,
                    "opd": 0.0,
                    "vignetteCode": 0,
                }
            )
    folder = design_dir / "Zemax_reference_output" / EACH_CONFIGURATION
    folder.mkdir(parents=True)
    (folder / "system.json").write_text(json.dumps(system), encoding="utf-8")
    write_csv(folder / "configurations.csv", numbers)
    write_csv(folder / "rays_at_image.csv", rays)


@pytest.fixture(scope="module")
def design_copy(tmp_path_factory):
    folder = tmp_path_factory.mktemp("design") / DESIGN
    folder.mkdir()
    shutil.copy(find_design(DESIGN) / f"{DESIGN}.raycrafter", folder)
    return folder


def test_each_configuration_is_paired_with_raycrafter_s_field_at_the_same_scan_angles(
    design_copy,
):
    zemax_run_from_raycrafter(design_copy, order=[0, 1, 2, 3, 4])
    project = design_copy / f"{DESIGN}.raycrafter"

    entries = scan_configurations.compare_configurations(design_copy, project, RINGS)

    assert [entry["scan_angles_deg"] for entry in entries] == [[-10], [-5], [0], [5], [10]]
    for entry in entries:
        assert entry["chief_y_mm"]["zemax"] == pytest.approx(entry["chief_y_mm"]["raycrafter"])
        assert entry["rays_paired"] and entry["rays_compared"] == 1 + 3 * RINGS * (RINGS + 1)
        assert entry["ray_position_worst_difference_mm"] < 1e-12
        assert entry["ray_slope_worst_difference"] < 1e-12
    rows = scan_configuration_rows(entries)
    assert [each["result"] for each in rows] == ["match", "match", "match"]


def test_configurations_in_another_order_than_the_scan_points_fail(design_copy):
    shutil.rmtree(design_copy / "Zemax_reference_output")
    zemax_run_from_raycrafter(design_copy, order=[4, 3, 2, 1, 0])
    project = design_copy / f"{DESIGN}.raycrafter"

    entries = scan_configurations.compare_configurations(design_copy, project, RINGS)

    assert entries[0]["chief_y_mm"]["zemax"] == pytest.approx(
        -entries[0]["chief_y_mm"]["raycrafter"]
    )
    assert [each["result"] for each in scan_configuration_rows(entries)][0] == "fail"
    shutil.rmtree(design_copy / "Zemax_reference_output")


def test_the_bench_compared_with_the_file_as_saved_has_its_scanners_at_rest():
    bench = Bench(empty=True)
    bench.load_project(find_design(DESIGN) / f"{DESIGN}.raycrafter")
    assert len(bench.fields) == 5

    stopped = scan_configurations.put_scanners_at_rest(bench)

    assert stopped == [
        {
            "element": 2,
            "max_angle_deg": 10.0,
            "angle_count": 5,
            "pivot_depth_mm": 0.0,
            "part": None,
        }
    ]
    assert [field.scan_angles_deg for field in bench.fields] == [()]


def benches_saved_and_stopped(name):
    saved, stopped = Bench(empty=True), Bench(empty=True)
    for bench in (saved, stopped):
        bench.load_project(find_design(name) / f"{name}.raycrafter")
    scan_configurations.put_scanners_at_rest(stopped)
    return saved, stopped


def test_a_gaussian_beam_on_a_scanner_keeps_its_edge_on_the_bench_as_saved():
    """Stopping the scanners cuts the beam at its 1/e^2 radius, inside the Cousa's back aperture,
    which cuts it in Zemax (evaluation #303)."""
    saved, stopped = benches_saved_and_stopped("scan_system_SL50_TL200_Cousa")

    (at_rest,) = scan_configurations.scanning_fields_at_rest(saved, stopped)

    assert saved.fields[at_rest].scan_angles_deg == (0.0, 0.0)
    assert saved.psf(at_rest).fraction_through < 0.95  # the back aperture cuts the light
    assert stopped.psf(0).fraction_through == pytest.approx(1.0)  # what must not be compared


def test_a_uniform_beam_on_a_scanner_needs_no_other_bench():
    saved, stopped = benches_saved_and_stopped(DESIGN)
    assert scan_configurations.scanning_fields_at_rest(saved, stopped) is None


def test_a_beam_with_no_field_at_rest_is_refused():
    saved, stopped = benches_saved_and_stopped("scanner_overfilled_gaussian")
    stopped.set_field(0, angle_deg=0.5)
    with pytest.raises(ValueError, match="0 fields at rest"):
        scan_configurations.scanning_fields_at_rest(saved, stopped)


def test_a_scan_with_no_position_at_rest_is_refused():
    bench = Bench(empty=True)
    mirror = bench.add_mirror(z_mm=60.0)
    bench.set_mirror_scan(mirror.index, max_angle_deg=4.0, angle_count=4)
    with pytest.raises(ValueError, match="rest is not one of them"):
        scan_configurations.put_scanners_at_rest(bench)


@pytest.mark.parametrize(
    ("order", "beam_deg", "system", "reason"),
    [
        (
            [0, 1, 2, 3],
            (0.0,) * 4,
            SYSTEM,
            "Zemax ran configurations [1, 2, 3, 4]; RayCrafter has 5",
        ),
        (
            [0, 1, 2, 3, 4],
            (0.0, 0.0, 0.3, 0.0, 0.0),
            SYSTEM,
            "Configuration 3: 0 of RayCrafter's fields are at scan position (0.0,)",
        ),
    ],
)
def test_what_cannot_be_compared_is_a_fail_row_with_its_reason(
    design_copy, order, beam_deg, system, reason
):
    zemax_run_from_raycrafter(design_copy, order, beam_deg, system)
    project = design_copy / f"{DESIGN}.raycrafter"

    entries = scan_configurations.compare_configurations(design_copy, project, RINGS)
    rows = scan_configuration_rows(entries)

    shutil.rmtree(design_copy / "Zemax_reference_output")
    assert rows[0]["label"] == "Scan positions: compared with RayCrafter"
    assert rows[0]["result"] == "fail" and reason in rows[0]["note"]
    compared = [entry for entry in entries if "problem" not in entry]
    # One unmatched configuration leaves the other four compared, and they match.
    assert len(compared) == (4 if "Configuration 3" in reason else 0)
    assert all(each["result"] == "match" for each in rows[1:])


def test_an_afocal_image_space_is_compared_on_the_image_and_by_divergence(tmp_path):
    # The scanner relay's light leaves collimated: Zemax's rays end on its exit pupil and are
    # carried on to the image, and its RMS spot is an angle, compared with the divergence.
    folder = tmp_path / AFOCAL_DESIGN
    folder.mkdir()
    shutil.copy(find_design(AFOCAL_DESIGN) / f"{AFOCAL_DESIGN}.raycrafter", folder)
    order = list(range(25))
    zemax_run_from_raycrafter(folder, order, (0.0,) * 25, AFOCAL_SYSTEM, AFOCAL_DESIGN)

    entries = scan_configurations.compare_configurations(
        folder, folder / f"{AFOCAL_DESIGN}.raycrafter", RINGS
    )

    assert len(entries) == 25 and not any("problem" in entry for entry in entries)
    for entry in entries:
        assert "rms_spot_mm" not in entry
        assert entry["divergence_urad"]["zemax"] == pytest.approx(
            entry["divergence_urad"]["raycrafter"]
        )
        # The relay images scanner 1 onto scanner 2, and the scan and tube lenses image
        # scanner 2 onto the back aperture: no walk there at any scan position.
        assert abs(entry["chief_x_mm"]["raycrafter"]) < 1e-9
        assert abs(entry["chief_y_mm"]["raycrafter"]) < 1e-9
        assert entry["ray_position_worst_difference_mm"] < 1e-9
    rows = scan_configuration_rows(entries)
    assert [each["label"] for each in rows] == [
        "Scan positions: chief ray at the image, x and y",
        "Scan positions: divergence of the leaving light",
        "Scan positions: rays at the image, ray by ray",
    ]
    assert [each["result"] for each in rows] == ["match", "match", "match"]


def test_an_afocal_run_whose_rays_are_left_on_the_exit_pupil_fails(tmp_path, monkeypatch):
    # Were the rays not carried on from Zemax's exit pupil, they would miss RayCrafter's.
    folder = tmp_path / AFOCAL_DESIGN
    folder.mkdir()
    shutil.copy(find_design(AFOCAL_DESIGN) / f"{AFOCAL_DESIGN}.raycrafter", folder)
    zemax_run_from_raycrafter(folder, list(range(25)), (0.0,) * 25, AFOCAL_SYSTEM, AFOCAL_DESIGN)
    from evaluation_tools.from_raycrafter import compare_zemax

    monkeypatch.setattr(compare_zemax, "rays_on_image", lambda rays, afocal: (rays["X"], rays["Y"]))
    entries = scan_configurations.compare_configurations(
        folder, folder / f"{AFOCAL_DESIGN}.raycrafter", RINGS
    )
    assert max(entry["ray_position_worst_difference_mm"] for entry in entries) > 1e-3


def divergence_entries(pairs):
    return [
        {
            "configuration": number,
            "chief_x_mm": {"zemax": 0.0, "raycrafter": 0.0},
            "chief_y_mm": {"zemax": 0.0, "raycrafter": 0.0},
            "divergence_urad": {"zemax": zemax, "raycrafter": ours},
            "rays_stopped": {"zemax_all_traced": 0, "raycrafter": 0},
            "rays_compared": 1,
            "ray_position_worst_difference_mm": 0.0,
        }
        for number, (zemax, ours) in enumerate(pairs, start=1)
    ]


@pytest.mark.parametrize(
    ("pairs", "result"),
    [
        # Two divergences near zero (an ideal relay): far apart as a percentage, a match by the
        # floor of 0.1 urad.
        ([(2e-3, 1e-10), (5e-2, 3e-11)], "match"),
        # Above the floor the percentage counts: 25 % off is a Fail.
        ([(40.0, 50.0)], "fail"),
    ],
)
def test_the_divergence_of_scan_positions_has_a_floor_in_urad(pairs, result):
    rows = scan_configuration_rows(divergence_entries(pairs))
    (divergence,) = [each for each in rows if "divergence" in each["label"]]
    assert divergence["result"] == result


@pytest.mark.parametrize(
    ("tilt_deg", "stretch"),
    [(0.0, 1.0), (10.0, np.sqrt((1 + 1 / np.cos(np.radians(10.0)) ** 2) / 2))],
)
def test_the_stretch_of_a_tilted_beam_on_a_flat_surface_is_found_from_its_rays(tilt_deg, stretch):
    """A round, narrow cone leaving at an angle (raycrafter #500): 1 / cos in one plane only."""
    around = np.linspace(0.0, 2 * np.pi, 24, endpoint=False)
    x, y, z = 1e-5 * np.cos(around), 1e-5 * np.sin(around), np.ones(24)
    tilt = np.radians(tilt_deg)
    rays = {
        "L": x * np.cos(tilt) + z * np.sin(tilt),
        "M": y,
        "N": z * np.cos(tilt) - x * np.sin(tilt),
        "vignetteCode": np.zeros(24),
        "X": np.zeros(24),
    }
    assert scan_configurations.afocal_spot_stretch(rays) == pytest.approx(stretch, rel=1e-6)


def scan_entry(configuration, raycrafter_chief_mm, zemax_chief_mm=(0.5, 0.0)):
    """One compared scan position, as ``compare_configurations`` gives it; NaN where RayCrafter
    traces no ray (all its spot's rays stopped)."""
    dark = not np.isfinite(raycrafter_chief_mm[0])
    entry = {
        "configuration": configuration,
        "scan_angles_deg": [10.0, 10.0 * configuration],
        "field": 0.0,
        "rays_paired": 0 if dark else 61,
        "rays_stopped": {"zemax_all_traced": 0, "raycrafter": 61 if dark else 0},
        "rms_spot_mm": {"zemax": 0.002, "raycrafter": float("nan") if dark else 0.002},
    }
    for number, key in enumerate(("chief_x_mm", "chief_y_mm")):
        entry[key] = {"zemax": zemax_chief_mm[number], "raycrafter": raycrafter_chief_mm[number]}
    if not dark:
        entry |= {"rays_compared": 61, "ray_position_worst_difference_mm": 1e-12}
    return entry


def test_a_scan_position_raycrafter_leaves_dark_is_its_own_fail_and_the_others_are_compared():
    # A beam outside a black box's fitted field (raycrafter #575): RayCrafter traces nothing,
    # so its chief ray is NaN. It must fail by name, not turn the chief-ray row into "none".
    nan = float("nan")
    entries = [scan_entry(1, (nan, nan)), scan_entry(2, (0.5, 0.0)), scan_entry(3, (0.5, 0.0))]

    rows = scan_configuration_rows(entries)

    assert rows[0]["label"] == "Scan positions: RayCrafter traces light at every one"
    assert rows[0]["result"] == "fail"
    assert "configuration 1 (10, 10)" in rows[0]["note"]
    assert "reaches it at 1 of these 1" in rows[0]["note"]
    assert [each["result"] for each in rows[1:]] == ["match", "match", "match"]
    assert "2 configurations (scan positions) where RayCrafter has light" in rows[1]["note"]
