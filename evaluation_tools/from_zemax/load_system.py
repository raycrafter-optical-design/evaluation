"""Prepare a Zemax design and load it into Optiland.

The .ZMX is UTF-16; the prepared copy is UTF-8, as the text is edited before it is loaded (a galvo
angle written in with its pickups, ``zemax_text``; a fold unfolded, ``unfold_text``).

Optiland 0.7.0 needs no patch of its own here. The thin-lens patch for rays travelling towards
-z (evaluation#21), the removal of surfaces Zemax is set to ignore (evaluation#48) and the
expansion of ``SCBD`` surface tilts into coordinate breaks (evaluation#23) were deleted when
their fixes were released in 0.7.0.
"""

from __future__ import annotations

import re
import traceback
from pathlib import Path

from optiland.fileio import load_zemax_file

from evaluation_tools.from_zemax.zemax_glass import zmx_text
from evaluation_tools.from_zemax.zemax_text import set_galvo_angle


def unfold_text(text: str) -> str:
    """Replace the 45-degree fold (COORDBRK, MIRROR, COORDBRK) by straight-through
    propagation. The mirror is planar, so this is optically identical, but it lets
    optiland's paraxial engine (pupils, ideal image height) work.

    Surfaces after the fold get their thickness sign flipped; the mirror becomes a
    dummy plane carrying the thickness of the second coordinate break.
    """
    head, *blocks = re.split(r"(?m)^(?=SURF \d+)", text)
    tail_split = re.split(r"(?m)^(?=DMFS|BLNK|MNCA|TOL |MNUM)", blocks[-1], maxsplit=1)
    blocks[-1] = tail_split[0]
    tail = tail_split[1] if len(tail_split) > 1 else ""

    def thickness(surface: str) -> float:
        """The surface's thickness (Zemax's DISZ, mm)."""
        return float(re.search(r"(?m)^\s+DISZ (\S+)", surface).group(1))

    def with_thickness(surface: str, thickness_mm: float) -> str:
        return re.sub(r"(?m)^(\s+DISZ )\S+", lambda m: f"{m.group(1)}{thickness_mm!r}", surface)

    kept, after_fold = [], False
    for surface in blocks:
        if re.search(r"(?m)^\s+TYPE COORDBRK", surface):
            if after_fold:  # second coordinate break: carry its thickness onto the mirror dummy
                kept[-1] = with_thickness(kept[-1], abs(thickness(surface)))
            continue
        if re.search(r"(?m)^\s+GLAS MIRROR", surface):
            surface = re.sub(r"(?m)^\s+GLAS MIRROR.*\n", "", surface)
            surface = re.sub(r"(?m)^(\s+COMM).*\n", "", surface)
            surface = surface.replace(
                "  TYPE STANDARD", "  COMM fold mirror (unfolded)\n  TYPE STANDARD", 1
            )
            after_fold = True
            kept.append(surface)
            continue
        if after_fold:
            # After the mirror Zemax's thicknesses are negative; straight through, positive.
            surface = with_thickness(surface, -thickness(surface) or 0.0)
        kept.append(surface)
    kept = [re.sub(r"^SURF \d+", f"SURF {number}", surface) for number, surface in enumerate(kept)]
    return head + "".join(kept) + tail


def load(
    zmx_source: Path,
    work_dir: Path,
    unfolded: bool = False,
    galvo_angle_deg: float | None = None,
    suffix: str = "",
):
    """Load ``zmx_source`` into Optiland; intermediate .zmx files are written to ``work_dir``.

    Parameters
    ----------
    zmx_source : pathlib.Path
        The design's ``.ZMX``, as Zemax saved it (UTF-16).
    work_dir : pathlib.Path
        Where the prepared copies go.
    unfolded : bool
        Replace the fold mirror by straight-through propagation (``unfold_text``).
    galvo_angle_deg : float, optional
        Write this galvo tilt (degrees) into the file, with its pickups, before loading.
        Optiland reads multi-configuration files as configuration 1 only.
    suffix : str
        Appended to the intermediate file names, so several configurations can coexist.
    """
    return load_zemax_file(
        str(prepare_zmx(zmx_source, work_dir, unfolded, galvo_angle_deg, suffix))
    )


def refusal_of(zmx_source: Path, work_dir: Path) -> str:
    """Why Optiland does not read a file (its message); empty if it reads it.

    A file that is not read leaves nothing to compare, so the analyses record this message and
    the page shows it as one Fail row (evaluation #225). A ``ValueError`` is a refusal: Optiland's
    reader raises it for a file it will not read. Any other error counts only where Optiland's own
    code raised it, a crash of its reader (evaluation #5); one of ours is a fault to be seen.
    """
    try:
        load(zmx_source, work_dir)
    except ValueError as error:
        return str(error)
    except Exception as error:  # noqa: BLE001 (raised again unless it is Optiland's)
        raised_in = Path(traceback.extract_tb(error.__traceback__)[-1].filename)
        if "optiland" not in raised_in.parts:
            raise
        return f"Optiland's reader crashed: {type(error).__name__}: {error}"
    return ""


def prepare_zmx(
    zmx_source: Path,
    work_dir: Path,
    unfolded: bool = False,
    galvo_angle_deg: float | None = None,
    suffix: str = "",
) -> Path:
    """Write the copy of a Zemax file that gets loaded, into ``work_dir``, and return it.

    The copy is UTF-8, with a galvo angle set if asked for, and the fold mirror removed if
    ``unfolded``. Both Optiland
    (``load``) and RayCrafter (``analyze_raycrafter``) read files prepared here, so the
    preparation is written only once. Parameters are as for ``load``.
    """
    stem = zmx_source.stem
    text = zmx_text(zmx_source.read_bytes())  # UTF-16 from Zemax; the lens_vault files are ASCII
    if galvo_angle_deg is not None:
        text = set_galvo_angle(text, galvo_angle_deg)
    path = work_dir / f"{stem}{suffix}_utf8.zmx"
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")
    if unfolded:
        unfolded_path = path.with_name(f"{stem}{suffix}_unfolded.zmx")
        unfolded_path.write_text(unfold_text(path.read_text(encoding="utf-8")), encoding="utf-8")
        path = unfolded_path
    return path
