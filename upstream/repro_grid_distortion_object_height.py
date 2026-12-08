"""Evaluation issue 44: distortion analyses treat fields given as heights in mm as angles in degrees.

Standalone reproduction (needs only Optiland). Run it against the pinned Optiland (0.6.3):

    uv run python upstream/repro_grid_distortion_object_height.py

Three checks:

1. An ideal lens with object-height fields. It has no distortion, so every number should be 0.
2. An ideal lens with paraxial-image-height fields and the object at infinity. f-tan should be 0.
   f-theta should be tan(a) / a - 1 at the field angle a, as a perfect lens maps tan(a) linearly.
3. Two achromats with object-height fields. OpticStudio 2024 R1.03 gives 0.1508 %.
"""

import warnings

import numpy as np
from optiland.analysis import Distortion, GridDistortion
from optiland.optic import Optic

warnings.filterwarnings("ignore")

KINDS = ("f-tan", "f-theta")


def ideal_lens(field_type: str, object_distance_mm: float, field_mm: float) -> Optic:
    """An ideal lens (f = 50 mm), imaging at infinite or unit-magnification conjugates."""
    optic = Optic()
    optic.surfaces.add(index=0, radius=np.inf, thickness=object_distance_mm)
    image_distance_mm = 50.0 if np.isinf(object_distance_mm) else 100.0
    optic.surfaces.add(
        index=1, surface_type="paraxial", f=50.0, thickness=image_distance_mm, is_stop=True
    )
    optic.surfaces.add(index=2)
    optic.set_aperture("EPD", 4.0)
    optic.fields.set_type(field_type)
    optic.fields.add(y=0.0)
    optic.fields.add(y=field_mm)
    optic.wavelengths.add(0.555, is_primary=True)
    return optic


def two_achromats() -> Optic:
    """AC254-100-A then AC254-050-A, a point object 95 mm in front, object heights 0 and 5 mm."""
    surfaces = [  # radius (mm), thickness (mm), glass
        (62.75, 4.0, "N-BK7"),
        (-45.71, 2.5, "SF5"),
        (-128.23, 10.0, "air"),
        (33.34, 9.0, "N-BAF10"),
        (-22.28, 2.5, "SF10"),
        (-291.07, 43.9, "air"),
    ]
    optic = Optic()
    optic.surfaces.add(index=0, radius=np.inf, thickness=95.0)
    for number, (radius, thickness, material) in enumerate(surfaces, start=1):
        optic.surfaces.add(
            index=number,
            radius=radius,
            thickness=thickness,
            material=material,
            is_stop=(number == 1),
        )
    optic.surfaces.add(index=7)
    optic.set_aperture("objectNA", 0.05)
    optic.fields.set_type("object_height")
    optic.fields.add(y=0.0)
    optic.fields.add(y=5.0)
    optic.wavelengths.add(0.555, is_primary=True)
    return optic


def largest_grid_distortion(optic: Optic, kind: str) -> float:
    """The largest grid distortion, in percent."""
    analysis = GridDistortion(optic, num_points=11, distortion_type=kind)
    return float(analysis.data["max_distortion"])


print("1. Ideal lens, object height, grid distortion (should be 0)")
for height_mm in (1.0, 5.0, 20.0):
    row = [
        f"{kind} {largest_grid_distortion(ideal_lens('object_height', 100.0, height_mm), kind):8.4f} %"
        for kind in KINDS
    ]
    print(f"   height {height_mm:5.1f} mm:  " + "   ".join(row))

print("2. Ideal lens, paraxial image height, object at infinity, distortion at the edge")
for height_mm in (5.0, 20.0):
    angle = np.arctan(height_mm / 50.0)
    row = []
    for kind in KINDS:
        optic = ideal_lens("paraxial_image_height", np.inf, height_mm)
        edge = float(Distortion(optic, distortion_type=kind).data[0][-1])
        row.append(f"{kind} {edge:8.4f} %")
    expected = 100.0 * (np.tan(angle) / angle - 1.0)
    print(
        f"   height {height_mm:5.1f} mm:  "
        + "   ".join(row)
        + f"   (should be 0 and {expected:.4f} %)"
    )

print("3. Two achromats, object height 5 mm, grid distortion (Zemax: 0.1508 %)")
print(
    "   "
    + "   ".join(f"{kind} {largest_grid_distortion(two_achromats(), kind):.4f} %" for kind in KINDS)
)
