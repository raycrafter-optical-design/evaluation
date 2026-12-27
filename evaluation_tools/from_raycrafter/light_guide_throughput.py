"""The throughput of a light guide (a fibre end) onto a detector: RayCrafter against Zemax.

A light guide's light is even in the direction sine within its NA, which is not how Zemax spreads
the rays of an object point (across the pupil, even in tan(theta)); so Zemax has no number for the
share of the guide's light that reaches a detector, and nor does the exported file hold the
detector. Instead Zemax traces a ray set made from the definition of the source
(``light_guide_rays.py``) through the exported file (``from_zemax/zemax_light_guide.py``), and:

- **Zemax's throughput** is the share of the rays that Zemax traces with no error and no
  vignetting and that land within the detector's radius at the image surface (``x**2 + y**2 <=
  (D / 2)**2``). Its standard error is binomial, ``sqrt(p (1 - p) / n)``: the rays are quasi-random
  (Sobol), so the true sampling error is smaller, and this one is the cautious choice.
- **RayCrafter's throughput** is what its Light delivered gives: ``geometric``, the share of all the
  light the guide emits that lands on the detector (no glass or coating losses). What the first
  lens stops is already in it (raycrafter #540), so it is not multiplied by ``collected_of_all``.
  Its standard error is RayCrafter's own.
- **The same rays**: the ray set is also traced through RayCrafter's own optic, by the functions
  RayCrafter's Light delivered is made of (``raycrafter.core.collection``: some are private, so a
  change of RayCrafter's makes this fail loudly), and the share of rays whose fate (on the detector
  or not) differs between the two programs is counted.
- **The losses by place**, as shares of all the light the guide emits: at each lens (in Zemax
  split into vignetted, missed and totally internally reflected, by the surface the ray was first
  stopped at), at the image surface, and beside the detector.

A design says it is one of these with a ``light_guide_rays`` entry in its ``zemax_analyses.json``.
The verdicts are in ``pages/light_guide_rows.py``.
"""

from __future__ import annotations

import warnings
from dataclasses import dataclass
from pathlib import Path
from typing import Any

import matplotlib.pyplot as plt
import numpy as np
from optiland.rays import RealRays
from raycrafter import Bench
from raycrafter.core import collection
from raycrafter.core.optic_builder import build_optic
from raycrafter.core.ray_launch import local_z

from evaluation_tools.designs import load_json
from evaluation_tools.from_raycrafter.compare_zemax import (
    OUTPUT,
    SYSTEM,
    compare_prescription,
    glass_indices,
    plain,
)
from evaluation_tools.from_raycrafter.export_record import RECORD_FILE
from evaluation_tools.from_raycrafter.light_guide_rays import file_sha256, load_rays
from evaluation_tools.from_zemax import zemax_reference as zemax
from evaluation_tools.from_zemax.zemax_light_guide import (
    MISSED_SURFACE_CODE,
    NO_ERROR,
    TIR_CODE,
    TRACED_FILE,
)
from evaluation_tools.from_zemax.zemax_settings import LIGHT_GUIDE_RAYS
from evaluation_tools.plot_style import (
    RAYCRAFTER_COLOUR,
    ZEMAX_COLOUR,
)
from evaluation_tools.ray_diagram import ray_diagram
from evaluation_tools.raycrafter_label import branch_text
from evaluation_tools.versions import versions

SETTINGS_KEY = LIGHT_GUIDE_RAYS
DELIVERED = "delivered"
BESIDE_DETECTOR = "beside the detector"
IMAGE_SURFACE = "image surface"
UNPLACED = "error, surface not known"
SHOWN_PAIRS = 8  # of the places two programs disagree on, in the results
SCATTER_RAYS = 4000  # the rays drawn in the image-plane figure
CAUSES = ("vignetted", "missed", "tir", "other")


def light_guide_settings(design_dir: Path) -> dict[str, Any] | None:
    """A design's ``light_guide_rays`` entry, or None if it is not a light-guide design."""
    return load_json(design_dir / "zemax_analyses.json").get(SETTINGS_KEY)


# ---------------------------------------------------------------------------- places ---
@dataclass(frozen=True)
class LensPlace:
    """A lens of the design and the surfaces of the exported file that belong to it."""

    label: str
    first_surface: int
    last_surface: int
    name: str  # RayCrafter's name for the element, as it is in its ``losses``


def lens_places(state: Any) -> list[LensPlace]:
    """The lenses of a design in order, as ``Lens 1 (ACL5040U)``, with their surface numbers
    (Zemax's, which are RayCrafter's: ``OpticalState.surface_range``)."""
    places = []
    for index, element in enumerate(state.elements):
        if not element.surface_count:
            continue
        first, last = state.surface_range(index)
        label = f"Lens {len(places) + 1} ({element.name})"
        places.append(LensPlace(label, first, last, element.name))
    return places


def raycrafter_place_names(state: Any, places: list[LensPlace]) -> dict[str, str]:
    """RayCrafter's name for each lens behind the objective (the key of its ``losses``) and the
    label of that lens here.

    Raises
    ------
    ValueError
        If two lenses behind the objective have the same name, as RayCrafter's ``losses`` then
        cannot say which lost the light.
    """
    objective = collection.objective_element_index(state)
    with_surfaces = [index for index, element in enumerate(state.elements) if element.surface_count]
    behind = [place for index, place in zip(with_surfaces, places) if index > objective]
    names = [place.name for place in behind]
    if len(set(names)) != len(names):
        raise ValueError(f"two lenses behind the objective are both called one of {names}")
    return {place.name: place.label for place in behind}


def objective_label(state: Any, places: list[LensPlace]) -> str:
    """The label of the lens that RayCrafter's ``collected`` is the share of: the objective."""
    indices = [i for i, element in enumerate(state.elements) if element.surface_count]
    return places[indices.index(collection.objective_element_index(state))].label


# --------------------------------------------------------------------------- Zemax ---
def read_traced(path: Path) -> dict[str, np.ndarray]:
    """Zemax's raw result for each ray (``zemax_light_guide.traced_arrays``), by name."""
    with np.load(path, allow_pickle=False) as data:
        return {name: np.asarray(data[name]) for name in data.files}


def stopping_surface(
    error_code: np.ndarray, vignette_code: np.ndarray, first_error_surface: np.ndarray
) -> tuple[np.ndarray, np.ndarray]:
    """The first surface that stopped each ray (0 if none) and why: ``vignetted`` (an aperture),
    ``missed`` or ``tir`` (an error, by Zemax's code) or ``other`` (an error of another code),
    "" for a ray not stopped.

    The vignetting code is the first surface whose aperture stopped the ray (Zemax traces on past
    it); the error code is the kind of error, not its surface, which ``first_error_surface`` is
    (-1 for none). A ray with both is stopped at the first of the two.
    """
    error_code = np.asarray(error_code, dtype=int)
    vignette_code = np.asarray(vignette_code, dtype=int)
    big = np.iinfo(np.int32).max
    at_error = np.where((error_code != 0) & (first_error_surface > 0), first_error_surface, big)
    at_vignette = np.where(vignette_code > 0, vignette_code, big)
    surface = np.minimum(at_error, at_vignette)
    # An error at no known surface stops the ray, but where is not known: surface -1.
    unknown = (error_code != 0) & (first_error_surface <= 0) & (at_vignette == big)
    surface = np.where(surface == big, 0, surface)
    surface = np.where(unknown, NO_ERROR, surface)
    by_error = (error_code != 0) & (at_error < at_vignette)
    cause = np.full(error_code.shape, "", dtype=object)
    cause[(surface != 0) & ~by_error & ~unknown] = "vignetted"
    cause[by_error | unknown] = "other"
    cause[(by_error | unknown) & (error_code == MISSED_SURFACE_CODE)] = "missed"
    cause[(by_error | unknown) & (error_code == TIR_CODE)] = "tir"
    return surface, cause


def zemax_places(
    traced: dict[str, np.ndarray],
    lenses: list[LensPlace],
    image_surface: int,
    detector_diameter_mm: float,
) -> tuple[np.ndarray, np.ndarray]:
    """Where each of Zemax's rays ended: a lens label, ``IMAGE_SURFACE``, ``UNPLACED``,
    ``BESIDE_DETECTOR`` or ``DELIVERED``, and the cause of the stop for those stopped."""
    surface, cause = stopping_surface(
        traced["error_code"], traced["vignette_code"], traced["first_error_surface"]
    )
    place = np.full(surface.shape, DELIVERED, dtype=object)
    inside = traced["x"] ** 2 + traced["y"] ** 2 <= (0.5 * detector_diameter_mm) ** 2
    place[(surface == 0) & ~inside] = BESIDE_DETECTOR
    place[surface == NO_ERROR] = UNPLACED
    place[surface == image_surface] = IMAGE_SURFACE
    for lens in lenses:
        place[(surface >= lens.first_surface) & (surface <= lens.last_surface)] = lens.label
    unlabelled = (surface > 0) & (place == DELIVERED)
    if unlabelled.any():
        raise ValueError(
            f"Zemax stopped {int(unlabelled.sum())} rays at surfaces that belong to no lens: "
            f"{sorted(set(surface[unlabelled].tolist()))}"
        )
    return place, cause


def binomial_error(share: float, count: int) -> float:
    """The standard error of a share of ``count`` independent rays, ``sqrt(p (1 - p) / n)``."""
    return float(np.sqrt(share * (1.0 - share) / count))


# ------------------------------------------------------------------------ RayCrafter ---
def raycrafter_places(
    bench: Bench, rays: dict[str, np.ndarray], lenses: list[LensPlace]
) -> dict[str, np.ndarray]:
    """Where each ray of the set ends in RayCrafter's own optic, by the functions of its Light
    delivered (``collection._through_objective``, then ``_behind_objective``), as ``place`` labels
    like Zemax's, and where it is at the image (``x``, ``y``; NaN if it does not get there)."""
    state = bench.state()
    count = rays["x"].size
    objective = collection.objective_only(state)
    objective_optic = build_optic(objective)
    wavelength_um = state.fields[0].wavelength_nm / 1000.0
    launched = RealRays(
        x=rays["x"],
        y=rays["y"],
        z=np.full(count, local_z(objective, objective_optic, state.source_z)),
        L=rays["L"],
        M=rays["M"],
        N=rays["N"],
        intensity=np.ones(count),
        wavelength=np.full(count, wavelength_um),
    )
    leaving, collected, outside_fit = collection._through_objective(  # noqa: SLF001
        objective, objective_optic, launched
    )
    leaving.z = leaving.z - local_z(objective, objective_optic, 0.0)
    through = collection._ObjectiveRays(  # noqa: SLF001
        point_x_mm=np.zeros(1),
        point_y_mm=np.zeros(1),
        rays={name: np.array(getattr(leaving, name), dtype=float) for name in collection.RAY_NAMES},
        collected=collected,
        angle_deg=np.zeros(count),
        outside_fit=outside_fit,
    )
    traced = collection._behind_objective(state, build_optic(state), through)  # noqa: SLF001
    labels = raycrafter_place_names(state, lenses)
    other = {
        collection.BESIDE_DETECTOR: BESIDE_DETECTOR,
        collection.MISSED_IMAGE: IMAGE_SURFACE,
        collection.OUTSIDE_IMAGE_OPENING: collection.OUTSIDE_IMAGE_OPENING,
        collection.OUTSIDE_DETECTOR_NA: collection.OUTSIDE_DETECTOR_NA,
    }
    place = np.full(count, DELIVERED, dtype=object)
    place[~collected] = objective_label(state, lenses)
    for lost_at in {str(each) for each in traced.lost_at[collected]} - {""}:
        place[collected & (traced.lost_at == lost_at)] = {**labels, **other}[lost_at]
    place[collected & ~traced.delivered & (traced.lost_at == "")] = UNPLACED
    at_image = np.where(traced.reached_image[None, :], traced.at_image[:2], np.nan)
    return {"place": place, "x": at_image[0], "y": at_image[1]}


def raycrafter_numbers(bench: Bench) -> dict[str, Any]:
    """RayCrafter's Light delivered, as shares of all the light the guide emits, and its parts.

    ``geometric`` in the results is the share of the light that the first lens passes, as in the
    results of RayCrafter versions whose own ``geometric`` was that (before raycrafter #540).

    Raises
    ------
    ValueError
        If RayCrafter gives no light delivered, or gives it as a share of other light.
    """
    result = bench.light_delivered()
    if result.unavailable_reason or not result.wavelengths:
        raise ValueError(f"RayCrafter gives no light delivered: {result.unavailable_reason}")
    if not result.is_of_all_light:
        raise ValueError("RayCrafter's light delivered is not a share of all the guide's light")
    each = result.wavelengths[0]
    return {
        "throughput": each.geometric,
        "standard_error": each.standard_error,
        "collected_of_all": each.collected_of_all,
        "geometric": each.geometric / each.collected_of_all,
        "losses": dict(each.losses),
    }


# ----------------------------------------------------------------------- the losses ---
def loss_rows(
    zemax_place: np.ndarray,
    cause: np.ndarray,
    raycrafter: dict[str, Any],
    state: Any,
    lenses: list[LensPlace],
) -> list[dict[str, Any]]:
    """The light lost at each place, as a share of all the light the guide emits, in each program.

    RayCrafter's ``losses`` are such shares too, by the name of the lens. What the first lens
    (RayCrafter's objective) does not collect is its loss; as a lens behind it may have the same
    name, and RayCrafter then gives one loss for both, what is left under that name is the other
    lens's. Zemax's are counted by place, with the cause of each stop.
    """
    count = zemax_place.size
    labels = raycrafter_place_names(state, lenses)
    ours: dict[str, float] = {lens.label: 0.0 for lens in lenses}
    lost_in_first_lens = 1.0 - raycrafter["collected_of_all"]
    first_lens_name = state.elements[collection.objective_element_index(state)].name
    ours[objective_label(state, lenses)] = lost_in_first_lens
    other = {
        collection.BESIDE_DETECTOR: BESIDE_DETECTOR,
        collection.MISSED_IMAGE: IMAGE_SURFACE,
    }
    for key, share in raycrafter["losses"].items():
        if key == first_lens_name:
            share = max(share - lost_in_first_lens, 0.0)
            if key not in labels:
                continue
        name = {**labels, **other}.get(key, key)
        ours[name] = ours.get(name, 0.0) + share
    places = [lens.label for lens in lenses] + [IMAGE_SURFACE, BESIDE_DETECTOR]
    places += [name for name in ours if name not in places]
    rows = []
    for place in places:
        here = zemax_place == place
        row = {
            "place": place,
            "zemax": float(here.sum()) / count,
            "raycrafter": ours.get(place, 0.0),
        }
        if place in (lens.label for lens in lenses) or place == IMAGE_SURFACE:
            row |= {name: float((here & (cause == name)).sum()) / count for name in CAUSES}
        rows.append(row)
    unplaced = float((zemax_place == UNPLACED).sum()) / count
    if unplaced:
        rows.append({"place": UNPLACED, "zemax": unplaced, "raycrafter": 0.0})
    return rows


def disagreements(
    zemax_place: np.ndarray, raycrafter_place: np.ndarray, differ: np.ndarray
) -> list[dict[str, Any]]:
    """The places a ray ends at in the two programs, for the rays whose fate differs, commonest
    first (``SHOWN_PAIRS`` of them)."""
    counts: dict[tuple[str, str], int] = {}
    for theirs, ours in zip(zemax_place[differ].tolist(), raycrafter_place[differ].tolist()):
        counts[(ours, theirs)] = counts.get((ours, theirs), 0) + 1
    ranked = sorted(counts.items(), key=lambda item: -item[1])[:SHOWN_PAIRS]
    return [{"raycrafter": ours, "zemax": theirs, "rays": n} for (ours, theirs), n in ranked]


def image_position_difference(
    traced: dict[str, np.ndarray], ours: dict[str, np.ndarray]
) -> dict[str, Any]:
    """How far apart the two programs put the rays that both bring to the image surface (mm):
    the median, the 99.9th percentile and the largest; not a verdict."""
    reached = (traced["error_code"] == 0) & (traced["vignette_code"] == 0) & np.isfinite(ours["x"])
    gap = np.hypot(
        traced["x"][reached] - ours["x"][reached], traced["y"][reached] - ours["y"][reached]
    )
    if not gap.size:
        return {"rays": 0}
    return {
        "rays": int(gap.size),
        "median_mm": plain(np.median(gap)),
        "p999_mm": plain(np.percentile(gap, 99.9)),
        "largest_mm": plain(gap.max()),
    }


# -------------------------------------------------------------------- the comparison ---
class LightGuideComparison:
    """One light-guide design: RayCrafter's bench, Zemax's traced rays, and the two compared."""

    def __init__(self, design_dir: Path, settings: dict[str, Any]) -> None:
        self.design_dir = design_dir
        self.settings = settings
        self.record = load_json(design_dir / RECORD_FILE)
        self.folder = zemax.reference_folder(design_dir) / SYSTEM
        self.system = load_json(self.folder / "system.json")
        self.run = load_json(zemax.reference_folder(design_dir) / "run.json")
        self.traced = read_traced(self.folder / TRACED_FILE)
        self.rays = load_rays(design_dir / settings["file"])
        self.bench = Bench(empty=True)
        self.bench.load_project(design_dir / self.record["raycrafter"])
        self.state = self.bench.state()
        self.lenses = lens_places(self.state)
        self.image_surface = len(self.system["surfaces"]) - 1
        self.diameter_mm = float(settings["detector_diameter_mm"])
        self._trace: dict[str, Any] | None = None
        self.check_inputs()

    def check_inputs(self) -> None:
        """Stop unless Zemax traced the ray set that is here, and RayCrafter has the design's
        detector, guide and surfaces.

        Raises
        ------
        ValueError
            Naming what does not fit.
        """
        recorded = self.run.get("light_guide_rays", {})
        count = self.rays["x"].size
        if recorded.get("sha256") != file_sha256(self.design_dir / self.settings["file"]):
            raise ValueError("Zemax traced another ray set than the one in the design's folder")
        if self.traced["error_code"].size != count or recorded.get("rays") != count:
            raise ValueError(f"Zemax traced {self.traced['error_code'].size} rays, not {count}")
        guide = self.state.light_guide
        if guide is None or self.state.detector is None:
            raise ValueError("the project has no light guide or no detector")
        if not np.isclose(guide.diameter_mm, self.rays["core_diameter_mm"]) or not np.isclose(
            guide.numerical_aperture, self.rays["numerical_aperture"]
        ):
            raise ValueError("the ray set is not that of the project's light guide")
        if not np.isclose(self.state.detector.half_width_mm * 2, self.diameter_mm):
            raise ValueError("the settings' detector is not the project's")
        if self.image_surface != recorded.get("image_surface"):
            raise ValueError("Zemax's image surface is not the last surface of its system")

    def raycrafter_trace(self) -> dict[str, np.ndarray]:
        """The ray set traced through RayCrafter's own optic (once)."""
        if self._trace is None:
            self._trace = raycrafter_places(self.bench, self.rays, self.lenses)
        return self._trace

    def results(self) -> dict[str, Any]:
        """Every number, beside Zemax's."""
        project = load_json(self.design_dir / self.record["raycrafter"])
        count = self.rays["x"].size
        place, cause = zemax_places(self.traced, self.lenses, self.image_surface, self.diameter_mm)
        zemax_share = float((place == DELIVERED).sum()) / count
        ours = raycrafter_numbers(self.bench)
        trace = self.raycrafter_trace()
        own_delivered = trace["place"] == DELIVERED
        differ = own_delivered != (place == DELIVERED)
        own_share = float(own_delivered.sum()) / count
        guide = self.state.light_guide
        light_guide = {
            "rays": count,
            "rays_sha256": file_sha256(self.design_dir / self.settings["file"]),
            "core_diameter_mm": guide.diameter_mm,
            "numerical_aperture": guide.numerical_aperture,
            "detector_diameter_mm": self.diameter_mm,
            "lenses": [lens.label for lens in self.lenses],
            "zemax": {
                "throughput": zemax_share,
                "standard_error": binomial_error(zemax_share, count),
                "counts": self.run["light_guide_rays"]["counts"],
            },
            "raycrafter": {
                "throughput": ours["throughput"],
                "standard_error": ours["standard_error"],
                "collected_of_all": ours["collected_of_all"],
                "geometric": ours["geometric"],
                "on_the_zemax_rays": own_share,
                "on_the_zemax_rays_standard_error": binomial_error(own_share, count),
            },
            "same_rays": {
                "differ": int(differ.sum()),
                "share_differing": float(differ.mean()),
                "only_zemax_delivers": int((differ & (place == DELIVERED)).sum()),
                "only_raycrafter_delivers": int((differ & own_delivered).sum()),
                "pairs": disagreements(place, trace["place"], differ),
                "image_position_difference": image_position_difference(self.traced, trace),
            },
            "losses": loss_rows(place, cause, ours, self.state, self.lenses),
        }
        return {
            "versions": {**versions(), **self.run["versions"]},
            "raycrafter_branch": branch_text(versions()),
            "zemax_run": self.run["date"],
            "zemax_warnings": self.run["warnings"],
            "zemax_failed_steps": self.run["failed_steps"],
            "zmx_sha256": self.record["zmx_sha256"],
            "field_unit": "mm",
            "afocal": False,
            "prescription": compare_prescription(project, self.system),
            "glasses": glass_indices(self.bench, project, self.system),
            "fields": [],
            "light_guide": light_guide,
        }

    def image_figure(self) -> Any:
        """Where a sample of the rays land on the image surface in each program, with the
        detector's edge: on it (filled) or beside it."""
        place, _ = zemax_places(self.traced, self.lenses, self.image_surface, self.diameter_mm)
        trace = self.raycrafter_trace()
        count = place.size
        chosen = np.random.default_rng(0).choice(count, min(SCATTER_RAYS, count), replace=False)
        radius = np.hypot(self.traced["x"], self.traced["y"])[
            (place == DELIVERED) | (place == BESIDE_DETECTOR)
        ]
        half = 0.5 * self.diameter_mm
        limit = (
            max(1.5 * half, float(np.percentile(radius, 99)) * 1.05) if radius.size else 2 * half
        )
        figure, axes = plt.subplots(1, 2, figsize=(9, 4.5), sharex=True, sharey=True)
        for axis, name, colour, x, y, here in (
            (axes[0], "Zemax", ZEMAX_COLOUR, self.traced["x"], self.traced["y"], place),
            (axes[1], "RayCrafter", RAYCRAFTER_COLOUR, trace["x"], trace["y"], trace["place"]),
        ):
            landed = chosen[
                np.isfinite(x[chosen])
                & ((here[chosen] == DELIVERED) | (here[chosen] == BESIDE_DETECTOR))
            ]
            on = here[landed] == DELIVERED
            axis.plot(
                x[landed][~on], y[landed][~on], ".", color=colour, ms=2, alpha=0.35, mfc="none"
            )
            axis.plot(x[landed][on], y[landed][on], ".", color=colour, ms=2.5)
            angle = np.linspace(0, 2 * np.pi, 200)
            axis.plot(half * np.cos(angle), half * np.sin(angle), "k", lw=1)
            axis.set_title(f"{name}: {(here == DELIVERED).mean():.4f} on the detector", fontsize=9)
            axis.set_xlabel("x at the image (mm)")
            axis.set_aspect("equal")
        axes[0].set_ylabel("y (mm)")
        axes[0].set_xlim(-limit, limit)
        axes[0].set_ylim(-limit, limit)
        figure.tight_layout()
        return figure

    def figures(self) -> dict[str, str]:
        """RayCrafter's ray diagram, and both programs' rays at the image surface."""
        output = self.design_dir / OUTPUT
        (output / "figs").mkdir(parents=True, exist_ok=True)
        for old in (output / "figs").glob("*.png"):
            old.unlink()
        saved = {}
        with warnings.catch_warnings():
            warnings.simplefilter("ignore")
            for name, figure in (
                ("layout", ray_diagram(self.bench)),
                ("light_guide_image", self.image_figure()),
            ):
                figure.savefig(output / "figs" / f"{name}.png", dpi=130)
                plt.close(figure)
                saved[name] = f"figs/{name}.png"
        return saved


__all__ = ["LightGuideComparison", "light_guide_settings"]
