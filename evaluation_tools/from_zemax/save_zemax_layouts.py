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

Zemax refused that picture for FTH100-1064 ("The system viewer export tool failed to run"), both
with its two scan mirrors and with them removed (2026-12-18). So for a black box the pictures of
``BOX_ATTEMPTS`` are tried, and ``layouts.json`` records each one's outcome with Zemax's own
message (``attempts``). For a box whose file has mirrors in front of it, every one is tried, so
that one run gives all that can be had; the page uses the first that worked. For any other box
the first that works is enough.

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
from types import SimpleNamespace
from typing import Any, NamedTuple

# This is run as a script, so the repository is not installed.
sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

from evaluation_tools.from_raycrafter.export_record import fingerprint  # noqa: E402
from evaluation_tools.from_zemax import zemax_inserted_surfaces as inserted_surfaces  # noqa: E402
from evaluation_tools.from_zemax import zemax_replaced_glass  # noqa: E402
from evaluation_tools.from_zemax.make_zemax_reference import (  # noqa: E402
    connect,
    copy_output,
    set_own_fields,
    software_versions,
    unfold_scanner,
)
from evaluation_tools.from_zemax.zemax_archive import is_black_box, opened_lens_file  # noqa: E402
from evaluation_tools.from_zemax.zemax_settings import (  # noqa: E402
    BLACK_BOX_DESIGNS,
    DESIGNS,
    FOLDED_DESIGNS,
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
SIDE_VIEW = "side_view_3d"  # Zemax's 3D layout seen from the side, where it refuses the 2D one
UNFOLDED = "_unfolded"  # ends the name of a picture of the file with its scan mirrors removed


class BoxAttempt(NamedTuple):
    """One way of getting a black box's picture: its file name, whether the scan mirrors are
    removed first (as the sampler does it), and whether the reference run's fields are set."""

    name: str
    unfolded: bool = False
    fields_set: bool = False


# In the order of preference. The pictures of the unfolded file come after those of the file as
# authored of the same kind; the 2D layout is the one that can be set beside RayCrafter's.
BOX_ATTEMPTS = [
    BoxAttempt(CROSS_SECTION),
    BoxAttempt(CROSS_SECTION + UNFOLDED, unfolded=True, fields_set=True),
    # As in the run that failed, with the file's one field on the axis: are the fields the cause?
    BoxAttempt(CROSS_SECTION + UNFOLDED + "_file_field", unfolded=True),
    BoxAttempt(SIDE_VIEW),
    BoxAttempt(SIDE_VIEW + UNFOLDED, unfolded=True, fields_set=True),
]


def default_designs() -> list[str]:
    """The names of the folded designs made in RayCrafter, and of every black-box lens."""
    folded = [
        path.name
        for root in DESIGNS
        for pattern in FOLDED_DESIGNS
        for path in root.glob(pattern)
        if path.is_dir()
    ]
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


def box_attempts(settings: dict[str, Any]) -> list[BoxAttempt]:
    """The pictures to try of a black box; those of an unfolded file only where the design's
    reference run unfolds it."""
    unfolds = bool(settings.get("own_fields", {}).get("unfold_before_box"))
    return [attempt for attempt in BOX_ATTEMPTS if unfolds or not attempt.unfolded]


def tool_message(oss: Any) -> str:
    """What Zemax itself says of the layout tool that has just failed (ZOSPy leaves the tool open
    and drops its message), which is then closed; "" if nothing."""
    try:
        tool = oss.Tools.CurrentTool
        if tool is None:
            return ""
        message = str(getattr(tool, "ErrorMessage", "") or "")
        tool.Close()
        return message
    except Exception as error:  # noqa: BLE001  (OpticStudio raises .NET exceptions of many kinds)
        return f"(no message could be read: {error})"


def save_box_pictures(
    zos: Any, oss: Any, source: Path, settings: dict[str, Any], output: Path, record: dict[str, Any]
) -> list[str]:
    """Try the pictures of a black box (``box_attempts``), each on the file loaded afresh, and
    record every outcome in ``record["attempts"]``; return what failed (nothing if there is a
    picture)."""
    attempts = box_attempts(settings)
    try_all = any(attempt.unfolded for attempt in attempts)
    record["attempts"] = []
    record["views_saved"] = []
    for attempt in attempts:
        outcome: dict[str, Any] = {**attempt._asdict(), "worked": False}
        record["attempts"].append(outcome)
        try:
            oss.load(source)
            change_as_reference_run(zos, oss, settings, {})
            if attempt.unfolded:
                unfold_scanner(zos, oss, settings)
            if attempt.fields_set:
                set_own_fields(SimpleNamespace(oss=oss, settings=settings))
            outcome["status"] = str(oss.update_status() or "Okay")
            path = (output / f"{attempt.name}.png").resolve()
            if attempt.name.startswith(CROSS_SECTION):
                save_cross_section(oss, path)
            else:
                save_view(oss, (0.0, 0.0, 0.0), path)
        except Exception as error:  # noqa: BLE001
            outcome["error"] = f"{type(error).__name__}: {error}"
            outcome["zemax_message"] = tool_message(oss)
            LOG.info("  not possible: %s (%s)", attempt.name, outcome["zemax_message"] or error)
            LOG.debug("%s", traceback.format_exc())
            (output / f"{attempt.name}.png").unlink(missing_ok=True)  # an empty file
            continue
        outcome["worked"] = True
        record["views_saved"].append(attempt.name)
        LOG.info("  wrote %s.png", attempt.name)
        if not try_all:
            break
    return [] if record["views_saved"] else ["every picture of the box"]


def save_views(oss: Any, output: Path, record: dict[str, Any]) -> list[str]:
    """Save Zemax's 3D views (``VIEWS``) of the design as loaded; return those that failed."""
    failed = []
    record["views_rotation_deg"] = VIEWS
    record["views_saved"] = []
    for name, angles in VIEWS.items():
        try:
            save_view(oss, angles, (output / f"{name}.png").resolve())
            record["views_saved"].append(name)
            LOG.info("  wrote %s.png", name)
        except Exception:  # noqa: BLE001
            LOG.error("FAILED %s\n%s", name, traceback.format_exc())
            failed.append(name)
    return failed


def change_as_reference_run(
    zos: Any, oss: Any, settings: dict[str, Any], record: dict[str, Any]
) -> None:
    """Replace a glass and insert surfaces where the reference run does; say so in ``record``."""
    if zemax_replaced_glass.SETTING in settings:
        plan = settings[zemax_replaced_glass.SETTING]
        record["replaced_glass"] = zemax_replaced_glass.replace_glass(zos, oss, plan)
    if inserted_surfaces.SETTING in settings:  # a black box in a system
        plan = settings[inserted_surfaces.SETTING]
        record["inserted_surfaces"] = inserted_surfaces.insert_surfaces(zos, oss, plan)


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
    failed: list[str] = []
    with (
        opened_lens_file(zos, oss, design_dir, settings) as (source, archive),
        tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as temporary,
    ):
        oss.load(source)
        output = Path(temporary)
        record: dict[str, Any] = {
            "zmx": source.name,
            "zmx_sha256": fingerprint(source),  # as the page checks it: line endings made plain
            "versions": software_versions(zos),
        }
        change_as_reference_run(zos, oss, settings, record)
        if archive is not None:
            record["archive"] = archive  # the vendor's archive it came from, with its SHA-256
        try:
            record["mirrors"] = mirror_apertures(oss)
        except Exception:  # noqa: BLE001  (OpticStudio raises .NET exceptions of many kinds)
            LOG.error("FAILED mirror apertures\n%s", traceback.format_exc())
            failed.append("mirror apertures")
        if is_black_box(settings):
            failed += save_box_pictures(zos, oss, source, settings, output, record)
        else:
            failed += save_views(oss, output, record)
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
