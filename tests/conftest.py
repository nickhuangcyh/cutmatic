"""Every test runs with its own cutmatic config folder. Without this, tests that link a channel or
a music library (also through a skill script in a subprocess) wrote their temporary folders into the
user's real ~/.config/cutmatic/defaults.json, and the next video started from folders that were gone."""

import pytest


@pytest.fixture(autouse=True)
def own_config(tmp_path_factory, monkeypatch):
    monkeypatch.setenv("CUTMATIC_CONFIG", str(tmp_path_factory.mktemp("cutmatic-config")))
