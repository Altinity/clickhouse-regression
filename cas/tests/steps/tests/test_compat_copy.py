"""The soak package's ``compat.py`` must be the generated copy of ``compat.py`` here."""

import importlib.util
import pathlib
import unittest

_GENERATOR = pathlib.Path(__file__).resolve().parents[3] / "soak" / "soak" / "generate_compat.py"


def load_generator():
    spec = importlib.util.spec_from_file_location("generate_compat", _GENERATOR)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


class CompatCopy(unittest.TestCase):
    def test_copy_matches_the_source(self):
        gen = load_generator()
        self.assertEqual(
            gen.TARGET.read_text(),
            gen.generate(gen.SOURCE.read_text()),
            "cas/soak/soak/compat.py is stale: run python3 cas/soak/soak/generate_compat.py",
        )


if __name__ == "__main__":
    unittest.main()
