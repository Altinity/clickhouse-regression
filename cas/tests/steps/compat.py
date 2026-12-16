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

# One marker per shape from each of two surfaces, taken from different changes of
# the series, so a build with only part of the series matches neither shape.
SHAPE_MARKERS = {
    OLD: frozenset({"table:cas_mounts", "event:CASEventDroppedContextExpired"}),
    NEW: frozenset({"table:cas_disks", "column:cas_gc.phases_in_round"}),
}

SHAPE_PROBE = (
    "SELECT concat('table:', name) FROM system.tables "
    "WHERE database = 'system' AND name IN ('cas_mounts', 'cas_disks') "
    "UNION ALL SELECT concat('event:', event) FROM system.events "
    "WHERE event = 'CASEventDroppedContextExpired' "
    "UNION ALL SELECT concat('column:', table, '.', name) FROM system.columns "
    "WHERE database = 'system' AND table = 'cas_gc' AND name = 'phases_in_round'"
)

# Kinds of items in ``NAMES``.
EVENT = "profile event"
GC_RUN_COLUMN = "SYSTEM CAS GC RUN column"
SYSTEM_TABLE = "system table"

# A sum of ``cas_requests_total`` cells in ``system.dimensional_metrics``.
RequestCells = namedtuple("RequestCells", "requests outcomes")

# The value a check reads from a column of the ``SYSTEM CAS GC RUN`` rows instead.
FromGcRunColumn = namedtuple("FromGcRunColumn", "column")

# ``old`` and ``new``: the name on that shape, a ``RequestCells``, a
# ``FromGcRunColumn``, or None when the server has no such item. ``reason`` says
# why a missing item is missing and is the skip reason of a check that needs it.
Name = namedtuple("Name", "kind suite_name old new reason")

NAMES = (
    # Part writes are read from the object events, so the snapshot helpers keep
    # reading system.events alone.
    Name(EVENT, "CASBlobPut", "CASBlobPut", "CASBlobsWritten", ""),
    Name(EVENT, "CASBlobBodyPutAvoided", "CASBlobBodyPutAvoided", "CASBlobsReused", ""),
    Name(
        EVENT,
        "CASBlobPutDeduplicated",
        "CASBlobPutDeduplicated",
        None,
        "CASBlobPutDeduplicated is removed; a blob found present counts in CASBlobsReused",
    ),
    Name(EVENT, "CASManifestPut", "CASManifestPut", "CASManifestsWritten", ""),
    Name(
        EVENT,
        "CASManifestPutDeduplicated",
        "CASManifestPutDeduplicated",
        None,
        "CASManifestPutDeduplicated is removed; a manifest write never finds its key present",
    ),
    # Counted in CASBlobsReused together with blobs found by HEAD.
    Name(EVENT, "CASBlobAdoptTrusted", "CASBlobAdoptTrusted", "CASBlobsReused", ""),
    Name(EVENT, "CASGCRetiredRedeleted", "CASGCRetiredRedeleted", "CASBlobsDeleted", ""),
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
        RequestCells(("put", "compare_and_swap"), ("ok", "exists", "conflict")),
        "",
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
        None,
        "CASGCRefWalkPlansBuilt is removed: it equals the PlanFold rows of "
        "system.cas_gc_log, which this suite does not enable",
    ),
    # Gone before the series: deletion intents replaced the meta markers.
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

_BY_KEY = {(item.kind, item.suite_name): item for item in NAMES}
assert len(_BY_KEY) == len(NAMES), "NAMES has two rows for one item"

# The CAS system tables that describe a disk and its pool, for diagnostic dumps.
CAS_STATE_TABLES = {
    OLD: ("cas_log", "cas_mounts"),
    NEW: ("cas_log", "cas_disks", "cas_gc", "cas_pool_members"),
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
    if node.name not in _shapes:
        result = node.query(
            SHAPE_PROBE, settings=[("system_events_show_zero_values", 1)]
        )
        markers = [line.strip() for line in result.output.splitlines() if line.strip()]
        _shapes[node.name] = shape_from_markers(markers)
    return _shapes[node.name]


def forget_server_shape(node):
    """Probe ``node`` again on next use, for a test that replaces its binary."""
    _shapes.pop(node.name, None)


def lookup(shape, kind, suite_name):
    """Return what ``suite_name`` is on ``shape``: a name, ``RequestCells``,
    ``FromGcRunColumn``, or None. A name without a row is the same on both shapes."""
    assert shape in SHAPES, f"unknown CAS name shape {shape!r}"
    item = _BY_KEY.get((kind, suite_name))
    if item is None:
        return suite_name
    return item.old if shape == OLD else item.new


def absence_reason(shape, kind, suite_name):
    """Return why ``shape`` has no ``suite_name``, or "" when it has one."""
    if lookup(shape, kind, suite_name) is not None:
        return ""
    return _BY_KEY[(kind, suite_name)].reason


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
