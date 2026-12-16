"""Thorlabs' 90 degree off-axis parabolic mirror files: what they hold, how Optiland reads them,
and RayCrafter's refusal of them.

The files are Thorlabs' own, as downloaded. Each is checked against the numbers Thorlabs
publishes (diameter, reflected focal length RFL, parent focal length), and a collimated beam
is traced through Optiland, with the ``SCBD`` decentre expanded as the evaluation loader does
(upstream issue 5), to the focus the geometry demands. Zemax's own trace is the real evidence
and is run by a person (the design's ``zemax_analyses.md``).
"""

import html
import json
import re
from pathlib import Path

import numpy as np
import pytest

from evaluation_tools.designs import REPO_ROOT
from evaluation_tools.from_zemax.compare_raycrafter import refusal_of_file_as_authored
from evaluation_tools.from_zemax.load_system import load, prepare_zmx
from evaluation_tools.from_zemax.optiland_fields import give_fields_set_for_zemax, settings_of
from evaluation_tools.pages import generic_page, zemax_run_page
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
def test_reading_the_file_expands_the_decentre_into_a_coordinate_break(part, tmp_path):
    prepared = prepare_zmx(oap_file(part), tmp_path).read_text(encoding="utf-8")

    assert not re.search(r"(?m)^\s+SCBD ", prepared)
    assert "tilt/decenter expanded from SCBD" in prepared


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
def test_optiland_is_given_the_1_degree_field_zemax_is_given(part, tmp_path):
    # The file has one field, at 0 deg; the design's settings give Zemax 0 and 1 deg
    # (own_fields.set_fields, add_missing_fields), and Optiland must trace the same (#196).
    lens = load(oap_file(part), tmp_path)
    assert [field.y for field in lens.fields.fields] == [0.0]

    assert give_fields_set_for_zemax(lens, settings_of(oap_folder(part)))
    assert [(field.x, field.y) for field in lens.fields.fields] == [(0.0, 0.0), (0.0, 1.0)]

    # Hy = 1 is now 1 deg: the focus moves off the on-axis point, and every ray gets through.
    def centroid_mm() -> np.ndarray:
        surfaces = lens.surfaces
        return np.array(
            [np.mean(np.asarray(axis[-1])) for axis in (surfaces.x, surfaces.y, surfaces.z)]
        )

    lens.trace(Hx=0, Hy=0, wavelength=0.55, num_rays=6, distribution="hexapolar")
    on_axis_mm = centroid_mm()
    lens.trace(Hx=0, Hy=1, wavelength=0.55, num_rays=6, distribution="hexapolar")
    assert np.all(np.asarray(lens.surfaces.intensity[-1]) > 0)
    # About RFL x tan(1 deg) on the image: 0.89 mm (MPD129) and 2.66 mm (MPD269)
    assert np.linalg.norm(centroid_mm() - on_axis_mm) > 0.5


@pytest.mark.parametrize("part", PARTS)
def test_optilands_results_were_made_with_the_1_degree_field(part):
    # Fails if give_fields_set_for_zemax is removed from analyze_zmx (#198); compare_optiland's
    # call is checked in test_compare_zemax.py, as no Zemax run exists here yet to compare.
    results_file = oap_folder(part) / "optiland_analysis" / "results.json"
    assert json.loads(results_file.read_text("utf-8"))["fields_deg"] == [0, 1]


REFUSAL = (
    "Could not load {part}-Zemax-ZMX.zmx: The curved mirror at surface 2 is tilted or decentred "
    "(SCBD); RayCrafter's curved mirrors are on the axis, at normal incidence."
)


@pytest.mark.parametrize("part", PARTS)
def test_raycrafter_refuses_the_file_and_the_refusal_is_recorded_without_a_zemax_run(part):
    # RayCrafter at the pinned commit; its curved mirrors are on the axis (raycrafter #376).
    assert refusal_of_file_as_authored(oap_folder(part)) == REFUSAL.format(part=part)
    recorded = json.loads(
        (oap_folder(part) / "raycrafter_analysis" / "zemax_comparison.json").read_text("utf-8")
    )
    assert recorded["import_refused"] == REFUSAL.format(part=part)


@pytest.mark.parametrize("part", PARTS)
def test_the_refusal_is_a_fail_row_first_on_the_page_and_counted_on_the_landing_page(part):
    folder = oap_folder(part)
    refused = zemax_run_page.refused_before_zemax(folder)
    assert refused["raycrafter_counts"]["fail"] == 1
    assert html.escape(REFUSAL.format(part=part).removesuffix(".")) in refused["html"]

    entry = generic_page.build_design(folder, write=False)
    assert entry["raycrafter_counts"] == refused["raycrafter_counts"]

    design = json.loads((folder / "design.json").read_text("utf-8"))
    box = generic_page.not_working_html(design, refused["failing"], zemax_run=False)
    assert "Not working on this page" in box and IMPORT_REFUSED in box
    assert "against our own Zemax run" not in box


def test_after_a_zemax_run_the_refusal_is_still_raycrafters_only_row():
    recorded = json.loads(
        (oap_folder("MPD129-G01") / "raycrafter_analysis" / "zemax_comparison.json").read_text(
            "utf-8"
        )
    )
    section, rows, spread = zemax_run_page.raycrafter_html(recorded, {})
    assert [(row["label"], row["result"]) for row in rows] == [(IMPORT_REFUSED, "fail")]
    assert "refuses the file as authored" in section and spread is None
