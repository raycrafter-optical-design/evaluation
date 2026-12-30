"""RayCrafter's polarised light against Zemax's, along the central ray (raycrafter #623).

Zemax's side is ``polarisation/polarisation_run.json``, written by ``from_zemax/zemax_polarisation.py``;
RayCrafter's is worked out again from the project. Run on any machine once Zemax has been run::

    uv run python -m evaluation_tools.from_raycrafter.polarisation_check

**The axes.** RayCrafter gives angles from x towards y of the unfolded path. In space these axes are
mirrored at every fold: ``(I - 2 n n^T)``, n the mirror's normal, which is taken here from where
RayCrafter has the light in space before and behind it. Zemax's field is turned into global axes by
the surface's rotation matrix, if the ray's direction shows that it is in the surface's own.

**The phase.** Zemax's fields go as cos(w t - k z) and RayCrafter's as cos(k z - w t), so Zemax's are
conjugated. The Jones Matrix surface was written in Zemax's sign, so the hand of circular light tests
the arithmetic and the axes, not whether the two programs mean the same by "right-handed".

**The light left** is Zemax's intensity with the change over that without it: the glass cancels.

Judged, by ``LIMITS``: the light left, the angle (not of circular light) and the ellipse's axis ratio.
Not judged, only shown:

- mirrors without a coating, which Zemax takes as aluminium and RayCrafter as perfect;
- ``polarisation_tilted_plate`` against RayCrafter, which takes the plate to pass s and p alike.
  Zemax is judged there against Fresnel's formulas instead: that it does what the check supposes.
"""

from __future__ import annotations

import math
import sys
from pathlib import Path
from typing import Any, NamedTuple

import numpy as np
from raycrafter import Bench
from raycrafter.core.glass_path import refractive_index

from evaluation_tools.designs import load_json
from evaluation_tools.from_raycrafter.export_record import zemax_output_is_stale
from evaluation_tools.from_raycrafter.polarisation_designs import (
    DESIGNS,
    FROM_RAYCRAFTER,
    WAVELENGTH_NM,
)
from evaluation_tools.from_zemax.zemax_polarisation import COLUMNS

RESULT = Path("Zemax_reference_output") / "polarisation" / "polarisation_run.json"
TILTED = "polarisation_tilted_plate"
TILT_DEG = 45.0
LIMITS = {"share": 0.001, "angle_deg": 0.1, "axis_ratio": 0.001}
DIRECTION_TOLERANCE = 1e-6  # of the ray's direction cosines, and of the field along the ray
FIRST_RUN_NAMES = (
    *("error", "exr", "exi", "eyr", "eyi", "ezr", "ezi", "intensity"),
    *("x", "y", "z", "l", "m", "n"),
)
CIRCULAR = 0.99  # an ellipse rounder than this has no angle to compare


class State(NamedTuple):
    """The light at one place: its share of what was launched (None: not known), the angle of its
    long axis (degrees, 0 to 180), its short axis over its long one, and its hand."""

    share: float | None
    angle_deg: float
    axis_ratio: float
    hand: str


class Row(NamedTuple):
    """One comparison. ``judged`` is False where a difference is expected."""

    design: str
    what: str
    expected: State
    zemax: State
    judged: bool = True

    @property
    def differences(self) -> dict[str, float]:
        """The size of each difference that can be taken."""
        found = {"axis_ratio": abs(self.expected.axis_ratio - self.zemax.axis_ratio)}
        if self.expected.share is not None and self.zemax.share is not None:
            found["share"] = abs(self.expected.share - self.zemax.share)
        if self.expected.axis_ratio < CIRCULAR:
            apart = abs(self.expected.angle_deg - self.zemax.angle_deg) % 180.0
            found["angle_deg"] = min(apart, 180.0 - apart)
        return found

    @property
    def passed(self) -> bool:
        same_hand = self.expected.hand == self.zemax.hand
        return same_hand and all(value <= LIMITS[k] for k, value in self.differences.items())


def state_of(field: np.ndarray, share: float | None) -> State:
    """The state of a field (Ex, Ey) in RayCrafter's sign, in right-handed axes.

    From the Stokes parameters, not by RayCrafter's own ``describe``.
    """
    x, y = field
    total = abs(x) ** 2 + abs(y) ** 2
    s1, s2 = abs(x) ** 2 - abs(y) ** 2, 2 * (np.conj(x) * y).real
    s3 = 2 * (np.conj(x) * y).imag
    ratio = math.tan(0.5 * math.asin(min(1.0, abs(s3) / total)))
    hand = "" if ratio < LIMITS["axis_ratio"] else ("right" if s3 < 0 else "left")
    return State(share, math.degrees(0.5 * math.atan2(s2, s1)) % 180.0, ratio, hand)


def axes_behind_mirrors(bench: Bench, mirror_z_mm: list[float]) -> list[np.ndarray]:
    """RayCrafter's x, y and the light's direction in space (rows), at the start and behind each
    mirror. A mirror mirrors x and y; the direction is where the light goes."""

    def direction(z_mm: float) -> np.ndarray:
        ends = [np.array(bench.position_in_space(z)) for z in (z_mm + 1.0, z_mm + 2.0)]
        return ends[1] - ends[0]

    axes = [np.eye(3)]
    for z_mm in mirror_z_mm:
        before, behind = axes[-1][2], direction(z_mm)
        normal = (behind - before) / np.linalg.norm(behind - before)
        axes.append(axes[-1] @ (np.eye(3) - 2 * np.outer(normal, normal)))
        if not np.allclose(axes[-1][2], behind, atol=DIRECTION_TOLERANCE):
            raise ValueError("the light does not go where a mirror would send it")
    return axes


def zemax_field(row: dict[str, Any], axes: np.ndarray) -> np.ndarray:
    """Zemax's field along RayCrafter's x and y, in RayCrafter's sign.

    Raises
    ------
    ValueError
        If the ray does not go along the path in either set of axes, or its field is not across it.
    """
    raw = np.array([complex(row[f"e{axis}r"], row[f"e{axis}i"]) for axis in "xyz"])
    direction = np.array([row["l"], row["m"], row["n"]])
    rotation = np.array(row["rotation"]).reshape(3, 3)
    for turn in (rotation, np.eye(3)):  # the surface's own axes, then global ones
        # Behind an odd number of mirrors Zemax gives the direction with its sign turned over
        if abs(abs(turn @ direction @ axes[2]) - 1.0) < DIRECTION_TOLERANCE:
            field = turn @ raw
            if abs(field @ axes[2]) > DIRECTION_TOLERANCE * np.linalg.norm(field):
                raise ValueError("Zemax's field is not across the ray: its axes are not the ray's")
            return np.conj(axes[:2] @ field)
    raise ValueError(f"Zemax's ray goes along {direction}, not along the path")


def fresnel_tilted_plate(launch_deg: float) -> State:
    """What an uncoated N-BK7 plate turned about x does to linear light (s is along x); its share
    is not given."""
    index = float(np.ravel(refractive_index("N-BK7", WAVELENGTH_NM))[0])
    outside = math.radians(TILT_DEG)
    inside = math.asin(math.sin(outside) / index)
    cos_out, cos_in = math.cos(outside), math.cos(inside)
    s = (cos_out - index * cos_in) / (cos_out + index * cos_in)
    p = (index * cos_out - cos_in) / (index * cos_out + cos_in)
    launch = math.radians(launch_deg)
    # Both faces together pass 1 - r^2 of a field
    field = np.array([(1 - s**2) * math.cos(launch), (1 - p**2) * math.sin(launch)], complex)
    return state_of(field, None)


def raycrafter_states(bench: Bench, launch_deg: float) -> tuple[list[State], State]:
    """RayCrafter's state behind each part that changes the polarisation, and at the end."""
    bench.set_source_polarisation("linear", launch_deg)
    result = bench.polarisation()[0]

    def converted(state: Any, share: float) -> State:
        return State(share, state.angle_deg or 0.0, state.axis_ratio, state.hand)

    return (
        [converted(step.state, step.share) for step in result.steps],
        converted(result.final, result.share),
    )


def with_right_names(run: dict[str, Any]) -> dict[str, Any]:
    """The run with each number under its own name.

    The first run in Zemax (2026-12-30) wrote every number, but took the field to come before the
    ray's place and direction, where Zemax gives it after. Its file has no ``columns``.
    """
    if "columns" in run:
        return run

    def renamed(row: dict[str, Any]) -> dict[str, Any]:
        values = [row[name] for name in FIRST_RUN_NAMES]
        return {**row, **dict(zip(COLUMNS, values, strict=True))}

    systems = {name: [renamed(row) for row in rows] for name, rows in run["systems"].items()}
    return {**run, "systems": systems}


def compare_design(name: str, bench: Bench, run: dict[str, Any]) -> list[Row]:
    """Every row of one design."""
    systems, mirrors = run["systems"], run["plan"]["after_surfaces"]
    mirror_z_mm = [element.front_z_mm for element in bench.elements if "mirror" in element.kind]
    if len(mirrors) != len(mirror_z_mm):
        raise ValueError(f"{name}: {len(mirrors)} mirrors traced, {len(mirror_z_mm)} on the bench")
    axes = axes_behind_mirrors(bench, mirror_z_mm)
    plain = systems["as_exported"]
    rows = []
    for system in ("as_exported",) if name == TILTED else ("jones", "coated", "as_exported"):
        if system not in systems or (system == "as_exported" and "jones" in systems):
            continue
        for number, row in enumerate(systems[system]):
            place = number // len(run["plan"]["launches_deg"])
            at_image = row["surface"] == "image"
            steps, final = raycrafter_states(bench, row["launch_deg"])
            expected = final if at_image else steps[place]
            here = axes[-1] if at_image else axes[place + 1]
            share = None
            if system == "jones":
                share = row["intensity"] / plain[number]["intensity"]
            elif system == "coated":  # the lens's own loss is not known behind it: compared below
                share = row["intensity"] / (systems[system][0]["intensity"])
            found = state_of(zemax_field(row, here), share)
            what = f"{system}, light at {row['launch_deg']:g} deg, after {row['surface']}"
            if name == TILTED:
                rows.append(
                    Row(name, what + ", Fresnel", fresnel_tilted_plate(row["launch_deg"]), found)
                )
            rows.append(Row(name, what, expected, found, judged=system != "as_exported"))
    return rows


def as_text(state: State) -> str:
    """A state in one short line."""
    share = "      -  " if state.share is None else f"{100 * state.share:8.3f}%"
    return f"{share} {state.angle_deg:8.3f} deg  {state.axis_ratio:.4f} {state.hand:5}"


def main() -> int:
    """Print every row; return 1 if one judged fails or a design has not been run."""
    failed = False
    for name in DESIGNS:
        folder = FROM_RAYCRAFTER / name
        if not (folder / RESULT).exists():
            print(f"{name}: not yet run in Zemax")
            failed = True
            continue
        if zemax_output_is_stale(folder):
            print(f"{name}: the Zemax output is of another export")
            failed = True
            continue
        run = with_right_names(load_json(folder / RESULT))
        # The first run counted Zemax's own window as a step; nothing is compared with it
        steps = [step for step in run["failed"] if "Zemax's window" not in step]
        for step in steps:
            print(f"{name}: Zemax's step failed: {step}")
        failed = failed or bool(steps)
        bench = Bench(empty=True)
        bench.load_project(str(folder / f"{name}.raycrafter"))
        for row in compare_design(name, bench, run):
            verdict = ("PASS" if row.passed else "FAIL") if row.judged else "shown"
            failed = failed or verdict == "FAIL"
            print(f"{verdict:5} {name}: {row.what}")
            print(
                f"        expected {as_text(row.expected)}\n        Zemax    {as_text(row.zemax)}"
            )
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
