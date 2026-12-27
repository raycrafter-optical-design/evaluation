"""Light that leaves a design made in Zemax parallel: scored against Zemax's afocal run, and a
Strehl ratio that Zemax has not given yet is shown as waiting, never dropped."""

import json
from pathlib import Path

import pytest
from raycrafter import Bench

from evaluation_tools.from_zemax.parallel_light import (
    AFOCAL_CONFIGURATIONS,
    NO_AFOCAL_RUN_THERE,
    NO_HUYGENS_PSF,
    compare_other_configurations,
    compare_parallel_light,
    leaves_parallel,
)
from evaluation_tools.note_length import long_blocks
from evaluation_tools.pages.parallel_light_rows import (
    RMS_LABEL,
    RMS_WAITS_LABEL,
    STREHL_WAITS_LABEL,
    parallel_light_rows,
)
from evaluation_tools.pages.rows import not_compared_html

DOUBLE_PASS = Path(__file__).resolve().parents[2] / "designs/from_zemax/double_pass_relay_1300nm"


def entry(**strehl) -> dict:
    return {
        "field": 0.0,
        "rms_wavefront_waves": {"raycrafter": 0.0872, "zemax": 0.0872},
        "strehl": {"raycrafter": 0.734, **strehl},
        "strehl_refocused": 0.969,
        "airy_radius_urad": 444.2,
    }


def rows_of(*entries: dict) -> dict[str, dict]:
    found = parallel_light_rows({"field_unit": "deg", "parallel_light": list(entries)})
    return {row["label"]: row for row in found}


def test_a_strehl_ratio_zemax_has_not_given_waits_with_no_verdict():
    rows = rows_of(entry(waits=NO_HUYGENS_PSF))

    assert rows[RMS_LABEL]["result"] == "match"
    waiting = rows[STREHL_WAITS_LABEL]
    assert waiting["result"] is None
    assert NO_HUYGENS_PSF in waiting["note"] and "0.734 at 0 deg" in waiting["note"]
    assert not long_blocks(not_compared_html([waiting]))


@pytest.mark.parametrize(("zemax", "result"), [(0.734, "match"), (0.5, "fail")])
def test_a_strehl_ratio_zemax_gives_is_scored(zemax, result):
    rows = rows_of(entry(zemax=zemax))

    assert STREHL_WAITS_LABEL not in rows
    assert rows["Strehl ratio, every field"]["result"] == result


def test_a_configuration_zemax_was_not_run_in_waits_under_its_own_name():
    other = entry(waits=NO_AFOCAL_RUN_THERE) | {"configuration": 1}
    other["rms_wavefront_waves"] = {"raycrafter": 0.103, "waits": NO_AFOCAL_RUN_THERE}
    rows = rows_of(entry(waits=NO_HUYGENS_PSF), other)

    assert rows[RMS_LABEL]["result"] == "match"  # of the saved configuration alone
    assert rows[RMS_WAITS_LABEL]["result"] is None
    assert "0.103 at 0 deg in configuration 1" in rows[RMS_WAITS_LABEL]["note"]
    assert "0.734 at 0 deg in configuration 1" in rows[STREHL_WAITS_LABEL]["note"]
    assert not long_blocks(not_compared_html([rows[STREHL_WAITS_LABEL]]))


def test_light_with_an_image_has_no_such_rows():
    assert parallel_light_rows({"field_unit": "deg", "fields": []}) == []


def test_the_double_pass_relay_is_compared_with_zemaxs_afocal_run():
    settings = json.loads((DOUBLE_PASS / "zemax_analyses.json").read_text(encoding="utf-8"))
    bench = Bench.from_zmx(DOUBLE_PASS / settings["zmx"], configuration=2)

    assert leaves_parallel(bench, 0)
    (found,) = compare_parallel_light(bench, [0], [0.0], "deg", DOUBLE_PASS)

    rms = found["rms_wavefront_waves"]
    assert rms["raycrafter"] == pytest.approx(rms["zemax"], abs=1e-6)
    assert "huygens_psf" not in settings["sampling"]["skip"]  # the next run makes the PSF
    assert found["strehl"]["raycrafter"] == pytest.approx(0.734, abs=5e-4)


def test_the_other_configuration_is_compared_once_zemax_has_run_it(tmp_path):
    zmx = DOUBLE_PASS / "back prop start.zmx"
    (waiting,) = compare_other_configurations(zmx, [0.0], "deg", tmp_path)
    assert waiting["configuration"] == 1
    assert waiting["rms_wavefront_waves"]["waits"] == NO_AFOCAL_RUN_THERE
    assert waiting["strehl"]["raycrafter"] == pytest.approx(0.647, abs=5e-4)  # as predicted
    assert waiting["rms_wavefront_waves"]["raycrafter"] == pytest.approx(0.103, abs=5e-4)

    # A made-up run, in the layout make_zemax_reference.py writes
    run = tmp_path / "Zemax_reference_output" / AFOCAL_CONFIGURATIONS
    details = run / "configuration_1" / "field_+0_deg"
    details.mkdir(parents=True)
    (run / "configurations.csv").write_text(
        "configuration,field,field_y_deg,rms_wavefront_centroid_waves\n1,1,0,0.5\n2,1,0,0.6\n"
    )
    (run / "rays_at_image.csv").write_text(
        "configuration,field,vignetteCode\n1,1,0\n1,1,0\n2,1,7\n"
    )
    (found,) = compare_other_configurations(zmx, [0.0], "deg", tmp_path)
    assert found["rms_wavefront_waves"]["zemax"] == 0.5
    assert found["strehl"]["waits"] == NO_HUYGENS_PSF
    rows = parallel_light_rows({"field_unit": "deg", "parallel_light": [found]})
    assert rows[0]["label"] == RMS_LABEL and rows[0]["result"] == "fail"
