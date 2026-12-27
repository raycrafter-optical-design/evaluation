"""The rows of light that leaves a design made in Zemax parallel (``from_zemax/parallel_light.py``)."""

from __future__ import annotations

from evaluation_tools.pages.diffraction_rows import strehl_rows
from evaluation_tools.pages.rows import not_given, wavefront_row, with_detail

RMS_LABEL = "RMS wavefront of the parallel light, Zemax's Afocal Image Space ticked"
RMS_WAITS_LABEL = "RMS wavefront of the parallel light: waits for Zemax"
STREHL_WAITS_LABEL = "PSF and Strehl ratio of the parallel light: waits for Zemax"
RMS_NOTE = (
    "The light leaves parallel, so both measure the wavefront from a plane, piston and tilt taken "
    "out."
)
STREHL_NOTE = "RayCrafter's far field against Zemax's Huygens PSF with Afocal Image Space ticked"


def parallel_light_rows(sweep: dict) -> list[dict]:
    """The RMS wavefront and the Strehl ratio, each scored where Zemax has a number and shown with
    no verdict, saying what it waits for, where it has none; empty if the light has an image."""
    entries = sweep.get("parallel_light", [])
    unit = sweep.get("field_unit", "deg")
    rows = []

    scored = [entry["rms_wavefront_waves"] for entry in entries]
    scored = [entry for entry in scored if "zemax" in entry]
    if scored:
        rows.append(
            wavefront_row(
                RMS_LABEL,
                [entry["raycrafter"] for entry in scored],
                [entry["zemax"] for entry in scored],
                RMS_NOTE,
            )
        )
    waiting = [entry for entry in entries if "waits" in entry["rms_wavefront_waves"]]
    if waiting:
        rows.append(not_given(RMS_WAITS_LABEL, waiting_note(waiting, "rms_wavefront_waves", unit)))

    made = [entry for entry in entries if "zemax" in entry["strehl"]]
    if made:
        names = [name_of(entry, unit) for entry in made]
        rows += strehl_rows([entry["strehl"] for entry in made], names, STREHL_NOTE)
    waiting = [entry for entry in entries if "waits" in entry["strehl"]]
    if waiting:
        refocused = ", ".join(f"{entry['strehl_refocused']:.3f}" for entry in waiting)
        airy = ", ".join(f"{entry['airy_radius_urad']:.0f}" for entry in waiting)
        rows.append(
            not_given(
                STREHL_WAITS_LABEL,
                with_detail(
                    waiting_note(waiting, "strehl", unit),
                    f"RayCrafter's Strehl ratio with the divergence taken out is {refocused}, and "
                    f"its Airy radius {airy} µrad.",
                ),
            )
        )
    return rows


def name_of(entry: dict, unit: str) -> str:
    """The beam's name on the page: its field, and its configuration if not the saved one."""
    configuration = entry.get("configuration")
    return f"{entry['field']:g} {unit}" + (
        f" in configuration {configuration}" if configuration else ""
    )


def waiting_note(entries: list[dict], key: str, unit: str) -> str:
    """Why there is no verdict yet, and the number RayCrafter gives at each field."""
    reasons = "; ".join(sorted({entry[key]["waits"] for entry in entries}))
    ours = ", ".join(
        f"{entry[key]['raycrafter']:.3f} at {name_of(entry, unit)}" for entry in entries
    )
    return f"No verdict: {reasons}. RayCrafter gives {ours}."
