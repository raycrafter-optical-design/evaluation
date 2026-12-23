"""How pages name the RayCrafter that made a result: a release, or a commit of dev."""

from evaluation_tools.pages.home_page import meta_html
from evaluation_tools.raycrafter_label import (
    branch_text,
    raycrafter_label,
    release_tag,
    version_callout,
)

COMMIT = "4dc1c22b46b53d6b8ba1788aa80cda8f58843cff"
RELEASE = {"raycrafter": "0.0.10", "raycrafter_commit": COMMIT}
DEV = {"raycrafter": "0.0.11.dev3+g4dc1c22b4", "raycrafter_commit": COMMIT}


def test_release_is_named_and_linked():
    assert release_tag(RELEASE) == "v0.0.10"
    label = raycrafter_label(RELEASE)
    assert "v0.0.10" in label and "the release on PyPI" in label and "releases/tag/v0.0.10" in label
    assert "not the release" not in version_callout(RELEASE)
    assert "v0.0.10" in meta_html(RELEASE | {"optiland": "0.7.1"})
    assert branch_text(RELEASE) == "release v0.0.10 (on PyPI)"


def test_dev_build_keeps_the_dev_wording_with_short_sha():
    assert release_tag(DEV) is None
    assert "dev" in raycrafter_label(DEV) and "4dc1c22b" in raycrafter_label(DEV)
    assert "the release on PyPI" not in raycrafter_label(DEV)
    assert "not the release on PyPI" in version_callout(DEV)
    assert "4dc1c22b" in meta_html(DEV | {"optiland": "0.7.1"})
    assert branch_text(DEV) == "dev (not the release on PyPI)"
