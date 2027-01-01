"""How far each black box is sampled (``sample_blackbox.py``): field, pupil and number of rays.

Standard library only, so that the Zemax session (``from_zemax/run_zemax_session.py``) can ask,
without Zemax, whether a lens still has to be sampled.

A lens is found by a part of its design's or archive's name. One that is in no table has the
usual domain: ``FIELD_FACTOR`` times its file's largest field, and its file's entrance pupil
radius plus ``PUPIL_MARGIN_MM``.
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from evaluation_tools.blackbox import beam_expanders

PUPIL_MARGIN_MM = 3.0  # added to the file's entrance pupil radius
FIELD_FACTOR = 1.2  # times the file's largest field angle

# The largest field angle (degrees) to sample, where ``FIELD_FACTOR`` times the file's own is not
# enough. In the samples of December 2026, 91 to 100 % of each of these lenses' own beam still
# passed in the last tenth of the field, so the limit was the sampling's, not the lens's.
SAMPLED_FIELD_DEG = {
    # +-5 deg is the vendor's usable scan; the corner of that square is 7.06 deg, just outside the
    # 7 deg sampled before. (Used backwards, a point 2 mm off the axis is at 5.7 deg: raycrafter
    # #299.) Both bands: ``fit_blackbox`` merges only bands of one domain.
    "Cousa": 8.5,
    # Wide on purpose, so that it need not be sampled again (Rob, 2027-01-01): 3.5 times its file's
    # own 4 deg. The corner of a square scan of +-4 deg is at 5.66 deg, and a point 2 mm off the axis,
    # for fluorescence going back, at about 6.8 deg. A fit can leave out the widest rays; it cannot
    # add any.
    "Avocado": 14.0,
    # A galvo pair at +-11.5 deg (the file's largest field) has its corner at 16.2 deg
    # (raycrafter #575)
    "SL50": 16.5,
    "TL200": 5.0,  # the file's own largest is 3.16 deg, at an image height of 11 mm
    # A precaution: the files' own largest, 10.6 and 14.5 deg, are already the corners of a scan
    "LSM04": 16.0,
    "LSM54-850": 21.0,
    # Its sister lens, the LSM54-850, with the same pupil, scan range and barrel, starts to cut its
    # own 6 mm beam at 17 deg and passes 54 % of it at 20.5 deg. A little further, so that most of
    # the fall-off is inside even if this lens's rims are slightly wider.
    "LSM54-1050": 24.0,
    **beam_expanders.FIELDS_DEG,  # the two groups of each beam expander (raycrafter #628)
}
# The pupil margin (mm) of a lens that needs another than ``PUPIL_MARGIN_MM``
PUPIL_MARGIN_BY_LENS_MM = {
    "SL50": 4.0,  # to 6 mm: the beam walks between two scan mirrors (4.75 mm on one bench)
    "TL200": 6.0,  # to 16 mm: the wings of a Gaussian beam from a scan system pass 13 mm
    **beam_expanders.PUPIL_MARGINS_MM,
}
# Times the usual number of rays, so that they lie about as close together in the wider domain
# (its volume goes as field squared times pupil radius squared)
RAYS_FACTOR = {
    "SL50": 2.0,
    "Cousa": 1.5,
    "Avocado": 4.0,
    "TL200": 2.5,
    "LSM04": 1.5,
    "LSM54-850": 1.5,
    "LSM54-1050": 2.0,
    **beam_expanders.RAYS_FACTORS,
}


def of_lens(table: dict[str, float], name: str, usual: float | None) -> float | None:
    """The entry of ``table`` whose key is part of ``name`` (case ignored), else ``usual``."""
    found = [value for part, value in table.items() if part.lower() in name.lower()]
    return found[0] if found else usual


def sampling_request(name: str) -> dict[str, float | None]:
    """What is asked of the sampling of the lens ``name``; written to its ``info.json``, by which
    ``sampled_as_asked`` knows whether the samples are of the present request."""
    return {
        "field_factor": FIELD_FACTOR,
        "field_at_least_deg": of_lens(SAMPLED_FIELD_DEG, name, None),
        "pupil_margin_mm": of_lens(PUPIL_MARGIN_BY_LENS_MM, name, PUPIL_MARGIN_MM),
        "rays_factor": of_lens(RAYS_FACTOR, name, 1.0),
    }


def sampled_as_asked(folder: Path, name: str) -> bool:
    """Whether every run in a lens's samples ``folder`` (itself, or one folder per band) worked
    and was made with the present ``sampling_request``."""
    bands = sorted(path.parent for path in folder.glob("*/info.json"))
    runs = bands or [folder]
    return all(run_as_asked(run, name) for run in runs)


def run_as_asked(folder: Path, name: str) -> bool:
    """``sampled_as_asked`` for one run's folder."""
    if not (folder / "info.json").exists() or not (folder / "samples.npz").exists():
        return False
    info: dict[str, Any] = json.loads((folder / "info.json").read_text(encoding="utf-8"))
    return "failed" not in info and info.get("sampling_request") == sampling_request(name)
