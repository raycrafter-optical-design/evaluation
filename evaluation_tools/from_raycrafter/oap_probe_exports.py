"""Write the probe exports of ``parabolic_scan_engine`` (raycrafter #367)::

    uv run python -m evaluation_tools.from_raycrafter.oap_probe_exports

The collimating parabola (OAP 1, surface 9) sits behind the scanning mirror, which is at its
focus. A ray from the focus of a 90 degree off-axis parabola runs parallel to the vertex plane
and meets the paraboloid twice, 100 mm ahead (the face, y = -100 in the parent's axes) and 100
mm behind (y = +100). The run of 2026-12-21 stopped every ray, as the run of 2026-12-17 did:
Zemax took the point behind. The export since raycrafter 3098d31 steps from the scanner to the
face (surface 7, ``at the face``) and back to the focus before the break to the parent's vertex
(surface 8), which evidently leaves the ray at the focus again (Zemax traces a ray to a
coordinate break's plane).

Each probe is the design's own export with surfaces 7 and 8, or 9, rewritten:

- ``pse_from_the_face``: no step back. The break is at the face and tilts first, then
  decenters (its order flag, ``PARM 6``, is 1): tilt 90 degrees about x, decenter y +100 mm,
  then 50 mm on to the vertex. The parabola's frame is the export's own (checked when this was
  written), but the ray now starts on the face: it meets the paraboloid 0 mm ahead and 200 mm
  behind, no tie.
- ``pse_face_other_side``: the export with the face's aperture on the other side (``OBDC`` y
  +100): if Zemax traces that one, it takes the point behind on a tie.

And ``oap_after_a_fold`` (in ``oap_stop_filled_collimating/probes``): that design, a lone
collimating parabola which Zemax traced right, with a flat fold mirror put 25 mm in front of it,
as the scan engine has its scanner: does one reflection before the parabola make Zemax take the
crossing behind?

Delete this module once the export is settled.
"""

from __future__ import annotations

import re
import warnings

from raycrafter import Bench

from evaluation_tools.designs import DESIGNS_FOLDER, FROM_RAYCRAFTER, REPO_ROOT

DESIGN = REPO_ROOT / DESIGNS_FOLDER / FROM_RAYCRAFTER / "parabolic_scan_engine"
EXPORT = DESIGN / "parabolic_scan_engine.zmx"
LONE_OAP = REPO_ROOT / DESIGNS_FOLDER / FROM_RAYCRAFTER / "oap_stop_filled_collimating"
FOLD_Z_MM = 125.0  # between the source (99.2: the focus) and the parabola (150.0)


def surface_blocks(text: str) -> list[str]:
    """The file cut before each ``SURF`` line: the header, then one block per surface."""
    return re.split(r"(?m)^(?=SURF \d+$)", text)


def set_line(block: str, key: str, value: str) -> str:
    """The block with its line ``  <key> ...`` made ``  <key> <value>`` (exactly one such line)."""
    pattern = re.compile(rf"(?m)^  {re.escape(key)} .*$")
    assert len(pattern.findall(block)) == 1, (key, block)
    return pattern.sub(f"  {key} {value}", block)


def from_the_face(blocks: list[str]) -> list[str]:
    """Surfaces 7 and 8 rewritten so that the break to the vertex is at the face."""
    face, vertex_break = blocks[8], blocks[9]  # blocks[0] is the header
    assert "COMM at the face" in face and "COMM to the parent's vertex" in vertex_break
    assert "PARM 2 -50.0" in vertex_break and "PARM 3 90.0" in vertex_break
    blocks = list(blocks)
    blocks[8] = set_line(face, "DISZ", "0")
    vertex_break = set_line(vertex_break, "PARM 2", "100.0")
    vertex_break = set_line(vertex_break, "PARM 6", "1")
    blocks[9] = set_line(vertex_break, "DISZ", "50.0")
    return blocks


def face_other_side(blocks: list[str]) -> list[str]:
    """The face's aperture moved to y = +100 on surface 9."""
    blocks = list(blocks)
    assert "OBDC 0 -100.0" in blocks[10]
    blocks[10] = blocks[10].replace("OBDC 0 -100.0", "OBDC 0 100.0")
    return blocks


def write_oap_after_a_fold() -> None:
    """Write ``oap_stop_filled_collimating/probes/oap_after_a_fold.zmx``."""
    bench = Bench.from_project(LONE_OAP / "oap_stop_filled_collimating.raycrafter")
    bench.insert_mirror(z_mm=FOLD_Z_MM, incidence_deg=45.0)
    (LONE_OAP / "probes").mkdir(exist_ok=True)
    with warnings.catch_warnings():  # what a ZMX file cannot hold: known
        warnings.simplefilter("ignore")
        bench.save_zmx(LONE_OAP / "probes" / "oap_after_a_fold.zmx")


def main() -> None:
    """Write ``probes/pse_<name>.zmx`` for each probe, removing the older probes, and
    ``oap_after_a_fold``."""
    probes = DESIGN / "probes"
    probes.mkdir(exist_ok=True)
    for old in probes.glob("*.zmx"):
        old.unlink()
    blocks = surface_blocks(EXPORT.read_text())
    for name, rewrite in (("from_the_face", from_the_face), ("face_other_side", face_other_side)):
        (probes / f"pse_{name}.zmx").write_text("".join(rewrite(blocks)))
    write_oap_after_a_fold()


if __name__ == "__main__":
    main()
