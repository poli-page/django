"""The test settings the Testing page asks for, for `test_quick_start_views.py`."""

from __future__ import annotations

from typing import Any

import pytest


@pytest.fixture(autouse=True)
def _sandbox_key(settings: Any) -> None:
    settings.POLI_PAGE = {"API_KEY": "pp_sandbox_" + "0" * 32}
