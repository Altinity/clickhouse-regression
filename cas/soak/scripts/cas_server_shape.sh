# Sourced by the soak shell scripts.
#
# cas_server_shape QUERY_FN: print "old" or "new" for the server QUERY_FN queries, by the probe and
# markers of `soak/compat.py`. QUERY_FN runs one SQL query and prints its TSV result. Prints nothing
# on stdout on failure: returns 2 when the query fails, 1 when the markers match neither shape.
_CAS_SHAPE_SOAK_DIR=$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)
cas_server_shape() {
    local probe markers
    probe=$(PYTHONPATH="$_CAS_SHAPE_SOAK_DIR" python3 -m soak.compat probe) || return 1
    markers=$("$1" "$probe") || {
        echo "cannot tell the CAS server shape: the probe query failed" >&2
        return 2
    }
    printf '%s\n' "$markers" | PYTHONPATH="$_CAS_SHAPE_SOAK_DIR" python3 -m soak.compat shape
}
