"""Thorlabs' 90 degree off-axis parabolic mirror files: what they hold, how Optiland reads them,
and RayCrafter's refusal of them.

The files are Thorlabs' own, as downloaded. Each is checked against the numbers Thorlabs
publishes (diameter, reflected focal length RFL, parent focal length), and a collimated beam
is traced through Optiland, with the ``SCBD`` decentre expanded as the evaluation loader does
(upstream issue 5), to the focus the geometry demands. Zemax's own trace is the real evidence
and is run by a person (the design's ``zemax_analyses.md``).
"""

import json
import re
from pathlib import Path

import numpy as np
import pytest

from evaluation_tools.designs import REPO_ROOT
from evaluation_tools.from_zemax.compare_raycrafter import refusal_of_file_as_authored
from evaluation_tools.from_zemax.load_system import load, prepare_zmx
from evaluation_tools.from_zemax.optiland_fields import give_fields_set_for_zemax, settings_of
from evaluation_tools.pages import zemax_run_page
from evaluation_tools.pages.zemax_run import IMPORT_REFUSED

# Part, diameter, reflected focal length, parent focal length: Thorlabs' table, in mm.
PARTS = {
    "MPD129-G01": (25.4, 50.8, 25.4),
    "MPD269-G01": (50.8, 152.4, 76.2),
}


def oap_folder(part: str) -> Path:
    """The design folder of one part."""
    return REPO_ROOT / "designs" / "from_zemax" / f"thorlabs_oap_{part}"


def oap_file(part: str) -> Path:
    """The committed Thorlabs file of one part."""
    return oap_folder(part) / f"{part}-Zemax-ZMX.zmx"


def file_text(part: str) -> str:
    """The file's text (Thorlabs saves it UTF-16)."""
    raw = oap_file(part).read_bytes()
    return raw.decode("utf-16") if raw[:2] in (b"\xff\xfe", b"\xfe\xff") else raw.decode()


def number_after(text: str, pattern: str) -> float:
    """The first number captured by ``pattern`` in ``text``."""
    return float(re.search(pattern, text).group(1))


@pytest.mark.parametrize("part", PARTS)
def test_the_file_holds_thorlabs_published_numbers(part):
    diameter_mm, reflected_mm, parent_mm = PARTS[part]
    text = file_text(part)

    radius_mm = 1 / number_after(text, r"(?m)^\s+CURV (-\S+)")
    assert radius_mm == pytest.approx(-2 * parent_mm, rel=1e-9)
    assert number_after(text, r"CONI (\S+)") == -1
    assert number_after(text, r"CLAP 0 (\S+)") == pytest.approx(diameter_mm / 2)
    # The aperture is offset by the RFL, and the surface decentred the other way, so a beam
    # on the axis meets the paraboloid one RFL from the parent axis.
    assert number_after(text, r"OBDC \S+ (\S+)") == pytest.approx(reflected_mm)
    assert number_after(text, r"SCBD 1 0 0 \S+ (\S+)") == pytest.approx(-reflected_mm)
    assert number_after(text, r"PARM 3 (\S+)") == -90


@pytest.mark.parametrize("part", PARTS)
def test_the_decentre_is_left_for_optiland_to_read(part, tmp_path):
    # Optiland 0.7.0 reads SCBD itself (evaluation#23): the next test checks where it puts it.
    prepared = prepare_zmx(oap_file(part), tmp_path).read_text(encoding="utf-8")

    assert re.search(r"(?m)^\s+SCBD 1 ", prepared)


# Optiland warns that its scalar first-order (paraxial) results treat a decentred surface as
# centred. Real rays, which this test uses, are exact. The paraxial numbers of an OAP are one
# of the things Zemax's run is to be compared on (see the design's zemax_analyses.md).
@pytest.mark.filterwarnings("ignore::optiland.paraxial_path.ParaxialDomainWarning")
@pytest.mark.parametrize("part", PARTS)
def test_optiland_focuses_a_collimated_beam_on_the_parent_focal_point(part, tmp_path):
    diameter_mm, reflected_mm, parent_mm = PARTS[part]
    lens = load(oap_file(part), tmp_path)
    surfaces = lens.surfaces
    mirror = surfaces.surfaces[2]

    # The aperture (CLAP, offset by OBDC) is read, one RFL off the parent axis where the beam is.
    assert mirror.aperture.r_max == pytest.approx(diameter_mm / 2)
    assert (mirror.aperture.offset_x, mirror.aperture.offset_y) == pytest.approx((0, reflected_mm))

    lens.trace(Hx=0, Hy=0, wavelength=0.55, num_rays=6, distribution="hexapolar")
    focus_x_mm, focus_y_mm, focus_z_mm = (
        np.asarray(axis[-1]) for axis in (surfaces.x, surfaces.y, surfaces.z)
    )
    mirror_z_mm = float(mirror.geometry.cs.z)

    # Every ray gets through the offset aperture (90 % of its diameter is filled). Without the
    # offset, the aperture would sit on the parent axis, one RFL from the beam, and stop them all.
    assert np.all(np.asarray(surfaces.intensity[-1]) > 0)

    # Every ray lands on one point: a paraboloid is stigmatic for a collimated beam.
    assert np.ptp(focus_x_mm) < 1e-6 and np.ptp(focus_y_mm) < 1e-6 and np.ptp(focus_z_mm) < 1e-6
    # The point is the parent focal point: on the parent axis, one parent focal length in front
    # of the mirror's vertex, and the parent axis is one RFL below the beam.
    assert focus_y_mm[0] == pytest.approx(-reflected_mm, abs=1e-6)
    assert focus_z_mm[0] == pytest.approx(mirror_z_mm - parent_mm, abs=1e-6)


@pytest.mark.filterwarnings("ignore::optiland.paraxial_path.ParaxialDomainWarning")
@pytest.mark.parametrize("part", PARTS)
def test_optiland_is_given_the_fields_zemax_is_given(part, tmp_path):
    # The file has one field, at 0 deg; the design's settings give Zemax 0 and two small fields
    # (own_fields.set_fields, add_missing_fields), and Optiland must trace the same (#196).
    lens = load(oap_file(part), tmp_path)
    assert [field.y for field in lens.fields.fields] == [0.0]

    settings = settings_of(oap_folder(part))
    assert give_fields_set_for_zemax(lens, settings)
    largest = settings["own_fields"]["fields_y"][-1]
    assert [(field.x, field.y) for field in lens.fields.fields] == [
        (0.0, value) for value in settings["own_fields"]["fields_y"]
    ]

    # Hy = 1 is now the largest field: the focus moves off the on-axis point by about
    # RFL x tan(field), and every ray gets through.
    def centroid_mm() -> np.ndarray:
        surfaces = lens.surfaces
        return np.array(
            [np.mean(np.asarray(axis[-1])) for axis in (surfaces.x, surfaces.y, surfaces.z)]
        )

    lens.trace(Hx=0, Hy=0, wavelength=0.55, num_rays=6, distribution="hexapolar")
    on_axis_mm = centroid_mm()
    lens.trace(Hx=0, Hy=1, wavelength=0.55, num_rays=6, distribution="hexapolar")
    assert np.all(np.asarray(lens.surfaces.intensity[-1]) > 0)
    reflected_focal_length_mm = PARTS[part][1]
    expected_mm = reflected_focal_length_mm * np.tan(np.radians(largest))  # 0.011, 0.024 mm
    assert np.linalg.norm(centroid_mm() - on_axis_mm) == pytest.approx(expected_mm, rel=0.05)


@pytest.mark.parametrize("part", PARTS)
def test_optilands_results_were_made_with_the_fields_of_zemaxs_run(part):
    # Fails if give_fields_set_for_zemax is removed from analyze_zmx (#198); compare_optiland's
    # call is checked in test_compare_zemax.py. The results are of the fields of the Zemax run
    # they are compared with (run.json): Zemax's run of 2026-12-23, at the new fields.
    results_file = oap_folder(part) / "optiland_analysis" / "results.json"
    run = json.loads((oap_folder(part) / "Zemax_reference_output" / "run.json").read_text("utf-8"))
    fields = json.loads(results_file.read_text("utf-8"))["fields_deg"]
    assert fields == run["settings"]["own_fields"]["fields_y"]
    assert len(fields) > 1


@pytest.mark.parametrize("part", PARTS)
def test_raycrafter_imports_the_file_and_its_rays_land_where_zemaxs_do(part):
    # Since raycrafter #376 RayCrafter imports the decentred mirror; the import refusal of the
    # earlier pin is gone, and the rows come from a comparison with our Zemax run.
    assert refusal_of_file_as_authored(oap_folder(part)) == ""
    recorded = json.loads(
        (oap_folder(part) / "raycrafter_analysis" / "zemax_comparison.json").read_text("utf-8")
    )
    assert "import_refused" not in recorded
    section, rows, spread, unscored = zemax_run_page.raycrafter_html(recorded, {})
    results = {row["label"]: row["result"] for row in rows}
    assert IMPORT_REFUSED not in results
    for label in (
        "Chief ray at the image, every field",
        "Rays at the image, ray by ray: position",
        "Rays at the image, ray by ray: slope",
    ):
        assert results[label] == "match"
