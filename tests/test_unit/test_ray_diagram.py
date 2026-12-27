"""RayCrafter's ray diagram colours scanned fields by angle when they share one wavelength."""

from types import SimpleNamespace

import pytest

from evaluation_tools.ray_diagram import PLAIN_CAPTION, colour_by_angle, ray_diagram, scan_caption


class FakeBench:
    def __init__(
        self, wavelengths: list[float], rule: str = "wavelength", angles: list[float] | None = None
    ) -> None:
        angles = angles or list(range(len(wavelengths)))
        self.fields = [
            SimpleNamespace(wavelength_nm=value, angle_deg=angle)
            for value, angle in zip(wavelengths, angles, strict=True)
        ]
        self.colour_rule = rule
        self.rules_during_plot: list[str] = []

    def set_colour_rule(self, rule: str) -> None:
        self.colour_rule = rule

    def plot(self, name: str) -> str:
        self.rules_during_plot.append(self.colour_rule)
        return name


def test_one_wavelength_and_several_fields_is_coloured_by_angle() -> None:
    bench = FakeBench([920.0, 920.0, 920.0])
    assert colour_by_angle(bench)
    assert ray_diagram(bench) == "ray_diagram"
    assert bench.rules_during_plot == ["angle"]
    assert bench.colour_rule == "wavelength"  # put back


def test_several_wavelengths_or_one_field_keeps_the_wavelength_colours() -> None:
    grid = ([486.0] * 2 + [588.0] * 2, [0, 5, 0, 5])  # several wavelengths, each at two angles
    for wavelengths, angles in (([486.0, 588.0, 656.0], [0, 0, 0]), ([920.0], [0]), grid):
        bench = FakeBench(wavelengths, angles=angles)
        ray_diagram(bench)
        assert bench.rules_during_plot == ["wavelength"]


def test_a_rule_the_design_already_has_is_left_alone() -> None:
    bench = FakeBench([920.0, 920.0], rule="custom")
    ray_diagram(bench)
    assert bench.rules_during_plot == ["custom"] and bench.colour_rule == "custom"


def test_extra_wavelength_fields_do_not_stop_a_scan_being_coloured_by_angle() -> None:
    bench = FakeBench([850.0, 850.0, 850.0, 750.0, 950.0], angles=[0, 10, 14, 0, 0])
    assert colour_by_angle(bench)


def scanner(turn_deg: float) -> dict:
    return {"type": "fold_mirror", "turn_deg": turn_deg, "scan": {"max_angle_deg": 5.0}}


@pytest.mark.parametrize(
    ("turns", "words"),
    [
        ([0.0], "from above, as it scans in x"),
        ([270.0], "from the side, as it scans in y"),
        ([0.0, 270.0], "from above (the X scan) and from the side (the Y scan)"),
    ],
)
def test_the_caption_says_which_way_a_scan_is_seen(turns: list[float], words: str) -> None:
    caption = scan_caption({"elements": [scanner(turn) for turn in turns]})
    assert words in caption and len(caption) < 150


def test_a_plain_fold_has_the_plain_caption() -> None:
    fold = {"type": "fold_mirror", "turn_deg": 90.0, "scan": None}
    assert scan_caption({"elements": [fold, {"type": "lens"}]}) == PLAIN_CAPTION
