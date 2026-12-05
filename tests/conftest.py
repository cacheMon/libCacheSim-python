from __future__ import annotations

import os
import gc

import pytest


def pytest_configure(config):
    # Registered here rather than in pyproject.toml: cibuildwheel copies only tests/
    # into a scratch directory, where pyproject.toml's pytest settings are not found.
    config.addinivalue_line("markers", "optional: mark test as optional")
