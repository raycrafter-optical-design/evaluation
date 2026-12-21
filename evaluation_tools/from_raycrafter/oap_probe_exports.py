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

Probe 2 (run 2026-12-21) showed the fold is the cause: after it, Zemax met the lone parabola
behind the ray too. Zemax seems to choose between the two crossings by the side of the surface
the ray comes from, and after an odd number of reflections it expects the other side. So probe
3 writes ``*_axis_reversed``: each file with the parabola's own axes turned 180 degrees about x
(``flip_parent_axes``): the same mirror, its z axis the other way, so that the face is on the
side Zemax expects.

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


def turned_half(angle_deg: float) -> float:
    """``angle_deg`` + 180 degrees, in (-180, 180]."""
    turned = (angle_deg + 180.0) % 360.0
    return turned - 360.0 if turned > 180.0 else turned


def flip_parent_axes(blocks: list[str], vertex_break: int) -> list[str]:
    """The off-axis parabola whose break to the vertex is ``blocks[vertex_break]`` (then the
    mirror, then the break onto the path) with its axes turned 180 degrees about x: y and z
    reversed. The break to the vertex tilts 180 degrees more about x; the mirror's curvature,
    thickness and aperture offset in y change sign; the break onto the path decenters the other
    way and tilts 180 degrees more about x, which brings the axes after it back to the export's.
    Only breaks that tilt about x alone are handled."""
    blocks = list(blocks)
    to_vertex, mirror, onto = blocks[vertex_break : vertex_break + 3]
    assert "COMM to the parent's vertex" in to_vertex and "COMM onto the path" in onto
    for each in (to_vertex, onto):
        assert re.search(r"(?m)^  PARM 4 0$", each) and re.search(r"(?m)^  PARM 5 0$", each)

    def number(block: str, key: str) -> float:
        return float(re.search(rf"(?m)^  {key} (\S+)", block).group(1))

    to_vertex = set_line(to_vertex, "PARM 3", repr(turned_half(number(to_vertex, "PARM 3"))))
    curvature = re.search(r"(?m)^  CURV (\S+)(.*)$", mirror)
    mirror = mirror.replace(
        curvature.group(0), f"  CURV {-float(curvature.group(1))!r}{curvature.group(2)}"
    )
    mirror = set_line(mirror, "DISZ", repr(-number(mirror, "DISZ")))
    offset_x, offset_y = re.search(r"(?m)^  OBDC (\S+) (\S+)$", mirror).groups()
    mirror = set_line(mirror, "OBDC", f"{offset_x} {-float(offset_y)!r}")
    onto = set_line(onto, "PARM 2", repr(-number(onto, "PARM 2")))
    onto = set_line(onto, "PARM 3", repr(turned_half(number(onto, "PARM 3"))))
    blocks[vertex_break : vertex_break + 3] = [to_vertex, mirror, onto]
    return blocks


def write_oap_after_a_fold() -> None:
    """Write ``oap_stop_filled_collimating/probes/oap_after_a_fold.zmx``."""
    bench = Bench.from_project(LONE_OAP / "oap_stop_filled_collimating.raycrafter")
    bench.insert_mirror(z_mm=FOLD_Z_MM, incidence_deg=45.0)
    (LONE_OAP / "probes").mkdir(exist_ok=True)
    with warnings.catch_warnings():  # what a ZMX file cannot hold: known
        warnings.simplefilter("ignore")
        bench.save_zmx(LONE_OAP / "probes" / "oap_after_a_fold.zmx")
    blocks = surface_blocks((LONE_OAP / "probes" / "oap_after_a_fold.zmx").read_text())
    (LONE_OAP / "probes" / "oap_after_a_fold_axis_reversed.zmx").write_text(
        "".join(flip_parent_axes(blocks, 6))  # surface 5, the break to the vertex
    )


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
    # OAP 1 alone: OAP 2 comes after two reflections, which Zemax traces right.
    (probes / "pse_axis_reversed.zmx").write_text("".join(flip_parent_axes(blocks, 9)))
    write_oap_after_a_fold()


if __name__ == "__main__":
    main()
