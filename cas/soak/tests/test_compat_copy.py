"""`soak/compat.py` must be the generated copy of `cas/tests/steps/compat.py`."""
from soak import generate_compat


def test_copy_matches_the_source():
    assert generate_compat.SOURCE.is_file(), f"no compat source at {generate_compat.SOURCE}"
    expected = generate_compat.generate(generate_compat.SOURCE.read_text())
    assert generate_compat.TARGET.read_text() == expected, (
        "soak/compat.py is stale: run python3 cas/soak/soak/generate_compat.py")


def test_copy_says_it_is_generated():
    text = generate_compat.generate("x = 1\n")
    assert text.startswith(generate_compat.HEADER)
    assert "generate_compat.py" in generate_compat.HEADER
