"""``reference_overlap``: two runs compared at their shared field."""

from pathlib import Path

from evaluation_tools.blackbox import reference_overlap as overlap


def write_run(root: Path, design: str, field_number: int, value: float) -> None:
    """A fake own-fields folder for field ``+3_deg`` with one CSV and one text file."""
    folder = root / design / overlap.OWN_FIELDS / "field_+3_deg"
    folder.mkdir(parents=True)
    (folder / "fan.csv").write_text(
        f'plot,description,x,y\n0,"field number {field_number} = 3 (deg)",0.5,{value}\n'
    )
    (folder / "zernike.txt").write_text(
        f"File : a.zmx\nDate : 06/12/2026\nField : {field_number}\nZ4  {value}  0.25\n"
    )


def test_same_numbers_pass_though_the_field_number_differs(tmp_path, monkeypatch):
    monkeypatch.setattr(overlap, "DESIGNS_FOLDER", tmp_path)
    write_run(tmp_path, "one", 4, 0.123456)
    write_run(tmp_path, "two", 2, 0.123456)
    assert all(value == 0 for _, value in overlap.compare_field("one", "two", "+3_deg"))
    assert overlap.main(["one", "two", "+3_deg"]) == 0


def test_a_changed_number_fails(tmp_path, monkeypatch):
    monkeypatch.setattr(overlap, "DESIGNS_FOLDER", tmp_path)
    write_run(tmp_path, "one", 4, 0.123456)
    write_run(tmp_path, "two", 2, 0.123999)
    assert overlap.main(["one", "two", "+3_deg"]) == 1


def test_a_file_missing_from_one_run_is_an_error(tmp_path, monkeypatch):
    import pytest

    monkeypatch.setattr(overlap, "DESIGNS_FOLDER", tmp_path)
    write_run(tmp_path, "one", 4, 0.1)
    write_run(tmp_path, "two", 2, 0.1)
    (tmp_path / "two" / overlap.OWN_FIELDS / "field_+3_deg" / "fan.csv").unlink()
    with pytest.raises(FileNotFoundError):
        overlap.compare_field("one", "two", "+3_deg")
