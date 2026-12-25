"""Optiland's ZMX reader and writer do not follow a COORDBRK's order of tilts and decenters.

With order flag (PARM 6) 0, Zemax decenters, then tilts about X, the new Y and the new Z:
the axes turn by Rx @ Ry @ Rz. With any other value it tilts about Z, the new Y and the new
X, then decenters (OpticStudio User's Manual, "The order flag"). Optiland's CoordinateSystem
turns by Rz @ Ry @ Rx. The reader (ZemaxToOpticConverter._consume_coordinate_break) passes
the file's three tilts to it as they are and ignores the flag, and the writer
(OpticToZemaxConverter) writes CoordinateSystem's angles as order-0 tilts, both in front of a
tilted surface and, negated, behind it. The two orders agree only when at most one tilt is
non-zero.

Two off-axis parabolas (a conic -1 mirror, in axes moved to its vertex) are written as .zmx
text and read with optiland.fileio.load_zemax_file. Each is also built with Optiland's Python
API from the same frames (Euler angles of the intended turn, in Optiland's own order). The
right answer is analytic. Needs only numpy, scipy and optiland.
"""

import tempfile
import warnings
from importlib.metadata import version
from pathlib import Path

import numpy as np
from optiland.fileio import load_zemax_file, save_zemax_file
from optiland.optic import Optic
from optiland.rays import RealRays
from scipy.spatial.transform import Rotation

F = 25.4  # focal length of the parent paraboloid, mm
CURV = -1.0 / (2.0 * F)  # sag z = CURV r^2 / 2: the bowl opens towards -z of its own axes
HEADER = (
    "VERS 240000 3 0\nMODE SEQ\nUNIT MM X W X CM MR CPMM\nENPD 10\nWAVM 1 0.55 1\nPWAV 1\n"
    "FTYP 0 0 1 1 0 0 0\nXFLN 0\nYFLN 0\n"
)


def turn(tilts_deg):
    """The turn of the axes by a break's tilts: about x, then the new y, then the new z."""
    return Rotation.from_euler("XYZ", tilts_deg, degrees=True).as_matrix()  # Rx @ Ry @ Rz


def tilts_of(rotation):
    """The tilts (degrees) of a break that turns the axes by ``rotation`` (inverse of turn)."""
    with warnings.catch_warnings():
        warnings.simplefilter("ignore")  # gimbal lock at 90 degrees: scipy's pick is exact
        return tuple(Rotation.from_matrix(rotation).as_euler("XYZ", degrees=True))


def system(mirror_origin, mirror_axes, hit, image_axes, image_origin):
    """The breaks that put a mirror's frame, then the image frame, where we want them.

    Frames are in the global axes (the object is at the origin, z along the path); axes are
    3x3 matrices whose columns are the frame's x, y and z. The mirror's frame is reached by a
    break from the object, the point ``hit`` on it by a decentre in the mirror's frame, and
    the image plane by a tilt and a thickness along its z. Returns the surface list as
    (kind, parameters), the Zemax way, and the frame of each surface.
    """
    along_z_before = mirror_origin[2]  # the object's thickness takes us to the vertex's plane
    first = ("break", mirror_origin[0], mirror_origin[1], tilts_of(mirror_axes), 0.0)
    local = mirror_axes.T @ (hit - mirror_origin)  # the hit point in the mirror's axes
    to_image = image_axes.T @ (image_origin - hit)
    assert np.allclose(to_image[:2], 0.0), "the image plane's z must go through the hit point"
    second = ("break", local[0], local[1], tilts_of(mirror_axes.T @ image_axes), to_image[2])
    return along_z_before, first, local[2], second


def clean(value):
    """A number as the file writes it: rounded, no -0, no 89.99999999999999."""
    return repr(round(float(value), 9) + 0.0)


def zmx_text(along_z_before, first, mirror_thickness, second):
    """The .zmx text: object, break, mirror, break, image."""

    def block(number, lines):
        return "\n".join([f"SURF {number}", *lines]) + "\n"

    def coordinate_break(spec):
        _, dx, dy, tilts, thickness = spec
        parameters = [
            f"  PARM {n} {clean(value)}" for n, value in enumerate((dx, dy, *tilts, 0), 1)
        ]
        return ["  TYPE COORDBRK", *parameters, f"  DISZ {clean(thickness)}"]

    mirror = [
        "  TYPE STANDARD",
        f"  CURV {CURV!r}",
        "  CONI -1",
        "  GLAS MIRROR 0 0 1.5 40 0 0 0 0 0 0",
        f"  DISZ {clean(mirror_thickness)}",
    ]
    return HEADER + "".join(
        [
            block(0, ["  TYPE STANDARD", "  CURV 0.0", f"  DISZ {clean(along_z_before)}"]),
            block(1, coordinate_break(first)),
            block(2, mirror),
            block(3, coordinate_break(second)),
            block(4, ["  TYPE STANDARD", "  CURV 0.0", "  DISZ 0.0"]),
        ]
    )


def frames(along_z_before, first, mirror_thickness, second):
    """Where the file puts the mirror and the image plane, as (origin, axes) of each, by
    Zemax's rules: a break decentres in the old axes, turns them, then the thickness is
    taken along the new z."""
    _, dx, dy, tilts, _ = first
    mirror_axes = turn(tilts)
    mirror_origin = np.array([0.0, 0.0, along_z_before]) + [dx, dy, 0.0]
    _, dx, dy, tilts, thickness = second
    hit = mirror_origin + mirror_axes @ [dx, dy, mirror_thickness]
    image_axes = mirror_axes @ turn(tilts)
    return (mirror_origin, mirror_axes), (hit + image_axes @ [0, 0, thickness], image_axes)


def read_zmx(text):
    """Optiland's reader on this text (its "gimbal lock" warning is silenced)."""
    with tempfile.TemporaryDirectory() as folder:
        path = Path(folder) / "system.zmx"
        path.write_text(text)
        with warnings.catch_warnings():
            warnings.simplefilter("ignore")
            return load_zemax_file(str(path))


def build_with_api(mirror_frame, image_frame):
    """The same system by Optiland's API: each surface is given its frame, as the reader does
    (position, and the Euler angles of its turn in Optiland's order, Rz @ Ry @ Rx)."""
    optic = Optic()
    optic.surfaces.add(index=0, thickness=0.0)
    for index, (origin, axes), radius, mirror in (
        (1, mirror_frame, 1.0 / CURV, True),
        (2, image_frame, np.inf, False),
    ):
        with warnings.catch_warnings():
            warnings.simplefilter("ignore")
            rx, ry, rz = Rotation.from_matrix(axes).as_euler("xyz")
        optic.surfaces.add(
            index=index,
            radius=radius,
            conic=-1.0 if mirror else 0.0,
            material="mirror" if mirror else "air",
            x=origin[0],
            y=origin[1],
            z=origin[2],
            rx=rx,
            ry=ry,
            rz=rz,
        )
    optic.set_aperture("EPD", 10.0)
    optic.fields.set_type("angle")
    optic.fields.add(y=0.0)
    optic.wavelengths.add(0.55, is_primary=True)
    return optic


def trace(optic, start, direction):
    """Trace rays from ``start`` along ``direction`` (N x 3); return the hits on the last
    surface and the directions after it, in the global axes."""
    count = len(start)
    rays = RealRays(*start.T, *direction.T, np.ones(count), np.full(count, 0.55))
    with warnings.catch_warnings():
        warnings.simplefilter("ignore")
        optic.surfaces.trace(rays)
    last = optic.surfaces[-1]
    hits = np.column_stack([np.asarray(last.x), np.asarray(last.y), np.asarray(last.z)])
    out = np.column_stack([np.asarray(last.L), np.asarray(last.M), np.asarray(last.N)])
    return hits, out


def return_break_residual():
    """A break of order 0 and then its negated values with order flag 1 undo each other.
    Return how far the image surface's frame is from the global one."""
    values = (1.0, 2.0, 30.0, 40.0, 50.0)

    def block(number, lines):
        return "\n".join([f"SURF {number}", *lines]) + "\n"

    def coordinate_break(parameters):
        lines = [f"  PARM {n} {value}" for n, value in enumerate(parameters, 1)]
        return ["  TYPE COORDBRK", *lines, "  DISZ 0.0"]

    plane = ["  TYPE STANDARD", "  CURV 0.0", "  DISZ 0.0"]
    text = HEADER + "".join(
        [
            block(0, plane),
            block(1, coordinate_break((*values, 0))),
            block(2, coordinate_break((*(-value for value in values), 1))),
            block(3, plane),
        ]
    )
    origin, axes = read_zmx(text).surfaces[-1].geometry.cs.get_effective_transform()
    return np.abs(np.asarray(origin)).max(), np.abs(np.asarray(axes) - np.eye(3)).max()


def zemax_turn(tilts_deg, order_flag):
    """The turn Zemax gives the axes for a break's tilts and order flag."""
    if order_flag == 0:
        return turn(tilts_deg)
    return Rotation.from_euler("ZYX", tilts_deg[::-1], degrees=True).as_matrix()


def written_turns():
    """Save a surface tilted about three axes and apply Zemax's rules to the file's breaks.
    Return how far Zemax's axes are from Optiland's at the surface and behind it."""
    angles = (0.3, 0.4, 0.2)  # radians, CoordinateSystem's rx, ry, rz
    optic = Optic()
    optic.surfaces.add(index=0, thickness=np.inf)
    optic.surfaces.add(index=1, thickness=5.0, is_stop=True)
    optic.surfaces.add(index=2, thickness=0.0, rx=angles[0], ry=angles[1], rz=angles[2])
    optic.surfaces.add(index=3)
    optic.set_aperture("EPD", 2.0)
    optic.fields.set_type("angle")
    optic.fields.add(y=0.0)
    optic.wavelengths.add(0.55, is_primary=True)
    with tempfile.TemporaryDirectory() as folder:
        path = Path(folder) / "tilted.zmx"
        with warnings.catch_warnings():
            warnings.simplefilter("ignore")
            save_zemax_file(optic, str(path))
        data = path.read_bytes()
    text = data.decode("utf-16" if data[:2] in (b"\xff\xfe", b"\xfe\xff") else "utf-8")
    breaks = []
    for block in text.split("SURF ")[1:]:
        if "COORDBRK" not in block:
            continue
        parameters = dict.fromkeys(range(1, 7), 0.0)  # a zero PARM is not written
        for line in block.splitlines():
            words = line.split()
            if words[:1] == ["PARM"]:
                parameters[int(words[1])] = float(words[2])
        breaks.append(zemax_turn([parameters[n] for n in (3, 4, 5)], parameters[6]))
    wanted = Rotation.from_euler("xyz", angles).as_matrix()
    in_front, behind = breaks
    return np.abs(in_front - wanted).max(), np.abs(in_front @ behind - np.eye(3)).max()


def axes_from(z_axis, x_hint):
    """Right-handed axes with the given z; x as near x_hint as possible."""
    z_axis = np.asarray(z_axis, float) / np.linalg.norm(z_axis)
    y_axis = np.cross(z_axis, x_hint)
    y_axis /= np.linalg.norm(y_axis)
    return np.column_stack([np.cross(y_axis, z_axis), y_axis, z_axis])


if __name__ == "__main__":
    import sys

    print("optiland", version("optiland"))
    show_files = "--show-zmx" in sys.argv  # print the .zmx text of each case

    # ----- Case 1: collimating OAP. A point source at the parent's focus (the origin) ------
    # Rays go along +z (within +-0.15) to a point P = (0, 0, 2F) 2F from the focus. The parent's
    # axis is along x and it opens towards the source: vertex (-F, 0, 0), z of its own axes
    # = -x. By the focus-directrix property every ray leaves along +x.
    print("\nCase 1: collimating OAP, point source at the focus. Rays should all leave along +x")
    slopes = np.random.default_rng(0).uniform(-0.15, 0.15, size=(40, 2))
    direction = np.column_stack([slopes, np.ones(40)])
    direction /= np.linalg.norm(direction, axis=1)[:, None]
    start = np.zeros((40, 3))
    vertex, hit = np.array([-F, 0, 0.0]), np.array([0, 0, 2 * F])
    for roll_deg in (0.0, -90.0):
        # the parent's z is -x either way; the roll about it is free (the paraboloid is round)
        mirror_axes = turn((roll_deg, -90.0, 0.0))
        assert np.allclose(mirror_axes[:, 2], [-1, 0, 0])
        image_axes = axes_from([-1, 0, 0], [0, 0, 1])  # a plane across the outgoing light
        spec = system(vertex, mirror_axes, hit, image_axes, hit + [2 * F, 0, 0])
        text = zmx_text(*spec)
        if show_files:
            print(text)
        mirror_frame, image_frame = frames(*spec)
        tilts = spec[1][3]
        print(
            f"\n  first break tilts (x, y, z): {tilts[0] + 0.0:.0f}, {tilts[1] + 0.0:.0f}, {tilts[2] + 0.0:.0f}"
        )
        for label, optic in (
            ("reader (.zmx)", read_zmx(text)),
            ("Python API", build_with_api(mirror_frame, image_frame)),
        ):
            _, out = trace(optic, start, direction)
            print(
                f"    {label:<14} largest error of an outgoing direction: "
                f"{np.abs(out - [1, 0, 0]).max():.2e}"
            )

    # ----- Case 2: focusing OAP, turned about the path's axis ------------------------------
    # A beam along +z, parallel to the parent's axis, which is offset by 2F in the direction
    # `turn` (azimuth) from the path's axis; the vertex is at z = 2F. Every ray should pass
    # through the focus, at the parent's axis, F before the vertex.
    print("\nCase 2: focusing OAP, light parallel to the parent's axis, image plane at the focus")
    disc = np.random.default_rng(1).uniform(-4, 4, size=(60, 2))
    disc = disc[np.hypot(*disc.T) < 4]
    start = np.column_stack([disc, np.zeros(len(disc))])
    direction = np.tile([0.0, 0.0, 1.0], (len(disc), 1))
    for azimuth_deg in (0.0, 45.0):
        azimuth = np.radians(azimuth_deg)
        offset = 2 * F * np.array([np.cos(azimuth), np.sin(azimuth), 0.0])
        vertex = np.array([-offset[0], -offset[1], 2 * F])  # the parent's axis, offset from ours
        hit = np.array([0, 0, 2 * F - (2 * F) ** 2 / (4 * F)])  # on the path's axis, on the face
        focus = vertex + [0, 0, -F]
        reflected = (focus - hit) / np.linalg.norm(focus - hit)
        mirror_axes = np.eye(3)
        image_axes = axes_from(reflected, [0, 0, 1])
        spec = system(vertex, mirror_axes, hit, image_axes, focus)
        text = zmx_text(*spec)
        if show_files:
            print(text)
        mirror_frame, image_frame = frames(*spec)
        tilts = spec[3][3]
        print(
            f"\n  azimuth {azimuth_deg:.0f} deg; the last break's tilts (x, y, z): "
            f"{tilts[0]:.1f}, {tilts[1]:.1f}, {tilts[2]:.1f}"
        )
        for label, optic in (
            ("reader (.zmx)", read_zmx(text)),
            ("Python API", build_with_api(mirror_frame, image_frame)),
        ):
            hits, _ = trace(optic, start, direction)
            rms_um = 1000 * np.sqrt(np.mean(np.sum((hits - focus) ** 2, axis=1)))
            print(f"    {label:<14} RMS distance of the hits from the focus: {rms_um:.4g} um")

    # ----- Case 3: the order flag. The way back from a compound break -----------------------
    print("\nCase 3: break (1, 2; 30, 40, 50 deg), then its negated values with order flag 1")
    position, axes = return_break_residual()
    print(f"    reader (.zmx)  left over: position {position:.2e} mm, axes {axes:.2e}")

    # ----- Case 4: the writer ---------------------------------------------------------------
    print("\nCase 4: save a surface tilted about three axes, apply Zemax's order to the file")
    at_surface, behind = written_turns()
    print(
        f"    writer (.zmx)  axes wrong by {at_surface:.2e} at the surface, {behind:.2e} behind it"
    )
