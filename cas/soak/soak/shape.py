"""The CAS name shape of the server behind a soak node: `compat.OLD` or `compat.NEW`.

Old and new builds report the same version, so the shape comes from probing the server once per
node address (`compat.server_shape_by_probe`). The soak code keeps the old names; `soak.compat`
gives each name on the node's shape.
"""
from soak import compat


def server_shape(node) -> str:
    return compat.server_shape_by_probe(
        repr(node), lambda sql: node.query(sql, settings={"system_events_show_zero_values": 1}))


def cluster_shape(cluster) -> str:
    """The shape of the first node of `cluster` that answers the probe (`compat.first_shape`)."""
    return compat.first_shape(cluster.nodes(), server_shape)


def removed_event_reason(cluster, name: str) -> str:
    """Why the servers of `cluster` have no counter for the old event `name`; empty when they have one."""
    return compat.absence_reason(cluster_shape(cluster), compat.EVENT, name)
