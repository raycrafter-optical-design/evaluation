"""The Diesel2p at rest traced by plain Snell's law from the published tables, against RayCrafter.

An independent check of the design ``diesel2p`` that needs no Zemax, and does not replace it: it
sees typing errors, wrong glasses and wrong gaps, not the galvos' tilts, the clipping or the
diffraction numbers. The tables, the glass formulas and the trace here are written out again and
share no code with RayCrafter or Optiland, which are imported only for the comparison at the end.

With both galvos at rest their mirrors only turn the light by 90 degrees, so the path is a straight
line of lenses. A collimated 8 mm beam is traced to the image plane, 0.5 mm deep in sea water: the
ray along the axis, and rays out to the edge of the pupil. The beam's shape is the same all round.

Sources: the tables of Yu et al. 2021, Nature Communications 12, 6639,
doi 10.1038/s41467-021-26736-4, Supplementary Figures 2 to 4 (CC BY 4.0). The glasses are
Sellmeier's formula with the makers' coefficients (Ohara, Schott); sea water is the formula of
Zemax's MISC catalogue.

Run from the repository root::

    uv run python -m evaluation_tools.from_raycrafter.diesel2p_snell_check
"""

from __future__ import annotations

import math

import numpy as np

WAVELENGTH_UM = 0.91
BEAM_RADIUS_MM = 4.0
HEIGHTS_OF_EDGE = (0.0, 0.25, 0.5, 0.75, 1.0)  # of the beam's radius
AGREE_MM = 1e-9  # both traces are exact: only rounding is left
AGREE_WAVES = 1e-5

# Sellmeier: n^2 = 1 + sum(B L^2 / (L^2 - C)), L in um: (B1, B2, B3, C1, C2, C3)
SELLMEIER = {
    "S-PHM52": (1.0996655, 0.478125422, 1.13214074, 0.0132718559, -0.000601649685, 130.595472),
    "S-LAH53": (1.91811619, 0.253724399, 1.39473885, 0.0102147684, 0.0433176011, 101.938021),
    "S-TIH6": (1.77227611, 0.34569125, 2.40788501, 0.0131182633, 0.0614479619, 200.753254),
    "S-TIH53": (1.87904886, 0.369719775, 2.33730863, 0.014412177, 0.063881799, 182.66818),
    "S-FPL51": (1.17010505, 0.0475710783, 0.763832445, 0.00616203924, 0.0263372876, 141.882642),
    "N-SF57": (1.87543831, 0.37375749, 2.30001797, 0.0141749518, 0.0640509927, 177.389795),
    "N-BK7": (1.03961212, 0.231792344, 1.01046945, 0.00600069867, 0.0200179144, 103.560653),
    "N-SK2": (1.28189012, 0.257738258, 0.96818604, 0.0072719164, 0.0242823527, 110.377773),
    "LF5": (1.28035628, 0.163505973, 0.893930112, 0.00929854416, 0.0449135769, 110.493685),
}
# Schott's older formula: n^2 = a0 + a1 L^2 + a2 L^-2 + a3 L^-4 + a4 L^-6 + a5 L^-8
SEA_WATER = (
    1.78736713,
    -0.0165099148,
    0.00147685351,
    0.00140145252,
    -0.000162869896,
    8.41096684e-6,
)

FLAT = math.inf
# (radius, thickness, what is behind it) in mm; the lenses of the scan lens are those of the
# relay's first half, and the relay's second half is its first turned round.
RELAY_HALF = [
    (-28.758, 18.905, "S-PHM52"),
    (-15.850, 11.727, "N-SF57"),
    (-35.283, 0.25, "air"),
    (92.835, 14.141, "N-SF57"),
    (36.302, 25.009, "S-LAH53"),
    (-73.561, 39.995, "air"),
    (-29.129, 15.824, "N-SF57"),
    (-36.881, 9.427, "N-BK7"),
]
SURFACES = [
    *RELAY_HALF,
    (-46.980, 20.0, "air"),
    (46.980, 9.427, "N-BK7"),
    (36.881, 15.824, "N-SF57"),
    (29.129, 39.995, "air"),
    (73.561, 25.009, "S-LAH53"),
    (-36.302, 14.141, "N-SF57"),
    (-92.835, 0.25, "air"),
    (35.283, 11.727, "N-SF57"),
    (15.850, 18.905, "S-PHM52"),
    (28.758, 2 * (15.458 + 1.937), "air"),  # to the Y galvo and on to the scan lens
    *RELAY_HALF,
    (-46.980, 30.0, "air"),
    (FLAT, 75.0, "N-BK7"),  # the cube
    (FLAT, 110.032, "air"),
    (-54.856, 19.753, "N-BK7"),  # the tube lens
    (-94.92, 0.25, "air"),
    (471.246, 25.0, "S-PHM52"),
    (-117.056, 11.366, "LF5"),
    (-134.483, 129.824, "air"),
    (119.545, 4.991, "LF5"),
    (53.014, 24.765, "S-FPL51"),
    (167.417, 150.0 - 13.53, "air"),
    (-39.472, 14.678, "S-TIH6"),  # the objective
    (121.92, 11.247, "air"),
    (299.796, 15.845, "N-SK2"),
    (-68.377, 29.202, "air"),
    (340.055, 25.0, "N-SK2"),
    (-87.103, 1.379, "air"),
    (118.661, 25.0, "S-PHM52"),
    (-65.237, 7.171, "S-TIH53"),
    (352.311, 7.637, "air"),
    (47.688, 20.378, "S-PHM52"),
    (102.060, 17.002, "air"),
    (37.297, 23.286, "S-TIH53"),
    (30.348, 1.695 + 8.0, "air"),
    (FLAT, 0.15, "N-BK7"),  # the coverslip
    (FLAT, 0.5, "sea water"),
]
GALVO_TO_FIRST_LENS_MM = 15.458 + 1.937


def refractive_index(medium: str) -> float:
    """The index of a glass, of sea water or of air (1) at ``WAVELENGTH_UM``."""
    squared = WAVELENGTH_UM**2
    if medium == "air":
        return 1.0
    if medium == "sea water":
        a = SEA_WATER
        powers = (1.0, squared, squared**-1, squared**-2, squared**-3, squared**-4)
        return math.sqrt(sum(factor * power for factor, power in zip(a, powers, strict=True)))
    b1, b2, b3, c1, c2, c3 = SELLMEIER[medium]
    terms = ((b1, c1), (b2, c2), (b3, c3))
    return math.sqrt(1.0 + sum(b * squared / (squared - c) for b, c in terms))


def trace(height_mm: float) -> tuple[float, float, float]:
    """A ray that starts parallel to the axis at this height, at the X galvo.

    Returns
    -------
    tuple of float
        Its height on the image plane (mm), the sine of its angle there, and its optical path
        from the X galvo to the image plane (mm).
    """
    y, z = height_mm, 0.0  # from the vertex of the surface that comes next, once moved there
    direction_y, direction_z = 0.0, 1.0
    index, path = 1.0, 0.0
    z -= GALVO_TO_FIRST_LENS_MM
    for radius, thickness, medium in SURFACES:
        curvature = 0.0 if math.isinf(radius) else 1.0 / radius
        # Where the ray meets the sphere: c (y^2 + z^2) - 2 z = 0
        half_b = curvature * (y * direction_y + z * direction_z) - direction_z
        constant = curvature * (y * y + z * z) - 2.0 * z
        distance = constant / (-half_b + math.sqrt(half_b * half_b - curvature * constant))
        y, z = y + distance * direction_y, z + distance * direction_z
        path += index * distance
        normal_y, normal_z = -curvature * y, 1.0 - curvature * z
        next_index = refractive_index(medium)
        ratio = index / next_index
        cos_in = normal_y * direction_y + normal_z * direction_z
        cos_out = math.sqrt(1.0 - ratio * ratio * (1.0 - cos_in * cos_in))
        bend = cos_out - ratio * cos_in
        direction_y = ratio * direction_y + bend * normal_y
        direction_z = ratio * direction_z + bend * normal_z
        index, z = next_index, z - thickness
    distance = -z / direction_z
    return y + distance * direction_y, direction_y, path + index * distance


def path_error_waves(rays: list[tuple[float, float, float]]) -> list[float]:
    """Each ray's path less the axial ray's, as an error against a sphere about the axial image
    point: the path is taken back along the ray to where it is square to that point."""
    index = refractive_index("sea water")
    axial = rays[0][2]
    return [1000.0 * (path - index * y * sine - axial) / WAVELENGTH_UM for y, sine, path in rays]


def main() -> int:
    """Print both programs' rays at rest and whether they agree."""
    # Only the comparison needs RayCrafter
    from raycrafter.core.optic_builder import build_optic
    from raycrafter.core.ray_launch import launch_rays, trace_rays

    from evaluation_tools.from_raycrafter.diesel2p_designs import diesel2p

    state = diesel2p().state()
    rest = next(field for field in state.fields if field.scan_angles_deg == (0.0, 0.0))
    optic = build_optic(state)
    share = np.array(HEIGHTS_OF_EDGE)
    traced = trace_rays(optic, launch_rays(state, rest, optic, np.zeros_like(share), share))
    theirs_mm = np.hypot(np.asarray(traced.x), np.asarray(traced.y))
    path = np.asarray(traced.opd, dtype=float)
    sine = np.hypot(np.asarray(traced.L), np.asarray(traced.M))

    rays = [trace(BEAM_RADIUS_MM * height) for height in HEIGHTS_OF_EDGE]
    errors = path_error_waves(rays)
    print(
        "ray at (mm)  on image (um)   RayCrafter (um)   sine       RayCrafter  path error (waves)"
    )
    worst_mm = worst_path = 0.0
    for number, (y, sin_angle, own_path) in enumerate(rays):
        gap = abs(abs(y) - theirs_mm[number])
        path_gap = 1000 * abs((own_path - rays[0][2]) - (path[number] - path[0])) / WAVELENGTH_UM
        worst_mm, worst_path = max(worst_mm, gap), max(worst_path, path_gap)
        print(
            f"{BEAM_RADIUS_MM * HEIGHTS_OF_EDGE[number]:10.2f} {1000 * abs(y):14.7f} "
            f"{1000 * theirs_mm[number]:16.7f} {abs(sin_angle):12.8f} {sine[number]:12.8f} "
            f"{errors[number]:12.5f}"
        )
    print(f"largest difference: {worst_mm:.2g} mm, {worst_path:.2g} waves of path")
    agree = worst_mm < AGREE_MM and worst_path < AGREE_WAVES
    print("AGREE" if agree else "DIFFER")
    return 0 if agree else 1


if __name__ == "__main__":
    raise SystemExit(main())
