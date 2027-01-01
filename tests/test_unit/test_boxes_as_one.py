"""Two black boxes with the stop between them taken as one lens (the Avocado), with a stand-in for
Zemax that traces rays: each "box" is a thin lens and a length of air."""

from __future__ import annotations

import json
import math
import sys
from pathlib import Path
from types import SimpleNamespace

import numpy as np
import pytest

from evaluation_tools.blackbox.sampling_domain import sampling_request
from evaluation_tools.blackbox.surrogate_file import INTERPOLATION_FEWEST

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "evaluation_tools" / "blackbox"))

import boxes_as_one  # noqa: E402
import probe_blackbox as probing  # noqa: E402
import sample_blackbox as sampling  # noqa: E402

DESIGN = Path(__file__).resolve().parents[2] / "designs" / "blackbox" / "Avocado"
PLAN = {"boxes": [2, 4], "stop_surface": 3, "stop_semi_diameter_mm": 17.062}
STOP_MM = PLAN["stop_semi_diameter_mm"]
FRONT_FOCAL_MM, FRONT_LENGTH_MM = -34.0, 24.0
SPREAD = 1 - FRONT_LENGTH_MM / FRONT_FOCAL_MM  # how much wider a beam is at the stop


class StandInZemax:
    """As much of ``probe_blackbox.Probe`` as ``make_one`` and ``trace_samples`` use. While the stop
    is inside, rays are aimed at it; afterwards they start from surface 1."""

    def __init__(self, stop_aperture="None"):
        lengths = [math.inf, 0.0, FRONT_LENGTH_MM, 0.0, 76.0, 9.7, 0.17, 0.3, 0.0]
        self.focal_mm = {2: FRONT_FOCAL_MM, 4: 20.0}
        self.surfaces = [
            SimpleNamespace(
                TypeName="Black Box Lens" if number in self.focal_mm else "Standard",
                Comment="", Material="", Radius=math.inf, Thickness=length,
                SemiDiameter=STOP_MM if number == 3 else 20.0, IsStop=number == 3,
                ApertureData=SimpleNamespace(CurrentType=stop_aperture),
            )
            for number, length in enumerate(lengths)
        ]  # fmt: skip
        self.aperture = SimpleNamespace(
            ApertureType="FloatByStopSize", ApertureValue=STOP_MM, AFocalImageSpace=False
        )
        self.aiming = SimpleNamespace(RayAiming="Real")
        wave = SimpleNamespace(Wavelength=0.92, IsPrimary=True)
        field = SimpleNamespace(X=0.0, Y=4.0)
        editor = SimpleNamespace(
            NumberOfConfigurations=1,
            NumberOfOperands=0,
            SetCurrentConfiguration=lambda number: None,
        )
        self.oss = SimpleNamespace(
            LDE=SimpleNamespace(
                NumberOfSurfaces=len(lengths), GetSurfaceAt=lambda index: self.surfaces[index]
            ),
            MCE=editor,
            update_status=self.update,
            SystemData=SimpleNamespace(
                Aperture=self.aperture,
                RayAiming=self.aiming,
                Fields=SimpleNamespace(
                    NumberOfFields=1, GetField=lambda n: field, GetFieldType=lambda: "Angle"
                ),
                Wavelengths=SimpleNamespace(NumberOfWavelengths=1, GetWavelength=lambda n: wave),
            ),
        )
        kinds = SimpleNamespace(
            ZemaxApertureType=SimpleNamespace(EntrancePupilDiameter="EntrancePupilDiameter"),
            RayAimingMethod=SimpleNamespace(Off="Off"),
        )
        operands = SimpleNamespace(MultiConfigOperandType=SimpleNamespace(MOFF="MOFF"))
        editors = SimpleNamespace(MCE=operands)
        self.zos = SimpleNamespace(ZOSAPI=SimpleNamespace(SystemData=kinds, Editors=editors))

    def update(self):
        """A lens has one stop: setting surface 1's unsets the one inside."""
        self.surfaces[3].IsStop = not self.surfaces[1].IsStop
        return "Okay"

    def launched(self, ray):
        """Where a ray (hx, hy, px, py) crosses surface 1, and its slopes."""
        slope_x, slope_y = (math.tan(math.radians(4.0 * h)) for h in ray[:2])
        if self.surfaces[1].IsStop:
            radius = self.aperture.ApertureValue / 2
            return ray[2] * radius, ray[3] * radius, slope_x, slope_y
        x, y = (
            (p * STOP_MM - slope * FRONT_LENGTH_MM) / SPREAD
            for p, slope in zip(ray[2:], (slope_x, slope_y))
        )
        return x, y, slope_x, slope_y

    def trace(self, rays, to_surface, wave, from_surface=None):
        results = []
        for ray in rays:
            if from_surface is None:
                x, y, slope_x, slope_y = self.launched(ray)
            else:
                x, y, slope_x, slope_y = ray[0], ray[1], ray[3] / ray[5], ray[4] / ray[5]
            for index in range(2, to_surface + 1):
                along = self.surfaces[index - 1].Thickness
                x, y = x + along * slope_x, y + along * slope_y
                if index in self.focal_mm:
                    slope_x -= x / self.focal_mm[index]
                    slope_y -= y / self.focal_mm[index]
            n = 1 / math.sqrt(1 + slope_x**2 + slope_y**2)
            numbers = {"x": x, "y": y, "z": 0.0, "l": slope_x * n, "m": slope_y * n, "n": n}
            results.append(numbers | {"error": 0, "vignette": 0, "opd": 0.0})
        return results


def test_the_stop_goes_in_front_with_a_beam_that_fills_the_one_inside():
    zemax = StandInZemax()

    done = boxes_as_one.make_one(zemax, PLAN)

    assert [surface.IsStop for surface in zemax.surfaces[1:4]] == [True, False, False]
    assert zemax.aiming.RayAiming == "Off"
    assert done["beam_diameter_mm"] == pytest.approx(2 * STOP_MM / SPREAD)
    assert zemax.aperture.ApertureValue == done["beam_diameter_mm"]
    assert done["largest_difference"] < 1e-12
    assert probing.box_span(zemax, probing.read_surfaces(zemax)) == (2, 4)


def test_where_the_rays_cross_the_stop_inside_is_sampled():
    zemax = StandInZemax()
    boxes_as_one.make_one(zemax, PLAN)
    rays = np.array([[0.0, 0.0, 0.0, 1.0], [0.0, 0.0, 0.5, 0.0], [0.0, 1.0, 0.0, 1.0]])

    sampled = sampling.trace_samples(zemax, rays, 5, 1, stop_inside=3)

    assert sampled["stop_xy"][:2] == pytest.approx(np.array([[0.0, STOP_MM], [STOP_MM / 2, 0.0]]))
    assert sampled["stop_xy"][2, 1] > STOP_MM  # a beam at an angle overruns one side of it
    assert "stop_xy" not in sampling.trace_samples(zemax, rays, 5, 1)


def test_a_lens_that_no_longer_sends_the_same_rays_is_refused():
    zemax = StandInZemax()
    update = zemax.oss.update_status

    def change_and_update():
        zemax.focal_mm[4] = 20.001
        return update()

    zemax.oss.update_status = change_and_update
    with pytest.raises(RuntimeError, match="sends rays elsewhere"):
        boxes_as_one.make_one(zemax, PLAN)


@pytest.mark.parametrize(
    "change", [{"boxes": [2, 5]}, {"stop_surface": 1}, {"stop_semi_diameter_mm": 17.0}]
)
def test_another_file_is_refused(change):
    with pytest.raises(RuntimeError):
        boxes_as_one.make_one(StandInZemax(), PLAN | change)


def test_a_stop_that_would_still_cut_the_rays_is_refused():
    with pytest.raises(RuntimeError, match="has an aperture"):
        boxes_as_one.make_one(StandInZemax(stop_aperture="CircularAperture"), PLAN)


def test_two_boxes_are_one_lens_only_where_the_design_says_so():
    zemax = StandInZemax()
    with pytest.raises(RuntimeError, match="expected one black box"):
        probing.box_span(zemax, probing.read_surfaces(zemax))


def test_the_avocado_is_sampled_wide_and_in_two_bands():
    settings = json.loads((DESIGN / "zemax_analyses.json").read_text(encoding="utf-8"))
    request = sampling_request("Avocado")
    assert settings["boxes_as_one"] == PLAN
    assert request["field_at_least_deg"] == 14.0
    assert max(y for _, y in settings["wide_fields"]["fields"]) < request["field_at_least_deg"]
    assert sampling.band_names("Avocado") == ["infrared", "visible"]
    own_um = settings["own_fields"]["wavelengths_um"]
    for band in ("infrared", "visible"):
        wavelengths = sampling.range_wavelengths("Avocado", own_um, band)
        assert INTERPOLATION_FEWEST <= len(wavelengths) <= sampling.ZEMAX_MOST_WAVELENGTHS
    assert set(own_um) <= set(sampling.range_wavelengths("Avocado", own_um))
