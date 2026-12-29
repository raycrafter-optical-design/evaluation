"""Whether two LSM54-850 scan lenses back to back relay a scanned beam as well as RayCrafter's lens
search says (raycrafter #608), worked out from Zemax's own rays.

The search tells its user the Strehl ratio behind an ideal lens at the second mirror, with ONE focus for
all angles. Zemax was not asked for that: it gives each angle's wavefront as the light leaves, from a
plane. Its rays (``rays_at_image.csv``) have all that is needed: where each meets the second mirror's
place, and its phase. An ideal lens there with its (flat) image plane moved takes out the curvature of
light from a plane 1 / V in front of it, V the same for every angle (dioptres). At an angle such light is
less curved than on the axis: its phase is ``V N s^2 / 2``, N the chief ray's cosine to the axis and s
the distance from that ray, square to it (not along the mirror's place).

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
PUPIL_GRID = '<a href="https://github.com/raycrafter-optical-design/evaluation/issues/287">evaluation #287</a>'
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
    phase from a plane (waves), the place from the chief ray's (mm), the chief ray's y (mm), and its
    direction cosines."""

    waves: np.ndarray
    x_mm: np.ndarray
    y_mm: np.ndarray
    chief_y_mm: float
    chief_direction: tuple[float, float, float]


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
    direction = tuple(float(rays[cosine][chief]) for cosine in ("L", "M", "N"))
    return LeavingLight(*(powers(px, py) @ fitted).T, float(y_mm[chief]), direction)


def refocused(light: LeavingLight, dioptres: float) -> np.ndarray:
    """The phase (waves) behind an ideal lens whose image plane is moved by this much (module
    docstring)."""
    across, up, along = light.chief_direction
    square_mm = light.x_mm**2 + light.y_mm**2 - (across * light.x_mm + up * light.y_mm) ** 2
    return light.waves + dioptres * along * square_mm / 2.0 / (WAVELENGTH_NM * 1e-3)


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

    def add(
        what: str, angle: float, predicted: float, name: str, limit: float | None, unit: str
    ) -> None:
        note = {} if limit else {"limit_note": "none was set"}
        entries.append(
            {
                "what": f"{what}, {angle:g}°",
                "unit": unit,
                "predicted": predicted,
                "zemax": found["by_angle_deg"][f"{angle:g}"][name],
                "limit": limit,
            }
            | note
        )

    for angle, (*_, one_focus) in PREDICTED.items():
        what = "Strehl ratio, one focus for all angles"
        add(what, angle, one_focus, "strehl_in_one_focus", None, "")
    for angle, (_, _, alone, _) in PREDICTED.items():
        what = "Strehl ratio, each angle in its own focus"
        add(what, angle, alone, "strehl_refocused_by_itself", None, "")
    for angle, (_, leaves, _, _) in PREDICTED.items():
        what = "Strehl ratio, as the light leaves"
        add(what, angle, leaves, "strehl_as_it_leaves", STREHL_LIMIT, "")
    for angle, (waves, *_) in PREDICTED.items():
        add("RMS wavefront", angle, waves, "rms_wavefront_waves", WAVES_LIMIT, "waves")
    for angle, chief_mm in PREDICTED_CHIEF_MM.items():
        what = "Middle of the beam on the second mirror"
        add(what, angle, chief_mm, "chief_ray_y_mm", None, "mm")
        # Its limit is 1e-6 mm, finer than the prediction's four decimals: the verdict table has it
        entries[-1]["limit_note"] = "in the table above"
    return entries


def main() -> None:
    """Write and print the numbers, and say whether the search's claim holds."""
    found = measured()
    by_angle = found["by_angle_deg"].values()
    lowest = min(each["strehl_in_one_focus"] for each in by_angle)
    moves_mm = max(abs(each["chief_ray_y_mm"]) for each in by_angle)
    holds = lowest >= CLAIMED_STREHL
    farthest = max(PREDICTED)
    psf = SYSTEM / f"field_{zemax.angle_label(farthest)}_deg" / "huygens_psf_grid.csv"
    printed = float(np.nanmax(zemax.grid(psf)))
    record = {
        "_what": "evaluation_tools/from_raycrafter/scan_lens_pair_check.py, from Zemax's rays",
        "predicted_by_raycrafter": "77055fa0627814aeb0c62c86f1bf3ceeb521e385",
        "note": (
            f"<b>Zemax {'confirms' if holds else 'does not confirm'} what RayCrafter's lens search "
            f"says of the light behind this pair</b>, at {WAVELENGTH_NM:g} nm with a {BEAM_MM:g} mm "
            f"beam. Behind an ideal lens, with one focus for the three angles, the Strehl ratio is "
            f"{lowest:.3f} or more (1 is perfect). The beam moves by {moves_mm:.3f} mm at most on the "
            f"second mirror, {100.0 * moves_mm / BEAM_MM:.1f} % of its width.</p>\n"
            f"  <p>The Strehl ratios are worked out from Zemax's rays. Its own PSF, as the light "
            f"leaves at {farthest:g}°, gives {printed:.3f}: it is less exact there "
            f"({PUPIL_GRID}). Not tested: other wavelengths, other beam widths, and errors in "
            f"building the pair."
        ),
        "from_zemaxs_rays": found,
        "numbers": compared(found),
    }
    path = FOLDER / CHECKED
    path.write_text(json.dumps(record, indent=1, ensure_ascii=False) + "\n", encoding="utf-8")
    print(json.dumps(record, indent=1, ensure_ascii=False))


if __name__ == "__main__":
    main()
