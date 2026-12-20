"""A second opinion on Zemax's FFT MTF far from focus, for ``make_zemax_reference.py``
(raycrafter #440).

Far from focus the MTF swings by several hundredths within a few cycles/mm. There RayCrafter's
MTF checked frequency by frequency (as it is for cylindrical lenses, #400) differed from Zemax's
FFT MTF by 0.01 to 0.07 on six fields, while doubling RayCrafter's sampling moved it by less than
0.003 (raycrafter #440, 2026-12-20). Zemax's FFT MTF samples the pupil on a fixed grid, which
these wavefronts may outrun. This step asks Zemax, for the chosen fields only, for:

- its Huygens MTF (``HuygensMtf``): the transform of the Huygens PSF, which makes no assumption
  about the pupil. Its frequency step is 1 / (the image window), so the window is set from the
  field's spot (``huygens_image_delta_um`` times the image sampling, a few times the spot's
  diameter);
- its FFT MTF again on a finer pupil (``fft_pupil``): if that moves towards the Huygens MTF, the
  design's own FFT MTF was under-sampled.

Opt-in, in a design's ``zemax_analyses.json`` (added to a run that exists with
``--only mtf_reference``)::

    "mtf_reference": {"fields": [2], "huygens_pupil": "S_512x512", "huygens_image": "S_512x512",
                      "huygens_image_delta_um": [2.0], "fft_pupil": "S_2048x2048",
                      "reason": "..."}

``fields`` are Zemax's field numbers (from 1); ``huygens_image_delta_um`` has one value for each
of them; ``mtf_max_per_mm`` (optional, else the design's) keeps the curves below the Huygens
image's Nyquist frequency. Written into ``mtf_reference/``: ``field_<n>_huygens_mtf`` and ``field_<n>_fft_mtf``
(``.txt`` and ``_curves.csv``, as every analysis).

NOT YET RUN IN ZEMAX: written on 2026-12-20 without OpticStudio at hand, from the settings the
design's own Huygens and FFT MTFs use (``zemax_settings.huygens_mtf_analysis``).
"""

from __future__ import annotations

import logging
from typing import Any

from evaluation_tools.from_zemax.zemax_settings import MTF_REFERENCE, wavelength_number
from evaluation_tools.from_zemax.zemax_windows import run_analysis

LOG = logging.getLogger("make_zemax_reference")


def mtf_reference_analyses(
    plan: dict[str, Any], sampling: dict[str, Any]
) -> list[tuple[str, str, dict[str, Any]]]:
    """(file name, Zemax's analysis, its settings) for each chosen field: the Huygens MTF, then
    the FFT MTF on the finer pupil, both to the design's ``mtf_max_per_mm``."""
    wavelength = wavelength_number(sampling)
    largest = plan.get("mtf_max_per_mm", sampling["mtf_max_per_mm"])
    analyses = []
    for field, delta_um in zip(plan["fields"], plan["huygens_image_delta_um"], strict=True):
        one = {"Field": field, "Wavelength": wavelength}
        analyses.append(
            (
                f"{MTF_REFERENCE}/field_{field}_huygens_mtf",
                "HuygensMtf",
                {
                    **one,
                    "PupilSampleSize": plan["huygens_pupil"],
                    "ImageSampleSize": plan["huygens_image"],
                    "ImageDelta": delta_um,
                    "MaximumFrequency": largest,
                },
            )
        )
        analyses.append(
            (
                f"{MTF_REFERENCE}/field_{field}_fft_mtf",
                "FftMtf",
                {**one, "SampleSize": plan["fft_pupil"], "MaximumFrequency": largest},
            )
        )
    return analyses


def do_mtf_reference(run: Any, plan: dict[str, Any], sampling: dict[str, Any]) -> None:
    """Run each analysis of ``mtf_reference_analyses`` on the design as it is open; one that
    fails is logged and the others are still done."""
    LOG.info("==== %s", MTF_REFERENCE)
    for relative, analysis_name, values in mtf_reference_analyses(plan, sampling):
        run.attempt(
            relative,
            lambda relative=relative, name=analysis_name, values=values: run_analysis(
                run, relative, name, values
            ),
        )
