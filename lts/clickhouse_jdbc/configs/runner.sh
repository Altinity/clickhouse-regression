#!/bin/bash
# Run the tests of the clickhouse-jdbc (V1) and jdbc-v2 (V2) modules of
# clickhouse-java at tag $RELEASE. The published clickhouse-jdbc artifact uses
# V2 unless clickhouse.jdbc.v1 is set, and the clickhouse-jdbc module's tests
# set it.
#
# The tests start ClickHouse from $CLICKHOUSE_IMAGE themselves with
# Testcontainers, through the host Docker socket. Testcontainers bind-mounts
# test resources and java.io.tmpdir into that container, and the host daemon
# resolves those paths, so everything lives in $WORK_DIR, which is mounted at
# the same path on the host and in this container.
#
# Surefire (unit) and failsafe (integration) JUnit XML is copied to
# /results/reports/<module>.
set -xe

: "${RELEASE:?}" "${CLICKHOUSE_IMAGE:?}" "${WORK_DIR:?}"

src="$WORK_DIR/clickhouse-java"
modules="clickhouse-jdbc jdbc-v2"

finish() {
    for module in $modules; do
        mkdir -p "/results/reports/$module"
        for kind in surefire failsafe; do
            for report in "$src/$module/target/$kind-reports"/TEST-*.xml; do
                [ -f "$report" ] && cp "$report" "/results/reports/$module/$kind-$(basename "$report")"
            done
        done
    done
    rm -rf "$src"
    chown -R "${HOST_UID:-0}:${HOST_GID:-0}" /results "$WORK_DIR" || true
}
trap finish EXIT

# Testcontainers defaults to Docker API 1.32, which Docker Engine 29 and later
# reject, so use the API version of the host daemon.
if [ -n "${DOCKER_API_VERSION:-}" ]; then
    echo "api.version=${DOCKER_API_VERSION}" > ~/.docker-java.properties
fi

mkdir -p "$WORK_DIR/tmp"
export JAVA_TOOL_OPTIONS="-Djava.io.tmpdir=$WORK_DIR/tmp"
# The test harness reads the image from TEST_CLICKHOUSE_IMAGE since v0.11.1,
# and from the clickhouseImage system property before that. Without either it
# silently starts upstream clickhouse/clickhouse-server:latest.
export TEST_CLICKHOUSE_IMAGE="$CLICKHOUSE_IMAGE"

git clone --branch "$RELEASE" --depth 1 --recursive https://github.com/ClickHouse/clickhouse-java.git "$src"
cd "$src"

projects=$(echo $modules | tr ' ' ',')
mvn -B -Dj8 install -DskipTests -pl "$projects" -am

set +e
# JDBC_MAVEN_ARGS is left unquoted on purpose so it can carry several options,
# for example -Dtest=... -Dit.test=... to run a single class.
mvn -B -Dj8 verify -pl "$projects" -fae \
    -DclickhouseImage="$CLICKHOUSE_IMAGE" \
    -Dmaven.test.failure.ignore=true \
    ${JDBC_MAVEN_ARGS}
rc=$?
# Test failures are ignored above, so a non-zero exit means Maven itself
# failed, for example a crashed test JVM.
echo "mvn exited with code $rc"
exit $rc
