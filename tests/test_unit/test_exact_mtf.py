"""The exact MTF of Zemax's own rays (evaluation #265): it uses nothing of RayCrafter or Optiland,
it is right on a design whose answer is known, each guard refuses what it must, and faults like
those of a real program show against it."""

from __future__ import annotations

import csv
import json
import shutil
import subprocess
import sys
from pathlib import Path

import numpy as np
import pytest

from evaluation_tools.designs import REPO_ROOT
from evaluation_tools.from_zemax import exact_mtf as module
from evaluation_tools.from_zemax import zemax_reference as zemax
from evaluation_tools.from_zemax.exact_mtf import exact_mtf
from evaluation_tools.from_zemax.pupil_overlap import Polynomials, Pupil
from evaluation_tools.from_zemax.zemax_light import Opening
from evaluation_tools.pages import tolerances
from tests.test_unit.test_pupil_overlap import overlap_of_discs

DESIGNS = REPO_ROOT / "designs/from_raycrafter"
PARABOLA = DESIGNS / "curved_mirror_parabola_f5/Zemax_reference_output/as_exported/field_+0_deg"
# A secondary and four vanes in front of a parabola
NEWTONIAN = DESIGNS / "newtonian_200mm_f5/Zemax_reference_output"
ON_AXIS = "field_+0_deg"
OFF_AXIS = "field_+0p5_deg"
RUN_FILES = ("fields.csv", "rays_at_image.csv", "system.json", "saved_by_zemax.zmx")
CUTOFF_SHARES = np.linspace(0.02, 0.98, 25)


@pytest.fixture
def run(tmp_path: Path) -> Path:
    """A copy of the Newtonian's run, to change."""
    folder = tmp_path / "as_exported"
    folder.mkdir()
    for name in RUN_FILES:
        shutil.copyfile(NEWTONIAN / "as_exported" / name, folder / name)
    for field in (ON_AXIS, OFF_AXIS):
        (folder / field).mkdir()
        for name in ("fft_mtf.txt", "wavefront_map_grid.csv"):
            shutil.copyfile(NEWTONIAN / "as_exported" / field / name, folder / field / name)
    return folder


def change_system(folder: Path, change) -> None:
    path = folder / "system.json"
    system = json.loads(path.read_text(encoding="utf-8"))
    change(system)
    path.write_text(json.dumps(system), encoding="utf-8")


def change_rays(folder: Path, change) -> None:
    """``change(ray)`` to each row (text) of the run's rays."""
    path = folder / "rays_at_image.csv"
    with path.open(encoding="utf-8", newline="") as file:
        reader = csv.DictReader(file)
        rays, names = list(reader), reader.fieldnames
    for ray in rays:
        change(ray)
    with path.open("w", encoding="utf-8", newline="") as file:
        writer = csv.DictWriter(file, names)
        writer.writeheader()
        writer.writerows(rays)


def refused_by(details: Path) -> str | None:
    return exact_mtf(details, np.array([0.0, 10.0])).get("refused_by")


def test_it_uses_nothing_of_raycrafter_or_optiland() -> None:
    """In a process where neither can be imported, it gives the same numbers."""
    code = f"""
import sys
sys.modules["raycrafter"] = sys.modules["optiland"] = None  # an import of either now fails
from pathlib import Path
import numpy as np
from evaluation_tools.from_zemax.exact_mtf import exact_mtf
found = exact_mtf(Path({str(NEWTONIAN / "as_exported" / OFF_AXIS)!r}), np.array([50.0, 150.0]))
print(*found["tangential"], *found["sagittal"])
"""
    printed = subprocess.run(
        [sys.executable, "-c", code], capture_output=True, text=True, check=True, cwd=REPO_ROOT
    ).stdout
    here = exact_mtf(NEWTONIAN / "as_exported" / OFF_AXIS, np.array([50.0, 150.0]))
    assert [float(each) for each in printed.split()] == pytest.approx(
        [*here["tangential"], *here["sagittal"]], abs=1e-12
    )


def test_a_perfect_disc_from_zemax_s_files_is_the_closed_form() -> None:
    """A parabola on its axis: the overlap of two discs, but for the slight weight J."""
    rays = module.field_rays(PARABOLA)
    frequencies = 2 * rays.cone / rays.wavelength_mm * CUTOFF_SHARES
    found = exact_mtf(PARABOLA, frequencies)
    known = overlap_of_discs(1.0, 1.0, 2 * CUTOFF_SHARES) / np.pi
    assert np.max(np.abs(found["tangential"] - known)) < found["every_ray_the_same"] + 1e-4
    assert found["sagittal"] == pytest.approx(found["tangential"], abs=1e-4)
    assert found["converged_to"] < module.CONVERGED_TO / 5


def test_the_match_limit_is_the_pages() -> None:
    assert module.MATCH_LIMIT == tolerances.MTF.match


def test_an_unchanged_copy_of_the_run_is_not_refused(run: Path) -> None:
    assert refused_by(run / OFF_AXIS) is None


@pytest.mark.parametrize(
    ("change", "by"),
    [
        (lambda s: s["surfaces"][-1].update(radius_mm=-500.0), "curved image"),
        (lambda s: s.update(afocal_image_space=True), "collimated light"),
        (lambda s: s["surfaces"][1].update(type="Paraxial"), "ideal lens"),
        # the mirror's radius: the way back no longer reaches one source
        (
            lambda s: [e.update(radius_mm=1.01 * (e["radius_mm"] or 0)) for e in s["surfaces"]],
            "edges not known",
        ),
    ],
)
def test_a_system_it_cannot_serve_is_refused(run: Path, change, by: str) -> None:
    change_system(run, change)
    assert refused_by(run / OFF_AXIS) == by


def test_a_ray_zemax_lost_is_refused(run: Path) -> None:
    change_rays(run, lambda ray: ray.update(ErrorCode="2") if float(ray["px"]) > 0.9 else None)
    assert refused_by(run / OFF_AXIS) == "rays lost"


def test_an_opd_that_is_not_the_rays_is_refused(run: Path) -> None:
    """An OPD 2 % larger than that of the rays: its slope misses them by 2 % of the spot."""
    change_rays(run, lambda ray: ray.update(opd=str(float(ray["opd"]) * 1.02)))
    assert refused_by(run / OFF_AXIS) == "OPD and rays differ"


def test_an_obstruction_that_is_not_the_run_s_is_refused(run: Path) -> None:
    """The saved file with its secondary 20 % larger: rays Zemax let through would be stopped."""
    path = run / "saved_by_zemax.zmx"
    raw = path.read_bytes()
    encoding = "utf-16" if raw[:2] in (b"\xff\xfe", b"\xfe\xff") else "utf-8"
    lines = raw.decode(encoding).splitlines()
    for number, line in enumerate(lines):
        words = line.split()
        if words and words[0] == "OBSC":
            lines[number] = f"  OBSC {words[1]} {float(words[2]) * 1.2} " + " ".join(words[3:])
    path.write_bytes("\r\n".join(lines).encode(encoding))
    assert refused_by(run / OFF_AXIS) == "edges not reproduced"


def test_a_wavefront_map_lit_elsewhere_is_refused(run: Path) -> None:
    path = run / OFF_AXIS / "wavefront_map_grid.csv"
    grid = zemax.grid(path)
    grid[: grid.shape[0] // 3] = np.nan
    np.savetxt(path, grid, delimiter=",")
    assert refused_by(run / OFF_AXIS) == "edges not reproduced"


def test_a_field_far_from_focus_is_refused(run: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(module, "RIPPLES_PER_STEP", 1e-3)
    assert refused_by(run / OFF_AXIS) == "far from focus"


def test_a_weight_that_decides_is_refused(run: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(module, "WEIGHT_DECIDES", 1e-6)
    assert refused_by(run / OFF_AXIS) == "the weight decides"


def test_a_value_that_is_not_converged_is_refused(
    run: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(module, "CONVERGED_TO", 1e-9)
    assert refused_by(run / OFF_AXIS) == "not converged"


def test_faults_like_a_program_s_do_not_match() -> None:
    """A tool that lost the rim (3 % of the radius), left out the secondary, or was out of focus by
    a quarter of a wave does not match the exact MTF."""
    details = NEWTONIAN / "as_exported" / OFF_AXIS
    rays = module.field_rays(details)
    pupil = module._prepared(details).pupil
    shifts = 2 * rays.cone * CUTOFF_SHARES
    right = pupil.mtf(True, shifts, module.FINENESS)[:, 0]
    centre = rays.directions.mean(axis=0)

    def radius(l_, m_):
        return np.hypot(l_ - centre[0], m_ - centre[1]) / rays.cone

    grid = np.linspace(-1.1, 1.1, 41) * rays.cone
    l_, m_ = (each.ravel() for each in np.meshgrid(grid, grid))
    defocused = pupil.light(l_, m_)
    defocused[:, 0] += 0.25 * radius(l_, m_) ** 2  # waves
    out_of_focus = Polynomials.fit(l_, m_, defocused, module.DEGREE)
    wrong = {
        "rim": Pupil(
            lambda a, b: np.minimum(pupil.gap(a, b), 0.97 - radius(a, b)), pupil.light, pupil.reach
        ),
        "secondary": Pupil(lambda a, b: 1.0 - radius(a, b), pupil.light, pupil.reach),
        "focus": Pupil(pupil.gap, out_of_focus, pupil.reach),
    }
    for name, each in wrong.items():
        off = np.max(np.abs(each.mtf(True, shifts, module.FINENESS)[:, 0] - right))
        assert off > tolerances.MTF.match, name


@pytest.mark.parametrize(
    ("opening", "lit", "dark"),
    [
        (Opening("CLAP", 2.0, 5.0), (3.0, 0.0), (1.0, 0.0)),
        (Opening("OBSC", 0.0, 2.0, (1.0, 0.0)), (-1.5, 0.0), (2.9, 0.0)),
        (Opening("SQAP", 1.0, 3.0), (0.9, 2.9), (1.1, 0.0)),
        (Opening("ELOB", 1.0, 3.0), (1.1, 0.0), (0.0, 2.9)),
        (Opening("SPID", 1.0, 3.0), (-4.0, 0.0), (4.0, 0.0)),  # three arms: none along -x
    ],
)
def test_each_aperture_lets_light_through_where_it_should(opening, lit, dark) -> None:
    assert opening.gap(*(np.array([each]) for each in lit))[0] > 0
    assert opening.gap(*(np.array([each]) for each in dark))[0] < 0
