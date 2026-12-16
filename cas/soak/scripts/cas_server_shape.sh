# Sourced by the soak shell scripts.
#
# cas_server_shape QUERY_FN: print "new" for a server with `system.cas_disks`, "old" for one with
# `system.cas_mounts`. QUERY_FN runs one SQL query and prints its TSV result. Fails, printing nothing
# on stdout, when the query fails or the server has both tables or neither.
cas_server_shape() {
    local tables
    tables=$("$1" "SELECT name FROM system.tables WHERE database = 'system' AND name IN ('cas_disks', 'cas_mounts') ORDER BY name FORMAT TSV") || {
        echo "cannot tell the CAS server shape: the probe query failed" >&2
        return 1
    }
    case "$tables" in
        cas_disks) echo new ;;
        cas_mounts) echo old ;;
        *)
            echo "cannot tell the CAS server shape: system tables '$(echo $tables)'" >&2
            return 1
            ;;
    esac
}
