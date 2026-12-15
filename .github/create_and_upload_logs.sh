#!/bin/bash

set -x
sudo chown -R $(whoami):$(whoami) $SUITE/

echo $version > version.log.txt
tfs --debug --no-colors transform nice-new-fails raw.log nice-new-fails.log.txt
tfs --debug --no-colors transform fails raw.log fails.log.txt
tfs --debug --no-colors report results -a "$JOB_REPORT_INDEX" raw.log - $confidential --copyright "Altinity Inc." --logo ./altinity.png | tfs --debug --no-colors document convert > report.html
echo "Re-compress the raw.log"
cat raw.log | xzcat | xz -z -T $(nproc) - > raw.log.2
mv raw.log.2 raw.log

if [[ "$artifacts" == "hetzner" ]]; then
  # Avoid set -x expanding secret values into the job log.
  { set +x; } 2>/dev/null
  export AWS_ACCESS_KEY_ID="$HETZNER_S3_KEY_ID"
  export AWS_SECRET_ACCESS_KEY="$HETZNER_S3_ACCESS_KEY"
  export AWS_DEFAULT_REGION="$HETZNER_S3_REGION"
  set -x
fi

#Specify whether logs should be uploaded.
if [[ $1 == 1 ]];
then
    echo "::notice title=$SUITE$STORAGE $(uname -i) s3 logs and reports::$REPORT_INDEX_URL"
    ./retry.sh 5 30 aws $aws_endpoint_args s3 cp version.log.txt $SUITE_REPORT_BUCKET_PATH/version.log.txt --content-type "\"text/plain; charset=utf-8\""
    ./retry.sh 5 30 aws $aws_endpoint_args s3 cp raw.log $SUITE_REPORT_BUCKET_PATH/raw.log
    ./retry.sh 5 30 aws $aws_endpoint_args s3 cp nice-new-fails.log.txt $SUITE_REPORT_BUCKET_PATH/nice-new-fails.log.txt --content-type "\"text/plain; charset=utf-8\""
    ./retry.sh 5 30 aws $aws_endpoint_args s3 cp fails.log.txt $SUITE_REPORT_BUCKET_PATH/fails.log.txt --content-type "\"text/plain; charset=utf-8\""
    ./retry.sh 5 30 aws $aws_endpoint_args s3 cp report.html $SUITE_REPORT_BUCKET_PATH/report.html
    sudo rm --recursive --force $SUITE/_instances/*/database/
    ./retry.sh 5 30 "aws $aws_endpoint_args s3 cp --recursive . $SUITE_REPORT_BUCKET_PATH/"' --exclude "*" --include "*/_instances/*.log" --content-type "\"text/plain; charset=utf-8\"" --no-follow-symlinks'
    # The LTS suites also keep JUnit XML and browser screenshots next to their
    # logs in lts/_instances/<suite>/. Skip the JDBC runner's scratch directory.
    if [[ "$SUITE" == "lts" ]]; then
        ./retry.sh 5 30 "aws $aws_endpoint_args s3 cp --recursive lts/_instances/ $SUITE_REPORT_BUCKET_PATH/lts/_instances/"' --exclude "*" --include "*.xml" --exclude "*/work/*" --content-type "\"text/xml; charset=utf-8\"" --no-follow-symlinks'
        ./retry.sh 5 30 "aws $aws_endpoint_args s3 cp --recursive lts/_instances/ $SUITE_REPORT_BUCKET_PATH/lts/_instances/"' --exclude "*" --include "*.png" --exclude "*/work/*" --content-type image/png --no-follow-symlinks'
    fi
    # oauth (and similar suites) collect docker service logs next to the compose
    # env dir (envs/<provider>/_service_logs), not at <suite>/_service_logs.
    if [[ ! -d "$SUITE/_service_logs" ]]; then
        for nested_logs in "$SUITE"/envs/*/_service_logs; do
            if [[ -d "$nested_logs" ]]; then
                cp -a "$nested_logs" "$SUITE/_service_logs"
                break
            fi
        done
    fi
    # Only exists if the cluster was started. Skip rather than let aws s3 cp
    # exit 255 on a missing path and mask the real failure.
    if [[ -d "$SUITE/_service_logs" ]]; then
        ./retry.sh 5 30 "aws $aws_endpoint_args s3 cp --recursive $SUITE/_service_logs/ $SUITE_REPORT_BUCKET_PATH/_service_logs/"' --exclude "*" --include "*.log" --content-type "\"text/plain; charset=utf-8\""'
    else
        echo "::notice title=$SUITE$STORAGE service logs::no service logs collected, skipping upload"
    fi
    # Soak cas_log dumps are written here, not under _instances, because the
    # container creates _instances as root and the test user cannot write it.
    if [[ -d "$SUITE/cas_log" ]]; then
        ./retry.sh 5 30 "aws $aws_endpoint_args s3 cp --recursive $SUITE/cas_log/ $SUITE_REPORT_BUCKET_PATH/cas_log/"' --exclude "*" --include "*.log" --content-type "\"text/plain; charset=utf-8\""'
    fi
    if [[ -d "$SUITE/store_capture" ]]; then
        ./retry.sh 5 30 "aws $aws_endpoint_args s3 cp --recursive $SUITE/store_capture/ $SUITE_REPORT_BUCKET_PATH/store_capture/"' --exclude "*" --include "*.log" --content-type "\"text/plain; charset=utf-8\""'
    fi
fi
