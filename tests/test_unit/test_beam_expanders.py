"""The 18 beam expanders (raycrafter #628): each has a design, and is sampled past its lenses' rims at
its coating's wavelengths. No Zemax."""

from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "evaluation_tools" / "blackbox"))

import sample_blackbox as sampling  # noqa: E402

from evaluation_tools.blackbox import beam_expanders  # noqa: E402
from evaluation_tools.blackbox.box_groups import lens_names  # noqa: E402
from evaluation_tools.blackbox.sampling_domain import sampling_request  # noqa: E402
from evaluation_tools.from_zemax.run_zemax_session import BOXES  # noqa: E402
from evaluation_tools.from_zemax.zemax_settings import REPO_ROOT  # noqa: E402

# Radius of the input and of the output lens (mm), from Thorlabs' Zemax files
RIMS_MM = {
    "GBE02": (6.35, 11.0),
    "GBE03": (6.35, 19.0),
    "GBE05": (6.35, 19.0),
    "GBE10": (4.0, 19.0),
    "GBE15": (4.0, 23.25),
    "GBE20": (4.0, 23.25),
}
AUTHORED_UM = {"A": [0.405, 0.543, 0.633], "B": [0.78, 0.98], "C": [1.064, 1.31, 1.55]}


@pytest.mark.parametrize("name", beam_expanders.EXPANDERS)
def test_each_is_sampled_past_the_rims_of_its_lenses_and_over_its_coating(name):
    folder = REPO_ROOT / "designs" / "blackbox" / name
    settings = json.loads((folder / "zemax_analyses.json").read_text(encoding="utf-8"))
    assert settings["zar"] == f"vendor/{name}-Zemax-ZAR.zar"
    assert settings["own_fields"]["configurations"] == len(AUTHORED_UM[name[-1]])
    assert json.loads((folder / "design.json").read_text(encoding="utf-8"))["name"] == name
    assert name in BOXES

    groups = zip(lens_names(name, settings), settings["box_groups"], RIMS_MM[name[:5]], strict=True)
    for lens, group, rim_mm in groups:
        asked = sampling_request(lens)
        sampled_mm = group["entrance_pupil_mm"] / 2 + asked["pupil_margin_mm"]
        assert rim_mm + 0.2 < sampled_mm < rim_mm + 1.0
        assert max(group["fields_deg"]) < asked["field_at_least_deg"]

        wavelengths = sampling.range_wavelengths(lens, AUTHORED_UM[name[-1]][:1])
        low, high, _count = beam_expanders.COATING_RANGES[name[-1]]
        assert wavelengths[0] == pytest.approx(low) and wavelengths[-1] == pytest.approx(high)
        assert set(beam_expanders.COATING_LASERS_UM[name[-1]]) <= set(wavelengths)


def test_the_samples_already_made_of_the_first_one_still_count():
    assert sampling_request("GBE02-B_input")["pupil_margin_mm"] == 2.35
    assert sampling_request("GBE02-B_input")["field_at_least_deg"] == 6.0
    assert sampling_request("GBE02-B_input")["rays_factor"] == 1.0
    output = sampling_request("GBE02-B_output")
    assert (output["pupil_margin_mm"], output["field_at_least_deg"]) == (3.5, 18.0)
    assert output["rays_factor"] == 2.0


def test_no_copy_of_a_vendors_lens_file_can_be_committed():
    path = "designs/blackbox/GBE05-A/Zemax_reference_output/own_fields_afocal/system.zmx"
    ignored = subprocess.run(["git", "check-ignore", "-q", path], cwd=REPO_ROOT, check=False)
    assert ignored.returncode == 0
