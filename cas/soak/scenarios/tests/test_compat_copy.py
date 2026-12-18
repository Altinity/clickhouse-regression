"""`soak/compat.py` must be the generated copy of `cas/tests/steps/compat.py`; the cards import it."""
from soak import generate_compat


def test_copy_matches_the_source():
    expected = generate_compat.generate(generate_compat.SOURCE.read_text())
    assert generate_compat.TARGET.read_text() == expected, (
        "soak/compat.py is stale: run python3 cas/soak/soak/generate_compat.py")
