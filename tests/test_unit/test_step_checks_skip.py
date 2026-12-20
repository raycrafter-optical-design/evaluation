"""step_checks.py checks only designs whose present export Zemax has run."""

from evaluation_tools.from_raycrafter import (
    cylinder_designs,
    refractor_designs,
    sct_designs,
    step_checks,
)


def test_a_design_whose_run_was_superseded_is_skipped(tmp_path, monkeypatch):
    # A new export moves the earlier Zemax run to superseded/ (export_zmx.py): with no names,
    # step_checks checks only the designs that have a run of their present export.
    telescope = sct_designs.TELESCOPES[0]
    (tmp_path / telescope.name / "Zemax_reference_output" / "chromatic").mkdir(parents=True)
    checked = []
    monkeypatch.setattr(step_checks, "FROM_RAYCRAFTER", tmp_path)
    monkeypatch.setattr(step_checks, "telescope_checks", lambda design: design.name)
    monkeypatch.setattr(step_checks, "refractor_checks", lambda design: design.name)
    monkeypatch.setattr(step_checks, "cylinder_checks", lambda design: design.name)
    monkeypatch.setattr(step_checks, "write", lambda folder, record: checked.append(record))
    step_checks.main([])
    assert checked == [telescope.name]
    # Named, a design is checked whatever has been run
    checked.clear()
    named = [sct_designs.TELESCOPES[1].name, refractor_designs.REFRACTORS[0].name]
    named.append(cylinder_designs.DESIGNS[0].name)
    step_checks.main(named)
    assert checked == named
