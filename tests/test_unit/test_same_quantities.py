"""Both tools scored on the same quantities (evaluation #225, WP5): the rows each tool gains,
and the rows that score a quantity again, shown and not counted."""

import numpy as np
import pytest

from evaluation_tools.pages import definitions, same_quantity_rows
from evaluation_tools.pages.comparison import tally_counts
from evaluation_tools.pages.rows import ANOTHER_VIEW, DEFINITION, is_improvable
from evaluation_tools.pages.side_by_side import missing_html


# ------------------------------------------------------------------------------ Optiland ---
def chief(optiland_mm, zemax_mm=1.0, optiland_blocked=False, zemax_blocked=False):
    return {
        "chief_ray": {
            "optiland_mm": optiland_mm,
            "zemax_mm": zemax_mm,
            "optiland_blocked": optiland_blocked,
            "zemax_blocked": zemax_blocked,
        }
    }


def by_label(rows):
    return {entry["label"]: entry for entry in rows}


def test_the_chief_ray_is_scored_as_raycrafters():
    rows = same_quantity_rows.optiland_rows([{"same_quantities": {"fields": [chief(1.0)]}}], [])
    assert by_label(rows)[same_quantity_rows.CHIEF_RAY]["result"] == "match"
    rows = same_quantity_rows.optiland_rows([{"same_quantities": {"fields": [chief(1.01)]}}], [])
    assert by_label(rows)[same_quantity_rows.CHIEF_RAY]["result"] == "fail"


def test_a_chief_ray_both_programs_block_is_left_out():
    fields = [chief(1.0), chief(float("nan"), float("nan"), True, True)]
    row = same_quantity_rows.chief_ray_row([field | {} for field in fields])
    assert row["result"] == "match" and "Both programs block it at 1" in row["note"]


def test_a_chief_ray_only_one_program_blocks_fails():
    row = same_quantity_rows.chief_ray_row([chief(1.0), chief(float("nan"), 2.0, True, False)])
    assert row["result"] == "fail" and "Only one program" in row["note"]


def test_a_fan_with_nothing_compared_is_left_out_of_the_largest():
    fields = [
        chief(1.0) | {"ray_fan": {"worst_difference_mm": None}},
        chief(1.0) | {"ray_fan": {"worst_difference_mm": 1e-7}},
    ]
    rows = by_label(same_quantity_rows.optiland_rows([{"same_quantities": {"fields": fields}}], []))
    assert rows[same_quantity_rows.RAY_FAN]["result"] == "match"


def focus(zemax, optiland):
    return {"offset_mm": [-1.0, 0.0, 1.0], "zemax_mm": zemax, "optiland_mm": optiland}


def test_through_focus_is_a_share_of_zemaxs_largest_spot():
    curve = focus([0.10, 0.02, 0.10], [0.1001, 0.02, 0.10])  # 0.1 % of 0.10
    row = same_quantity_rows.focus_row([curve], every=True)
    assert row["label"] == same_quantity_rows.THROUGH_FOCUS
    assert row["difference"].startswith("0.1")


def test_through_focus_names_the_fields_it_leaves_out():
    fields = [chief(1.0) | {"through_focus": focus([1, 1, 1], [1, 1, 1])}, chief(1.0)]
    rows = by_label(same_quantity_rows.optiland_rows([{"same_quantities": {"fields": fields}}], []))
    assert "RMS spot against focus, fields with no ray stopped" in rows


def test_no_second_through_focus_row_where_optiland_has_one():
    fields = [chief(1.0) | {"through_focus": focus([1, 1, 1], [1, 1, 1])}]
    existing = [{"label": "RMS spot through focus, every field"}]
    rows = same_quantity_rows.optiland_rows([{"same_quantities": {"fields": fields}}], existing)
    assert same_quantity_rows.THROUGH_FOCUS not in by_label(rows)


def test_a_system_without_the_numbers_adds_no_row():
    assert same_quantity_rows.optiland_rows([{"fields": []}], []) == []


# ---------------------------------------------------------------------------- RayCrafter ---
def test_a_refused_seidel_fails_unless_zemax_warns_its_own_table():
    refused = same_quantity_rows.seidel_sums_rows({"declined": "not here"})
    assert refused[0]["result"] == "fail" and refused[0]["label"] == "Seidel sums S1 to S5"
    warned = same_quantity_rows.seidel_sums_rows(
        {"declined": "not here", "zemax_warning": "Surface 3 is an unsupported type"}
    )
    assert warned[0]["result"] is None


def test_seidel_sums_that_differ_by_the_field_alone_are_found():
    zemax = np.array([0.01, 0.002, 0.003, 0.001, 0.0005])
    scale = 1.02
    ours = zemax * scale**same_quantity_rows.SEIDEL_FIELD_POWERS
    assert same_quantity_rows.field_scaled(list(ours), list(zemax)) == pytest.approx(scale)
    ours[0] += 1e-4  # S1 needs no field: a change there is not the field
    assert same_quantity_rows.field_scaled(list(ours), list(zemax)) is None


def test_seidel_sums_of_an_axis_only_field_are_found():
    assert same_quantity_rows.only_axis([0.01, 0.1, 0.2, 0.3, 0.4], [0.01, 0, 0, 0, 0])
    assert not same_quantity_rows.only_axis([0.02, 0, 0, 0, 0], [0.01, 0, 0, 0, 0])
    assert not same_quantity_rows.only_axis([0.01, 0, 0, 0, 0], [0.01, 0.001, 0, 0, 0])


def raycrafter_sweep(glasses, fields=()):
    return {"same_quantities": {"zernike": [], "glasses": glasses, "fields": list(fields)}}


def test_glasses_that_cannot_be_paired_are_said_not_scored():
    sweep = raycrafter_sweep({"paired": False, "pairing": "3 glasses against 2"})
    [glass] = same_quantity_rows.raycrafter_rows(sweep)
    assert glass["label"] == "Refractive index of each glass" and glass["result"] is None


def test_the_opd_row_is_the_worst_ray_as_optilands():
    fields = [
        {
            "opd_worst_difference_waves": worst,
            "zemax_opd_rms_waves": 0.5,
            "opd_rays_compared": 10,
            "opd_rays_zemax": 12,
        }
        for worst in (1e-4, 3e-2)
    ]
    rows = by_label(
        same_quantity_rows.raycrafter_rows(
            raycrafter_sweep({"paired": True, "glasses": []}, fields)
        )
    )
    assert rows[same_quantity_rows.OPD]["result"] == "fail"
    assert "20 of Zemax's 24 rays" in rows[same_quantity_rows.OPD]["note"]


# --------------------------------------------------------- another view, shown not counted ---
OWN = "Strehl ratio, FFTPSF as it comes"
PARTNER = "Strehl ratio, FFTPSF, glass absorption divided out"


def verdict(label, result):
    return {"label": label, "difference": "1", "tolerance": "", "note": "", "result": result}


@pytest.mark.parametrize(
    ("partner", "own", "expected"),
    [
        ("fail", "fail", ANOTHER_VIEW),  # one error, counted once
        ("partial", "match", ANOTHER_VIEW),
        ("match", "partial", "partial"),  # worse than its partner: a fault only it shows
        (None, "fail", "fail"),  # partner not compared
    ],
)
def test_a_row_is_another_view_only_where_it_adds_no_failure(partner, own, expected):
    views = {OWN: PARTNER}
    rows = definitions.another_view([verdict(PARTNER, partner), verdict(OWN, own)], views)
    assert rows[1]["result"] == expected


def test_a_row_without_its_partner_stays_counted():
    rows = definitions.another_view([verdict(OWN, "fail")], {OWN: PARTNER})
    assert rows[0]["result"] == "fail"


def test_a_definition_stays_a_definition():
    rows = definitions.another_view(
        [verdict(PARTNER, "match"), verdict(OWN, DEFINITION)], {OWN: PARTNER}
    )
    assert rows[1]["result"] == DEFINITION


def test_another_view_is_counted_apart_and_never_improvable():
    rows = definitions.another_view(
        [verdict(PARTNER, "fail"), verdict(OWN, "fail")], {OWN: PARTNER}
    )
    counts = tally_counts(rows)
    assert (counts["fail"], counts[ANOTHER_VIEW]) == (1, 1)
    assert not is_improvable(rows[1])


def test_the_afocal_rows_stay_counted_when_worse_than_the_sign_turned_ones():
    # issue 29, the afocal sign of afocal=True, is counted nowhere else
    own = "Afocal: OPD of every ray, afocal=True as it comes"
    rows = definitions.another_view(
        [verdict("Afocal: OPD of every ray, sign turned", "match"), verdict(own, "fail")],
        definitions.OPTILAND_VIEWS,
    )
    assert rows[1]["result"] == "fail"


def test_raycrafters_mtf_of_every_wavelength_is_another_view_of_its_one_wavelength():
    rows = definitions.another_view(
        [
            verdict("MTF plot (one wavelength)", "partial"),
            verdict("MTF plot (all wavelengths)", "partial"),
        ],
        definitions.RAYCRAFTER_VIEWS,
    )
    assert rows[1]["result"] == ANOTHER_VIEW


# -------------------------------------------------------------- what stays one-sided ---
def test_a_quantity_left_one_sided_says_why():
    assert "dummy" in missing_html("raycrafter", {}, "Position of every surface")
    assert "image heights" in missing_html(
        "optiland", {}, "Beam angle of each field (fields given as image heights)"
    )


def test_a_designs_own_reason_comes_first():
    assert "refuses" in missing_html(
        "optiland", {"optiland": "Optiland refuses the file"}, "Position of every surface"
    )


def test_every_one_sided_reason_names_a_quantity():
    from evaluation_tools.pages.side_by_side import QUANTITIES, UNSCORED

    assert set(UNSCORED) <= {quantity.title for quantity in QUANTITIES}


# ------------------------------------------------- through focus on a curved image ---
class Sphere:
    """The image surface of a fake Optiland system: a sphere of radius ``radius`` mm."""

    def __init__(self, radius):
        self.radius = radius

    def sag(self, x=0, y=0):
        r2 = np.asarray(x) ** 2 + np.asarray(y) ** 2
        return r2 / (self.radius * (1 + np.sqrt(1 - r2 / self.radius**2)))


class FakeOptic:
    def __init__(self, radius):
        self.surfaces = [type("Surface", (), {"geometry": Sphere(radius)})()]


def test_rays_meet_the_moved_curved_image_where_it_is():
    from evaluation_tools.from_zemax.optiland_output import on_shifted_image

    op = FakeOptic(-50.0)
    x, y = np.array([5.0]), np.array([0.0])
    direction = np.array([[0.2], [0.0], [1.0]])
    shift = 1.0
    xs, ys = on_shifted_image(op, x, y, direction, shift)
    # The point lies on the line from the ray's start and on the sphere moved by the shift.
    start = op.surfaces[0].geometry.sag(x, y)
    travel = (xs - x) / 0.2
    assert op.surfaces[0].geometry.sag(xs, ys) + shift == pytest.approx(start + travel)
    assert ys == pytest.approx(0.0)


def test_on_a_flat_image_the_rays_travel_the_shift():
    from evaluation_tools.from_zemax.optiland_output import on_shifted_image

    op = FakeOptic(np.inf)
    op.surfaces[0].geometry.sag = lambda x=0, y=0: 0.0 * np.asarray(x)
    xs, _ = on_shifted_image(op, np.array([1.0]), np.array([0.0]), np.array([[0.1], [0], [1]]), 2)
    assert xs == pytest.approx(1.2)
