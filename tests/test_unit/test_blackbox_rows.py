"""The rows and limits of a black-box lens's page, on small synthetic results."""

from __future__ import annotations

import json

import numpy as np
import pytest

from evaluation_tools.from_zemax import zemax_reference
from evaluation_tools.pages import psf_caption, tolerances, zemax_run_cases


def test_the_vendor_file_optiland_refuses_is_a_failing_row():
    results = {
        "vendor_files": [
            {"file": "Lens_BB.ZMX", "in_archive": True, "refused": "ValueError: blackbox"},
            {"file": "loose.zmx", "in_archive": False, "loaded": True},
        ]
    }
    refused, loaded = zemax_run_cases.vendor_file_rows(results)
    assert refused["result"] == "fail" and refused["difference"] == "refused"
    assert "ValueError: blackbox" in refused["note"]
    assert "loose.zmx, the vendor's loose download" in loaded["label"]
    assert loaded["result"] == "fail"
    assert zemax_run_cases.vendor_file_rows({}) == []


def test_issue_24_is_named_only_where_the_light_meets_a_mirror():
    assert "issue 24" in zemax_run_cases.grid_distortion_note([{"folded": True}])
    assert "issue 24" in zemax_run_cases.grid_distortion_note([{}])  # recorded before "folded"
    assert "not issue 24" in zemax_run_cases.grid_distortion_note([{"folded": False}])


def test_surrogate_limits_apply_only_inside_the_block():
    shared = tolerances.RAY_POSITION
    with tolerances.overridden(tolerances.SURROGATE):
        assert tolerances.RAY_POSITION is tolerances.SURROGATE["RAY_POSITION"]
        assert tolerances.RAY_POSITION.match == pytest.approx(1e-4)  # evaluation #33
    assert tolerances.RAY_POSITION is shared

    with pytest.raises(RuntimeError), tolerances.overridden(tolerances.SURROGATE):
        raise RuntimeError("a row builder fails")
    assert tolerances.RAY_POSITION is shared


def test_zemax_gaussian_apodization_weights_by_intensity():
    px, py = np.array([0.0, 1.0, 0.0]), np.array([0.0, 0.0, 0.5])
    gaussian = {"apodization": "Gaussian", "apodization_factor": 1.0}
    np.testing.assert_allclose(
        zemax_reference.apodization_intensity(gaussian, px, py),
        [1.0, np.exp(-2.0), np.exp(-0.5)],
    )
    for uniform in (
        {"apodization": "Uniform", "apodization_factor": 1.0},
        {"apodization": "Gaussian", "apodization_factor": 0.0},
        {"apodization": "Gaussian", "apodization_factor": None},
    ):
        np.testing.assert_array_equal(zemax_reference.apodization_intensity(uniform, px, py), 1.0)


def test_a_design_without_its_zemax_file_is_read_from_the_zemax_run(tmp_path):
    folder = tmp_path / "Zemax_reference_output" / "own_fields"
    folder.mkdir(parents=True)
    surfaces = [{"type": "Standard"}, {"type": "Black Box Lens"}, {"type": "Standard"}]
    (folder / "system.json").write_text(json.dumps({"surfaces": surfaces}), encoding="utf-8")
    assert not psf_caption.has_ideal_lens(tmp_path)

    surfaces[1]["type"] = "Paraxial"
    (folder / "system.json").write_text(json.dumps({"surfaces": surfaces}), encoding="utf-8")
    assert psf_caption.has_ideal_lens(tmp_path)
