"""Light that leaves a design made in Zemax parallel: scored against Zemax's afocal run, and a
Strehl ratio that Zemax has not given yet is shown as waiting, never dropped."""

import json
from pathlib import Path

import pytest
from raycrafter import Bench

from evaluation_tools.from_zemax.parallel_light import (
    NO_HUYGENS_PSF,
    compare_parallel_light,
    leaves_parallel,
)
from evaluation_tools.note_length import long_blocks
from evaluation_tools.pages.parallel_light_rows import (
    RMS_LABEL,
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
