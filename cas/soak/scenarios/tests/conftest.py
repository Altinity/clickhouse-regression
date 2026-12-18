import pytest

from soak import compat


@pytest.fixture(autouse=True)
def _probe_each_fake_server_again():
    """Fake nodes share addresses across tests; `compat` caches the server shape by address."""
    compat._shapes.clear()
    yield
    compat._shapes.clear()
