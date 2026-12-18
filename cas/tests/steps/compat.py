"""CAS server names that differ between builds before and after the introspection renames.

Old and new builds report the same version string, so ``server_shape`` probes the
server for items that exist in only one of the two. The suite keeps reading items
by their old name; ``NAMES`` gives the name on each shape. To follow a later
rename, edit its row in ``NAMES``.
"""

from collections import namedtuple

OLD = "old"
NEW = "new"
SHAPES = (OLD, NEW)

# A server has a shape when the items ``SHAPE_PROBE`` finds are exactly that
# shape's markers. Checked against the server source of every commit from
# ce48c5289fb5 to 8ef1dc217872: old builds run up to 0df47ff93bae, the last
# commit before the renames, and include 20a939d7b91f; new builds have the last
# renames and the typed ``SYSTEM CAS FSCK`` (from 5a40a4403ac0). Builds between
# the two, 21496f11cf77 among them, match neither shape. A check that reads a
# surface with no marker here, such as the ``cas-fsck`` keys, relies on that.
SHAPE_MARKERS = {
    OLD: frozenset({"table:cas_mounts", "event:CASBlobPut"}),
    NEW: frozenset(
        {
            "table:cas_disks",
            "column:cas_gc.phases_in_round",
            "column:cas_gc.last_round_status:LowCardinality(Nullable(String))",
            "column:cas_gc.too_few_changes_rounds",
            "event:CASFsckRunsFailed",
        }
    ),
}

SHAPE_PROBE = (
    "SELECT concat('table:', name) FROM system.tables "
    "WHERE database = 'system' AND name IN ('cas_mounts', 'cas_disks') "
    "UNION ALL SELECT concat('event:', event) FROM system.events "
    "WHERE event IN ('CASBlobPut', 'CASFsckRunsFailed') "
    "UNION ALL SELECT concat('column:', table, '.', name, "
    "if(name = 'last_round_status', concat(':', type), '')) FROM system.columns "
    "WHERE database = 'system' AND table = 'cas_gc' "
    "AND name IN ('phases_in_round', 'last_round_status', 'too_few_changes_rounds')"
)

# Old builds differ in a few CAS events, none of them read by a check. The
# early CAS log queue removed the first set and its commits added the second.
OLD_BUILD_MISSING_EVENTS = {
    "CASEventDroppedContextExpired": (
        "CASEventDroppedContextExpired is removed by the early CAS log queue "
        "(20a939d7b91f): CAS log rows no longer depend on a storage Context"
    ),
}
OLD_BUILD_EXTRA_EVENTS = frozenset(
    {
        "CASLogEarlyLimitReached",
        "CASGCLogEarlyLimitReached",
        "CASLogRowsDroppedLogNotReady",
        "CASGcLogRowsDroppedLogNotReady",
    }
)

# Kinds of items in ``NAMES``.
EVENT = "profile event"
GC_RUN_COLUMN = "SYSTEM CAS GC RUN column"
SYSTEM_TABLE = "system table"

# A sum of ``cas_requests_total`` cells in ``system.dimensional_metrics``: the
# labels ``object``, ``request`` and ``outcome``, each a tuple of values or None
# for every value.
RequestCells = namedtuple("RequestCells", "objects requests outcomes")

# New servers count a delete of a ``gc/`` key in the ``gc_state`` or
# ``server_root`` cells, or under ``other`` when its batch mixes objects. So 0
# in these cells proves that no ``gc/`` key was deleted; a positive sum proves
# nothing. ``suite_event_values`` gives the sum under this key.
GC_DELETES_AT_MOST = "CASGCDelete upper bound"
GC_DELETE_CELLS = RequestCells(
    ("gc_state", "server_root", "other"),
    ("delete", "delete_batch"),
    ("ok", "exists", "conflict", "miss", "error"),
)

# Old counters that new servers do not have, and the key of their upper bound.
UPPER_BOUNDS = {
    "CASGCDelete": GC_DELETES_AT_MOST,
}

# The value a check reads from a column of the ``SYSTEM CAS GC RUN`` rows instead.
FromGcRunColumn = namedtuple("FromGcRunColumn", "column")

# The number of ``SYSTEM CAS GC RUN`` rows whose ``status`` is one of ``statuses``.
FromGcRunStatus = namedtuple("FromGcRunStatus", "statuses")

# ``old`` and ``new``: the name on that shape, a ``RequestCells``, a
# ``FromGcRunColumn``, a ``FromGcRunStatus``, or None when the server has no such item. ``reason`` says
# why a missing item is missing and is the skip reason of a check that needs it.
# For an item that exists, ``reason`` says how the new source counts
# differently, and goes into the message of a check that reads it.
Name = namedtuple("Name", "kind suite_name old new reason")

# The per-object request counters of old servers. Each counted one call of the
# CAS backend by the first path component of the key; ``cas_requests_total``
# counts the same calls by ``object``. ``gc/`` keys, ``gc/server-roots/``
# included, were one class.
_OLD_REQUEST_OBJECTS = {
    "Blob": ("blob",),
    "Manifest": ("manifest",),
    "Root": ("ref",),
    "GC": ("gc_state", "server_root"),
    "Other": ("other",),
}
_OLD_REQUEST_OPERATIONS = {
    "Put": (("put",), ("ok",)),
    "PutDeduplicated": (("put",), ("exists",)),
    "Overwrite": (("compare_and_swap",), ("ok",)),
    "CompareSwapConflict": (("compare_and_swap",), ("conflict",)),
    "Head": (("head",), ("ok",)),
    "HeadMiss": (("head",), ("miss",)),
    "Get": (("get",), ("ok", "miss")),
    "Delete": (("delete", "delete_batch"), ("ok", "miss", "conflict")),
    "List": (("list",), ("ok",)),
}
# Intent keys had their own events for these operations and counted in the
# ``CASOther*`` events for the rest.
_OLD_INTENT_OPERATIONS = {
    "Put": (("put",), ("ok", "exists")),
    "Get": (("get",), ("ok", "miss")),
    "Delete": (("delete", "delete_batch"), ("ok", "miss", "conflict")),
    "List": (("list",), ("ok",)),
}
_OTHER_WITH_INTENTS = ("Overwrite", "CompareSwapConflict", "Head", "HeadMiss")
# Old counters whose cells on new servers count other calls too. New servers
# count a streamed read in the get cells: the source-edge runs of ``gc/`` and
# the staged part files under ``staging/`` (object ``other``). They count a
# batch delete as one request, under ``other`` when its keys are of more than
# one object, where old servers counted each key.
_NOT_COMPARABLE = {
    ("GC", "Get"): "the gc_state get cells also count the streamed source-edge runs",
    ("Other", "Get"): "the other get cells also count the streamed staging reads",
}
_DELETE_REASON = (
    "the delete_batch cells count one request per batch, under other when its keys "
    "are of more than one object; the old counter counted each key by its own object"
)


def _request_row(name, old_object, operation, cells):
    if operation == "Delete":
        return Name(EVENT, name, name, None, f"{name} is removed: {_DELETE_REASON}")
    reason = _NOT_COMPARABLE.get((old_object, operation))
    if reason:
        return Name(EVENT, name, name, None, f"{name} is removed: {reason}")
    return Name(EVENT, name, name, cells, "")


def _request_names():
    rows = []
    for old_object, objects in _OLD_REQUEST_OBJECTS.items():
        for operation, (requests, outcomes) in _OLD_REQUEST_OPERATIONS.items():
            if (old_object, operation) == ("Blob", "Get"):
                continue
            if old_object == "Other" and operation in _OTHER_WITH_INTENTS:
                objects = ("other", "intent")
            elif old_object == "Other":
                objects = ("other",)
            cells = RequestCells(objects, requests, outcomes)
            rows.append(_request_row(f"CAS{old_object}{operation}", old_object, operation, cells))
    for operation, (requests, outcomes) in _OLD_INTENT_OPERATIONS.items():
        cells = RequestCells(("intent",), requests, outcomes)
        rows.append(_request_row(f"CASBlobIntent{operation}", "Intent", operation, cells))
    return rows


_REQUEST_NAMES = tuple(_request_names())

NAMES = _REQUEST_NAMES + (
    Name(
        EVENT,
        "CASBlobHeadFirst",
        None,
        None,
        "CASBlobHeadFirst is not a server counter on either build",
    ),
    Name(
        EVENT,
        "CASBlobDeduplicationCacheHit",
        None,
        None,
        "CASBlobDeduplicationCacheHit is not a server counter on either build",
    ),
    Name(
        EVENT,
        "CASBlobGet",
        "CASBlobGet",
        None,
        "CASBlobGet is removed: blob data is read by the object-storage disk, "
        "not through the CAS backend, so no server read counted in it",
    ),
    Name(
        EVENT,
        "CASRootCompareSwap",
        "CASRootCompareSwap",
        None,
        "CASRootCompareSwap is removed: no caller passed the operation, so it never counted",
    ),
    Name(
        EVENT,
        "CASRefAppendDefiniteFailure",
        "CASRefAppendDefiniteFailure",
        None,
        "CASRefAppendDefiniteFailure is removed: the error cells of cas_requests_total "
        "also count transport failures",
    ),
    Name(
        EVENT,
        "CASRefGlobalListPages",
        "CASRefGlobalListPages",
        None,
        "CASRefGlobalListPages is removed: its pages are part of the ref list cell",
    ),
    Name(
        EVENT,
        "CASRefLogBodyGets",
        "CASRefLogBodyGets",
        None,
        "CASRefLogBodyGets is removed: no counter of new servers counts the ref log body "
        "reads alone",
    ),
    Name(
        EVENT,
        "CASRefRepoint",
        "CASRefRepoint",
        None,
        "CASRefRepoint is removed: a repoint is a RefRepoint row of system.cas_log",
    ),
    Name(
        EVENT,
        "CASBlobBodyPutAvoided",
        "CASBlobBodyPutAvoided",
        "CASBlobsReused",
        "",
    ),
    Name(
        EVENT,
        "CASBlobAdoptTrusted",
        "CASBlobAdoptTrusted",
        None,
        "CASBlobAdoptTrusted is removed: CASBlobsReused counts trusted adoption together "
        "with blobs found by HEAD",
    ),
    Name(
        EVENT,
        "CASGCRetiredRedeleted",
        "CASGCRetiredRedeleted",
        FromGcRunColumn("entries_bodies_deleted"),
        "",
    ),
    Name(
        EVENT,
        "CASGCRetiredCondemned",
        "CASGCRetiredCondemned",
        FromGcRunColumn("entries_condemned"),
        "",
    ),
    Name(
        EVENT,
        "CASGCRetiredGraduated",
        "CASGCRetiredGraduated",
        FromGcRunColumn("entries_intent_confirmed"),
        "",
    ),
    Name(
        EVENT,
        "CASConditionalWriteCommitted",
        "CASConditionalWriteCommitted",
        None,
        "CASConditionalWriteCommitted is removed: the put and compare_and_swap cells of "
        "cas_requests_total do not tell an applied conditional write from a blob upload",
    ),
    Name(
        EVENT,
        "CASConditionalWriteAttempts",
        "CASConditionalWriteAttempts",
        None,
        "CASConditionalWriteAttempts is removed: HTTP attempts are not counted",
    ),
    Name(
        EVENT,
        "CASBlobUploadFanoutBatches",
        "CASBlobUploadFanoutBatches",
        None,
        "CASBlobUploadFanoutBatches is removed: the upload pool is not counted",
    ),
    Name(
        EVENT,
        "CASBlobUploadFanoutTasks",
        "CASBlobUploadFanoutTasks",
        None,
        "CASBlobUploadFanoutTasks is removed: the upload pool is not counted",
    ),
    Name(
        EVENT,
        "CASGCRefWalkPlansBuilt",
        "CASGCRefWalkPlansBuilt",
        FromGcRunStatus(("Ok", "TooFewChanges")),
        "a GC round builds its plan before it decides to defer, so each Ok or "
        "TooFewChanges round built one; scheduled rounds are not in the count",
    ),
    Name(
        EVENT,
        "CASGCClampSuppressedPasses",
        "CASGCClampSuppressedPasses",
        "CASGCFoldsSuppressed",
        "",
    ),
    Name(
        EVENT,
        "CASRefSnapshotPublishBackoff",
        "CASRefSnapshotPublishBackoff",
        "CASRefSnapshotPublishBackoffs",
        "",
    ),
    Name(
        EVENT,
        "CASRefAppendPreAttemptRefused",
        "CASRefAppendPreAttemptRefused",
        None,
        "CASRefAppendPreAttemptRefused is removed: ref-log append chunks refused "
        "before the first request are not counted",
    ),
    Name(
        EVENT,
        "CASRefAppendSealRejected",
        "CASRefAppendSealRejected",
        None,
        "CASRefAppendSealRejected is removed: ref-log transactions rejected by a "
        "successor's seal are not counted",
    ),
    Name(
        EVENT,
        "CASRefRecoveryStragglerAdopted",
        "CASRefRecoveryStragglerAdopted",
        None,
        "CASRefRecoveryStragglerAdopted is removed: stragglers adopted by a ref-log "
        "recovery are not counted",
    ),
    # Gone before the series: deletion intents replaced the meta markers.
    Name(
        EVENT,
        "CASGCCondemnMarkerUnconfirmedCarry",
        None,
        None,
        "CASGCCondemnMarkerUnconfirmedCarry is removed: nothing writes or reads a condemn marker",
    ),
    Name(
        EVENT,
        "CASMetaPut",
        None,
        None,
        "CASMetaPut is removed: an insert writes no meta marker",
    ),
    Name(
        EVENT,
        "CASMetaCreateClean",
        None,
        None,
        "CASMetaCreateClean is removed: an insert writes no meta marker",
    ),
    Name(GC_RUN_COLUMN, "entries_condemned", "entries_condemned", "blobs_newly_condemned", ""),
    Name(
        GC_RUN_COLUMN,
        "entries_bodies_deleted",
        "entries_bodies_deleted",
        "blob_deletes_answered",
        "",
    ),
    Name(
        GC_RUN_COLUMN,
        "entries_intent_confirmed",
        "entries_intent_confirmed",
        "blobs_scheduled_for_deletion",
        "",
    ),
    Name(
        SYSTEM_TABLE,
        "cas_mounts",
        "cas_mounts",
        None,
        "system.cas_mounts is split into cas_disks, cas_gc and cas_pool_members",
    ),
)

NAMES_BY_KEY = {(item.kind, item.suite_name): item for item in NAMES}

# Counters that new servers give only through ``cas_requests_total``.
REQUEST_CELL_COUNTERS = frozenset(
    [item.suite_name for item in NAMES if item.kind == EVENT and isinstance(item.new, RequestCells)]
    + [GC_DELETES_AT_MOST]
)
assert len(NAMES_BY_KEY) == len(NAMES), "NAMES has two rows for one item"

# The CAS system tables that describe a disk and its pool, for diagnostic dumps.
CAS_STATE_TABLES = {
    OLD: ("cas_log", "cas_mounts"),
    NEW: ("cas_log", "cas_disks", "cas_gc", "cas_pool_members"),
}

REQUEST_CELLS_QUERY = (
    "SELECT labels['object'], labels['request'], labels['outcome'], value "
    "FROM system.dimensional_metrics WHERE metric = 'cas_requests_total' "
    "FORMAT TabSeparated"
)

# ``system.cas_gc_log`` columns that the suites read, as SQL that gives the old
# column and its old values on each shape. A new ``Failed`` round with a
# transient error code is an old ``Aborted`` one: both builds tell the two
# apart by the same codes (S3_ERROR, NETWORK_ERROR, ABORTED, TIMEOUT_EXCEEDED,
# SOCKET_TIMEOUT, MEMORY_LIMIT_EXCEEDED). ``blobs_deleted`` includes the blobs
# found already absent; ``objects_deleted`` did not. Old servers wrote round 0
# and outcome ``Unknown`` on Start and Phase rows. On a finish row they wrote
# the round the attempt committed, the last committed round on a deferred one,
# and 0 without a commit; new servers write the round the attempt works toward
# and keep a commit's generation in ``gc_generation``.
GC_LOG_ROUND_FINISH = {OLD: "Finish", NEW: "RoundFinish"}
GC_LOG_COLUMNS = {
    "round": (
        "multiIf(event_type != 'RoundFinish', 0, status = 'Ok', gc_round_number, "
        "status = 'TooFewChanges', gc_round_number - 1, "
        "status IN ('Failed', 'Cancelled') AND gc_generation IS NOT NULL, gc_round_number, 0)"
    ),
    "outcome": (
        "multiIf(event_type != 'RoundFinish', 'Unknown', "
        "status = 'Ok', 'Success', status = 'NotLeader', 'NotALeader', "
        "status = 'TooFewChanges', 'Deferred', status = 'Cancelled', 'Stopped', "
        "status = 'Failed' AND error_code IN (499, 210, 236, 159, 209, 241), 'Aborted', "
        "status = 'Failed', 'Error', 'Unknown')"
    ),
    "objects_deleted": "blobs_deleted - blobs_already_absent",
    "objects_absent": "blobs_already_absent",
    "objects_replaced": "blobs_replaced",
    "objects_spared": "blobs_spared",
    "duration_ms": "intDiv(duration_microseconds, 1000)",
    "candidates_marked": "blobs_newly_condemned",
    "entries_condemned": "blobs_newly_condemned",
    "entries_intent_confirmed": "blobs_scheduled_for_deletion",
    "entries_graduated": "blobs_scheduled_for_deletion",
    "entries_bodies_deleted": "blob_deletes_answered",
    "entries_redeleted": "blob_deletes_answered",
    "entries_body_delete_failed": "blob_delete_failures",
    "entries_redelete_failed": "blob_delete_failures",
    "fence_outs": "mounts_fenced",
}

# ``system.cas_gc_log`` phase rows: one row per phase a round attempt reached.
GC_LOG_PHASE_FINISH = {OLD: "Phase", NEW: "PhaseFinish"}
GC_LOG_PHASE_COLUMNS = {
    "round_id": "gc_round_attempt_id",
    "phase_duration_microseconds": "duration_microseconds",
}
# Old phase names and the new ones. A new phase that is not here keeps its name.
GC_PHASES = {
    "lease": "AcquireLease",
    "pre_fold_ref_drain": "ReconcileNamespaceCatalog",
    "heartbeat_floor": "CheckMountLeases",
    "defer_decision": "PlanFold",
    "parent_seal_read": "LoadParentRuns",
    "fold_ref_group": "GroupRefObjects",
    "fold_seal_read": "LoadFoldState",
    "fold_ref_intake": "ReadRefChanges",
    "intent_sweep_list": "ListDeletionIntents",
    "fold_reduce": "ReduceBlobReferences",
    "fold_seal_write": "WriteFoldSeal",
    "pending_deletes": "DeleteScheduledBlobs",
    "round_commit": "CommitRound",
    "handoff_reclaim": "ReclaimUnusedGenerations",
    "manifest_deletes": "DeleteRemovedPartManifests",
    "orphan_sweep": "DeleteOrphanManifests",
    "namespace_cleanup": "DeleteRemovedNamespaceObjects",
    "ref_object_cleanup": "DeleteFoldedRefObjects",
}
# ``phase_metrics`` keys by (old phase, old key): the new key on the phase that
# ``GC_PHASES`` names, or None when new servers do not publish such a key in
# ``system.cas_gc_log``.
GC_PHASE_METRICS = {
    ("fold_ref_intake", "logs_accounted"): None,
    ("fold_ref_intake", "logs_applied"): "ref_logs_applied",
    ("fold_ref_group", "ref_folding_aborted"): None,
    ("fold_reduce", "transactions_unapplied"): None,
    ("namespace_cleanup", "janitor_pages"): "removed_namespace_pages",
    ("namespace_cleanup", "janitor_keys"): "removed_namespace_objects_listed",
    ("namespace_cleanup", "janitor_deleted"): "removed_namespace_objects_deleted",
}
GC_PHASE_METRIC_REASONS = {
    ("fold_ref_intake", "logs_accounted"): "fold_ref_intake.logs_accounted is not published: "
    "the ReadRefChanges row carries ref_logs_applied only",
    ("fold_ref_group", "ref_folding_aborted"): "fold_ref_group.ref_folding_aborted is not published: "
    "the GroupRefObjects row carries no phase_metrics key",
    ("fold_reduce", "transactions_unapplied"): "fold_reduce.transactions_unapplied is removed: "
    "CASGCUnappliedFoldedTransactions counts the same transactions",
}

# Old ``system.cas_log`` event types, keyed with the old ``outcome`` a check
# filters on (None: any), that have one successor: the new rows that record
# the same occurrences. A None field of a row matches any value.
CasLogRow = namedtuple("CasLogRow", "event_type status reason")
CAS_LOG_TYPES = {
    ("blob_put", None): (CasLogRow("BlobWrite", None, None),),
    ("blob_reuse_adopt", None): (CasLogRow("BlobReuse", None, None),),
    ("blob_reuse_resurrect", None): (CasLogRow("BlobIntentObserve", None, None),),
    ("blob_delete", None): (
        CasLogRow("BlobDelete", "Ok", None),
        CasLogRow("BlobDelete", "Conflict", None),
    ),
    ("ref_drop", None): (CasLogRow("RefDrop", "Ok", ""),),
    ("precommit", None): (CasLogRow("PrecommitAdd", None, None),),
    ("precommit_removed", None): (
        CasLogRow("PrecommitRemove", "Ok", ""),
        CasLogRow("PrecommitRemove", "Skipped", None),
    ),
    ("precommit_reclaim", None): (CasLogRow("PrecommitRemove", "Ok", "WriterSuperseded"),),
    ("read_missing", None): (CasLogRow("ManifestRead", "Failed", "ObjectAbsent"),),
    ("corrupt_decode", None): (
        CasLogRow("BlobHeaderValidate", "Failed", None),
        CasLogRow("ManifestRead", "Failed", "ManifestIdMismatch"),
        CasLogRow("ManifestRead", "Failed", "ManifestNamespaceMismatch"),
    ),
    ("build_start", None): (CasLogRow("BuildStart", None, None),),
    ("build_publish", None): (CasLogRow("RefPublish", None, None),),
    ("manifest_put", None): (CasLogRow("ManifestWrite", None, None),),
    ("foreign_interference", None): (CasLogRow("ForeignInterferenceDetect", None, None),),
    ("watermark_renew", "recovered"): (CasLogRow("MountLeaseRenew", "Ok", None),),
    ("watermark_renew", "failed"): (
        CasLogRow("MountLeaseRenew", "Failed", None),
        CasLogRow("MountLeaseRenew", "Conflict", None),
    ),
}

# Old event types that the suites read and that have no single successor.
CAS_LOG_UNMAPPED = {
    "gc_recheck_verdict": "gc_recheck_verdict is split into BlobDelete, BlobSpare and "
    "BlobDeleteSchedule rows",
    "gc_lease_acquire": "gc_lease_acquire has no successor and no build wrote it",
    "gc_lease_steal": "gc_lease_steal has no successor and no build wrote it",
    "dangling_access": "dangling_access has no successor and no build wrote it",
    "corrupt_dangle": "corrupt_dangle has no successor and no build wrote it",
    "snap_journal_incoherent": "snap_journal_incoherent has no successor and no build wrote it",
    "exception": "exception has no successor and no build wrote it",
    "ref_publish": "ref_publish has no successor and no build wrote it",
}

# ``clickhouse disks cas-fsck`` summary keys of old servers and the new keys
# whose sum is the same count. A new key is absent when its phase did not run,
# and so is the old key then.
FSCK_SUMMARY_KEYS = {
    "reachable": ("blobs_reachable",),
    "dangling": ("blobs_missing", "manifests_missing_or_mismatched"),
    "unreachable": ("blobs_unreferenced", "manifests_unreferenced"),
    "pending_gc": ("blobs_unreferenced_scheduled_for_deletion",),
    "awaiting_gc": ("blobs_awaiting_fold",),
    "unaccounted": ("blobs_unaccounted",),
    "stale_edge": ("blobs_with_stale_references",),
    "corrupted_runs": ("gc_runs_corrupted",),
    "chain_broken": ("namespaces_chain_broken",),
    "lifeless_keys": ("keys_unparsable",),
    "unchecked": ("namespaces_unchecked",),
    "ref_records_walked": ("ref_records_walked",),
    "physical_bytes": ("blobs_listed_stored_bytes", "intents_stored_bytes"),
    "referenced_logical_bytes": ("blob_references_payload_bytes",),
    "distinct_blobs": ("blobs_referenced",),
    "total_blob_refs": ("blob_references",),
    "partial": ("is_partial",),
    "janitor_pending": ("namespace_objects_pending_cleanup",),
    "janitor_pending_bytes": ("namespace_objects_pending_cleanup_stored_bytes",),
    "janitor_pending_lives": ("namespace_lives_pending_cleanup",),
}
# Old keys that count a key the server cannot parse differently on the two
# builds: old servers count it as unreachable and unaccounted, and its bytes;
# new servers count it in ``keys_unparsable`` only. They are derived only from a
# summary with ``keys_unparsable=0``.
FSCK_KEYS_WITHOUT_UNPARSABLE = frozenset(
    {"unreachable", "unaccounted", "lifeless_keys", "physical_bytes"}
)
# The first key of a new summary line; an old line starts with ``reachable=``.
FSCK_NEW_SUMMARY_START = "status="
# ``cas-fsck --detail`` row classes renamed by new servers.
FSCK_DETAIL_CLASSES = {
    "missing": "dangling",
    "manifest-unreferenced": "unreachable",
    "key-unparsable": "lifeless-key",
}
# The count line of ``clickhouse disks cas-gc-dryrun``.
DRYRUN_COUNT_KEYS = {OLD: "preview_deletes", NEW: "blobs_previewed"}

# The state of one disk as old servers spelled it in ``system.cas_mounts``:
# ``lifecycle(lifecycle_reason)``. New servers give no reason for ``WritesPaused``,
# which covers old ``not_live(lease_expired)`` and a transient loss of liveness.
DISK_LIFECYCLE_QUERY = {
    OLD: "SELECT lifecycle || '(' || lifecycle_reason || ')' FROM system.cas_mounts "
    "WHERE disk = '{disk}'",
    NEW: "SELECT multiIf(state = 'Live', 'live()', state = 'WritesPaused', 'not_live()', "
    "state = 'IdentityLost', 'identity_lost()', state = 'PoolReplaced', 'vanished(replaced)', "
    "state = 'PoolForgotten', 'vanished(forgotten)', state = 'Constructing', 'constructing()', "
    "'shutdown()') FROM system.cas_disks WHERE disk_name = '{disk}'",
}

# The mount slot of one pool member, ``state, writer_epoch, retirement_verified``, in the
# old spelling of ``state`` (``live``, ``expired``, ``terminated``, ``fenced``, ``retired``).
# New servers keep the members in ``system.cas_pool_members``.
MOUNT_SLOT_QUERY = {
    OLD: "SELECT state, writer_epoch, retirement_verified FROM system.cas_mounts "
    "WHERE disk = '{disk}' AND server_root_id = '{server_root_id}' "
    "ORDER BY writer_epoch DESC LIMIT 1",
    NEW: "SELECT lower(toString(state)), writer_epoch, is_retirement_verified "
    "FROM system.cas_pool_members "
    "WHERE disk_name = '{disk}' AND server_root_id = '{server_root_id}' "
    "ORDER BY writer_epoch DESC LIMIT 1",
}

# The columns of the one-row report of ``SYSTEM CAS DROP POOL MEMBER``, in order. Old
# servers say whether the member was retired in ``member_retired``; new servers say it in
# ``status``, which is ``Ok`` for a verified retirement.
DROP_POOL_MEMBER_COLUMNS = {
    OLD: (
        "server_root_id",
        "namespaces_removed",
        "namespaces_already_removed",
        "committed_refs_removed",
        "precommits_removed",
        "manifest_debris_removed",
        "staging_objects_removed",
        "mountpoint_objects_removed",
        "member_retired",
        "warnings",
        "namespaces_pending_gc",
    ),
    NEW: (
        "disk_name",
        "server_root_id",
        "status",
        "warnings",
        "namespaces_removed",
        "namespaces_already_removed",
        "namespaces_pending_gc",
        "refs_removed",
        "precommits_removed",
        "manifests_deleted",
        "staging_objects_deleted",
        "mount_objects_deleted",
    ),
}


def member_retired(shape, report):
    """Whether a ``SYSTEM CAS DROP POOL MEMBER`` report, as a dict, says the member is retired."""
    if shape == OLD:
        return report["member_retired"] in ("1", "true")
    return report["status"] == "Ok"


# The lease of this server's own mount of a disk, ``state, lifecycle, renewal sequence,
# seconds until expiry``. New servers give the lease in ``system.cas_pool_members`` (the row
# with ``is_local``) and the lifecycle in ``system.cas_disks``.
OWN_MOUNT_QUERY = {
    OLD: "SELECT state, lifecycle, renewal_sequence, dateDiff('second', now(), expires_at) "
    "FROM system.cas_mounts WHERE disk = '{disk}' AND renewal_in_progress IS NOT NULL "
    "FORMAT TSV",
    NEW: "SELECT lower(toString(m.state)), lower(toString(d.state)), m.lease_renewal_number, "
    "dateDiff('second', now(), m.lease_expiration_time) "
    "FROM system.cas_pool_members AS m INNER JOIN system.cas_disks AS d "
    "ON m.disk_name = d.disk_name "
    "WHERE m.disk_name = '{disk}' AND m.is_local = 1 FORMAT TSV",
}

# Every ``CAS*`` ProfileEvent of each shape, from ``src/Common/ProfileEvents.cpp``.
PROFILE_EVENTS = {
    OLD: (
        "CASBlobAdoptTrusted",
        "CASBlobBodyPutAvoided",
        "CASBlobCompareSwap",
        "CASBlobCompareSwapConflict",
        "CASBlobDelete",
        "CASBlobGet",
        "CASBlobGetStream",
        "CASBlobHead",
        "CASBlobHeadMiss",
        "CASBlobIntentDelete",
        "CASBlobIntentGet",
        "CASBlobIntentList",
        "CASBlobIntentPut",
        "CASBlobList",
        "CASBlobOverwrite",
        "CASBlobPublishAttemptFailed",
        "CASBlobPublishDigestMismatch",
        "CASBlobPublishGaveUp",
        "CASBlobPut",
        "CASBlobPutDeduplicated",
        "CASBlobReuseIntentPresent",
        "CASBlobReuseTokenRejected",
        "CASBlobUploadFanoutBatches",
        "CASBlobUploadFanoutTasks",
        "CASBulkDeleteRequests",
        "CASConditionalWriteAttempts",
        "CASConditionalWriteCommitted",
        "CASConditionalWriteDefiniteFailure",
        "CASConditionalWriteUnresolved",
        "CASDataRootVanished",
        "CASDetachedWorkDrainTimeouts",
        "CASEventDroppedContextExpired",
        "CASGCClampSuppressedPasses",
        "CASGCCompareSwap",
        "CASGCCompareSwapConflict",
        "CASGCDeadPrecommitSkipped",
        "CASGCDelete",
        "CASGCEnumerationPages",
        "CASGCGet",
        "CASGCGetStream",
        "CASGCHead",
        "CASGCHeadMiss",
        "CASGCHeartbeatFenceOuts",
        "CASGCIntentAdopted",
        "CASGCIntentConfirmedExisting",
        "CASGCIntentCreated",
        "CASGCIntentDeleted",
        "CASGCIntentDeletedOnSpare",
        "CASGCIntentLeftOnSpare",
        "CASGCIntentStandingAnomaly",
        "CASGCIntentTokenRejected",
        "CASGCIntentUnconfirmedCarry",
        "CASGCList",
        "CASGCNamespaceCleanupLeaks",
        "CASGCOverwrite",
        "CASGCPut",
        "CASGCPutDeduplicated",
        "CASGCReadAheadHit",
        "CASGCReadAheadMiss",
        "CASGCReadAheadWasted",
        "CASGCRebuildVirginByEnumeration",
        "CASGCRefWalkPlansBuilt",
        "CASGCRetiredBodyDeleted",
        "CASGCRetiredBodyDeleteFailed",
        "CASGCRetiredCondemned",
        "CASGCRetiredGraduated",
        "CASGCRetiredIntentConfirmed",
        "CASGCRetiredRedeleted",
        "CASGCRetiredRedeleteFailed",
        "CASGCRetiredSpared",
        "CASGCRetiredSparedByReref",
        "CASGCRetireReplaced",
        "CASGCStalledCreatingCancelled",
        "CASGCStuckRemovals",
        "CASGCUnappliedFoldedTransactions",
        "CASGCUndecodableBlobBody",
        "CASGCUnmatchedAdoptedParentLives",
        "CASGCUnmatchedRemoveDeltas",
        "CASHotKeyCacheStarts",
        "CASHotKeyCacheVerdictsReread",
        "CASHotKeyQueueWaitMicroseconds",
        "CASHotKeyReadStarts",
        "CASIdentityLost",
        "CASInlineWriteMemoryBudgetSpills",
        "CASManifestCompareSwap",
        "CASManifestCompareSwapConflict",
        "CASManifestDelete",
        "CASManifestGet",
        "CASManifestGetStream",
        "CASManifestHead",
        "CASManifestHeadMiss",
        "CASManifestInlineEntriesSelectedForBlob",
        "CASManifestList",
        "CASManifestOverwrite",
        "CASManifestPut",
        "CASManifestPutDeduplicated",
        "CASMountExclusivityViolation",
        "CASMountLeaseLost",
        "CASMountReleaseSkippedForeignOccupant",
        "CASMountRenewalAttempts",
        "CASMountRenewalDeadlineExceeded",
        "CASMountRenewalRecovered",
        "CASMountRenewalResolved",
        "CASMountRenewalRetries",
        "CASOtherCompareSwap",
        "CASOtherCompareSwapConflict",
        "CASOtherDelete",
        "CASOtherGet",
        "CASOtherGetStream",
        "CASOtherHead",
        "CASOtherHeadMiss",
        "CASOtherList",
        "CASOtherOverwrite",
        "CASOtherPut",
        "CASOtherPutDeduplicated",
        "CASOwnCreatingCancelled",
        "CASOwnershipConflict",
        "CASPartFolderManifestGets",
        "CASPartFolderViewHits",
        "CASPartFolderViewInvalidations",
        "CASPartFolderViewMisses",
        "CASPartFolderViewOversizedBypasses",
        "CASPartFolderViewValidationMismatches",
        "CASRefAppendDefiniteFailure",
        "CASRefAppendOccupantUnreadable",
        "CASRefAppendPreAttemptRefused",
        "CASRefAppendSealRejected",
        "CASRefAppendTombstoneWritten",
        "CASRefAppendUnwedged",
        "CASRefAppendWedged",
        "CASRefBatchedMutations",
        "CASRefBatchFlushes",
        "CASRefBatchScopeCuts",
        "CASRefCheckpointIdenticalSkip",
        "CASRefCheckpointNotAdvanced",
        "CASRefCheckpointPublished",
        "CASRefCheckpointStamped",
        "CASRefCleanupChunksUnderCatalogChange",
        "CASRefCleanupNamespacesSkipped",
        "CASRefCleanupObjectsDeleted",
        "CASRefCleanupObjectsPlanned",
        "CASRefCleanupStoppedAuthorityUnverified",
        "CASRefCleanupStoppedLeaseMoved",
        "CASRefEmittedEdges",
        "CASRefGlobalListPages",
        "CASRefLogBodyGets",
        "CASRefManifestBodyFoldGets",
        "CASRefMaterializeCopy",
        "CASRefMaterializeInPlace",
        "CASRefMove",
        "CASRefNeedsRecovery",
        "CASRefQueueWaitMicroseconds",
        "CASRefRecoveryCancelled",
        "CASRefRecoveryEpochSealAdopted",
        "CASRefRecoveryEpochSealed",
        "CASRefRecoveryRestarts",
        "CASRefRecoveryRetries",
        "CASRefRecoveryStragglerAdopted",
        "CASRefRecoveryStreamHole",
        "CASRefRepoint",
        "CASRefRollbackBestEffortDropFailed",
        "CASRefSnapshotPublishBackoff",
        "CASRefSnapshotPublishDispatched",
        "CASRefSnapshotPutBytes",
        "CASRefSnapshotTailLogs",
        "CASRefStalePrecommitsReclaimed",
        "CASRefSweepDeferred",
        "CASRefSweepRearmed",
        "CASRefTableEvictions",
        "CASRelinkConfirmRefusedLaneBroken",
        "CASRelinkConfirmRefusedLaneWedged",
        "CASRelinkConfirmRefusedMountCannotSpeak",
        "CASRelinkConfirmRefusedRefMutationInFlight",
        "CASRelinkConfirmRefusedSlotMoved",
        "CASRelinkConfirmRefusedSlotUnreadable",
        "CASRelinkConfirmRefusedStateLockBusy",
        "CASRemountAttempts",
        "CASRemountFailed",
        "CASRemountHeldTransient",
        "CASRemountSucceeded",
        "CASRequestAttempt",
        "CASRequestConflictPause",
        "CASRequestConnectFailureHint",
        "CASRequestFenceLostPostWrite",
        "CASRequestFirstAttemptFuse",
        "CASRequestGaveUp",
        "CASRequestRefused",
        "CASRequestReissue",
        "CASRequestResolveRead",
        "CASRootCompareSwap",
        "CASRootCompareSwapConflict",
        "CASRootDelete",
        "CASRootGet",
        "CASRootGetStream",
        "CASRootHead",
        "CASRootHeadMiss",
        "CASRootList",
        "CASRootOverwrite",
        "CASRootPut",
        "CASRootPutDeduplicated",
        "CASServerCompareSwap",
        "CASServerCompareSwapConflict",
        "CASServerDelete",
        "CASServerGet",
        "CASServerGetStream",
        "CASServerHead",
        "CASServerHeadMiss",
        "CASServerList",
        "CASServerOverwrite",
        "CASServerPut",
        "CASServerPutDeduplicated",
    ),
    NEW: (
        "CASAdmissionRefusedReads",
        "CASAdmissionRefusedWrites",
        "CASBlobPublishAttemptFailed",
        "CASBlobPublishDigestMismatch",
        "CASBlobPublishGaveUp",
        "CASBlobReadAbsent",
        "CASBlobReadAbsentRowsSuppressed",
        "CASBlobReuseTokenRejected",
        "CASBlobsDeleted",
        "CASBlobsDeletedBytes",
        "CASBlobsReused",
        "CASBlobsReusedBytes",
        "CASBlobsWritten",
        "CASBlobsWrittenBytes",
        "CASBlobsWrittenOverIntent",
        "CASDetachedWorkDrainTimeouts",
        "CASDisksIdentityLost",
        "CASDisksVanished",
        "CASFsckRunsFailed",
        "CASGCFoldsSuppressed",
        "CASGCIntentCreatesUnconfirmed",
        "CASGCIntentStandingAnomaly",
        "CASGCIntentTokenRejected",
        "CASGCNamespaceCleanupLeaks",
        "CASGCReadAheadHits",
        "CASGCReadAheadMisses",
        "CASGCReadAheadWasted",
        "CASGCRetiredBodyDeleteFailed",
        "CASGCRoundsCancelled",
        "CASGCRoundsFailed",
        "CASGCStuckRemovals",
        "CASGCUnappliedFoldedTransactions",
        "CASGCUndecodableBlobBody",
        "CASGCUnmatchedRemoveDeltas",
        "CASHotKeyCacheStarts",
        "CASHotKeyCacheVerdictsReread",
        "CASHotKeyQueueWaitMicroseconds",
        "CASHotKeyReadStarts",
        "CASInlineFilesWrittenBytes",
        "CASInlineWriteMemoryBudgetSpills",
        "CASManifestDecodeCacheEvictions",
        "CASManifestDecodeCacheHits",
        "CASManifestDecodeCacheMisses",
        "CASManifestsDeleted",
        "CASManifestsWritten",
        "CASMountExclusivityViolation",
        "CASMountLeasesLost",
        "CASMountRemountsFailed",
        "CASMountRenewalDeadlineExceeded",
        "CASMountRenewalRetries",
        "CASMountsFencedByGC",
        "CASMountWritePauses",
        "CASPartFolderCacheHits",
        "CASPartFolderCacheInvalidations",
        "CASPartFolderCacheMisses",
        "CASPartFolderCacheOversizedBypasses",
        "CASPartFolderCacheValidationMismatches",
        "CASPartFolderManifestGets",
        "CASRefAppendOccupantUnreadable",
        "CASRefAppendTombstoneWritten",
        "CASRefAppendUnwedged",
        "CASRefAppendWedged",
        "CASRefBatchedMutations",
        "CASRefBatchFlushes",
        "CASRefCatalogConflictPause",
        "CASRefCheckpointNotAdvanced",
        "CASRefCleanupStoppedAuthorityUnverified",
        "CASRefNeedsRecovery",
        "CASRefQueueWaitMicroseconds",
        "CASRefRecoveryEpochSealed",
        "CASRefRecoveryRetries",
        "CASRefRecoveryStreamHole",
        "CASRefRollbackBestEffortDropFailed",
        "CASRefSnapshotPublishBackoffs",
        "CASRefSnapshotPublishDispatched",
        "CASRefSnapshotPutBytes",
        "CASRefTableEvictions",
        "CASRelinkConfirmRefusedLaneBroken",
        "CASRelinkConfirmRefusedLaneWedged",
        "CASRelinkConfirmRefusedMountCannotSpeak",
        "CASRelinkConfirmRefusedRefMutationInFlight",
        "CASRelinkConfirmRefusedSlotMoved",
        "CASRelinkConfirmRefusedSlotUnreadable",
        "CASRelinkConfirmRefusedStateLockBusy",
        "CASRemountHeldTransient",
        "CASRequestConnectFailureHint",
        "CASRequestGaveUp",
        "CASRequestRefused",
        "CASRequestReissue",
        "CASRetryLater",
    ),
}


def shape_from_markers(markers):
    """Return the shape whose ``SHAPE_MARKERS`` are exactly ``markers``."""
    markers = frozenset(markers)
    for shape, expected in SHAPE_MARKERS.items():
        if markers == expected:
            return shape
    raise AssertionError(
        f"the server matches no CAS name shape: found {sorted(markers)}, "
        f"expected one of {({s: sorted(m) for s, m in SHAPE_MARKERS.items()})}"
    )


_shapes = {}


def server_shape(node):
    """Return ``OLD`` or ``NEW`` for ``node``; the server is probed once per node name."""
    return server_shape_by_probe(
        node.name,
        lambda sql: node.query(sql, settings=[("system_events_show_zero_values", 1)]).output,
    )


def first_shape(nodes, shape_of):
    """The shape ``shape_of`` gives for the first of ``nodes`` that answers; the
    nodes of a cluster run one build, so a node that is down does not stop a check.
    A shape the suite does not know raises ``AssertionError`` at once; when no node
    answers, the last error is raised."""
    error = None
    for node in nodes:
        try:
            return shape_of(node)
        except AssertionError:
            raise
        except Exception as e:
            error = e
    raise error


def forget_server_shape(node):
    """Probe ``node`` again on next use, for a test that replaces its binary."""
    _shapes.pop(node.name, None)


def lookup(shape, kind, suite_name):
    """Return what ``suite_name`` is on ``shape``: a name, ``RequestCells``,
    ``FromGcRunColumn``, ``FromGcRunStatus``, or None. A name without a row is the same on both shapes."""
    assert shape in SHAPES, f"unknown CAS name shape {shape!r}"
    item = NAMES_BY_KEY.get((kind, suite_name))
    if item is None:
        return suite_name
    return item.old if shape == OLD else item.new


def absence_reason(shape, kind, suite_name):
    """Return why ``shape`` has no ``suite_name``, or "" when it has one."""
    if lookup(shape, kind, suite_name) is not None:
        return ""
    return NAMES_BY_KEY[(kind, suite_name)].reason


def describe_source(found):
    """Text for a ``lookup`` result in a message."""
    if isinstance(found, RequestCells):
        objects = "|".join(found.objects) if found.objects else "any object"
        return (
            f"cas_requests_total {objects}/{'|'.join(found.requests)}/"
            f"{'|'.join(found.outcomes)}"
        )
    return str(found)


def server_name(shape, kind, suite_name):
    """Return the name ``suite_name`` has on ``shape``.

    Fails, naming the item, when the shape has no such item or reads it from
    another source.
    """
    found = lookup(shape, kind, suite_name)
    assert found is not None, (
        f"{kind} {suite_name} does not exist on {shape} servers: "
        f"{absence_reason(shape, kind, suite_name)}"
    )
    assert isinstance(found, str), (
        f"{kind} {suite_name} is read from {found} on {shape} servers, not by name"
    )
    return found


def row_value(row, shape, kind, suite_name):
    """Return the column of ``row`` that holds ``suite_name`` on ``shape``.

    A missing column fails instead of reading as zero.
    """
    column = server_name(shape, kind, suite_name)
    assert column in row, (
        f"{kind} {suite_name} is {column} on {shape} servers, "
        f"but the row has no such column: {row}"
    )
    return row[column]


def event_registry_difference(shape, server_events):
    """Compare the CAS events a server lists with ``PROFILE_EVENTS[shape]``.

    Returns ``(extra, missing, not_read)``: sorted names only the server has,
    sorted names only the list has, and ``{name: reason}`` for each event of
    ``OLD_BUILD_MISSING_EVENTS`` an old server lacks. The events of
    ``OLD_BUILD_EXTRA_EVENTS`` are not extra on an old server.
    """
    expected = set(PROFILE_EVENTS[shape])
    server_events = set(server_events)
    if shape != OLD:
        return sorted(server_events - expected), sorted(expected - server_events), {}
    lacking = expected - server_events
    not_read = {
        name: OLD_BUILD_MISSING_EVENTS[name]
        for name in sorted(lacking & set(OLD_BUILD_MISSING_EVENTS))
    }
    return (
        sorted(server_events - expected - OLD_BUILD_EXTRA_EVENTS),
        sorted(lacking - set(not_read)),
        not_read,
    )


def server_shape_by_probe(key, run_probe):
    """Return the shape of the server ``key`` names; ``run_probe(sql)`` returns
    the text of a query run with ``system_events_show_zero_values = 1``. The
    server is probed once per key."""
    if key not in _shapes:
        markers = [line.strip() for line in run_probe(SHAPE_PROBE).splitlines() if line.strip()]
        _shapes[key] = shape_from_markers(markers)
    return _shapes[key]


# Labels of ``cas_requests_total``, from ``Backend/CasRequestMetrics.cpp``.
REQUEST_CELL_LABELS = (
    frozenset({"blob", "manifest", "ref", "intent", "server_root", "gc_state", "other"}),
    frozenset({"put", "compare_and_swap", "head", "get", "delete", "delete_batch", "list"}),
    frozenset({"ok", "exists", "conflict", "miss", "error"}),
)


def parse_request_cells(text):
    """Parse ``REQUEST_CELLS_QUERY`` output into ``{(object, request, outcome): value}``.

    Raises ``ValueError`` on a line it cannot read, so a cell is never dropped.
    """
    cells = {}
    for line in text.splitlines():
        if not line.strip():
            continue
        parts = line.split("\t")
        if len(parts) != 4 or any(
            label not in known for label, known in zip(parts, REQUEST_CELL_LABELS)
        ):
            raise ValueError(f"unexpected cas_requests_total line: {line!r}")
        cells[tuple(parts[:3])] = int(float(parts[3]))
    return cells


class CountersUnavailable(Exception):
    """A counter was read from a node whose counters could not be read."""


class UnmeasuredCounters:
    """Counters of a node that did not answer, or a delta or total that uses them.

    Every read raises ``CountersUnavailable``, so a gap is never read as zero.
    Not a ``dict``: a report that stores one prints ``str()``, the reason,
    instead of an empty mapping. ``measured`` holds the sums over the nodes that
    answered; read it with ``lower_bound``. ``unread`` None means no counter was
    read in full; a set names the only counters that were not (``read_value``).
    """

    def __init__(self, reason, measured=None, unread=None):
        self.reason = reason
        self.measured = dict(measured or {})
        self.unread = unread

    def _refuse(self, *args, **kwargs):
        raise CountersUnavailable(f"counters not read: {self.reason}")

    __getitem__ = get = __contains__ = __iter__ = __len__ = __bool__ = _refuse
    keys = values = items = _refuse

    def __str__(self):
        return f"not read: {self.reason}"

    def __repr__(self):
        return f"UnmeasuredCounters({self.reason!r})"


def read_value(counters, name):
    """``name`` in ``counters`` when it was read in full, else None."""
    if isinstance(counters, UnmeasuredCounters):
        if counters.unread is None or name in counters.unread:
            return None
        return int(counters.measured.get(name, 0))
    return int(counters.get(name, 0))


def counters_delta(before, after):
    """``after - before`` per counter, zero deltas dropped. A counter that went
    down (a restart) gives its ``after`` value. A gap in either gives a gap that
    keeps the counters both read in full."""
    gaps = [snap for snap in (after, before) if isinstance(snap, UnmeasuredCounters)]
    for snap in gaps:
        if snap.unread is None:
            return UnmeasuredCounters(snap.reason)
    unread = frozenset().union(*(snap.unread for snap in gaps))
    after_values = after.measured if isinstance(after, UnmeasuredCounters) else after
    before_values = before.measured if isinstance(before, UnmeasuredCounters) else before
    out = {}
    for k, v in after_values.items():
        if k in unread:
            continue
        d = v - before_values.get(k, 0)
        if d > 0:
            out[k] = d
        elif d < 0:
            out[k] = v
    return UnmeasuredCounters(gaps[0].reason, out, unread) if gaps else out


def cluster_counters_delta(before, after, restarted=False):
    """Per-node ``counters_delta`` plus ``_total``, which is a gap when any node's delta is.

    ``restarted``: every node restarted inside the window, so a node not read
    before it counts from zero.
    """
    per_node = {}
    total = {}
    gap = ""
    unread = frozenset()
    for node, aft in after.items():
        prior = before.get(node, {})
        if restarted and isinstance(prior, UnmeasuredCounters):
            prior = {}
        d = counters_delta(prior, aft)
        per_node[node] = d
        if isinstance(d, UnmeasuredCounters):
            gap = gap or f"{node}: {d.reason}"
            if d.unread is None:
                unread = None
                continue
            if unread is not None:
                unread |= d.unread
            d = d.measured
        for k, v in d.items():
            total[k] = total.get(k, 0) + v
    per_node["_total"] = UnmeasuredCounters(gap, total, unread) if gap else total
    return per_node


def lower_bound(counters, name):
    """``name`` in ``counters``; for ``UnmeasuredCounters``, its sum over the nodes
    that answered. Per-node deltas are never negative, so that sum is a lower bound."""
    if isinstance(counters, UnmeasuredCounters):
        return int(counters.measured.get(name, 0))
    return int(counters.get(name, 0))


def at_least_key(name):
    """The key under which a window with a node down keeps ``lower_bound`` of ``name``."""
    return f"{name} at least"


def floor_of(values, name):
    """The lower bound of ``name`` in observed ``values``: the value when it was read,
    else the sum kept under ``at_least_key``, else 0."""
    value = values[name]
    return value if isinstance(value, int) else int(values.get(at_least_key(name), 0))


def grew_from(first, last, last_floor, grew, first_floor=0):
    """``grew(first, last)`` when both were read; True when ``first`` was read and
    ``grew(first, last_floor)`` already holds; False when ``last`` was read and
    ``grew(first_floor, last)`` does not hold; else None. ``grew`` must rise with
    its second argument and fall with its first."""
    if isinstance(first, int) and isinstance(last, int):
        return grew(first, last)
    if isinstance(first, int) and grew(first, last_floor):
        return True
    if isinstance(last, int) and not grew(first_floor, last):
        return False
    return None


def within_limit(value, floor, limit):
    """Whether a counter stayed at most ``limit``: decided by ``value`` when it is an
    int (it was read), by ``floor`` (``lower_bound``) when that is already over the
    limit, else None."""
    if isinstance(value, int):
        return value <= limit
    return False if floor > limit else None


def reaches(value, floor, minimum):
    """Whether a counter reached ``minimum``: decided by ``value`` when it is an int,
    by ``floor`` when that already reaches it, else None."""
    if isinstance(value, int):
        return value >= minimum
    return True if floor >= minimum else None


def all_of(*checks):
    """False when a check is False, None when one is None (not decided), else True."""
    if False in checks:
        return False
    return None if None in checks else True


def request_cells_sum(cells, wanted):
    """Sum the parsed ``cells`` that ``wanted`` (a ``RequestCells``) selects.

    A cell appears at its first count, so a missing cell is zero. The counter is
    server-wide: a check takes the difference of two reads.
    """
    total = 0
    for (obj, request, outcome), value in cells.items():
        if wanted.objects is not None and obj not in wanted.objects:
            continue
        if request in wanted.requests and outcome in wanted.outcomes:
            total += value
    return total


def request_cells_unread(reason, values):
    """Counters of a new server whose ``system.events`` answered and whose
    ``cas_requests_total`` did not: only the counters built from it are not read."""
    measured = {k: v for k, v in values.items() if k not in REQUEST_CELL_COUNTERS}
    return UnmeasuredCounters(reason, measured, REQUEST_CELL_COUNTERS)


def suite_event_values(shape, events, cells):
    """Return the ``NAMES`` counters of a new server by suite name.

    ``events`` maps server event names to values; ``cells`` is the output of
    ``parse_request_cells``. An item the server has no counter for is left out.
    On old servers, ``events`` already uses suite names and nothing is added.
    """
    if shape == OLD:
        return {}
    values = {}
    for item in NAMES:
        if item.kind != EVENT:
            continue
        if isinstance(item.new, RequestCells):
            values[item.suite_name] = request_cells_sum(cells, item.new)
        elif isinstance(item.new, str) and item.new in events:
            values[item.suite_name] = events[item.new]
    values[GC_DELETES_AT_MOST] = request_cells_sum(cells, GC_DELETE_CELLS)
    return values


def gc_log_columns(shape, columns):
    """Return SQL selecting ``columns`` of ``system.cas_gc_log`` under their old names."""
    if shape == OLD:
        return ", ".join(columns)
    return ", ".join(
        f"{GC_LOG_COLUMNS[c]} AS {c}" if c in GC_LOG_COLUMNS else c for c in columns
    )


def _cas_log_quote(value):
    assert "'" not in value and "\\" not in value, f"not a plain value: {value!r}"
    return f"'{value}'"


def cas_log_condition(shape, event_type, outcome=None):
    """Return a SQL condition on ``system.cas_log`` for an old event type and outcome.

    Fails, naming the type, when new servers have no single successor for it.
    """
    if shape == OLD:
        condition = f"event_type = {_cas_log_quote(event_type)}"
        if outcome is not None:
            condition += f" AND outcome = {_cas_log_quote(outcome)}"
        return condition
    rows = CAS_LOG_TYPES.get((event_type, outcome))
    assert rows is not None, (
        f"system.cas_log event type {event_type} (outcome {outcome}) has no successor "
        f"on {shape} servers: {CAS_LOG_UNMAPPED.get(event_type, 'not in CAS_LOG_TYPES')}"
    )
    alternatives = []
    for row in rows:
        parts = [f"event_type = {_cas_log_quote(row.event_type)}"]
        if row.status is not None:
            parts.append(f"status = {_cas_log_quote(row.status)}")
        if row.reason is not None:
            parts.append(f"reason = {_cas_log_quote(row.reason)}")
        alternatives.append("(" + " AND ".join(parts) + ")")
    return "(" + " OR ".join(alternatives) + ")"


# ``system.cas_log`` row counts by type; ``{where}`` is a condition.
CAS_LOG_COUNT_QUERY = {
    OLD: "SELECT event_type, count() FROM system.cas_log WHERE {where} "
    "GROUP BY event_type ORDER BY event_type FORMAT TabSeparated",
    NEW: "SELECT event_type, status, reason, count() FROM system.cas_log WHERE {where} "
    "GROUP BY event_type, status, reason FORMAT TabSeparated",
}


def cas_log_counts(shape, text):
    """Parse ``CAS_LOG_COUNT_QUERY`` output into row counts by old event type.

    On new servers only the types of ``CAS_LOG_TYPES`` without an outcome are
    counted, so a type that has no successor is absent.
    """
    counts = {}
    for line in text.splitlines():
        parts = line.split("\t")
        if shape == OLD and len(parts) == 2:
            counts[parts[0]] = counts.get(parts[0], 0) + int(parts[1])
        elif shape == NEW and len(parts) == 4:
            event_type, status, reason, count = parts
            for (old_type, outcome), rows in CAS_LOG_TYPES.items():
                if outcome is not None:
                    continue
                if any(
                    row.event_type == event_type
                    and row.status in (None, status)
                    and row.reason in (None, reason)
                    for row in rows
                ):
                    counts[old_type] = counts.get(old_type, 0) + int(count)
    return counts


# ``system.cas_log`` columns of the lifetime trace of one object.
CAS_LOG_LIFETIME_COLUMNS = {
    OLD: (
        "event_time_microseconds",
        "event_type",
        "namespace",
        "ref_name",
        "object_kind",
        "object_hash",
        "token",
        "outcome",
        "reason",
    ),
    NEW: (
        "event_time_microseconds",
        "event_type",
        "status",
        "reason",
        "namespace",
        "ref_name",
        "blob_hash",
        "object_key",
        "object_version",
    ),
}


def cas_log_blob_condition(shape, blob_hex):
    """Return a SQL condition on the ``system.cas_log`` rows of the blob with content
    hash ``blob_hex``. Both builds write the hash as ``<algorithm>:<hex>``."""
    column = "object_hash" if shape == OLD else "blob_hash"
    return f"endsWith({column}, {_cas_log_quote(':' + blob_hex)})"


def parse_key_values(text):
    """Parse ``key=value`` tokens; a value is an int, a float, or the text."""
    out = {}
    for token in text.split():
        if "=" not in token:
            continue
        key, value = token.split("=", 1)
        try:
            out[key] = float(value) if "." in value else int(value)
        except ValueError:
            out[key] = value
    return out


def fsck_summary_as_old(new_summary):
    """Return a new ``cas-fsck`` summary with the old keys added.

    An old key is added only when every new key it sums is present, so an
    unmeasured count stays missing instead of reading as zero.
    """
    out = dict(new_summary)
    no_unparsable = new_summary.get("keys_unparsable") == 0
    for old_key, new_keys in FSCK_SUMMARY_KEYS.items():
        if old_key in FSCK_KEYS_WITHOUT_UNPARSABLE and not no_unparsable:
            continue
        if all(k in new_summary for k in new_keys):
            out[old_key] = sum(int(new_summary[k]) for k in new_keys)
    return out


def fsck_zero_check(summary, old_keys):
    """Whether every ``old_keys`` count of an old-keyed ``cas-fsck`` summary is 0:
    True, False, or None when one is not printed and no count is positive.

    A positive new key fails the check even when the rest of its sum is missing:
    new servers print a finding whenever they found one.
    """
    measured = True
    for old_key in old_keys:
        for key in (old_key,) + FSCK_SUMMARY_KEYS.get(old_key, ()):
            if int(summary.get(key) or 0) > 0:
                return False
        if summary.get(old_key) in (None, ""):
            measured = False
    return True if measured else None


def fsck_counts_text(summary, old_keys):
    """The printed counts behind ``old_keys``, for a verdict's observed value."""
    keys = [k for old in old_keys for k in (old,) + FSCK_SUMMARY_KEYS.get(old, ())]
    return " ".join(f"{k}={summary.get(k)}" for k in dict.fromkeys(keys) if k in summary) or "none"


_OLD_GC_PHASES = {new: old for old, new in GC_PHASES.items()}


def old_gc_phase(phase):
    """Return the old name of a ``system.cas_gc_log`` phase; a name without an
    old one, or already old, is returned unchanged."""
    return _OLD_GC_PHASES.get(phase, phase)


def gc_phase_metric_key(shape, phase, key):
    """Return the ``phase_metrics`` key that ``shape`` uses for an old phase and key.

    None when the shape has no such key: a missing map key reads as zero, so the
    caller must not read it.
    """
    if shape == OLD:
        return key
    return GC_PHASE_METRICS.get((phase, key), key)


def main(argv=None):
    """Shape probe for shell scripts: ``probe`` prints the query, ``shape`` reads its
    answer on stdin and prints ``old`` or ``new``, or fails naming what it found."""
    import sys

    command = (sys.argv[1:] if argv is None else argv) or [""]
    if command == ["probe"]:
        # system.events leaves out counters at zero unless asked.
        print(SHAPE_PROBE + " SETTINGS system_events_show_zero_values = 1")
        return 0
    if command == ["shape"]:
        markers = [line.strip() for line in sys.stdin if line.strip()]
        try:
            print(shape_from_markers(markers))
        except AssertionError as e:
            print(f"cannot tell the CAS server shape: {e}", file=sys.stderr)
            return 1
        return 0
    print("usage: compat.py probe | shape", file=sys.stderr)
    return 2


if __name__ == "__main__":
    raise SystemExit(main())
