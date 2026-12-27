"""The files of a tissue phantom's emitter (``tissue_emitter_designs``), traced without Zemax or
RayCrafter: the light starts inside the tissue, as the file says, and lands where RayCrafter has it."""

from __future__ import annotations

import re

import numpy as np
import pytest
from raycrafter import Bench
from raycrafter.core.analysis import transmitted
from raycrafter.core.glass_path import refractive_index
from raycrafter.core.optic_builder import build_optic
from raycrafter.core.ray_launch import launch_rays, trace_rays

from evaluation_tools.from_raycrafter.tissue_emitter_designs import (
    BARE,
    FROM_RAYCRAFTER,
    TISSUE_INDEX,
    UNDER_COVERSLIP,
)
from evaluation_tools.from_raycrafter.zmx_plain_trace import read_file, trace
from evaluation_tools.from_zemax.zemax_settings import hexapolar_pupil

WAVELENGTH_NM = 520.0


def index_of(glass: str) -> float:
    """The file's model glass is the tissue; the others are the makers' glasses."""
    if glass == "___BLANK":
        return TISSUE_INDEX
    return float(refractive_index(glass, WAVELENGTH_NM)[0])


@pytest.mark.parametrize("name", [BARE, UNDER_COVERSLIP])
def test_the_files_object_in_the_tissue_gives_raycrafters_rays(name):
    folder = FROM_RAYCRAFTER / name
    text = (folder / f"{name}.zmx").read_text(encoding="utf-8")
    assert re.search(r"(?m)^FTYP 1 1 ", text)  # object heights, a telecentric object space
    sine = float(re.search(r"(?m)^OBNA (\S+)", text)[1]) / TISSUE_INDEX
    surfaces = read_file(text).surfaces
    # With the tissue's top in air the file has a surface there, else the coverslip is on it
    assert surfaces[0].glass == "___BLANK"
    assert surfaces[1].glass == ("" if name == BARE else "N-BK7")

    bench = Bench(empty=True)
    bench.load_project(folder / f"{name}.raycrafter")
    state = bench.state()
    optic = build_optic(state)
    pupil_x, pupil_y = (np.array(each) for each in hexapolar_pupil(10))
    across = sine * np.column_stack([pupil_x, pupil_y])  # even in the sine, about the axis
    along = np.sqrt(1.0 - (across**2).sum(axis=1))
    depth_mm = surfaces[0].thickness
    for field in state.fields:
        points, through, *_ = trace(
            surfaces,
            depth_mm * across[:, 0] / along,
            field.height_y_mm + depth_mm * across[:, 1] / along,
            directions=np.column_stack([across, along]),
            index=TISSUE_INDEX,
            index_of=index_of,
        )
        rays = trace_rays(optic, launch_rays(state, field, optic, pupil_x, pupil_y))
        theirs = np.asarray(transmitted(rays), dtype=bool)
        np.testing.assert_array_equal(through, theirs)
        both = through & theirs
        assert points[both, 0] == pytest.approx(np.asarray(rays.x)[both], abs=1e-7)
        assert points[both, 1] == pytest.approx(np.asarray(rays.y)[both], abs=1e-7)
