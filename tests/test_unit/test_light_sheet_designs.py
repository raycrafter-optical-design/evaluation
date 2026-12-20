"""The light sheet's comparison with Zemax's POP (raycrafter #439, ``light_sheet_designs``):
the files with the image moved, and the comparison on a POP grid made from RayCrafter's own
profile."""

import gzip
import json

import numpy as np
import pytest

from evaluation_tools.from_raycrafter import light_sheet_designs as designs
from evaluation_tools.from_zemax.zemax_settings import ADDED_STEPS, LIGHT_SHEET
from evaluation_tools.from_zemax.zemax_text import split_surfaces

pytest.importorskip("raycrafter.core.light_sheet")  # the RayCrafter pinned has it from #439


def thickness(text: str, surface: int) -> float:
    _head, blocks, _tail = split_surfaces(text)
    line = next(line for line in blocks[surface].splitlines() if line.split()[:1] == ["DISZ"])
    return float(line.split()[1])


def test_each_file_has_only_its_image_moved():
    original = (designs.DESIGN_DIR / f"{designs.DESIGN}.zmx").read_text(encoding="utf-8")
    for plane_mm in designs.PLANES_MM:
        moved = designs.with_image_moved(original, plane_mm)
        assert thickness(moved, designs.LAST_SURFACE) == pytest.approx(
            thickness(original, designs.LAST_SURFACE) + plane_mm, abs=1e-12
        )
        changed = [a for a, b in zip(original.splitlines(), moved.splitlines()) if a != b]
        assert len(changed) == 1 and "DISZ" in changed[0]


def test_the_committed_files_are_those_written_now_and_listed_in_the_settings(tmp_path):
    settings = json.loads((designs.DESIGN_DIR / "zemax_analyses.json").read_text())
    assert settings[LIGHT_SHEET]["files"] == [designs.relative_path(z) for z in designs.PLANES_MM]
    assert LIGHT_SHEET in ADDED_STEPS  # the design does not become pending
    original = (designs.DESIGN_DIR / f"{designs.DESIGN}.zmx").read_text(encoding="utf-8")
    for plane_mm in designs.PLANES_MM:
        committed = (designs.DESIGN_DIR / designs.relative_path(plane_mm)).read_text()
        assert committed == designs.with_image_moved(original, plane_mm)


def fake_pop_output(design_dir, stretch: float = 1.0, folder: str = "") -> None:
    """POP's files as they would be if POP gave RayCrafter's profile (its offsets times
    ``stretch``): rows across y, a 10 mm even beam along x; in ``folder`` of the output's."""
    output = design_dir / designs.OUTPUT / folder
    output.mkdir(parents=True)
    pixel_mm = 0.27e-3
    y_mm = (np.arange(601) - 300) * pixel_mm
    x_mm = np.linspace(-6.0, 6.0, 41)
    along_x = (np.abs(x_mm) < 5.0).astype(float)
    for plane_mm in designs.PLANES_MM:
        offsets_um, profile = designs.raycrafter_profile(plane_mm)
        across_y = np.interp(y_mm * 1000.0, offsets_um * stretch, profile, left=0, right=0)
        grid = np.outer(across_y, along_x)
        header = {
            "dx_mm": x_mm[1] - x_mm[0],
            "dy_mm": pixel_mm,
            "min_x_mm": x_mm[0],
            "min_y_mm": y_mm[0],
            "nx": x_mm.size,
            "ny": y_mm.size,
        }
        lines = [f"# {key}: {value}\n" for key, value in header.items()]
        lines += [",".join(f"{value:.12g}" for value in row) + "\n" for row in grid]
        stem = designs.relative_path(plane_mm).split("/")[-1][:-4]
        with gzip.open(output / f"{stem}_irradiance.csv.gz", "wt", encoding="utf-8") as stream:
            stream.write("".join(lines))


def test_raycrafter_passes_against_its_own_profile_and_fails_one_5_percent_wider(tmp_path):
    for name in (f"{designs.DESIGN}.raycrafter",):
        (tmp_path / name).write_bytes((designs.DESIGN_DIR / name).read_bytes())
    fake_pop_output(tmp_path)
    results = designs.compare(tmp_path)
    assert all(result["profile_passes"] and result["sampling_passes"] for result in results)
    assert all(
        result["fwhm_um"]["passes"] and result["e2_width_um"]["passes"] for result in results
    )

    wider = tmp_path / "wider"
    wider.mkdir()
    (wider / f"{designs.DESIGN}.raycrafter").write_bytes(
        (designs.DESIGN_DIR / f"{designs.DESIGN}.raycrafter").read_bytes()
    )
    fake_pop_output(wider, stretch=1.05)
    results = designs.compare(wider)
    assert not all(result["profile_passes"] for result in results)
    assert not all(result["fwhm_um"]["passes"] for result in results)


def test_a_plane_where_pops_two_samplings_differ_is_zemax_unsure(tmp_path):
    (tmp_path / f"{designs.DESIGN}.raycrafter").write_bytes(
        (designs.DESIGN_DIR / f"{designs.DESIGN}.raycrafter").read_bytes()
    )
    fake_pop_output(tmp_path)
    fake_pop_output(tmp_path, stretch=1.05, folder="sampling_4096")
    results = designs.compare(tmp_path)
    assert all(result["pop_spread"] > designs.PROFILE_TOLERANCE for result in results)
    assert all(result["zemax_unsure"] and result["profile_passes"] for result in results)


def test_without_a_finer_sampling_pop_is_taken_as_settled(tmp_path):
    (tmp_path / f"{designs.DESIGN}.raycrafter").write_bytes(
        (designs.DESIGN_DIR / f"{designs.DESIGN}.raycrafter").read_bytes()
    )
    fake_pop_output(tmp_path)
    results = designs.compare(tmp_path)
    assert all(np.isnan(result["pop_spread"]) and not result["zemax_unsure"] for result in results)
