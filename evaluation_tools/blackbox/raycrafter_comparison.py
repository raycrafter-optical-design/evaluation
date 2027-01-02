"""RayCrafter against our own Zemax run of a black-box design (evaluation #26, raycrafter #266).

Run from the repository root, in an environment with the pinned RayCrafter::

    uv run python -m evaluation_tools.blackbox.raycrafter_comparison designs/blackbox/SL50-2P2

The design is built in RayCrafter from parts (``raycrafter_bench.py``), then compared with our
own Zemax run exactly as a design made in Zemax is (``from_zemax/compare_raycrafter.py``'s
``compare_fields`` and ``overlay_figures``, which take a ready bench). The rows are scored at the
surrogate's limits (``tolerances.SURROGATE``) when the page is built, as the Optiland rows are.
It writes ``raycrafter_analysis/zemax_comparison.json`` and its figures, and adds to the JSON:

``surrogate``
    Whether RayCrafter's packaged surrogate is the one validated here: the SHA-256 of each one's
    canonical JSON (``surrogate_check``). A difference stops the run: the page would otherwise
    validate a different fit.
``own_fields.seidel_unavailable``
    What RayCrafter's Seidel plot says for a box, and ``zemax_seidel_warning`` Zemax's own
    warning that the box may invalidate its table (then the row has no verdict).
``own_fields.blocked_rays``
    For each field where Zemax's apertures stop rays: how many of its pupil points each program
    stops, and how many only one does.
``own_fields.fields[].rays_by_ray``, ``own_fields.other_wavelengths[].rays_by_ray``
    RayCrafter's rays against Zemax's, ray by ray (position and slope at the image), at each
    field of the primary wavelength and at the fields RayCrafter has at each other wavelength
    (on axis only, as built here).
``own_fields.fields[].through_focus``
    RMS spot against focus, RayCrafter at Zemax's own focus offsets (not at a field where Zemax's
    apertures stop rays).
"""

from __future__ import annotations

import hashlib
import json
import sys
import warnings
from pathlib import Path
from typing import Any

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
from raycrafter import Bench
from raycrafter.lenscatalog import catalog as packaged

from evaluation_tools import plot_style  # noqa: F401 - the site's lettering on every figure
from evaluation_tools.blackbox import (
    raycrafter_bench,
    same_rays,
    same_rays_mtf,
    surrogate_system,
)
from evaluation_tools.from_raycrafter.blocked_rays import through
from evaluation_tools.from_zemax import compare_raycrafter as comparison
from evaluation_tools.from_zemax import zemax_reference as zemax
from evaluation_tools.from_zemax.compare_optiland import hexapolar_weights
from evaluation_tools.from_zemax.image_height_angles import stopped_at_pupil_points
from evaluation_tools.ray_diagram import ray_diagram
from evaluation_tools.raycrafter_label import branch_text
from evaluation_tools.strehl_plot import strehl_spread_figure
from evaluation_tools.versions import versions

COMPARISON = Path("raycrafter_analysis") / "zemax_comparison.json"
README = Path("raycrafter_analysis") / "README.md"
# Zemax's cross-section draws z = 0 and the image plane at these fractions of its picture's width
# (measured on every saved layout), and the two axes to one scale.
LAYOUT_LEFT, LAYOUT_RIGHT = 0.051, 0.948
LAYOUT_WIDTH_INCHES = 10.0
LAYOUT_BELOW_INCHES, LAYOUT_ABOVE_INCHES = 0.55, 0.1
LAYOUT_MARGIN = 1.1  # the drawing is this much taller than what is in it


def canonical_sha256(record: dict[str, Any]) -> str:
    """SHA-256 of a record's canonical JSON (sorted keys, no spaces)."""
    text = json.dumps(record, sort_keys=True, separators=(",", ":"), ensure_ascii=False)
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def surrogate_check(design_dir: Path, part_number: str, earlier: dict | None) -> dict[str, Any]:
    """Whether RayCrafter's packaged surrogate of the box is the one validated here.

    Parameters
    ----------
    design_dir : pathlib.Path
        The design (``design.json``'s ``black_box`` names the box whose fit it uses).
    part_number : str
        RayCrafter's key of the box, e.g. "Thorlabs LSM54-850".
    earlier : dict, optional
        This function's result in the comparison being replaced. Where the validated file is not
        at hand (it is not in git) and RayCrafter's packaged surrogate is the one that was
        checked then, that check stands, marked ``kept_from_earlier_run``.

    Returns
    -------
    dict
        ``part_number``, ``packaged_sha256``, ``validated_file``, ``validated_sha256`` and
        ``same``.

    Raises
    ------
    SystemExit
        If the two differ, or the validated file is missing and there is no check to keep.
    """
    packaged_record = packaged.read_packaged_catalog("whitebox.json.gz")["lenses"][part_number]
    packaged_hash = canonical_sha256(packaged_record["surrogate"])
    try:
        path: Path | None = surrogate_system.surrogate_path(design_dir)
    except SystemExit:  # the validated file is not in git, and may not be in this clone
        path = None
    if path is None:
        if earlier and earlier.get("packaged_sha256") == packaged_hash and earlier["same"]:
            return earlier | {"kept_from_earlier_run": True}
        raise SystemExit(
            f"the validated surrogate {surrogate_system.SURROGATES} is not here, and the check "
            "of an earlier run is not of this RayCrafter's surrogate: cannot show they are equal"
        )
    validated_hash = canonical_sha256(json.loads(path.read_text(encoding="utf-8")))
    if validated_hash != packaged_hash:
        raise SystemExit(
            f"{part_number}: RayCrafter's packaged surrogate ({packaged_hash[:12]}) is not the "
            f"one validated here, {path.name} ({validated_hash[:12]}). Stop: the page would "
            "validate a different fit."
        )
    return {
        "part_number": part_number,
        "packaged_sha256": packaged_hash,
        "validated_file": path.name,
        "validated_sha256": validated_hash,
        "same": True,
    }


def seidel_message(bench: Bench) -> str:
    """What RayCrafter's own Seidel plot says for this design: the title that says why it is
    empty, or "" if it draws the coefficients."""
    figure = bench.plot("seidel")
    title = " ".join(axes.get_title() for axes in figure.axes).strip()
    plt.close(figure)
    return title


def blocked_ray_counts(bench: Bench, design_dir: Path, sweep: dict) -> list[dict[str, Any]]:
    """For each field where Zemax's apertures stop rays: how many of Zemax's pupil points each
    program stops (RayCrafter's rays launched at them), and how many only one stops."""
    folder = zemax.reference_folder(design_dir) / sweep["system"]
    description = json.loads((folder / "system.json").read_text(encoding="utf-8"))
    numbers = zemax.read_table(folder / "fields.csv")
    rays = zemax.rays_by(folder / "rays_at_image.csv", "field")
    found = []
    # The beams' angles, also where Zemax gives the fields as image heights
    for number, angle in zip(numbers, sweep["field_angle_deg"]["zemax"]):
        traced = rays[number["field"]]
        zemax_stops = ~through(traced)
        if not zemax_stops.any():
            continue
        index = comparison.field_index(bench, angle, bench.fields[0].wavelength_nm, 1e-6)
        ours = stopped_at_pupil_points(bench, index, angle, traced["px"], traced["py"])
        found.append(
            {
                "field_deg": angle,
                "pupil_points": int(len(ours)),
                "zemax_stops": int(zemax_stops.sum()),
                "raycrafter_stops": int(ours.sum()),
                "stopped_by_one_program_only": int((ours != zemax_stops).sum()),
                "zemax_rays_rms_wavefront_waves": rays_rms_wavefront(
                    traced, ~zemax_stops, description
                ),
            }
        )
    return found


def rays_rms_wavefront(traced: dict, kept: np.ndarray, description: dict) -> float:
    """RMS of the optical path difference (waves) of the rays Zemax lets through, about their
    weighted mean: each ray weighted by the pupil area it stands for and by the beam's
    amplitude (as Zemax's own RMS wavefront is, log.md 2026-12-05). Zemax's own rays, to set
    beside its Wavefront Map where a rim cuts the pupil."""
    weight = hexapolar_weights(traced["px"], traced["py"]) * np.sqrt(
        zemax.apodization_intensity(description, traced["px"], traced["py"])
    )
    weight, opd = weight[kept] / weight[kept].sum(), traced["opd"][kept]
    return float(np.sqrt(weight @ (opd - weight @ opd) ** 2))


def layout_figure(bench: Bench, output: Path, name: str = "layout") -> str:
    """RayCrafter's 2D layout, at Zemax's scale and in the same place in its width.

    Zemax's Cross-Section puts z = 0 and the image plane at fixed fractions of the picture's
    width and draws both axes to one scale. So this one is 10 inches wide with its axes between
    the same fractions, equal aspect, and as high as the system needs.

    Returns
    -------
    str
        The figure's path relative to ``raycrafter_analysis/``.
    """
    figure = ray_diagram(bench)
    axes = figure.axes[0]
    # Zemax draws from its leftmost surface (a box that starts in front of its input plane, as
    # Cousa's does, is the leftmost) to its image, which is the evaluation plane where the image
    # plane cannot be as near as that (``raycrafter_bench.build``)
    left_z_mm = min([float(bench.source_z_mm)] + [element.front_z_mm for element in bench.elements])
    evaluation_z_mm = bench.evaluation_plane
    image_z_mm = float(bench.image_z_mm if evaluation_z_mm is None else evaluation_z_mm)
    # As high as the parts and the rays drawn, not RayCrafter's default window
    drawn_mm = [abs(value) for line in axes.lines for value in np.ravel(line.get_ydata())]
    half_height_mm = LAYOUT_MARGIN * max(
        [element.clear_diameter_mm / 2 for element in bench.elements] + drawn_mm
    )
    axes_width = (LAYOUT_RIGHT - LAYOUT_LEFT) * LAYOUT_WIDTH_INCHES
    axes_height = 2 * half_height_mm * axes_width / (image_z_mm - left_z_mm)  # one scale
    height = axes_height + LAYOUT_BELOW_INCHES + LAYOUT_ABOVE_INCHES
    figure.set_size_inches(LAYOUT_WIDTH_INCHES, height)
    axes.set_position(
        [
            LAYOUT_LEFT,
            LAYOUT_BELOW_INCHES / height,
            LAYOUT_RIGHT - LAYOUT_LEFT,
            axes_height / height,
        ]
    )
    axes.set_xlim(left_z_mm, image_z_mm)
    axes.set_ylim(-half_height_mm, half_height_mm)
    return comparison.save(figure, output, name)


def save_bench(design_dir: Path) -> Path:
    """Save the bench built from parts as ``<design>/<design>.raycrafter``, which the page
    offers for download (evaluation #154). It holds RayCrafter's own "Whitebox" part, never the
    vendor's file."""
    bench, _ = raycrafter_bench.build(design_dir)
    return bench.save_project(design_dir / f"{design_dir.name}.raycrafter")


def compare(design_dir: Path) -> Path:
    """Write the comparison of one black-box design with Zemax; return the JSON's path."""
    warnings.filterwarnings("ignore")
    output = design_dir / "raycrafter_analysis"
    output.mkdir(exist_ok=True)
    path = design_dir / COMPARISON
    earlier = json.loads(path.read_text(encoding="utf-8")) if path.exists() else {}
    bench, built = raycrafter_bench.build(design_dir)
    bench.save_project(design_dir / f"{design_dir.name}.raycrafter")
    design = json.loads((design_dir / "design.json").read_text(encoding="utf-8"))
    part = raycrafter_bench.box_part_number(bench, design.get("black_box") or design["name"])
    results: dict[str, Any] = {
        "versions": versions(),
        "raycrafter_branch": branch_text(versions()),
        "surrogate": surrogate_check(design_dir, part, earlier.get("surrogate")),
        "import_notes": [f"Built from parts, as a user would: {note}." for note in built],
    }
    system = comparison.system_of(design_dir)
    sweep = comparison.compare_fields(bench, design_dir, system)
    sweep["seidel_unavailable"] = seidel_message(bench)
    seidel_path = zemax.reference_folder(design_dir) / system / "seidel.txt"
    if seidel_path.exists():
        sweep["zemax_seidel_warning"] = zemax.seidel_warning(seidel_path)
    sweep["blocked_rays"] = blocked_ray_counts(bench, design_dir, sweep)
    if raycrafter_bench.has_boxes_as_one(design_dir):  # its stop is inside: how each fills it
        sweep[same_rays.SAME_RAYS] = same_rays.compare(
            bench, design_dir.name, zemax.reference_folder(design_dir) / system, sweep
        )
        sweep[same_rays.SAME_RAYS]["mtf"] = same_rays_mtf.compare(bench, design_dir, system)
    results[system] = sweep
    results["figs"] = comparison.overlay_figures(bench, design_dir, output, system)
    results["figs"]["layout"] = layout_figure(bench, output)
    psf_figures, sweep["psf_sections"] = comparison.psf_section_figures(
        bench, design_dir, output, system
    )
    results["figs"] |= psf_figures
    results["figs"] |= strehl_spread_figure(
        [
            (field[f"field_{sweep['field_unit']}"], field["strehl"])
            for field in sweep["fields"]
            if isinstance(field.get("strehl"), dict)
        ],
        sweep["field_unit"],
        f"{design_dir.name}: Strehl ratio, every Zemax number",
        output,
    )
    path.write_text(json.dumps(results, indent=1) + "\n", encoding="utf-8")
    write_readme(design_dir)
    return path


def write_readme(design_dir: Path) -> None:
    """List every file of ``raycrafter_analysis/``, as the repository's rule asks."""
    folder = design_dir / "raycrafter_analysis"
    files = sorted(
        path.relative_to(folder).as_posix()
        for path in folder.rglob("*")
        if path.is_file() and path.name != "README.md"
    )
    lines = [
        f"# RayCrafter: {design_dir.name}",
        "",
        "Written by `python -m evaluation_tools.blackbox.raycrafter_comparison`: the design built "
        "in RayCrafter from parts (`evaluation_tools/blackbox/raycrafter_bench.py`), compared with "
        "`../Zemax_reference_output/`. RayCrafter cannot read the vendor's file.",
        "",
        "| File | What |",
        "|---|---|",
    ]
    what = {
        "zemax_comparison.json": "both programs' numbers side by side, whether RayCrafter's "
        "surrogate is the validated one, and how the design was built",
        "figs/layout.png": "RayCrafter's 2D layout at the scale of Zemax's Cross-Section",
    }
    for name in files:
        lines.append(f"| `{name}` | {what.get(name, 'figure (see the design page)')} |")
    (design_dir / README).write_text("\n".join(lines) + "\n", encoding="utf-8")


def main() -> None:
    """Run the command line: one or more ``designs/blackbox/<lens>`` folders."""
    if len(sys.argv) < 2:
        raise SystemExit(__doc__)
    if sys.argv[1] == "--bench-only":  # just the downloadable bench, no analysis
        for design in sys.argv[2:]:
            print("wrote", save_bench(Path(design)))
        return
    for design in sys.argv[1:]:
        print("wrote", compare(Path(design)))


if __name__ == "__main__":
    main()
