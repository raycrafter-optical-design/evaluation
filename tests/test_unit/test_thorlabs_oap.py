"""Thorlabs' 90 degree off-axis parabolic mirror files: what they hold, and how Optiland reads them.

The files are Thorlabs' own, as downloaded. Each is checked against the numbers Thorlabs
publishes (diameter, reflected focal length RFL, parent focal length), and a collimated beam
is traced through Optiland, with the ``SCBD`` decentre expanded as the evaluation loader does
(upstream issue 5), to the focus the geometry demands. Zemax's own trace is the real evidence
and is run by a person (the design's ``zemax_analyses.md``).
"""

import re
from pathlib import Path

import numpy as np
import pytest

from evaluation_tools.designs import REPO_ROOT
from evaluation_tools.from_zemax.load_system import load, prepare_zmx

# Part, diameter, reflected focal length, parent focal length: Thorlabs' table, in mm.
PARTS = {
    "MPD129-G01": (25.4, 50.8, 25.4),
    "MPD269-G01": (50.8, 152.4, 76.2),
}


def oap_file(part: str) -> Path:
    """The committed Thorlabs file of one part."""
    folder = REPO_ROOT / "designs" / "from_zemax" / f"thorlabs_oap_{part}"
    return folder / f"{part}-Zemax-ZMX.zmx"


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
    _, reflected_mm, parent_mm = PARTS[part]
    lens = load(oap_file(part), tmp_path)
    surfaces = lens.surfaces

    lens.trace(Hx=0, Hy=0, wavelength=0.55, num_rays=6, distribution="hexapolar")
    focus_x_mm, focus_y_mm, focus_z_mm = (
        np.asarray(axis[-1]) for axis in (surfaces.x, surfaces.y, surfaces.z)
    )
    mirror_z_mm = float(surfaces.surfaces[2].geometry.cs.z)

    # Every ray lands on one point: a paraboloid is stigmatic for a collimated beam.
    assert np.ptp(focus_x_mm) < 1e-6 and np.ptp(focus_y_mm) < 1e-6 and np.ptp(focus_z_mm) < 1e-6
    # The point is the parent focal point: on the parent axis, one parent focal length in front
    # of the mirror's vertex, and the parent axis is one RFL below the beam.
    assert focus_y_mm[0] == pytest.approx(-reflected_mm, abs=1e-6)
    assert focus_z_mm[0] == pytest.approx(mirror_z_mm - parent_mm, abs=1e-6)
