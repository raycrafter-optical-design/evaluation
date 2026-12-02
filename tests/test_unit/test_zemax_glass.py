"""Tests for the glass and ignored-surface parts of the Zemax run that need no Zemax."""

from types import SimpleNamespace

import pytest

from evaluation_tools.from_zemax import make_zemax_reference as reference
from evaluation_tools.from_zemax import zemax_glass, zemax_settings

TEXT = """SURF 0
  TYPE STANDARD
SURF 1
  HIDE 0 0 0 0 0 1 0 0 0 0
  GLAS ___BLANK 1 0 1.56 6.4167336E+1 -9.E-4 0 0 0 0 0
SURF 2
  HIDE 0 0 0 0 0 0 0 0 0 0
"""


@pytest.mark.parametrize("encoding", ["utf-8", "utf-16"])
def test_ignored_surfaces_are_those_with_the_sixth_hide_number_set(encoding):
    assert zemax_glass.ignored_surfaces(TEXT.encode(encoding)) == [1]


def test_only_the_partial_dispersion_offset_is_zeroed():
    changed = zemax_glass.zmx_text(zemax_glass.without_partial_dispersion(TEXT.encode("utf-16")))
    assert "GLAS ___BLANK 1 0 1.56 6.4167336E+1 0 0 0 0 0 0" in changed
    assert changed.count("\n") == TEXT.count("\n")
    with pytest.raises(ValueError, match="no model glass"):
        zemax_glass.without_partial_dispersion(b"SURF 0\n")


def test_indices_are_asked_for_at_each_added_wavelength():
    held = [0.5876]

    class Wavelengths:
        NumberOfWavelengths = property(lambda self: len(held))

        def AddWavelength(self, value, weight):
            held.append(value)

        def GetWavelength(self, number):
            return SimpleNamespace(Wavelength=held[number - 1])

    table = Wavelengths()
    system = SimpleNamespace(
        SystemData=SimpleNamespace(Wavelengths=table), LDE=SimpleNamespace(NumberOfSurfaces=3)
    )
    run = SimpleNamespace(oss=system, operand=lambda name, surface, wave: surface + held[wave - 1])
    rows = zemax_glass.glass_index_rows(run, [0.488, 0.633])
    assert [(row["surface"], row["wavelength_um"]) for row in rows] == [
        (0, 0.488), (0, 0.633), (1, 0.488), (1, 0.633)
    ]  # fmt: skip
    assert rows[3]["index"] == pytest.approx(1.633)


def test_an_ignored_surface_needs_no_glass_data():
    rows = [{"surface": 5, "material": "SF5", "index": 1.0}]
    reference.check_glasses(rows, ignored=[5])
    with pytest.raises(SystemExit):
        reference.check_glasses(rows)


def test_the_afocal_system_is_planned_after_the_files_own(capsys, tmp_path):
    folder = zemax_settings.find_design("relay_custom_spha")
    settings = zemax_settings.load_settings(folder)
    assert zemax_settings.planned_systems(settings) == ["own_fields", "own_fields_afocal"]
    zemax_settings.list_plan(folder, settings)
    assert "own_fields_afocal" in capsys.readouterr().out
    ignored = zemax_glass.ignored_surfaces((folder / settings["zmx"]).read_bytes())
    assert ignored == [5, 6, 12, 13]
