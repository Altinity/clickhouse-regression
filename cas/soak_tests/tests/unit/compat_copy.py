"""The soak package's ``compat.py`` must be the generated copy of ``cas/tests/steps/compat.py``."""

from testflows.core import *
from testflows.asserts import error

from cas.tests.steps.tests.test_compat_copy import load_generator


@TestScenario
@Name("soak compat copy matches the source")
def copy_matches_the_source(self):
    gen = load_generator()
    assert gen.TARGET.read_text() == gen.generate(gen.SOURCE.read_text()), error(
        "cas/soak/soak/compat.py is stale: run python3 cas/soak/soak/generate_compat.py"
    )


@TestFeature
@Name("compat copy")
def feature(self):
    for scenario in loads(current_module(), Scenario):
        scenario()
