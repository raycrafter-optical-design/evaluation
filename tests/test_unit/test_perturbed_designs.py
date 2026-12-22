"""The cylinder design with one lens out of place (raycrafter #402): the copies of its file, read
by Optiland, against RayCrafter's builds with the same errors; the Zemax step and the comparison
with Zemax faked."""

import csv
import json
import os
import tempfile
from pathlib import Path

import numpy as np
import pytest
from optiland.fileio import load_zemax_file

from evaluation_tools.from_raycrafter import perturbed_designs as P
from evaluation_tools.from_zemax import zemax_perturbed, zemax_settings
from evaluation_tools.from_zemax.zemax_text import join_surfaces, split_surfaces

PUPIL_X = np.linspace(-0.9, 0.9, 7)
PUPIL_Y = np.linspace(0.7, -0.7, 7)
WAVELENGTH_UM = 0.58756


def _words(block: str) -> dict[int, float]:
    return {
        int(line.split()[1]): float(line.split()[2])
        for line in block.splitlines()
        if line.split()[:1] == ["PARM"]
    }


def _for_optiland(text: str) -> str:
    """The file as Optiland 0.6.3 reads it rightly, the same optics: the second lens's toroid
    with its power in x as one with its power in y turned by 90 degrees (Optiland's toroid with a
    flat y-z curve has no power), and each break turned about x and z split into two, x first
    (Optiland turns z first; Zemax, order 0, x first, evaluation #202)."""
    header, blocks, tail = split_surfaces(text)
    radius = 25.840005486994688
    out: list[str] = []
    number = 0
    while number < len(blocks):
        block = blocks[number]
        if "TYPE TOROIDAL" in block and f"PARM 1 {radius!r}" in block:
            block = block.replace("CURV 0.0\n", f"CURV {1 / radius!r}\n")
            block = block.replace(f"PARM 1 {radius!r}", "PARM 1 0.0")
            back = blocks[number + 1]
            out += [
                P.coordinate_break("turn", 0.0, tilts_deg=(0.0, 0.0, 90.0)),
                block,
                P._with_thickness(back, 0.0),
                P.coordinate_break("unturn", P._parameter(back, "DISZ"), tilts_deg=(0, 0, -90.0)),
            ]
            number += 2
            continue
        values = _words(block)
        if "TYPE COORDBRK" in block and values.get(3) and values.get(5):
            thickness = P._parameter(block, "DISZ")
            assert values[1] == values[2] == 0.0
            if values[6] == 0.0:
                out += [
                    P.coordinate_break("x", 0.0, tilts_deg=(values[3], 0.0, 0.0)),
                    P.coordinate_break("z", thickness, tilts_deg=(0.0, 0.0, values[5])),
                ]
            else:
                out += [
                    P.coordinate_break("z", 0.0, tilts_deg=(0.0, 0.0, values[5])),
                    P.coordinate_break("x", thickness, tilts_deg=(values[3], 0.0, 0.0)),
                ]
            number += 1
            continue
        out.append(block)
        number += 1
    return join_surfaces(header, out, tail)


def _optiland_rays(path: Path, field_y: float) -> np.ndarray:
    with tempfile.NamedTemporaryFile("w", suffix=".zmx", delete=False) as handle:
        handle.write(_for_optiland(path.read_text(encoding="utf-8")))
    try:
        optic = load_zemax_file(handle.name)
    finally:
        os.unlink(handle.name)
    optic.trace_generic(Hx=0.0, Hy=field_y, Px=PUPIL_X, Py=PUPIL_Y, wavelength=WAVELENGTH_UM)
    return np.column_stack([np.asarray(optic.surfaces.x[-1]), np.asarray(optic.surfaces.y[-1])])


def test_a_lens_is_wrapped_in_four_breaks_about_its_middle() -> None:
    text = (P.DESIGN_DIR / f"{P.DESIGN}.zmx").read_text(encoding="utf-8")
    moved = P.with_lens_moved(text, 2, 3, {"decentre_x_mm": 0.2, "tilt_x_deg": 1.0})
    _, blocks, _ = split_surfaces(moved)

    breaks = [block for block in blocks if "TYPE COORDBRK" in block]
    assert len(blocks) == len(split_surfaces(text)[1]) + 4
    assert [P._parameter(block, "DISZ") for block in breaks] == [2.5, -2.5, 0.0, 12.5]
    assert _words(breaks[0])[1] == 0.2 and _words(breaks[3])[1] == -0.2
    assert _words(breaks[1])[3] == 1.0 and _words(breaks[2])[3] == -1.0
    assert _words(breaks[2])[6] == 1.0  # undone in the reverse order
    assert P._parameter(blocks[5], "DISZ") == -2.5  # the lens's back surface, back to its middle


def test_a_tilt_about_both_x_and_y_is_refused() -> None:
    text = (P.DESIGN_DIR / f"{P.DESIGN}.zmx").read_text(encoding="utf-8")

    with pytest.raises(ValueError, match="different order"):
        P.with_lens_moved(text, 2, 3, {"tilt_x_deg": 1.0, "tilt_y_deg": 1.0})


def test_the_committed_copies_are_those_written_now(tmp_path) -> None:
    (tmp_path / f"{P.DESIGN}.zmx").write_bytes((P.DESIGN_DIR / f"{P.DESIGN}.zmx").read_bytes())
    files = P.write_files(tmp_path)
    settings = json.loads((P.DESIGN_DIR / "zemax_analyses.json").read_text(encoding="utf-8"))

    assert settings["perturbed"]["files"] == files
    for relative in files:
        assert (tmp_path / relative).read_bytes() == (P.DESIGN_DIR / relative).read_bytes()
    assert zemax_settings.PERTURBED in zemax_settings.ADDED_STEPS
    # The step does not make the design pending: its settings are those of its last run (the
    # run of the export before, while Zemax has not been run on the present one).
    from latest_zemax_output import latest_zemax_output

    copy = tmp_path / "copy"
    (copy / "Zemax_reference_output").mkdir(parents=True)
    (copy / "zemax_analyses.json").write_bytes((P.DESIGN_DIR / "zemax_analyses.json").read_bytes())
    run = latest_zemax_output(P.DESIGN_DIR) / "run.json"
    (copy / "Zemax_reference_output" / "run.json").write_bytes(run.read_bytes())
    assert zemax_settings.pending_reason(copy) is None


@pytest.mark.parametrize("perturbation", P.PERTURBATIONS, ids=lambda each: each.name)
def test_optiland_reading_each_copy_traces_what_raycrafter_builds(perturbation) -> None:
    state = P.perturbed_state(perturbation)
    unmoved = P.perturbed_state(P.UNPERTURBED)
    path = P.DESIGN_DIR / P.relative_path(perturbation)

    for field_index, field_y in ((0, 0.0), (1, 1.0)):
        ours = P.raycrafter_rays(state, field_index, PUPIL_X, PUPIL_Y)
        # 5e-8 mm: Optiland's and RayCrafter's own ways of aiming the 1 degree field
        assert np.abs(_optiland_rays(path, field_y) - ours).max() < 1e-6
    if perturbation is not P.UNPERTURBED:  # and the error does move the light
        moved = P.raycrafter_rays(state, 0, PUPIL_X, PUPIL_Y)
        assert np.abs(moved - P.raycrafter_rays(unmoved, 0, PUPIL_X, PUPIL_Y)).max() > 1e-3


class FakeRun:
    """Enough of ``make_zemax_reference.Run`` for the step, with Zemax faked."""

    def __init__(self) -> None:
        self.written: dict[str, list] = {}
        self.thickness = 10.0

        run = self

        class Surface:
            @property
            def Thickness(self):  # noqa: N802 (ZOS-API's name)
                return run.thickness

            @Thickness.setter
            def Thickness(self, value):  # noqa: N802
                run.thickness = value

        class Fields:
            NumberOfFields = 2

            def DeleteFieldAt(self, number):  # noqa: N802
                assert number == self.NumberOfFields
                self.NumberOfFields -= 1

        class Tool:
            def RunAndWaitForCompletion(self):  # noqa: N802
                run.thickness += 0.25

            def Close(self):  # noqa: N802
                pass

        class Criteria:
            WavefrontOPD = "the wavefront"

        self.fields = Fields()
        self.oss = type("OSS", (), {})()
        self.oss.SystemData = type("SystemData", (), {"Fields": self.fields})()
        self.oss.LDE = type(
            "LDE", (), {"NumberOfSurfaces": 8, "GetSurfaceAt": lambda _self, number: Surface()}
        )()
        self.oss.Tools = type("Tools", (), {"OpenQuickFocus": lambda _self: Tool()})()
        general = type("General", (), {"QuickFocusCriterion": Criteria})
        tools = type("Tools", (), {"General": general})
        self.zos = type("ZOS", (), {"ZOSAPI": type("API", (), {"Tools": tools})})()

    wavelength = 1

    def operand(self, name, *arguments):
        # RWCE least 0.1 mm short of where Quick Focus leaves the image (10.25 mm).
        assert name == "RWCE"
        return 5.0 + (self.thickness - 10.15) ** 2

    def attempt(self, step, function):
        return function()

    def write_csv(self, relative, rows):
        self.written[relative] = rows


def test_the_step_traces_each_field_then_focuses_on_the_first_alone(monkeypatch) -> None:
    monkeypatch.setattr(
        zemax_perturbed, "trace_pupil", lambda run, hx, hy, surface: [{"px": 0.0, "Y": hy}]
    )
    monkeypatch.setattr(
        zemax_perturbed, "beam_numbers", lambda run, hx, hy: {"rms_wavefront_centroid_waves": hy}
    )
    run, opened = FakeRun(), []

    zemax_perturbed.do_perturbed(
        run, {"files": ["a.zmx"], "fields_hy": [0.0, 1.0]}, P.DESIGN_DIR, opened.append
    )

    assert opened == [P.DESIGN_DIR / "a.zmx"]
    assert [row["field"] for row in run.written["perturbed/rays_at_image.csv"]] == [1, 2]
    assert len(run.written["perturbed/beam_numbers.csv"]) == 2
    assert run.fields.NumberOfFields == 1
    (focus,) = run.written["perturbed/quick_focus.csv"]
    assert focus["criterion"] == "WavefrontOPD"
    assert focus["thickness_after_mm"] - focus["thickness_before_mm"] == 0.25
    # Then Zemax's RMS wavefront through focus about it, and the image left where Quick Focus put it.
    scan = run.written["perturbed/wavefront_through_focus.csv"]
    assert len(scan) == 2 * round(zemax_perturbed.SCAN_REACH_MM / zemax_perturbed.SCAN_STEP_MM) + 1
    assert run.thickness == 10.25
    rows = [{key: str(value) for key, value in row.items()} for row in scan]
    assert P.least_wavefront_shift_mm(rows) == pytest.approx(0.15, abs=1e-9)


def test_the_least_wavefront_outside_the_scan_is_not_a_focus() -> None:
    rows = [
        {"moved_mm": str(moved), "rms_wavefront_centroid_waves": str(10.0 - moved)}
        for moved in (0.0, 0.05, 0.1)
    ]
    assert np.isnan(P.least_wavefront_shift_mm(rows))


def _write(path: Path, rows: list[dict]) -> None:
    with path.open("w", encoding="utf-8", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)


def _faked_zemax(design_dir: Path, nudge_mm: float = 0.0) -> None:
    """Zemax's tables made from RayCrafter's own numbers (one ray nudged by ``nudge_mm``)."""
    (design_dir / P.OUTPUT).mkdir(parents=True)
    rays, numbers, foci = [], [], []
    pupil_x, pupil_y = np.array([0.0, 0.5, -0.3]), np.array([0.0, 0.2, 0.6])
    for perturbation in P.PERTURBATIONS[:2]:
        relative = P.relative_path(perturbation)
        state = P.perturbed_state(perturbation)
        for field in (1, 2):
            ours = P.raycrafter_rays(state, field - 1, pupil_x, pupil_y)
            for number in range(len(pupil_x)):
                rays.append(
                    {
                        "file": relative,
                        "field": field,
                        "px": pupil_x[number],
                        "py": pupil_y[number],
                        "X": ours[number, 0] + nudge_mm,
                        "Y": ours[number, 1],
                        "ErrorCode": 0,
                        "vignetteCode": 0,
                    }
                )
            numbers.append(
                {
                    "file": relative,
                    "field": field,
                    "rms_wavefront_centroid_waves": P.raycrafter_rms_wavefront_waves(
                        state, field - 1
                    ),
                }
            )
        foci.append(
            {
                "file": relative,
                "thickness_before_mm": 10.0,
                "thickness_after_mm": 10.0 + P.raycrafter_focus_shift_mm(state),
            }
        )
    _write(design_dir / P.OUTPUT / "rays_at_image.csv", rays)
    _write(design_dir / P.OUTPUT / "beam_numbers.csv", numbers)
    _write(design_dir / P.OUTPUT / "quick_focus.csv", foci)


def test_the_comparison_passes_raycrafters_own_numbers_and_fails_a_ray_moved(
    tmp_path, monkeypatch
) -> None:
    for name in ("cylinder_crossed_pair.raycrafter", "cylinder_crossed_pair.zmx"):
        (tmp_path / name).write_bytes((P.DESIGN_DIR / name).read_bytes())
    monkeypatch.setattr(P, "PERTURBATIONS", P.PERTURBATIONS[:2])
    _faked_zemax(tmp_path)

    assert all(result["passes"] for result in P.compare(tmp_path))

    moved = tmp_path / "moved"
    moved.mkdir()
    for name in ("cylinder_crossed_pair.raycrafter", "cylinder_crossed_pair.zmx"):
        (moved / name).write_bytes((P.DESIGN_DIR / name).read_bytes())
    _faked_zemax(moved, nudge_mm=1e-3)
    assert not any(result["passes"] for result in P.compare(moved))
