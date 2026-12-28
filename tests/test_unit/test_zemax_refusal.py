"""An exported file that Zemax refuses is one Fail row with Zemax's message, and no other row."""

from __future__ import annotations

import json

import pytest

from evaluation_tools.from_raycrafter import zemax_refusal
from evaluation_tools.pages import refused_export_page

SAID = "Wavelength 0.92 is not within valid range of dispersion formula for glass E-FKH1!"
LOG = f"""12:00:00 INFO  Opening design.zmx
Traceback (most recent call last):
  File "make_zemax_reference.py", line 1, in check_status
    raise RuntimeError(f"{{path}}: Zemax says the system is not valid: {{problem}}")
RuntimeError: C:\\design.zmx: Zemax says the system is not valid: {SAID}
12:00:01 INFO  Done
"""


def write_run(design_dir, failed_steps, log=LOG, opened=False):
    """A run's output folder with this log."""
    output = design_dir / "Zemax_reference_output"
    output.mkdir(parents=True)
    (output / "run.json").write_text(json.dumps({"failed_steps": failed_steps}))
    if log is not None:
        (output / "run.log").write_text(log)
    if opened:
        (output / "as_exported").mkdir()
    return output


def test_zemaxs_message_is_read_from_the_exception_not_from_the_code_above_it(tmp_path):
    output = write_run(tmp_path, [zemax_refusal.EXPORTED_SYSTEM_FAILED])
    assert zemax_refusal.refused_by_zemax(output)
    assert zemax_refusal.zemax_message(output) == SAID


@pytest.mark.parametrize("steps, opened", [([], True), (["mtf"], True), (["mtf"], False)])
def test_a_run_that_opened_the_file_is_not_a_refusal(tmp_path, steps, opened):
    assert not zemax_refusal.refused_by_zemax(write_run(tmp_path, steps, opened=opened))


@pytest.mark.parametrize("log", [None, "12:00:00 INFO  the licence server did not answer\n"])
def test_a_failed_run_without_a_message_of_zemaxs_is_not_called_a_refusal(tmp_path, log):
    output = write_run(tmp_path, [zemax_refusal.EXPORTED_SYSTEM_FAILED], log)
    with pytest.raises(SystemExit, match="does not say why"):
        zemax_refusal.zemax_message(output)


def test_a_refused_file_is_one_fail_row_with_the_message():
    results = {"zemax_refused": SAID}
    assert refused_export_page.is_refused(results)
    assert not refused_export_page.is_refused({"fields": []})
    (row,) = refused_export_page.refused_rows(results)
    assert row["result"] == "fail"
    assert SAID in row["note"]
