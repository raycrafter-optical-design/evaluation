"""Tests for the comparisons with Zemax, on cases with known answers."""

import math
from types import SimpleNamespace

import matplotlib.pyplot as plt
import numpy as np
import pytest

from evaluation_tools.from_raycrafter import blocked_rays, compare_zemax, folds
from evaluation_tools.from_zemax import zemax_reference
from evaluation_tools.from_zemax.compare_optiland import quadrature_pupil
from evaluation_tools.from_zemax.compare_raycrafter import equivalent_angle_deg


def test_quadrature_is_the_mean_over_a_uniform_disc():
    pupil = quadrature_pupil()
    radius_squared = pupil["px"] ** 2 + pupil["py"] ** 2
    assert pupil["weight"].sum() == pytest.approx(1.0)
    assert pupil["weight"] @ radius_squared == pytest.approx(1 / 2)
    assert pupil["weight"] @ radius_squared**2 == pytest.approx(1 / 3)
    assert pupil["weight"] @ pupil["px"] ** 2 == pytest.approx(1 / 4)


def test_equivalent_angle_is_that_of_the_reflected_ray():
    tilt = math.radians(8.0)
    root = math.sqrt(0.5)
    normal = np.array([root * math.cos(tilt), -math.sin(tilt), root * math.cos(tilt)])
    incoming = np.array([0.0, 0.0, 1.0])
    reflected = incoming - 2 * (incoming @ normal) * normal
    at_rest = np.array([-1.0, 0.0, 0.0])
    angle = math.degrees(math.acos(reflected @ at_rest))
    assert equivalent_angle_deg(8.0) == pytest.approx(angle)


def test_curves_are_named_by_plot_where_several_share_a_file(tmp_path):
    path = tmp_path / "fan_curves.csv"
    path.write_text(
        "plot,description,curve,x_label,x,y\n"
        "0,Tangential fan,0.92,Pupil,-1,2\n"
        "1,Sagittal fan,0.92,Pupil,-1,3\n"
    )
    curves = zemax_reference.curves(path)
    assert set(curves) == {"Tangential: 0.92", "Sagittal: 0.92"}
    assert curves["Sagittal: 0.92"][1].tolist() == [3.0]


def test_area_weighted_rms_of_a_uniform_disc():
    from evaluation_tools.from_zemax.compare_optiland import area_weighted_rms
    from evaluation_tools.from_zemax.zemax_settings import hexapolar_pupil

    px, py = (np.array(v) for v in hexapolar_pupil(40))
    rays = {"px": px, "py": py, "X": px, "Y": py}  # the spot is the pupil itself
    assert area_weighted_rms(rays) == pytest.approx(math.sqrt(0.5), rel=2e-3)


def test_area_weights_keep_their_rings_where_the_middle_of_the_pupil_is_stopped():
    # twinkle_collection at 10 deg: a rim stops the inner rings, and the weights of the rays left
    # were taken from the nearest ring, as if the pattern had two rings (raycrafter #231).
    from evaluation_tools.from_zemax.compare_optiland import area_weighted_rms
    from evaluation_tools.from_zemax.zemax_settings import hexapolar_pupil

    px, py = (np.array(v) for v in hexapolar_pupil(40))
    rays = {"px": px, "py": py, "X": px, "Y": py}
    outer = np.hypot(px, py) > 0.5  # the middle is stopped
    # r^2 averaged over the annulus from 0.5 to 1 of a uniform disc: (1 - 0.5^4) / 4 over
    # (1 - 0.5^2) / 2 = 0.625; the centroid is on the axis.
    expected = math.sqrt(0.625)
    assert area_weighted_rms(rays, outer) == pytest.approx(expected, rel=1e-2)


def one_lens_and_a_mirror() -> tuple[dict, dict]:
    """A project of a one-glass lens and a mirror, and Zemax's system.json of the straight path."""
    lens = {
        "type": "lens",
        "front_z_mm": 0.0,
        "part": {"clear_diameter_mm": 10.0},
        "surfaces": [
            {"radius_mm": 50.0, "thickness_after_mm": 3.0, "material_after": "N-BK7"},
            {"radius_mm": None, "thickness_after_mm": 0.0, "material_after": "air"},
        ],
    }
    mirror = {"type": "fold_mirror", "front_z_mm": 20.0}
    project = {"elements": [lens, mirror], "image_z_mm": 40.0}

    def surface(material: str, index: float) -> dict:
        return {
            "surface": 0,
            "type": "Standard",
            "radius_mm": None,
            "thickness_mm": 1.0,
            "material": material,
            "index": index,
            "is_stop": False,
        }

    system = {
        "wavelengths_um": [
            {"wavelength": 0.5, "primary": False},
            {"wavelength": 0.6, "primary": True},
        ],
        "surfaces": [
            surface("", 1.0),  # object
            surface("N-BK7", 1.5168),
            surface("", 1.0),
            surface("MIRROR", 1.0),
            surface("", 1.0),  # image
        ],
    }
    return project, system


def test_the_indices_are_read_at_zemaxs_primary_wavelength():
    _, system = one_lens_and_a_mirror()
    assert compare_zemax.primary_wavelength_um(system) == 0.6


def test_a_glass_is_paired_by_position_even_if_its_index_is_near_one():
    project, system = one_lens_and_a_mirror()
    # RayCrafter's index after each surface between object and image: lens front, back, mirror.
    pairs = compare_zemax.pair_glass_indices([1.005, 1.0, 1.0], project, system)
    assert pairs == [{"glass": "N-BK7", "zemax": 1.5168, "raycrafter": 1.005}]


def test_only_the_rays_of_the_spot_diagram_are_paired_with_zemaxs():
    values = np.array([1.0, 2.0, 3.0])
    spot = SimpleNamespace(
        position_x=values,
        position_y=10 * values,
        slope_x=values,
        slope_y=values,
        drawn=np.array([True, False, True]),
    )
    assert compare_zemax.drawn_rays(spot)[:, :2].tolist() == [[1.0, 10.0], [3.0, 30.0]]


def test_a_field_with_no_drawn_ray_at_the_image_still_gets_a_spot_diagram():
    # Only quadrature rays reach the image (raycrafter #170 keeps both in one array).
    blocked = SimpleNamespace(
        position_x=np.array([0.1]),
        position_y=np.array([0.2]),
        slope_x=np.zeros(1),
        slope_y=np.zeros(1),
        drawn=np.array([False]),
        x=np.empty(0),
        pattern_rays_through=0,
    )
    bench = SimpleNamespace(
        spots=lambda rings: [blocked],
        summary=lambda: SimpleNamespace(chief_ray_image_mm=[(0.0, 0.5)]),
    )
    zemax_rays = {
        "X": np.array([0.0, 0.001]),
        "Y": np.array([0.5, 0.501]),
        "vignetteCode": np.array([0, 0]),
        "px": np.array([0.0, 0.1]),
        "py": np.array([0.0, 0.0]),
    }
    comparison = object.__new__(compare_zemax.Comparison)
    comparison.bench, comparison.afocal, comparison.unit = bench, False, "mm"
    comparison.run = {"settings": {"sampling": {"ray_rings": 10}}}
    comparison.numbers, comparison.field_values = [{"field": 1}], [0.5]
    comparison.scanning_index = None
    comparison.rays = {1: zemax_rays}
    figure = comparison.spots_figure()
    assert len(figure.axes[0].lines) == 2
    compare_zemax.plt.close(figure)


def test_a_lens_into_water_has_the_water_as_a_glass():
    # immersion_achromat_into_water: water from the lens's back face to the image. Zemax holds
    # it as a model glass named by its numbers (1.33,55.8); RayCrafter as the lens's
    # medium_after (raycrafter #183).
    project, system = one_lens_and_a_mirror()
    project["elements"] = project["elements"][:1]
    project["elements"][0]["medium_after"] = "WATER"
    system["surfaces"] = [
        system["surfaces"][0],
        system["surfaces"][1],
        {
            **system["surfaces"][2],
            "material": "1.33,55.8",
            "material_solve": "MaterialModel",
            "index": 1.3334,
        },
        system["surfaces"][4],
    ]
    assert [row["material"] for row in compare_zemax.project_surfaces(project)] == [
        "N-BK7",
        "WATER",
    ]
    pairs = compare_zemax.pair_glass_indices([1.5168, 1.3334], project, system)
    assert [pair["glass"] for pair in pairs] == ["N-BK7", "1.33,55.8"]


def test_a_model_glass_is_not_called_a_different_glass_by_its_name():
    # Zemax names a model glass by its numbers; its index is checked in the glass rows instead.
    model = {"material": "1.33,55.8", "material_solve": "MaterialModel"}
    assert compare_zemax.glass_names_agree({"material": "WATER"}, model)
    assert not compare_zemax.glass_names_agree({"material": ""}, model)  # air, not water
    catalogue = {"material": "N-BK7", "material_solve": "Fixed"}
    assert compare_zemax.glass_names_agree({"material": "N-BK7"}, catalogue)
    assert not compare_zemax.glass_names_agree({"material": "N-SF5"}, catalogue)


def test_an_open_aperture_is_no_surface():
    # 4f_scan_system: the back aperture is marked by an aperture of no size, which the export
    # leaves out; its gap joins the lens's gap to the image.
    lens = {
        "type": "lens",
        "front_z_mm": 0.0,
        "part": {"clear_diameter_mm": 10.0},
        "surfaces": [
            {"radius_mm": 50.0, "thickness_after_mm": 3.0, "material_after": "N-BK7"},
            {"radius_mm": None, "thickness_after_mm": 0.0, "material_after": "air"},
        ],
    }
    mark = {"type": "aperture", "front_z_mm": 40.0, "diameter_mm": None, "medium_after": "air"}
    rows = compare_zemax.project_surfaces({"elements": [lens, mark], "image_z_mm": 41.0})
    assert [row["thickness_mm"] for row in rows] == [3.0, 38.0]


def test_each_face_keeps_its_own_semi_diameter():
    # objective_olympus_lumplfln40xw: a catalogue objective gives each face its own size, and the
    # export writes those, not half the part's clear diameter (11.9 mm) on every face.
    front = {
        "radius_mm": -50.0,
        "thickness_after_mm": 1.7,
        "material_after": "S-BSL7",
        "semi_aperture_mm": 3.0,
    }
    back = {"radius_mm": -15.0, "thickness_after_mm": 0.0, "material_after": "air"}
    lens = {
        "type": "lens",
        "front_z_mm": 0.0,
        "part": {"clear_diameter_mm": 11.9},
        "surfaces": [front, {**back, "semi_aperture_mm": None}],
    }
    rows = compare_zemax.project_surfaces({"elements": [lens], "image_z_mm": 10.0})
    assert [row["semi_diameter_mm"] for row in rows] == [3.0, 5.95]
    flipped = compare_zemax.project_surfaces(
        {"elements": [{**lens, "flipped": True}], "image_z_mm": 10.0}
    )
    assert [row["semi_diameter_mm"] for row in flipped] == [5.95, 3.0]


@pytest.mark.parametrize("kind", ["window", "polarisation_plate"])
def test_a_window_or_a_wave_plate_is_a_plate_with_two_faces(kind):
    # immersion_diamond_window: a 3 mm diamond window in air, 10 mm in front of the image. The
    # wave plates of remote_focusing are held the same way, under a type of their own.
    window = {
        "type": kind,
        "front_z_mm": 5.0,
        "diameter_mm": 25.4,
        "thickness_mm": 3.0,
        "material": "DIAMOND",
        "medium_after": "air",
    }
    rows = compare_zemax.project_surfaces({"elements": [window], "image_z_mm": 18.0})
    assert [(row["thickness_mm"], row["material"]) for row in rows] == [
        (3.0, "DIAMOND"),
        (10.0, ""),
    ]
    assert rows[0]["semi_diameter_mm"] == 12.7


def image_in_air_behind(index: float, radius_mm: float | None = None) -> dict:
    """A ``system.json`` with a medium of this index in front of an image surface in air."""
    return {"surfaces": [{"index": index}, {"index": 1.0, "radius_mm": radius_mm}]}


def test_zemaxs_direction_cosines_in_water_give_the_geometric_slope():
    # Zemax gives the direction after the image surface, in its own material (air): on a flat
    # image Snell's law makes L and M n times the geometric ones (immersion_*_into_water).
    slope, water = 0.0749, 1.3347
    sine = slope / np.sqrt(1 + slope**2)
    optical = water * sine
    rays = {
        "X": np.array([0.0]),
        "Y": np.array([0.0]),
        "Z": np.array([0.0]),
        "L": np.array([optical]),
        "M": np.array([0.0]),
        "N": np.array([np.sqrt(1 - optical**2)]),
    }
    slope_x, slope_y = compare_zemax.geometric_slopes(rays, image_in_air_behind(water))
    assert slope_x[0] == pytest.approx(slope, abs=1e-12) and slope_y[0] == 0.0
    in_air = compare_zemax.geometric_slopes(rays, image_in_air_behind(1.0))[0][0]
    assert in_air == pytest.approx(rays["L"][0] / rays["N"][0])


def test_on_a_curved_image_the_refraction_is_undone_about_its_normal():
    # A ray along the normal of a curved image is not bent, whatever the media.
    radius_mm, x_mm = 50.0, 10.0
    sag_mm = radius_mm - np.sqrt(radius_mm**2 - x_mm**2)
    normal = np.array([-x_mm, 0.0, radius_mm - sag_mm]) / radius_mm
    rays = {
        "X": np.array([x_mm]),
        "Y": np.array([0.0]),
        "Z": np.array([sag_mm]),
        "L": np.array([normal[0]]),
        "M": np.array([0.0]),
        "N": np.array([normal[2]]),
    }
    system = image_in_air_behind(1.3347, radius_mm)
    direction = compare_zemax.directions_before_image(rays, system)[0]
    assert direction == pytest.approx(normal, abs=1e-12)
    flat = compare_zemax.directions_before_image(rays, image_in_air_behind(1.3347))[0]
    assert flat[0] == pytest.approx(normal[0] / 1.3347)  # on a flat image it would be bent


def afocal_comparison(kind: str, angular_magnification: float) -> compare_zemax.Comparison:
    """An afocal comparison of one field of ``kind``, RayCrafter giving this magnification."""
    comparison = object.__new__(compare_zemax.Comparison)
    comparison.afocal = True
    comparison.numbers = [
        {
            "effective_focal_length_mm": 50.141,
            "entrance_pupil_diameter_mm": 8.0,
            "exit_pupil_diameter_mm": 6.8,
        }
    ]
    comparison.bench = SimpleNamespace(
        summary=lambda: SimpleNamespace(effective_focal_length_mm=50.141),
        collimation=lambda index: SimpleNamespace(angular_magnification=angular_magnification),
        fields=[SimpleNamespace(kind=kind)],
    )
    return comparison


def test_an_objective_at_infinity_is_compared_by_its_focal_length():
    # An object point on the focal plane, imaged at infinity: no beam comes in, so there is no
    # angular magnification (RayCrafter gives NaN); the focal length is compared instead.
    first = afocal_comparison("object_point", float("nan")).first_order()
    assert first == {"effective_focal_length_mm": {"zemax": 50.141, "raycrafter": 50.141}}
    telescope = afocal_comparison("beam", -9.99).first_order()
    assert telescope["angular_magnification"]["raycrafter"] == -9.99


def test_the_afocal_row_is_chosen_by_the_design_not_by_raycrafters_answer():
    # An objective for which RayCrafter wrongly gives a magnification is still compared by its
    # focal length; a telescope for which it gives none still has the magnification row.
    objective = afocal_comparison("object_point", 1.0).first_order()
    assert "effective_focal_length_mm" in objective
    telescope = afocal_comparison("beam", float("nan")).first_order()
    assert telescope["angular_magnification"]["raycrafter"] is None


def test_a_collimated_output_has_the_strehl_ratio_of_each_fields_own_angle(monkeypatch, tmp_path):
    # 4f_scan_system: fields at 0, 2.5 and 5 deg. The field at 2.5 deg was once given the Strehl
    # ratio at 5 deg, the end of a sweep from 0 to the largest field.
    (tmp_path / "huygens_psf.txt").write_text("")
    fields = [SimpleNamespace(angle=angle) for angle in (0.0, 2.5, 5.0)]
    state = SimpleNamespace(fields=fields)
    swept_to = []

    def wavefront_vs_field(index, max_angle_deg, points):
        swept_to.append(max_angle_deg)
        return SimpleNamespace(strehl=[[1.0, 1 - max_angle_deg / 50]], notes=[""])

    comparison = object.__new__(compare_zemax.Comparison)
    comparison.afocal = True
    comparison.details = lambda index: tmp_path
    comparison.bench = SimpleNamespace(state=lambda: state, wavefront_vs_field=wavefront_vs_field)
    monkeypatch.setattr(compare_zemax.zemax, "huygens_strehl", lambda path: 0.9)
    monkeypatch.setattr(compare_zemax, "chief_ray_angle_deg", lambda state, field: -field.angle)

    results = [comparison.strehl(index, None) for index in range(3)]

    assert [result["raycrafter"] for result in results] == [1.0, 0.95, 0.9]
    # each field swept twice: as it is, and with Zemax's equal-amplitude rays (evidence only)
    assert swept_to == [5.0, 5.0, 2.5, 2.5, 5.0, 5.0]
    assert [result["raycrafter_equal_amplitude"] for result in results] == [1.0, 0.95, 0.9]


def test_an_open_aperture_is_not_the_first_element_of_the_folds():
    # An open aperture before the first lens is left out of the file, so it is not the first lens.
    project = {
        "elements": [
            {"type": "aperture", "diameter_mm": None, "front_z_mm": 0.0},
            {"type": "lens", "front_z_mm": 5.0},
        ]
    }
    assert folds.first_element(project)["type"] == "lens"


def test_raycrafter_draws_as_many_rings_as_zemax_ran():
    asked = []
    comparison = object.__new__(compare_zemax.Comparison)
    comparison.run = {"settings": {"sampling": {"ray_rings": 10}}}
    comparison.bench = SimpleNamespace(spots=lambda rings: asked.append(rings) or ["spot"])
    comparison.scanning_index, comparison.afocal, comparison.numbers = None, False, [{}]
    assert comparison.spots() == ["spot"]
    assert asked == [10]


@pytest.mark.parametrize("afocal, expected", [(False, "saved, at rest"), (True, "stopped")])
def test_a_scanned_gaussian_beams_rays_come_from_the_bench_as_saved(afocal, expected):
    """With its scanners stopped RayCrafter cuts the beam at its 1/e^2 radius, which the exported
    file does not: 204 of Zemax's 331 rays then seemed to be stopped in RayCrafter."""
    comparison = object.__new__(compare_zemax.Comparison)
    comparison.run = {"settings": {"sampling": {"ray_rings": 10}}}
    comparison.bench = SimpleNamespace(spots=lambda rings: ["stopped"])
    comparison.scanning = SimpleNamespace(spots=lambda rings: ["a scan end", "saved, at rest"])
    comparison.scanning_index = [1]
    comparison.afocal, comparison.numbers = afocal, [{}]
    assert comparison.spots() == [expected]


def test_hexapolar_ring_and_place_of_each_point():
    rings = 30
    expected_ring = [0] + [ring for ring in range(1, rings + 1) for _ in range(6 * ring)]
    expected_place = [0] + [place for ring in range(1, rings + 1) for place in range(6 * ring)]
    ring, place = blocked_rays.ring_and_place(np.arange(len(expected_ring)))
    assert ring.tolist() == expected_ring
    assert place.tolist() == expected_place


@pytest.mark.parametrize("rings, drawn_rings", [(10, 10), (12, 12), (20, 10), (96, 12), (100, 11)])
def test_coarse_pattern_is_a_hexapolar_pattern_of_at_most_twelve_rings(rings, drawn_rings):
    chosen = blocked_rays.coarse_pattern(rings)
    ring, _ = blocked_rays.ring_and_place(np.arange(len(chosen)))
    assert len(chosen) == 1 + 3 * rings * (rings + 1)
    assert chosen.sum() == 1 + 3 * drawn_rings * (drawn_rings + 1)
    assert chosen[0]  # the chief ray is always drawn
    assert ring[chosen].max() <= rings


def test_the_object_medium_of_the_real_coverslip_export_is_a_glass_row():
    # Zemax's surface 0 holds the water the object is in; RayCrafter's index is compared with it.
    import json
    from pathlib import Path

    from latest_zemax_output import latest_zemax_output

    folder = Path(__file__).resolve().parents[2] / "designs/from_raycrafter"
    design = folder / "immersion_object_under_coverslip"
    system = json.loads(
        (latest_zemax_output(design) / "as_exported/system.json").read_text(encoding="utf-8")
    )
    (row,) = compare_zemax.object_medium_row(system, 1.3346833)
    assert row["glass"] == "1.33,55.9 (object medium)"
    assert row["zemax"] == pytest.approx(1.3346833, abs=1e-6)
    air_object = json.loads(
        (
            latest_zemax_output(folder / "immersion_achromat_into_water")
            / "as_exported/system.json"
        ).read_text(encoding="utf-8")
    )
    assert compare_zemax.object_medium_row(air_object, 1.0) == []


def test_a_vignetting_failure_is_recorded_as_declined_not_raised():
    # raycrafter #263: Bench.vignetting raises AssertionError with the plane in front of the stop.
    class Bench:
        def state(self):
            return SimpleNamespace(fields=[object()])

        def vignetting(self, *args, **kwargs):
            raise AssertionError

    traced = {"px": np.array([0.0]), "py": np.array([0.0])}
    with pytest.MonkeyPatch.context() as patch:
        patch.setattr(
            compare_zemax,
            "pupil_share",
            lambda *a: SimpleNamespace(estimate=1.0, low=1.0, high=1.0),
        )
        patch.setattr(compare_zemax, "through", lambda traced: np.array([True]))
        patch.setattr(compare_zemax, "chief_ray_angle_deg", lambda state, field: 0.25)
        share = compare_zemax.light_share(Bench(), 0, traced)
    assert "raycrafter_vignetting_share" not in share
    assert "AssertionError" in share["raycrafter_vignetting_declined"]


def test_divergence_rows_split_clear_and_stopped_fields() -> None:
    from evaluation_tools.pages.raycrafter_image_rows import divergence_rows

    clear = {"field": 0.0, "divergence_urad": {"zemax": 50.0, "raycrafter": 50.0}}
    stopped = {
        "field": 0.33,
        "divergence_urad": {"zemax": 1077.0, "raycrafter": 70.0},
        "divergence_urad_through": {"zemax": 68.3, "raycrafter": 68.3},
    }
    rows = divergence_rows([clear, stopped])
    assert len(rows) == 2
    assert "fields with no ray stopped" in rows[0]["label"]
    assert "against Zemax's own rays" in rows[1]["label"]
    # The stopped field is judged on the rays that get through, not on Zemax's operand.
    assert "1077" not in str(rows[1].get("difference", ""))
    assert divergence_rows([clear])[0]["label"].endswith("every field")


def test_divergence_rows_have_a_like_for_like_row_on_zemaxs_own_rays() -> None:
    from evaluation_tools.pages.definitions import SAME_RAYS_SUFFIX
    from evaluation_tools.pages.raycrafter_image_rows import divergence_rows, extra_field_rows

    pair = {"zemax": 2820.0, "raycrafter": 2815.0}
    same = {"zemax": 2824.3, "raycrafter": 2824.3}
    field = {"field": 0.75, "divergence_urad": pair, "divergence_urad_same_rays": same}
    chief = {"zemax": 1.0, "raycrafter": 1.0}
    extra = {**field, "chief_ray_mm": chief, "light_through": {}}

    rows = divergence_rows([field])
    extra_rows = extra_field_rows([extra], afocal=True)

    assert [entry["label"] for entry in rows][1] == rows[0]["label"] + SAME_RAYS_SUFFIX
    assert rows[1]["result"] == "match"
    assert any(
        entry["label"] == "Extra fields: divergence of the leaving light" + SAME_RAYS_SUFFIX
        for entry in extra_rows
    )
    # an analysis made before the rows existed has none
    assert len(divergence_rows([{"field": 0.75, "divergence_urad": pair}])) == 1


def test_optiland_is_given_the_fields_zemax_was_given_when_fields_are_compared(
    monkeypatch, tmp_path
):
    # compare_fields must call give_fields_set_for_zemax with the run's settings, or Optiland
    # traces the file's own fields instead of Zemax's (evaluation #196, #198).
    from evaluation_tools.from_zemax import compare_optiland

    reference = zemax_reference.reference_folder(tmp_path)
    (reference / "own_fields").mkdir(parents=True)
    (reference / "own_fields" / "system.json").write_text("{}")
    (reference / "run.json").write_text('{"settings": {"own_fields": {"set_fields": true}}}')
    given = []

    class Stop(Exception):
        pass

    def record(op, run_settings):
        given.append(run_settings)
        raise Stop

    monkeypatch.setattr(compare_optiland, "load", lambda *args, **kwargs: object())
    monkeypatch.setattr(compare_optiland.zemax, "with_apodization_factor", lambda d, f: d)
    monkeypatch.setattr(compare_optiland, "give_fields_set_for_zemax", record)
    with pytest.raises(Stop):
        compare_optiland.compare_fields(tmp_path, "own_fields", tmp_path / "f.zmx", tmp_path)
    assert given == [{"own_fields": {"set_fields": True}}]


def test_an_mtf_plots_legend_covers_no_curve_and_is_not_cut_off():
    """Inside the axes, ten entries lay over the curves of a design near the diffraction limit."""
    figure, axes = plt.subplots(figsize=(4.4, 4.4))
    for number in range(9):
        axes.plot([0, 1], [1, 0], label=f"Zemax Huygens, tangential {number}")
    axes.plot([0, 1], [1, 0], label="up to 0.123 apart, more than the 0.03 scale S")
    axes.legend()
    compare_zemax.legend_below(figure, axes)
    figure.canvas.draw()
    legend = figure.legends[0].get_window_extent()
    assert axes.get_legend() is None
    assert legend.y1 < axes.get_window_extent().y0
    assert legend.x0 >= 0 and legend.x1 <= figure.bbox.width
    plt.close(figure)
