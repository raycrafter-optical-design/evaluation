"""Text-level fixes for Zemax features that Optiland 0.7.0 does not reproduce.

The TWINKLE designs scan a galvo through Zemax configurations, which Optiland does not read. Each
problem has an entry in ``upstream/optiland_issues_found.md``. Here we rewrite the (UTF-8) ``.zmx``
text before it is loaded:

* ``MNUM`` / ``PRAM``: multi-configuration data (the galvo angle). Optiland loads configuration 1
  only. We list the configuration values and write any one of them into the text.
* ``PPAR``: a parameter pickup (the galvo return tilt is minus the galvo tilt). Optiland 0.7.0
  reads pickups, but not those of a coordinate break, so we re-evaluate them after the file has
  been edited.

(``SCBD`` surface tilts and surfaces set to be ignored were also handled here until Optiland 0.7.0
read them itself: evaluation#23 and #48.)

The multi-configuration operand is not named in the file in a form we can decode, so
:func:`galvo_surface_index` assumes it is parameter 3 (tilt about x) of the surface that other
surfaces pick up from. That matches the Zemax API script in the TWINKLE repository.
"""

from __future__ import annotations

import re

SURFACE_START = re.compile(r"(?m)^(?=SURF \d+)")
TAIL_START = re.compile(r"(?m)^(?=DMFS|BLNK|MNCA|TOL |MNUM)")


def split_surfaces(text: str) -> tuple[str, list[str], str]:
    """Split ``.zmx`` text into ``(header, surface_blocks, tail)``.

    The tail holds everything after the last surface (merit function, tolerances, multi-config
    data), which Optiland does not need but which must be written back unchanged.
    """
    header, *blocks = SURFACE_START.split(text)
    last_block, *rest = TAIL_START.split(blocks[-1], maxsplit=1)
    blocks[-1] = last_block
    return header, blocks, rest[0] if rest else ""


def join_surfaces(header: str, blocks: list[str], tail: str) -> str:
    """Inverse of :func:`split_surfaces`, renumbering the ``SURF n`` lines from zero."""
    numbered = [re.sub(r"^SURF \d+", f"SURF {i}", block) for i, block in enumerate(blocks)]
    return header + "".join(numbered) + tail


def _get_parameter(block: str, name: str) -> float | None:
    """Value of a ``PARM n`` line (``name`` is e.g. ``"PARM 3"``) in a surface block."""
    match = re.search(rf"(?m)^\s+{name} (\S+)", block)
    return float(match.group(1)) if match else None


def _set_parameter(block: str, name: str, value: float) -> str:
    """Replace the value of a ``PARM n`` line, if the block has one."""
    return re.sub(rf"(?m)^(\s+{name} )\S+", lambda m: f"{m.group(1)}{value!r}", block, count=1)


def _block_type(block: str) -> str:
    match = re.search(r"(?m)^\s+TYPE (\w+)", block)
    return match.group(1) if match else ""


# ------------------------------------------------------------------ pickups ---
def galvo_surface_index(text: str) -> int | None:
    """Index of the surface whose tilt the multi-configuration table drives.

    This is the source of the first ``PPAR 3 <source> ...`` pickup, i.e. the coordinate break
    that another break copies its x tilt from. Returns None when there are no such pickups.
    """
    match = re.search(r"(?m)^\s+PPAR 3 (\d+) ", text)
    return int(match.group(1)) if match else None


def apply_pickups(blocks: list[str]) -> list[str]:
    """Re-evaluate ``PPAR <param> <source surface> <scale> <offset>`` pickups, in surface order."""
    blocks = list(blocks)
    for index, block in enumerate(blocks):
        for match in re.finditer(r"(?m)^\s+PPAR (\d) (\d+) (\S+) (\S+)", block):
            parameter, source, scale, offset = int(match[1]), int(match[2]), match[3], match[4]
            source_value = _get_parameter(blocks[source], f"PARM {parameter}")
            if source_value is not None:
                new_value = float(scale) * source_value + float(offset)
                blocks[index] = _set_parameter(blocks[index], f"PARM {parameter}", new_value)
    return blocks


# ------------------------------------------------------------ configurations ---
def configuration_values(text: str) -> list[float]:
    """Operand values of every configuration, from the ``PRAM`` lines (empty if single-config)."""
    return [float(line.split()[3]) for line in text.splitlines() if line.startswith("PRAM")]


def set_galvo_angle(text: str, angle_deg: float) -> str:
    """Return ``text`` with the galvo tilt set to ``angle_deg`` and the pickups re-evaluated."""
    galvo = galvo_surface_index(text)
    if galvo is None:
        raise ValueError("no PPAR pickups found, so the galvo surface is unknown")
    header, blocks, tail = split_surfaces(text)
    blocks[galvo] = _set_parameter(blocks[galvo], "PARM 3", angle_deg)
    return join_surfaces(header, apply_pickups(blocks), tail)
