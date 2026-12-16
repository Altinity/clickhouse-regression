"""The CAS name shape of the server behind a soak node: `compat.OLD` or `compat.NEW`.

Old and new builds report the same version, so the shape comes from probing the server once per
node address (`compat.server_shape_by_probe`). The soak code keeps the old names; `soak.compat`
gives each name on the node's shape.
"""
from soak import compat


def server_shape(node) -> str:
    return compat.server_shape_by_probe(
        repr(node), lambda sql: node.query(sql, settings={"system_events_show_zero_values": 1}))


def removed_event_reason(node, name: str) -> str:
    """Why the server of `node` has no counter for the old event `name`; empty when it has one."""
    return compat.absence_reason(server_shape(node), compat.EVENT, name)
