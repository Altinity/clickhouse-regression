"""Check the compat tables against names taken from the server source.

The files in ``server_fixtures`` are generated from the ClickHouse source of the
build before the CAS introspection renames and of the build after them; each file
names its source files and revisions in ``source``.
"""

import json
import os
import unittest

from cas.tests.steps import compat

FIXTURES = os.path.join(os.path.dirname(__file__), "server_fixtures")


def fixture(name):
    with open(os.path.join(FIXTURES, f"{name}.json")) as f:
        return json.load(f)


class GcPhaseFixtures(unittest.TestCase):
    phases = fixture("gc_phases")

    def test_phase_names_exist_on_their_build(self):
        published = self.phases["new_published_phase_keys"]
        for old, new in compat.GC_PHASES.items():
            self.assertIn(old, self.phases["old_phases"])
            self.assertIn(new, published)

    def test_every_old_phase_has_a_new_name(self):
        self.assertEqual(sorted(compat.GC_PHASES), sorted(self.phases["old_phases"]))

    def test_new_phase_metric_keys_are_published(self):
        published = self.phases["new_published_phase_keys"]
        for (phase, key), new_key in compat.GC_PHASE_METRICS.items():
            self.assertIn(key, self.phases["old_phase_metric_keys"], (phase, key))
            if new_key is not None:
                self.assertIn(new_key, published[compat.GC_PHASES[phase]], (phase, key))


if __name__ == "__main__":
    unittest.main()
