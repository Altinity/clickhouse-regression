"""ProfileEvents snapshot deltas. Pure: no cluster I/O."""

from cas.tests.steps.compat import cluster_counters_delta as cluster_events_delta
from cas.tests.steps.compat import counters_delta as events_delta

__all__ = ["cluster_events_delta", "events_delta"]
