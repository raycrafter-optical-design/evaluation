"""Shared set-up for the tests."""

import pytest

from evaluation_tools.designs import REPO_ROOT


@pytest.fixture(scope="session", autouse=True)
def built_pages():
    """The site's pages, built if they are not there: they are generated and not committed
    (``publish_pages.py``), and several tests read them. A checkout with pages keeps them: the
    tests read what was built from its data, as before."""
    if not (REPO_ROOT / "index.html").exists():
        from evaluation_tools import build_summary

        build_summary.main()
