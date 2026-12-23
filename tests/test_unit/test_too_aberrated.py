"""A field RayCrafter declines as too aberrated for diffraction is not comparable, not a Fail
(Rob, 2026-12-23; log.md). Any other refusal still fails the row (CLAUDE.md)."""

from __future__ import annotations

import numpy as np
import pytest

from evaluation_tools.from_zemax import zemax_reference
from evaluation_tools.pages import not_working_box, why_differ, zemax_run_raycrafter
from evaluation_tools.pages.diffraction_rows import is_too_aberrated, strehl_rows

STREHL_REASON = (
    "The aberrations are too large for a diffraction calculation: far below the diffraction "
    "limit. The spot diagram is the better guide"
)
MTF_REASON = "The aberrations at 550 nm are too large for a diffraction MTF: see the spot diagram"
OLD_STREHL_REASON = (
    "No Strehl ratio where the aberrations are too large for the calculation (far below the "
    "diffraction limit)"
)
OTHER_REASON = "No MTF where the image surface is tilted"


@pytest.mark.parametrize("reason", [STREHL_REASON, MTF_REASON, OLD_STREHL_REASON])
def test_raycrafters_too_aberrated_reasons_qualify(reason):
    assert is_too_aberrated(reason)


@pytest.mark.parametrize(
    "reason",
    [
        OTHER_REASON,
        "",
        "Not yet: an ideal lens",
        "The aberrations are large",  # not "too large for a diffraction" anything
        "The file is too large for a diffraction calculation",  # not the aberrations
        "The aberrations are too large for the grid of the wavefront map",
        "RayCrafter's PSF refuses a cut beam",
    ],
)
def test_any_other_refusal_does_not_qualify(reason):
    assert not is_too_aberrated(reason)


def test_raycrafters_own_reason_qualifies():
    # If RayCrafter rewords its reason, this fails rather than the rule silently lapsing
    wavefront = pytest.importorskip("raycrafter.core.wavefront")
    assert is_too_aberrated(wavefront.TOO_ABERRATED_PSF_REASON)


def mtf_fields(second):
    return [
        {"field_deg": 0.0, "mtf_worst_difference": {"tangential": 0.0117, "sagittal": 0.01}},
        {"field_deg": 1.0, "mtf_worst_difference": second},
    ]


def test_a_too_aberrated_mtf_field_is_left_out_and_named():
    # thorlabs_oap_MPD129-G01: 0.0117 on axis (under the fail limit), declined at 1 deg
    [mtf] = zemax_run_raycrafter.mtf_rows(
        mtf_fields({"none": MTF_REASON}),
        "mtf_worst_difference",
        "MTF plot",
        "",
        zemax_waves={"1 deg": 16.11},
    )

    assert mtf["result"] == "partial"  # scored on axis only: not a Fail
    assert mtf["difference"] == "0.0117 at 0 deg; not comparable at 1 deg"
    assert mtf["note"].startswith("Not comparable at 1 deg: 16.1 waves RMS (Zemax)")
    assert "raycrafter #551" in mtf["note"]
    assert mtf["not_comparable"] == ["1 deg"]


def test_another_mtf_refusal_still_fails():
    [mtf] = zemax_run_raycrafter.mtf_rows(
        mtf_fields({"none": OTHER_REASON}), "mtf_worst_difference", "MTF plot", ""
    )

    assert mtf["result"] == "fail"
    assert "not_comparable" not in mtf


def test_a_row_with_every_field_too_aberrated_has_no_verdict_and_is_never_a_match():
    fields = [{"field_deg": 1.0, "mtf_worst_difference": {"none": MTF_REASON}}]

    [mtf] = zemax_run_raycrafter.mtf_rows(fields, "mtf_worst_difference", "MTF plot", "")

    assert mtf["result"] is None  # listed with the rows not compared, not counted
    assert mtf["difference"] == "not comparable at 1 deg"


def test_a_too_aberrated_strehl_field_is_left_out_not_failed():
    fields = [{"zemax": 1.0, "raycrafter": 1.0}, {"zemax": 0.0, "declined": STREHL_REASON}]

    rows = strehl_rows(fields, ["0 deg", "1 deg"], "note", declined_fails=True)

    assert [row["result"] for row in rows] == ["match"]
    assert rows[0]["difference"].endswith(" at 0 deg; not comparable at 1 deg")
    assert rows[0]["not_comparable"] == ["1 deg"]


def test_another_strehl_refusal_still_fails_beside_a_too_aberrated_field():
    fields = [
        {"zemax": 1.0, "raycrafter": 1.0},
        {"zemax": 0.0, "declined": STREHL_REASON},
        {"zemax": 0.5, "declined": "RayCrafter's PSF refuses a cut beam"},
    ]

    rows = strehl_rows(fields, ["0 deg", "1 deg", "2 deg"], "note", declined_fails=True)

    assert [row["result"] for row in rows] == ["match", "fail"]
    assert "1 of 3 fields" in rows[1]["note"] and "cut beam" in rows[1]["note"]


def test_a_strehl_with_only_too_aberrated_fields_is_not_comparable():
    rows = strehl_rows(
        [{"zemax": 0.0, "declined": STREHL_REASON}], ["1 deg"], "note", declined_fails=True
    )

    assert [(row["result"], row["difference"]) for row in rows] == [
        (None, "not comparable at 1 deg")
    ]


def test_a_design_made_in_raycrafter_is_unchanged():
    # There a declined field was never a Fail (declined_fails False): no "not comparable" text
    fields = [{"zemax": 1.0, "raycrafter": 1.0}, {"zemax": 0.0, "declined": STREHL_REASON}]

    rows = strehl_rows(fields, ["0 deg", "1 deg"], "note")

    assert [row["result"] for row in rows] == ["match"]
    assert "not comparable" not in rows[0]["difference"]


def test_zemax_own_wavefront_is_read_from_its_zernike_listing(tmp_path):
    folder = tmp_path / "Zemax_reference_output" / "own_fields" / "field_+1_deg"
    folder.mkdir(parents=True)
    (folder / "zernike_standard.txt").write_text(
        "From integration of the rays:\nRMS (to centroid)            :\t   16.11145649 waves\n"
        "From integration of the fitted coefficients:\n"
        "RMS (to centroid)            :\t   16.13384609 waves\n",
        encoding="utf-8",
    )
    fields = mtf_fields({"none": MTF_REASON})

    found = zemax_run_raycrafter.zemax_wavefront_by_field(tmp_path, "own_fields", fields, "deg")

    assert found == {"1 deg": pytest.approx(16.11145649)}  # the rays', not the fit's
    assert zemax_reference.zernike_rms_waves(tmp_path / "missing.txt") is None


def test_the_landing_panel_says_which_rows_leave_a_field_out():
    entries = [
        {
            "kind": "from_zemax",
            "dir_name": "oap",
            "raycrafter_rows": [
                {"label": "MTF plot", "result": "partial", "not_comparable": ["1 deg"]},
                {"label": "Ray fan", "result": "match"},
            ],
        },
        {"kind": "from_raycrafter", "dir_name": "x", "raycrafter_rows": []},
    ]

    line = why_differ.not_comparable_line(entries, depth=0)

    assert "Not counted as Fails" in line and ">oap</a>" in line and "1 row " in line
    assert why_differ.not_comparable_line(entries[1:], depth=0) == ""


def test_a_not_comparable_entry_in_the_box_quotes_zemax(tmp_path):
    folder = tmp_path / "Zemax_reference_output" / "own_fields" / "field_+1_deg"
    folder.mkdir(parents=True)
    (folder / "zernike_standard.txt").write_text(
        "RMS (to centroid)            :\t   16.11145649 waves\n", encoding="utf-8"
    )
    (folder / "spot.txt").write_text("RMS Spot Radius   :\t  1.44804066E+02 µm\n", "utf-8")
    item = {
        "what": "Not comparable: Strehl ratio and MTF at 1 degree.",
        "cause": "Too aberrated (raycrafter #551).",
        "ref": "raycrafter #551",
        "zemax_field": "own_fields/field_+1_deg",
    }

    text = not_working_box.known_item_html(item, tmp_path)

    assert "RMS wavefront 16.1 waves" in text and "RMS spot 144.8 µm" in text


class FakeResult:
    """What ``geometric_mtf_and_strehl_bound`` reads of RayCrafter's MTF and PSF."""

    def __init__(self, **values):
        self.__dict__.update(values)


class FakeBench:
    """A RayCrafter whose geometric MTF falls linearly to 0 at 10 cycles/mm, with a Strehl
    bound (``None``: a RayCrafter before #551, whose PSF has no bound)."""

    def __init__(self, bound):
        self.bound = bound

    def mtf(self, index, geometric=False):
        frequency = np.linspace(0.0, 10.0, 11)
        values = 1.0 - frequency / 10.0
        return FakeResult(
            frequency=frequency,
            tangential=values,
            sagittal=values,
            geometric=geometric,
            unavailable_reason="",
        )

    def psf(self, index):
        if self.bound is None:
            return FakeResult(strehl=float("nan"))
        return FakeResult(strehl=0.0, strehl_bound=self.bound)


def write_curves(folder, offset):
    """A Zemax ``geometric_mtf_curves.csv``: the fake bench's line, raised by ``offset``."""
    lines = ["plot,description,curve,x_label,x,y"]
    for name in ("Tangential", "Sagittal"):
        for x in np.linspace(0.0, 30.0, 61):
            lines.append(
                f"0,Field: 1.0000 (deg),{name},Spatial Frequency,{x},{max(0.0, 1 - x / 10) + offset}"
            )
    (folder / "geometric_mtf_curves.csv").write_text("\n".join(lines) + "\n")


def test_raycrafters_geometric_mtf_is_scored_against_zemaxs_with_its_strehl_bound(tmp_path):
    # raycrafter #560: MPD129-G01 at 1 degree; the pass is within 0.03 at each frequency.
    from evaluation_tools.from_zemax.compare_raycrafter import geometric_mtf_and_strehl_bound

    assert geometric_mtf_and_strehl_bound(FakeBench(0.00056), 1, tmp_path) == {}  # no Zemax MTF
    write_curves(tmp_path, 0.02)
    found = geometric_mtf_and_strehl_bound(FakeBench(0.00056), 1, tmp_path)
    assert found["geometric_mtf_is_geometric"] is True
    assert found["geometric_mtf_worst_difference"] == pytest.approx(
        {"tangential": 0.02, "sagittal": 0.02}
    )
    assert found["strehl_about_zero"] == {"raycrafter": 0.0, "raycrafter_bound": 0.00056}
    assert "strehl_about_zero" not in geometric_mtf_and_strehl_bound(FakeBench(None), 1, tmp_path)


class BenchBefore551(FakeBench):
    """A RayCrafter before #551: its ``mtf`` takes no ``geometric`` argument."""

    def mtf(self, index):
        return super().mtf(index)


def test_a_raycrafter_without_a_geometric_mtf_is_left_uncompared(tmp_path):
    # The pin before #551 must not stop the design's whole comparison with a TypeError.
    from evaluation_tools.from_zemax.compare_raycrafter import geometric_mtf_and_strehl_bound

    write_curves(tmp_path, 0.0)
    found = geometric_mtf_and_strehl_bound(BenchBefore551(None), 1, tmp_path)
    assert set(found) == {"geometric_mtf_not_compared"}
