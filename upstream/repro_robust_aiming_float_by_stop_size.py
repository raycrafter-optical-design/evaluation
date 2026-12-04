"""Evaluation issue 66: robust ray aiming crashes (TypeError) when the aperture is float_by_stop_size (easy PR)

Standalone reproduction. Run it against the pinned Optiland (0.6.3):

    uv run python upstream/repro_robust_aiming_float_by_stop_size.py
"""

from optiland.optic import Optic

lens = Optic()
lens.surfaces.add(index=0, radius=float("inf"), thickness=float("inf"))
lens.surfaces.add(index=1, radius=50.0, thickness=5.0, material="N-BK7")
lens.surfaces.add(index=2, radius=-50.0, thickness=20.0)
lens.surfaces.add(index=3, thickness=60.0, is_stop=True)  # stop in air behind the lens
lens.surfaces.add(index=4)
lens.set_aperture("float_by_stop_size", 6.0)
lens.fields.set_type("angle")
lens.fields.add(y=0.0)
lens.fields.add(y=5.0)
lens.wavelengths.add(0.55, is_primary=True)

lens.ray_tracer.set_aiming("paraxial")
print(lens.trace_generic(0.0, 1.0, 0.0, 0.0, 0.55).y)  # works
lens.ray_tracer.set_aiming("robust")
print(lens.trace_generic(0.0, 1.0, 0.0, 0.0, 0.55).y)  # TypeError
