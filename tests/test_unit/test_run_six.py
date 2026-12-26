"""The Zemax steps added for the run-6 list (raycrafter #176): extra fields, the Geometric MTF,
bigger Huygens MTF pupils, and the layouts of folded designs that have none."""

import json

import pytest

from evaluation_tools.from_zemax import make_zemax_reference as reference
from evaluation_tools.from_zemax import zemax_settings
from evaluation_tools.from_zemax.zemax_settings import beam_analyses

SAMPLING = {
    "fft_pupil": "S_64x64",
    "wavefront_map": "S_64x64",
    "huygens_pupil": "S_64x64",
    "huygens_image": "S_64x64",
    "huygens_image_delta_um": 1.0,
    "mtf_max_per_mm": 100.0,
}


def test_the_geometric_mtf_is_asked_for_only_when_the_settings_say_so():
    names = [analysis[0] for analysis in beam_analyses(SAMPLING, 2)]
    assert "geometric_mtf" not in names
    asked = [analysis for analysis in beam_analyses({**SAMPLING, "geometric_mtf": True}, 2)]
    (geometric,) = [analysis for analysis in asked if analysis[0] == "geometric_mtf"]
    assert geometric[1] == "GeometricMtf"
    assert geometric[2] == {"Field": 2, "Wavelength": 1, "MaximumFrequency": 100.0}


def test_the_geometric_mtf_can_set_its_range_sampling_and_diffraction_limit():
    # raycrafter #560: MPD129-G01 at 1 degree, against RayCrafter's geometric MTF, which is
    # always multiplied by the diffraction limit; Zemax's own default is not relied on.
    plan = {"max_per_mm": 30, "sample_size": "S_128x128", "multiply_by_diffraction_limit": True}
    asked = beam_analyses({**SAMPLING, "geometric_mtf": plan}, 2)
    (geometric,) = [analysis for analysis in asked if analysis[0] == "geometric_mtf"]
    assert geometric[2] == {
        "Field": 2,
        "Wavelength": 1,
        "MaximumFrequency": 30,
        "SampleSize": "S_128x128",
        "MultiplyByDiffractionLimit": True,
    }
    (fft,) = [analysis for analysis in asked if analysis[0] == "fft_mtf"]
    assert fft[2]["MaximumFrequency"] == 100.0  # the FFT MTF keeps the design's range


@pytest.mark.parametrize("design", ["thorlabs_oap_MPD129-G01", "thorlabs_oap_MPD269-G01"])
def test_the_oaps_ask_for_a_geometric_mtf_multiplied_by_the_diffraction_limit(design):
    folder = reference.find_design(design)
    plan = json.loads((folder / "zemax_analyses.json").read_text())["sampling"]["geometric_mtf"]
    assert plan["multiply_by_diffraction_limit"] is True
    assert plan["sample_size"] == "S_128x128"
    # Within the range of the design's FFT MTF: at the realistic fields (about 0.1 and 0.2 waves
    # RMS) the geometric MTF is checked where the diffraction MTF is (raycrafter #551)
    sampling = json.loads((folder / "zemax_analyses.json").read_text())["sampling"]
    assert 100 <= plan["max_per_mm"] <= sampling["mtf_max_per_mm"]


def test_the_aberrated_singlet_asks_for_zemaxs_geometric_mtf():
    # 100mm_TL_biconvex_obj_at_infinity (23 to 24 waves RMS): where raycrafter #551 gives a
    # geometric MTF in place of the diffraction MTF, Zemax's Geometric MTF checks it
    folder = reference.find_design("100mm_TL_biconvex_obj_at_infinity")
    sampling = json.loads((folder / "zemax_analyses.json").read_text())["sampling"]
    assert sampling["geometric_mtf"]["max_per_mm"] == sampling["mtf_max_per_mm"]


def test_a_larger_huygens_mtf_pupil_keeps_the_pixel_of_the_mtfs_nyquist():
    sampling = {**SAMPLING, "huygens_mtf": True, "huygens_mtf_pupil": "S_512x512"}
    pupil, image, delta = zemax_settings.huygens_mtf_grid(sampling, 1)
    assert (pupil, image, delta) == ("S_512x512", "S_64x64", 5.0)


class FakeRun:
    """What ``trace_extra_fields`` needs of a run: a log, a writer and the ray trace."""

    def __init__(self):
        self.written = {}
        self.failed = []

    def attempt(self, step, function):
        return function()

    def write_csv(self, relative, rows):
        self.written[relative] = rows


def test_extra_fields_are_traced_at_normalised_heights_without_adding_fields(monkeypatch):
    traced_at = []

    def fake_trace(run, hx, hy, surface, wavelength=None, pupil=None, opd_mode=None):
        traced_at.append((hx, hy))
        return [{"px": 0.0, "py": 0.0, "X": 0.0, "Y": hy}]

    monkeypatch.setattr(reference, "trace_pupil", fake_trace)
    monkeypatch.setattr(reference, "beam_numbers", lambda run, hx, hy: {"hy": hy})
    system = {"field_type": "RealImageHeight", "fields": [{"x": 0, "y": 0}, {"x": 0, "y": 21.6}]}
    run = FakeRun()

    reference.trace_extra_fields(run, "own_fields", system, [10.8, 21.0])

    assert traced_at == [(0.0, 0.5), (0.0, pytest.approx(21.0 / 21.6))]
    numbers = run.written["own_fields/extra_fields.csv"]
    assert [row["field_y_mm"] for row in numbers] == [10.8, 21.0]
    assert numbers[0]["extra_field"] == 1 and numbers[0]["hy"] == 0.5
    rays = run.written["own_fields/rays_at_image_extra_fields.csv"]
    assert len(rays) == 2 and rays[1]["extra_field"] == 2


def test_the_plan_names_the_extra_fields(capsys):
    design = zemax_settings.find_design("keplerian_telescope_no_eye")
    zemax_settings.list_plan(design, zemax_settings.load_settings(design))
    assert "extra fields 0.75, 1.2" in capsys.readouterr().out


def test_folded_designs_without_layouts_are_the_ones_listed(tmp_path):
    for name, has in (
        ("fold_a", True),
        ("fold_b", False),
        ("cube_turns_c", False),
        ("cube_straight_on", False),
        ("not_folded", False),
    ):
        folder = tmp_path / name
        (folder / "Zemax_layouts").mkdir(parents=True)
        if has:
            (folder / "Zemax_layouts" / "layouts.json").write_text(json.dumps({}))
    assert zemax_settings.designs_without_layouts([tmp_path]) == ["cube_turns_c", "fold_b"]


def test_black_boxes_without_a_layout_are_listed_too(tmp_path):
    boxes = tmp_path / "blackbox"
    for name, has in (("box_a", True), ("box_b", False)):
        folder = boxes / name
        (folder / "Zemax_layouts").mkdir(parents=True)
        (folder / "design.json").write_text("{}")
        if has:
            (folder / "Zemax_layouts" / "layouts.json").write_text(json.dumps({}))
    (boxes / "no_design_yet").mkdir()
    assert zemax_settings.designs_without_layouts([boxes]) == ["box_b"]


def test_a_black_box_is_drawn_by_zemax_s_2d_layout_first():
    from evaluation_tools.from_zemax import save_zemax_layouts

    attempts = save_zemax_layouts.box_attempts({"zar": "vendor/lens.zar"})
    assert [each.name for each in attempts] == ["cross_section", "side_view_3d"]
    assert {"SL50-2P2", "LSM54-850", "LSM04-BB"} <= set(save_zemax_layouts.default_designs())


# evaluation #256: the eight designs whose geometric MTF rows failed ask Zemax again, to about
# 8 / (Zemax's RMS spot radius, um) at the worst field, with many more rays.
GEOMETRIC_MTF_RERUN = {
    "asphere_AL7560": (170.0, 47.81),
    "curved_mirror_sphere_f5": (100.0, 70.44),
    "Galilean_telescope": (65.0, 122.12),
    "ideal_lens_behind_aberrated_singlet": (44.0, 180.61),
    "keplerian_telescope": (44.0, 183.35),
    "oap_built_90deg": (50.0, 151.26),
    "oap_stop_pivot_MPD129": (50.0, 144.80),
    "sct_8in_f10_flat_corrector": (15.0, 536.17),
}


@pytest.mark.parametrize("design", sorted(GEOMETRIC_MTF_RERUN))
def test_the_failing_geometric_mtfs_ask_for_a_range_near_eight_rms_radii(design):
    folder = reference.find_design(design)
    sampling = json.loads((folder / "zemax_analyses.json").read_text())["sampling"]
    plan = sampling["geometric_mtf"]
    max_per_mm, rms_um = GEOMETRIC_MTF_RERUN[design]
    assert plan["max_per_mm"] == max_per_mm <= sampling["mtf_max_per_mm"]
    assert 0.85 < max_per_mm / (8000.0 / rms_um) < 1.15
    assert plan["sample_size"] == "S_1024x1024"
    assert plan["multiply_by_diffraction_limit"] is True
    (geometric,) = [a for a in beam_analyses(sampling, 1) if a[0] == "geometric_mtf"]
    assert geometric[2]["MaximumFrequency"] == max_per_mm
    assert geometric[2]["SampleSize"] == "S_1024x1024"
