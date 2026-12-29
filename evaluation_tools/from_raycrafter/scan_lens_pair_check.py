"""Whether two LSM54-850 scan lenses back to back relay a scanned beam as well as RayCrafter's lens
search says (raycrafter #608), worked out from Zemax's own rays.

The search tells its user the Strehl ratio behind an ideal lens at the second mirror, with ONE focus for
all angles. Zemax was not asked for that: it gives each angle's wavefront as the light leaves, from a
plane. Its rays (``rays_at_image.csv``) have all that is needed: where each meets the second mirror's
place, and its phase. An ideal lens there with its image plane moved adds a phase of ``V r^2 / 2``, r
the distance from the chief ray in that plane and V the same for every angle (dioptres).

Zemax lists these rays 0.663 mm behind the image plane. With "Afocal Image Space" ticked its trace ends
on its exit pupil, which is there; ``compare_zemax.rays_on_image`` carries each ray back along its line.
``fields.csv``, traced to the image surface itself, has the same chief rays.

Run from the repository root (a few seconds)::

    uv run python -m evaluation_tools.from_raycrafter.scan_lens_pair_check

It writes ``raycrafter_analysis/predictions_check.json``, which the page shows
(``pages/predictions_section.py``).
"""

from __future__ import annotations

import json
from typing import Any, NamedTuple

import numpy as np
from scipy.optimize import minimize, minimize_scalar

from evaluation_tools.from_raycrafter.compare_zemax import rays_on_image
from evaluation_tools.from_raycrafter.scan_lens_pair_designs import (
    BEAM_MM,
    FROM_RAYCRAFTER,
    NAME,
    WAVELENGTH_NM,
)
from evaluation_tools.from_raycrafter.spot_convergence import pupil_quadrature
from evaluation_tools.from_zemax import zemax_reference as zemax

FOLDER = FROM_RAYCRAFTER / NAME
SYSTEM = FOLDER / "Zemax_reference_output" / "as_exported"
CHECKED = "raycrafter_analysis/predictions_check.json"
FIT_ORDER = 10  # of the polynomial through Zemax's 331 rays, which it meets to 1e-9 waves
FARTHEST_DIOPTRES = 0.3
STREHL_LIMIT = 0.01
WAVES_LIMIT = 0.001
CLAIMED_STREHL = 0.95  # with one focus, at every angle
# RayCrafter 77055fa0, written before the run (the design's ``zemax_analyses.md``), by angle: the RMS
# wavefront (waves), and the Strehl ratio as the light leaves, refocused by itself, and in one focus
PREDICTED = {
    0.0: (0.0006, 1.000, 1.000, 0.958),
    6.5: (0.0233, 0.979, 1.000, 0.996),
    13.0: (0.0637, 0.851, 0.984, 0.953),
}
PREDICTED_CHIEF_MM = {0.0: 0.0, 6.5: 0.0519, 13.0: -0.0388}  # y on the second mirror


class LeavingLight(NamedTuple):
    """One angle's light at the second mirror's place, at the points of ``pupil_quadrature``: the
    phase from a plane (waves), the place from the chief ray's (mm), and the chief ray's y (mm)."""

    waves: np.ndarray
    x_mm: np.ndarray
    y_mm: np.ndarray
    chief_y_mm: float


def powers(px: np.ndarray, py: np.ndarray) -> np.ndarray:
    """The products of powers of the pupil's coordinates up to ``FIT_ORDER``, a column each."""
    return np.column_stack(
        [
            px**across * py ** (order - across)
            for order in range(FIT_ORDER + 1)
            for across in range(order + 1)
        ]
    )


def leaving_light(rays: dict[str, np.ndarray]) -> LeavingLight:
    """A field's light, from Zemax's rays of it (``zemax_reference.rays_by``)."""
    x_mm, y_mm = rays_on_image(rays)
    chief = int(np.argmin(np.hypot(rays["px"], rays["py"])))
    values = np.column_stack([rays["opd"], x_mm - x_mm[chief], y_mm - y_mm[chief]])
    fitted = np.linalg.lstsq(powers(rays["px"], rays["py"]), values, rcond=None)[0]
    px, py, _ = pupil_quadrature()
    return LeavingLight(*(powers(px, py) @ fitted).T, float(y_mm[chief]))


def refocused(light: LeavingLight, dioptres: float) -> np.ndarray:
    """The phase (waves) with this much curvature added."""
    square_mm = light.x_mm**2 + light.y_mm**2
    return light.waves + dioptres * square_mm / 2.0 / (WAVELENGTH_NM * 1e-3)


def without_tilt(waves: np.ndarray) -> tuple[np.ndarray, float]:
    """The phase with its mean and tilt taken away, and the RMS of what is left."""
    px, py, weight = pupil_quadrature()
    share = np.sqrt(weight)[:, None]
    terms = np.column_stack([np.ones_like(px), px, py])
    fitted = np.linalg.lstsq(terms * share, waves * share[:, 0], rcond=None)[0]
    left = waves - terms @ fitted
    return left, float(np.sqrt(weight @ left**2))


def strehl(waves: np.ndarray) -> float:
    """The peak of the PSF of an evenly lit beam with this phase, 1 for a flat one."""
    px, py, weight = pupil_quadrature()
    left = without_tilt(waves)[0]

    def darkness(tilt: np.ndarray) -> float:
        """Minus the intensity in a direction (waves across the pupil's radius)."""
        return -(abs(weight @ np.exp(2j * np.pi * (left - tilt[0] * px - tilt[1] * py))) ** 2)

    corners = np.array([[0.0, 0.0], [0.05, 0.0], [0.0, 0.05]])
    options = {"xatol": 1e-6, "fatol": 1e-10, "initial_simplex": corners}
    return -float(minimize(darkness, np.zeros(2), method="Nelder-Mead", options=options).fun)


def best_focus(lights: list[LeavingLight]) -> float:
    """The curvature (dioptres) with which the worst of these angles has the highest Strehl ratio."""

    def worst(dioptres: float) -> float:
        return min(strehl(refocused(light, dioptres)) for light in lights)

    steps = np.linspace(-FARTHEST_DIOPTRES, FARTHEST_DIOPTRES, 61)
    start = max(steps, key=worst)
    step = steps[1] - steps[0]
    found = minimize_scalar(
        lambda dioptres: -worst(dioptres),
        bounds=(start - step, start + step),
        method="bounded",
        options={"xatol": 1e-6},
    )
    return float(found.x)


def measured() -> dict[str, Any]:
    """By angle, from Zemax's rays: RMS wavefront, Strehl ratios, and the chief ray's place; where
    Zemax lists the rays; and the curvatures (dioptres) that focus each angle by itself and all of them at once."""
    rays = zemax.rays_by(SYSTEM / "rays_at_image.csv", "field")
    angles = [row["field_y_deg"] for row in zemax.read_table(SYSTEM / "fields.csv")]
    lights = {angle: leaving_light(rays[number]) for number, angle in enumerate(angles, start=1)}
    together = best_focus(list(lights.values()))
    found = {}
    for angle, light in lights.items():
        alone = best_focus([light])
        found[f"{angle:g}"] = {
            "rms_wavefront_waves": without_tilt(light.waves)[1],
            "strehl_as_it_leaves": strehl(light.waves),
            "strehl_refocused_by_itself": strehl(refocused(light, alone)),
            "strehl_in_one_focus": strehl(refocused(light, together)),
            "focused_by_itself_dioptres": alone,
            "chief_ray_y_mm": light.chief_y_mm,
        }
    return {
        "rays_listed_behind_image_mm": float(rays[1]["Z"][0]),
        "one_focus_dioptres": together,
        "by_angle_deg": found,
    }


def compared(found: dict[str, Any]) -> list[dict[str, Any]]:
    """The predictions beside Zemax's numbers, as ``predictions_section`` shows them."""
    entries = []

    def add(what: str, angle: float, predicted: float, name: str, limit: float, unit: str) -> None:
        entries.append(
            {
                "what": f"{what}, {angle:g}°",
                "unit": unit,
                "predicted": predicted,
                "zemax": found["by_angle_deg"][f"{angle:g}"][name],
                "limit": limit,
            }
        )

    for angle, (*_, one_focus) in PREDICTED.items():
        what = "Strehl ratio, one focus for all angles"
        add(what, angle, one_focus, "strehl_in_one_focus", STREHL_LIMIT, "")
    for angle, (_, _, alone, _) in PREDICTED.items():
        what = "Strehl ratio, each angle in its own focus"
        add(what, angle, alone, "strehl_refocused_by_itself", STREHL_LIMIT, "")
    for angle, (_, leaves, _, _) in PREDICTED.items():
        what = "Strehl ratio, as the light leaves"
        add(what, angle, leaves, "strehl_as_it_leaves", STREHL_LIMIT, "")
    for angle, (waves, *_) in PREDICTED.items():
        add("RMS wavefront", angle, waves, "rms_wavefront_waves", WAVES_LIMIT, "waves")
    for angle, chief_mm in PREDICTED_CHIEF_MM.items():
        what = "Middle of the beam on the second mirror"
        add(what, angle, chief_mm, "chief_ray_y_mm", 1e-4, "mm")
    return entries


def main() -> None:
    """Write and print the numbers, and say whether the search's claim holds."""
    found = measured()
    by_angle = found["by_angle_deg"].values()
    lowest = min(each["strehl_in_one_focus"] for each in by_angle)
    moves_mm = max(abs(each["chief_ray_y_mm"]) for each in by_angle)
    holds = lowest >= CLAIMED_STREHL
    record = {
        "_what": "evaluation_tools/from_raycrafter/scan_lens_pair_check.py, from Zemax's rays",
        "predicted_by_raycrafter": "77055fa0627814aeb0c62c86f1bf3ceeb521e385",
        "note": (
            f"<b>What RayCrafter's lens search says of this pair is "
            f"{'confirmed' if holds else 'not confirmed'}.</b> Behind an ideal lens, with one focus "
            f"for the three angles, Zemax's own rays give a Strehl ratio of {lowest:.3f} or more. "
            f"The beam moves by {moves_mm:.3f} mm at most on the second mirror, "
            f"{100.0 * moves_mm / BEAM_MM:.1f} % of its width."
        ),
        "from_zemaxs_rays": found,
        "numbers": compared(found),
    }
    path = FOLDER / CHECKED
    path.write_text(json.dumps(record, indent=1, ensure_ascii=False) + "\n", encoding="utf-8")
    print(json.dumps(record, indent=1, ensure_ascii=False))


if __name__ == "__main__":
    main()
