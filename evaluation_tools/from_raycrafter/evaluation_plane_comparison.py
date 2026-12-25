"""RayCrafter evaluated at a plane inside the design, against Zemax evaluated there (raycrafter
#245, stage 5).

A design's ``zemax_analyses.json`` has an ``evaluation_plane`` entry (``from_zemax/
zemax_evaluation_plane.py`` says what it holds and what Zemax does). RayCrafter's own analyses
at that plane are ``Bench`` with ``bench.evaluation_plane = z``; here they are compared with
Zemax's, in two ways, each a system of the Zemax run:

``truncated`` (``as_exported_evaluation_plane``)
    Zemax's image surface moved to the plane: every surface between deleted. Possible where
    the stop is in front of the plane. Everything the image-plane comparison does is done, with
    ``Comparison`` itself.
``whole_design`` (``as_exported_evaluation_plane_whole_design``)
    The whole system with a dummy surface at the plane, and the analyses taken there where the
    ZOS-API lets them (the Wavefront Map, FFT MTF and FFT PSF have a ``Surface`` setting; the
    spot comes from the rays traced to the surface). The stop behind the plane still sets the
    pupil, which is the point of it: the case RayCrafter aims by the whole design.

Until Zemax has been run with the plane's settings each system says "no Zemax run yet".
"""

from __future__ import annotations

from pathlib import Path
from typing import Any

import numpy as np
from raycrafter.core import analysis
from raycrafter.core.evaluation_plane import cut_off, evaluation_z

from evaluation_tools.designs import load_json
from evaluation_tools.from_raycrafter.blocked_rays import through
from evaluation_tools.from_raycrafter.compare_zemax import Comparison, declined
from evaluation_tools.from_raycrafter.spot_convergence import rms_spot_at_pupil_points
from evaluation_tools.from_raycrafter.strehl_evidence import strehl_bound_of
from evaluation_tools.from_raycrafter.wavefront_map_nodes import stopped_field_wavefront
from evaluation_tools.from_zemax import zemax_reference as zemax
from evaluation_tools.from_zemax.compare_optiland import area_weighted_rms, hexapolar_weights
from evaluation_tools.from_zemax.zemax_settings import (
    EVALUATION_PLANE,
    EVALUATION_PLANE_WHOLE,
    SETTINGS_FILE,
)

NO_RUN = "no Zemax run yet"
SYSTEMS = {"truncated": EVALUATION_PLANE, "whole_design": EVALUATION_PLANE_WHOLE}


def plane_plan(design_dir: Path) -> dict[str, Any] | None:
    """The design's ``evaluation_plane`` settings; None if it has none."""
    return load_json(design_dir / SETTINGS_FILE).get("evaluation_plane")


class PlaneComparison(Comparison):
    """RayCrafter at the plane against Zemax's image moved there (the ``truncated`` system).

    Parameters
    ----------
    design_dir : pathlib.Path
        The design.
    system : str
        The Zemax system's folder.
    plan : dict
        The design's ``evaluation_plane`` settings.
    """

    def __init__(self, design_dir: Path, system: str, plan: dict[str, Any]) -> None:
        super().__init__(design_dir, system, plan["z_mm"])
        self.plan = plan
        self._spots: list[Any] | None = None

    def spots(self) -> list[Any]:
        """RayCrafter's spots at the plane, worked out once."""
        if self._spots is None:
            self._spots = super().spots()
        return self._spots

    def chief_ray_mm(self, index: int) -> tuple[float, float]:
        """The pupil's centre ray at the plane: ``Bench.summary`` stays on the whole design, and
        a spot diagram's first ray is the chief ray (the hexapolar pattern starts at the centre)."""
        spot = self.spots()[index]
        return float(spot.position_x[0]), float(spot.position_y[0])

    def results(self) -> dict[str, Any]:
        """The numbers of this system, in the layout of ``Comparison.results`` where they are the
        same, so that the same rows can be made of them."""
        result: dict[str, Any] = {
            "system": self.system_name,
            "z_mm": self.plan["z_mm"],
            "zemax_run": self.run["date"],
            "zemax_warnings": [
                text for text in self.run["warnings"] if text.startswith(self.system_name)
            ],
            "field_unit": self.unit,
            "afocal": self.afocal,
            "prescription": {"surfaces": [{"type": s["type"]} for s in self.system["surfaces"]]},
            "fields": self.field_results(),
        }
        if self.swept:
            result["scan"] = self.field_scan()
        if self.scan:
            result["distortion"] = self.distortion()
        if self.swept and not self.afocal:
            result["field_curvature"] = self.field_curvature()
        return result


class WholeDesignComparison(PlaneComparison):
    """RayCrafter at the plane against Zemax's whole system analysed at a dummy surface there.

    Zemax gave no operands, fans or Huygens analyses here (they have no ``Surface`` setting), so
    its numbers are worked out from the rays it traced to the surface and from the three
    analyses it could take there.
    """

    has_fans = False

    def read_numbers(self) -> list[dict[str, Any]]:
        """One row for each field, from the rays traced to the plane (there is no
        ``fields.csv``): the chief ray, and the RMS spot of the rays that get through."""
        rays = zemax.rays_by(self.folder / "rays_at_image.csv", "field")
        unit = "deg" if self.system["field_type"] == "Angle" else "mm"
        labels = {row["field"]: row for row in zemax.read_table(self.folder / "rays_at_image.csv")}
        rows = []
        for number, traced in rays.items():
            kept = through(traced)
            rows.append(
                {
                    "field": number,
                    f"field_y_{unit}": labels[number][f"field_y_{unit}"],
                    "chief_y_mm": float(traced["Y"][0]),
                    "rms_spot_centroid_mm": area_weighted_rms(traced, kept),
                    "rms_wavefront_centroid_waves": None,
                    "exit_pupil_position_mm": None,
                }
            )
        return rows

    def slopes(self, traced: dict[str, np.ndarray]) -> tuple[np.ndarray, np.ndarray]:
        """dx/dz and dy/dz of the rays: the dummy surface is in air on both sides, so the
        direction cosines after it are those arriving."""
        return traced["L"] / traced["N"], traced["M"] / traced["N"]

    def one_field(self, index: int) -> dict[str, Any]:
        """As ``Comparison.one_field``, with the wavefront from Zemax's Wavefront Map and the
        Strehl ratio from its FFT PSF, the two numbers it gives at the plane.

        Zemax's RMS spot here is a sum over its 331 traced rays, which is up to about 1 % from a
        fine one (0.75 % at 0.25 deg on evaluation_plane_stop_behind). RayCrafter's is summed the
        same way, of its rays launched at Zemax's pupil points with the same weights, so that
        only the rays can differ; its own spot's RMS is kept beside it.
        """
        entry = super().one_field(index)
        entry.pop("rms_wavefront_waves", None)
        traced = self.rays[self.numbers[index]["field"]]
        same_rays = rms_spot_at_pupil_points(
            self.bench,
            index,
            traced["px"],
            traced["py"],
            hexapolar_weights(traced["px"], traced["py"]),
            through(traced),
        )
        if "rms_spot_mm" in entry and same_rays["rms_mm"] is not None:
            entry["rms_spot_mm"] |= {
                "raycrafter": same_rays["rms_mm"],
                "raycrafter_own_spot": entry["rms_spot_mm"]["raycrafter"],
            }
        lit_bench, lit_index = self.diffraction_field(index)
        psf = lit_bench.psf(lit_index)
        path = self.details(index) / "wavefront_map_grid.csv"
        if path.exists() and np.isfinite(psf.rms_wavefront_waves):
            entry["rms_wavefront_waves_through"] = stopped_field_wavefront(
                lit_bench, lit_index, path
            ) | {"raycrafter_reported": psf.rms_wavefront_waves}
        return entry

    def strehl(self, index: int, psf: Any) -> dict[str, Any]:
        """Strehl ratio against the peak of Zemax's FFT PSF at the plane."""
        path = self.details(index) / "fft_psf_grid.csv"
        if not path.exists():
            return {"not_run": "Zemax was not asked for an FFT PSF"}
        peak = zemax.fft_psf_peak(path)
        bound = strehl_bound_of(getattr(psf, "strehl_bound", np.nan))
        if bound is not None:  # too aberrated: only a bound (raycrafter #551)
            return {"zemax": peak, "raycrafter_bound": bound}
        if not np.isfinite(psf.strehl):
            return declined("RayCrafter gives no Strehl ratio here") | {"zemax": peak}
        return {"zemax": peak, "raycrafter": float(psf.strehl)}

    def results(self) -> dict[str, Any]:
        """As ``PlaneComparison.results``, with what the stop behind the plane does."""
        result = super().results()
        if not self.plan.get("truncated"):
            result["naive_cut"] = self.naive_cut()
        return result

    def naive_cut(self) -> dict[str, Any]:
        """RayCrafter's spot at the plane aimed by the whole design, and the same design cut off
        and aimed on its own, as a naive cut would (the first aperture left would be the stop):
        the two differ if the stop behind the plane is honoured."""
        state = self.bench.state()
        z_mm = evaluation_z(state)
        naive = cut_off(state, z_mm)
        naive.whole_design = None
        return {
            "rms_spot_mm": [spot.rms_radius for spot in self.spots()],
            "rms_spot_naive_cut_mm": [spot.rms_radius for spot in analysis.trace_fast(naive).spots],
        }


def compare_evaluation_plane(design_dir: Path) -> dict[str, Any] | None:
    """Every system of the design's evaluation plane, compared; None if it has none.

    A system Zemax has not been run on is ``{"not_run": "no Zemax run yet"}``.
    """
    plan = plane_plan(design_dir)
    if plan is None:
        return None
    result: dict[str, Any] = {"plan": plan}
    for kind, system in SYSTEMS.items():
        if not plan.get(kind):
            continue
        if not (zemax.reference_folder(design_dir) / system / "system.json").exists():
            result[kind] = {"not_run": NO_RUN}
            continue
        comparison_class = WholeDesignComparison if kind == "whole_design" else PlaneComparison
        result[kind] = comparison_class(design_dir, system, plan).results()
    both = zemax_systems_against_each_other(design_dir)
    if both:
        result["zemax_systems_against_each_other"] = both
    return result


def zemax_systems_against_each_other(design_dir: Path) -> list[dict[str, Any]]:
    """Zemax's Wavefront Map RMS at each field in the two systems, where both were run.

    The image moved to the plane has the reference sphere Zemax uses at an image; the whole
    system has whatever it uses at a surface that is not the image. A reference sphere centred
    elsewhere (or a plane) shows as a difference here, whatever RayCrafter gives.
    """
    folder = zemax.reference_folder(design_dir)
    truncated, whole = folder / EVALUATION_PLANE, folder / EVALUATION_PLANE_WHOLE
    found = []
    for field in sorted(path.name for path in truncated.glob("field_*") if path.is_dir()):
        paths = [each / field / "wavefront_map_grid.csv" for each in (truncated, whole)]
        if all(path.exists() for path in paths):
            found.append(
                {
                    "field": field,
                    "truncated": zemax.wavefront_map_rms_waves(paths[0]),
                    "whole_design": zemax.wavefront_map_rms_waves(paths[1]),
                }
            )
    return found
