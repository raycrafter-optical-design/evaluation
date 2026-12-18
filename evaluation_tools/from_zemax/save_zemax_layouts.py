# /// script
# requires-python = ">=3.10,<3.14"
# dependencies = ["zospy==2.2.0", "numpy"]
# ///
"""Save pictures of Zemax's layout of designs, for their pages.

Run by a person on the Windows PC that has OpticStudio 2024 R1 or later::

    uv run save_zemax_layouts.py fold_one_up fold_periscope SL50-2P2
    uv run save_zemax_layouts.py            # every folded design and every black box

A folded design gets Zemax's 3D layout from several sides. A black-box lens gets its 2D layout
(Cross-Section), which its page shows first, above RayCrafter's (CLAUDE.md); it is opened from
the vendor's archive in ``vendor/`` as the reference run opens it (``zemax_archive``).

Writes ``Zemax_layouts/`` in each design's folder: one ``.png`` per view and ``layouts.json``,
which records the file drawn, the views saved and what Zemax holds as each mirror's
aperture. Pictures of an earlier run are removed. The design's
``.zmx`` is only opened, never saved.
"""

from __future__ import annotations

import argparse
import json
import logging
import sys
import tempfile
import traceback
from pathlib import Path
from typing import Any

# This is run as a script, so the repository is not installed.
sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

from evaluation_tools.from_raycrafter.export_record import fingerprint  # noqa: E402
from evaluation_tools.from_zemax import zemax_inserted_surfaces as inserted_surfaces  # noqa: E402
from evaluation_tools.from_zemax import zemax_replaced_glass  # noqa: E402
from evaluation_tools.from_zemax.make_zemax_reference import (  # noqa: E402
    connect,
    copy_output,
    software_versions,
    unfold_scanner,
)
from evaluation_tools.from_zemax.zemax_archive import is_black_box, opened_lens_file  # noqa: E402
from evaluation_tools.from_zemax.zemax_settings import (  # noqa: E402
    BLACK_BOX_DESIGNS,
    DESIGNS,
    find_design,
    load_settings,
)

LOG = logging.getLogger("save_zemax_layouts")

OUTPUT_FOLDER = "Zemax_layouts"
IMAGE_SIZE = (1400, 1000)
RAYS_PER_FIELD = 7
# Rotation of the system about x, y and z (degrees). Several, as folds go in different planes.
VIEWS = {
    "view_x0_y0": (0.0, 0.0, 0.0),
    "view_x0_y90": (0.0, 90.0, 0.0),
    "view_x90_y0": (90.0, 0.0, 0.0),
    "view_oblique": (30.0, -45.0, 0.0),
}
CROSS_SECTION = "cross_section"  # Zemax's 2D layout: a black box's view


def default_designs() -> list[str]:
    """The names of the folded designs made in RayCrafter, and of every black-box lens."""
    folded = [path.name for root in DESIGNS for path in root.glob("fold_*") if path.is_dir()]
    boxes = [path.name for path in BLACK_BOX_DESIGNS.glob("*") if (path / "design.json").exists()]
    return sorted(folded) + sorted(boxes)


def mirror_apertures(oss: Any) -> list[dict[str, Any]]:
    """What Zemax holds as the aperture of every mirror surface."""
    rows = []
    for number in range(oss.LDE.NumberOfSurfaces):
        surface = oss.LDE.GetSurfaceAt(number)
        if str(surface.Material).upper() != "MIRROR":
            continue
        row = {"surface": number, "semi_diameter_mm": float(surface.SemiDiameter)}
        kind = surface.ApertureData.CurrentType
        row["aperture_type"] = str(kind)
        settings = surface.ApertureData.CurrentTypeSettings
        # The settings are under a property named for the type, e.g. _S_RectangularAperture.
        inner = getattr(settings, f"_S_{kind}", None)
        for name in ("XHalfWidth", "YHalfWidth", "MinimumRadius", "MaximumRadius"):
            if inner is not None and hasattr(inner, name):
                row[name] = float(getattr(inner, name))
        rows.append(row)
    return rows


def save_view(oss: Any, angles: tuple[float, float, float], path: Path) -> None:
    """Save Zemax's 3D layout, seen at these rotations, as a picture."""
    from zospy.analyses.systemviewers import Viewer3D

    about_x, about_y, about_z = angles
    Viewer3D(
        number_of_rays=RAYS_PER_FIELD,
        ray_pattern="XYFan",
        color_rays_by="Fields",
        camera_viewpoint_angle_x=about_x,
        camera_viewpoint_angle_y=about_y,
        camera_viewpoint_angle_z=about_z,
        image_size=IMAGE_SIZE,
    ).run(oss, image_output_file=path)
    if not path.exists() or path.stat().st_size == 0:
        raise RuntimeError(f"Zemax wrote no picture {path.name}")


def save_cross_section(oss: Any, path: Path) -> None:
    """Save Zemax's 2D layout (Cross-Section), rays coloured by field, as a picture."""
    from zospy.analyses.systemviewers import CrossSection

    CrossSection(number_of_rays=RAYS_PER_FIELD, color_rays_by="Fields", image_size=IMAGE_SIZE).run(
        oss, image_output_file=path
    )
    if not path.exists() or path.stat().st_size == 0:
        raise RuntimeError(f"Zemax wrote no picture {path.name}")


def views_of(settings: dict[str, Any]) -> dict[str, Any]:
    """The pictures to save of a design, by file name: 3D views, or a black box's 2D layout."""
    if is_black_box(settings):
        return {CROSS_SECTION: save_cross_section}
    return {
        name: lambda oss, path, angles=angles: save_view(oss, angles, path)
        for name, angles in VIEWS.items()
    }


def replace_output(output: Path, destination: Path) -> None:
    """Make ``destination`` hold what is in ``output`` and nothing older.

    The pictures and ``layouts.json`` of an earlier export are removed first: a view that failed
    this time must not remain from the last, and be taken for current.
    """
    if destination.exists():
        for old in [*destination.glob("*.png"), destination / "layouts.json"]:
            old.unlink(missing_ok=True)
    copy_output(output, destination)


def save_layouts(zos: Any, oss: Any, design_dir: Path) -> list[str]:
    """Save every view of one design; return what failed."""
    settings = load_settings(design_dir)
    views = views_of(settings)
    failed: list[str] = []
    with (
        opened_lens_file(zos, oss, design_dir, settings) as (source, archive),
        tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as temporary,
    ):
        oss.load(source)
        unfold_scanner(zos, oss, settings)
        output = Path(temporary)
        record: dict[str, Any] = {
            "zmx": source.name,
            "zmx_sha256": fingerprint(source),  # as the page checks it: line endings made plain
            "versions": software_versions(zos),
        }
        if zemax_replaced_glass.SETTING in settings:  # a glass replaced, as Zemax ran it
            plan = settings[zemax_replaced_glass.SETTING]
            record["replaced_glass"] = zemax_replaced_glass.replace_glass(zos, oss, plan)
        if inserted_surfaces.SETTING in settings:  # a black box in a system: as Zemax ran it
            plan = settings[inserted_surfaces.SETTING]
            record["inserted_surfaces"] = inserted_surfaces.insert_surfaces(zos, oss, plan)
        if archive is None:
            record["views_rotation_deg"] = VIEWS
        else:
            record["archive"] = archive  # the vendor's archive it came from, with its SHA-256
        try:
            record["mirrors"] = mirror_apertures(oss)
        except Exception:  # noqa: BLE001  (OpticStudio raises .NET exceptions of many kinds)
            LOG.error("FAILED mirror apertures\n%s", traceback.format_exc())
            failed.append("mirror apertures")
        record["views_saved"] = []
        for name, save in views.items():
            try:
                save(oss, (output / f"{name}.png").resolve())
                record["views_saved"].append(name)
                LOG.info("  wrote %s.png", name)
            except Exception:  # noqa: BLE001
                LOG.error("FAILED %s\n%s", name, traceback.format_exc())
                failed.append(name)
        text = json.dumps(record, indent=1) + "\n"
        (output / "layouts.json").write_text(text, encoding="utf-8", newline="\n")
        replace_output(output, design_dir / OUTPUT_FOLDER)
    return failed


def main() -> int:
    """Run the command line."""
    parser = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    parser.add_argument(
        "designs", nargs="*", help="design folders; every folded one and every black box if none"
    )
    options = parser.parse_args()
    logging.basicConfig(level=logging.WARNING, format="%(message)s", stream=sys.stdout)
    LOG.setLevel(logging.INFO)

    folders = [find_design(name) for name in options.designs or default_designs()]
    zos, oss = connect()
    failures: dict[str, list[str]] = {}
    for design_dir in folders:
        LOG.info("==== %s", design_dir.name)
        try:
            failed = save_layouts(zos, oss, design_dir)
        except (Exception, SystemExit):  # noqa: BLE001
            LOG.error("FAILED %s\n%s", design_dir.name, traceback.format_exc())
            failed = ["the whole design"]
        if failed:
            failures[design_dir.name] = failed
    for name, steps in failures.items():
        LOG.info("%s failed: %s", name, ", ".join(steps))
    if not failures:
        LOG.info("No step failed.")
    try:
        zos.disconnect()
    except Exception as error:  # noqa: BLE001
        LOG.info("disconnect: %s", error)
    return 1 if failures else 0


if __name__ == "__main__":
    raise SystemExit(main())
