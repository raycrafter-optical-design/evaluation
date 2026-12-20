"""The ``mtf_reference`` step (raycrafter #440): what it asks of Zemax for each chosen field."""

import json

import pytest

from evaluation_tools.from_zemax.zemax_mtf_reference import mtf_reference_analyses
from evaluation_tools.from_zemax.zemax_settings import MTF_REFERENCE, find_design


def test_each_field_gets_a_huygens_mtf_and_a_finer_fft_mtf_below_nyquist():
    plan = {
        "fields": [2, 3],
        "huygens_pupil": "S_512x512",
        "huygens_image": "S_512x512",
        "huygens_image_delta_um": [2.0, 4.0],
        "fft_pupil": "S_2048x2048",
        "mtf_max_per_mm": 100.0,
    }
    analyses = mtf_reference_analyses(plan, {"mtf_max_per_mm": 800.0})
    assert [(name, kind) for name, kind, _ in analyses] == [
        ("mtf_reference/field_2_huygens_mtf", "HuygensMtf"),
        ("mtf_reference/field_2_fft_mtf", "FftMtf"),
        ("mtf_reference/field_3_huygens_mtf", "HuygensMtf"),
        ("mtf_reference/field_3_fft_mtf", "FftMtf"),
    ]
    huygens = analyses[2][2]
    assert huygens["Field"] == 3 and huygens["ImageDelta"] == 4.0
    assert huygens["MaximumFrequency"] == 100.0  # the plan's, not the design's 800
    assert analyses[3][2]["SampleSize"] == "S_2048x2048"


def test_one_delta_for_each_field():
    plan = {
        "fields": [1, 2],
        "huygens_pupil": "S_512x512",
        "huygens_image": "S_512x512",
        "huygens_image_delta_um": [2.0],
        "fft_pupil": "S_2048x2048",
    }
    with pytest.raises(ValueError):
        mtf_reference_analyses(plan, {"mtf_max_per_mm": 100.0})


@pytest.mark.parametrize(
    "design", ["oap_stop_pivot_MPD129", "sct_8in_f10_flat_corrector", "Galilean_telescope"]
)
def test_the_designs_ask_below_the_huygens_images_nyquist_frequency(design):
    settings = json.loads((find_design(design) / "zemax_analyses.json").read_text("utf-8"))
    plan = settings[MTF_REFERENCE]
    for delta_um in plan["huygens_image_delta_um"]:
        assert plan["mtf_max_per_mm"] <= 1000.0 / (2.0 * delta_um)
