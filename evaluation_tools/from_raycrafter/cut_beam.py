"""Compare RayCrafter with Zemax on a design whose beam is stopped down to a small part of itself.

Such a design tests RayCrafter where its ordinary ray pattern, spread over the whole beam, would
find only one ray getting through (raycrafter #129 and #193). The two programs' rays then cannot
be paired one by one: RayCrafter fits its pattern to the opening. Instead the same quantities are
measured from each program's own rays, and RayCrafter's solve (autofocus, or "Collimate" on a
gap) is run again and held against what Zemax's rays show on the exported file.

A design says it is one of these with a ``cut_beam`` entry in its ``zemax_analyses.json``:
``{"solve": "autofocus"}``, or ``{"solve": "collimate", "gap_after_element": 1,
"from_gap_mm": 190}`` for a design saved at the gap Collimate found.
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

import matplotlib.pyplot as plt
import numpy as np

from evaluation_tools.designs import load_json
from evaluation_tools.from_raycrafter.compare_zemax import (
    OUTPUT,
    Comparison,
    compare_prescription,
    directions_before_image,
    glass_indices,
    light_share,
    plain,
    rays_on_image,
)
from evaluation_tools.from_zemax import zemax_reference as zemax
from evaluation_tools.from_zemax.zemax_settings import FLOAT_BY_STOP
from evaluation_tools.plot_style import RAYCRAFTER_SPOT_MARKS, ZEMAX_SPOT_MARKS
from evaluation_tools.ray_diagram import ray_diagram
from evaluation_tools.raycrafter_label import branch_text
from evaluation_tools.versions import versions

SETTINGS_KEY = "cut_beam"


def ring_weights(px: np.ndarray, py: np.ndarray) -> np.ndarray:
    """The weight of each of Zemax's surviving rays: 1, but 1/2 on the outermost ring through.

    The rays of a hexapolar grid stand for equal areas, except those of the rim, which have area
    on one side of them only. Counting all alike makes a disc of 10 rings 5 % too wide (RMS);
    with the rim halved it is within 0.5 %.
    """
    radius = np.hypot(px, py)
    return np.where(radius > radius.max() - 1e-9, 0.5, 1.0)


def ray_statistics(rays: dict[str, np.ndarray], system: dict) -> dict[str, float]:
    """What Zemax's rays that get through say about the light behind the last surface.

    Parameters
    ----------
    rays : dict of numpy.ndarray
        The columns of one field's rays (``zemax_reference.rays_by``).
    system : dict
        Zemax's ``system.json``: the media either side of the image, for the rays' directions
        in front of it (``directions_before_image``).

    Returns
    -------
    dict
        ``rays_through``; at the image, ``rms_spot_mm`` (about the centroid) and
        ``radius_mm`` (the farthest ray from it); ``divergence_urad``, the RMS angle to the
        mean direction; and ``best_focus_offset_mm``, from the image to where the RMS spot of
        these straight rays is smallest (NaN if they are parallel).
    """
    through = rays["vignetteCode"] == 0
    if through.sum() < 3:
        raise ValueError(f"only {through.sum()} of Zemax's rays get through")
    kept = {name: values[through] for name, values in rays.items()}
    weights = ring_weights(kept["px"], kept["py"])

    def mean(values: np.ndarray) -> float:
        return float(np.average(values, weights=weights))

    x, y = rays_on_image(kept)
    x, y = x - mean(x), y - mean(y)
    directions = directions_before_image(kept, system)
    slope_x, slope_y = directions[:, 0] / directions[:, 2], directions[:, 1] / directions[:, 2]
    slope_x, slope_y = slope_x - mean(slope_x), slope_y - mean(slope_y)
    along = np.average(directions, axis=0, weights=weights)
    sines = np.linalg.norm(np.cross(directions, along / np.linalg.norm(along)), axis=1)
    spread = mean(slope_x**2 + slope_y**2)
    focus = -mean(x * slope_x + y * slope_y) / spread if spread > 1e-20 else float("nan")
    return {
        "rays_through": int(through.sum()),
        "rms_spot_mm": float(np.sqrt(mean(x**2 + y**2))),
        "radius_mm": float(np.hypot(x, y).max()),
        "divergence_urad": 1e6 * float(np.sqrt(mean(sines**2))),
        "best_focus_offset_mm": focus,
    }


class CutBeamComparison(Comparison):
    """One stopped-down design: RayCrafter's bench, Zemax's rays, and RayCrafter's solve."""

    def __init__(self, design_dir: Path, settings: dict[str, Any]) -> None:
        super().__init__(design_dir)
        self.settings = settings
        self.theirs = ray_statistics(self.rays[self.numbers[0]["field"]], self.system)

    def results(self) -> dict[str, Any]:
        """Every number, beside Zemax's."""
        project = load_json(self.design_dir / self.record["raycrafter"])
        number, spot = self.numbers[0], self.spots()[0]
        collimation = self.bench.collimation(0)
        drawn_x, drawn_y = spot.drawn_position_x, spot.drawn_position_y
        ours_radius = float(np.hypot(drawn_x - drawn_x.mean(), drawn_y - drawn_y.mean()).max())

        def pair(key: str, ours: float) -> dict[str, float | None]:
            return {"zemax": plain(self.theirs[key]), "raycrafter": plain(ours)}

        cut: dict[str, Any] = {
            "solve": self.settings["solve"],
            "zemax_rays_through": self.theirs["rays_through"],
            "zemax_rays_traced": len(self.rays[number["field"]]["px"]),
            "raycrafter_rays_through": spot.pattern_rays_through,
            "light_share": light_share(self.bench, 0, self.rays[number["field"]]),
            "radius_mm": pair("radius_mm", ours_radius),
            "divergence_urad": pair("divergence_urad", collimation.divergence_urad),
        }
        first_order: dict[str, Any] = {}
        if self.afocal:
            first_order["angular_magnification"] = {
                "zemax": number["entrance_pupil_diameter_mm"] / number["exit_pupil_diameter_mm"],
                "raycrafter": plain(collimation.angular_magnification),
            }
        else:
            cut["rms_spot_mm"] = pair("rms_spot_mm", spot.rms_radius)
            # Not the f-number: Zemax's is of the whole pupil, RayCrafter's of the light through.
            first_order["effective_focal_length_mm"] = {
                "zemax": number["effective_focal_length_mm"],
                "raycrafter": self.bench.summary().effective_focal_length_mm,
            }
        cut.update(self.solve(project))
        return {
            "versions": {**versions(), **self.run["versions"]},
            "raycrafter_branch": branch_text(versions()),
            "zemax_run": self.run["date"],
            "zemax_warnings": self.run["warnings"],
            "zemax_failed_steps": self.run["failed_steps"],
            "zmx_sha256": self.record["zmx_sha256"],
            "field_unit": self.unit,
            "afocal": self.afocal,
            "prescription": compare_prescription(project, self.system),
            "glasses": glass_indices(self.bench, project, self.system),
            "first_order": first_order,
            "fields": [{"field": self.field_values[0]}],
            SETTINGS_KEY: cut,
        }

    def entrance_pupil_diameter_mm(self) -> float:
        """Zemax's entrance pupil diameter: the size that a ray's pupil coordinate scales by.

        It is read from Zemax's own output, not from the design's ``aperture_value``, which is
        the entrance pupil diameter only when ``aperture_type`` says so (not for an object-space
        NA, say).
        """
        return float(self.numbers[0]["entrance_pupil_diameter_mm"])

    def entrance(self) -> dict[str, Any]:
        """The part of the entrance beam that gets through, and the f-numbers each program
        reports (raycrafter #4, #5).

        Zemax traces rings of rays, so it fixes the edge only to between its outermost ring
        through and the next one.
        """
        rays = self.rays[self.numbers[0]["field"]]
        radius = np.hypot(rays["px"], rays["py"])
        kept = rays["vignetteCode"] == 0
        beam_mm = self.entrance_pupil_diameter_mm()
        inner = float(radius[kept].max())
        beyond = radius[~kept & (radius > inner + 1e-9)]
        outer = float(beyond.min()) if beyond.size else inner
        summary = self.bench.summary()
        entrance: dict[str, Any] = {
            "beam_diameter_mm": beam_mm,
            "zemax_diameter_between_mm": [beam_mm * inner, beam_mm * outer],
            "raycrafter_diameter_mm": summary.transmitted_beam_diameter_mm,
            "f_numbers": {
                "raycrafter": summary.f_number,
                "zemax_image_space": self.numbers[0]["image_space_f_number"],
                "zemax_working": self.numbers[0]["working_f_number"],
            },
        }
        floating = self.folder.parent / FLOAT_BY_STOP / "fields.csv"
        if floating.exists():
            numbers = zemax.read_table(floating)[0]
            entrance["f_numbers"] |= {
                "zemax_image_space_float_by_stop": numbers["image_space_f_number"],
                "zemax_working_float_by_stop": numbers["working_f_number"],
            }
        return entrance

    def solve(self, project: dict) -> dict[str, Any]:
        """Run RayCrafter's solve again, on a bench of its own; nothing if there is none."""
        if self.settings["solve"] == "none":
            return {"entrance": self.entrance()}
        bench = type(self.bench)(empty=True)
        bench.load_project(self.design_dir / self.record["raycrafter"])
        if self.settings["solve"] == "autofocus":
            return {
                "best_focus_z_mm": {
                    "zemax": project["image_z_mm"] + self.theirs["best_focus_offset_mm"],
                    "raycrafter": bench.autofocus(),
                }
            }
        gap = self.settings["gap_after_element"]
        saved = bench.state()
        saved_gap = saved.elements[gap + 1].z - saved.elements[gap].back_z
        bench.set_gap(gap, self.settings["from_gap_mm"])
        found = bench.optimise_gap(gap, "collimate")
        # Zemax's side is the file itself, saved at the gap Collimate found: its rays must leave
        # collimated (``divergence_urad``) for that gap to be right.
        return {"collimating_gap_mm": {"zemax": saved_gap, "raycrafter": found.gap_after_mm}}

    def entrance_figure(self) -> Any:
        """The entrance pupil: Zemax's rays through and stopped, and RayCrafter's edge."""
        rays = self.rays[self.numbers[0]["field"]]
        half = self.entrance_pupil_diameter_mm() / 2
        kept = rays["vignetteCode"] == 0
        figure, axes = plt.subplots(figsize=(5, 4.5))
        for chosen, color, label in ((kept, "#0f766e", "through"), (~kept, "#c2410c", "stopped")):
            axes.plot(
                half * rays["px"][chosen],
                half * rays["py"][chosen],
                ".",
                color=color,
                ms=1,
                label=f"Zemax, {label}",
            )
        edge = self.bench.summary().transmitted_beam_diameter_mm / 2
        angle = np.linspace(0, 2 * np.pi, 400)
        axes.plot(
            edge * np.cos(angle), edge * np.sin(angle), color="#1a1a1a", label="RayCrafter's edge"
        )
        axes.set_xlabel("x at the entrance (mm)")
        axes.set_ylabel("y (mm)")
        axes.set_aspect("equal")
        axes.legend(fontsize=8, loc="upper right", markerscale=6)
        figure.tight_layout()
        return figure

    def figures(self) -> dict[str, str]:
        """RayCrafter's ray diagram, and both programs' rays on the image plane."""
        output = self.design_dir / OUTPUT
        (output / "figs").mkdir(parents=True, exist_ok=True)
        for old in (output / "figs").glob("*.png"):
            old.unlink()
        rays = self.rays[self.numbers[0]["field"]]
        through = rays["vignetteCode"] == 0
        x, y = rays_on_image({name: values[through] for name, values in rays.items()})
        spot = self.spots()[0]
        spots, axes = plt.subplots(figsize=(4.5, 4.5))
        axes.plot(1000 * x, 1000 * y, **ZEMAX_SPOT_MARKS, label="Zemax")
        axes.plot(
            1000 * spot.drawn_position_x,
            1000 * spot.drawn_position_y,
            **RAYCRAFTER_SPOT_MARKS,
            label="RayCrafter",
        )
        axes.set_xlabel("x (µm)")
        axes.set_ylabel("y (µm)")
        axes.set_aspect("equal", adjustable="datalim")
        axes.legend(fontsize=8, markerscale=2.5)
        spots.tight_layout()
        saved = {}
        figures = [("layout", ray_diagram(self.bench)), ("spots", spots)]
        if self.settings["solve"] == "none":
            figures.append(("stopped_rays", self.entrance_figure()))
        for name, figure in figures:
            figure.savefig(output / "figs" / f"{name}.png", dpi=130)
            plt.close(figure)
            saved[name] = f"figs/{name}.png"
        return saved


def cut_beam_settings(design_dir: Path) -> dict[str, Any] | None:
    """A design's ``cut_beam`` entry, or None if it is not a stopped-down design."""
    path = design_dir / "zemax_analyses.json"
    return json.loads(path.read_text(encoding="utf-8")).get(SETTINGS_KEY)
