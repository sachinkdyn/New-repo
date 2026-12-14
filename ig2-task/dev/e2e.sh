#!/bin/bash
. /opt/zt/env.sh; export ZEPHYR_WORKSPACE=/opt/zt/zephyrproject
F=/home/user/New-repo/ig2-task/final
mkdir -p /opt/zt/work/fakeapp /opt/zt/work/e2e
for v in empty starter gold naive_a naive_b naive_c naive_d naive_e; do
  rm -rf /home/engineer/ig2
  case $v in
    empty) ;;
    starter) mkdir -p /home/engineer && (cd /home/engineer && mkdir ig2 && cd ig2 && unzip -q $F/3_files/ig2.zip) ;;
    gold) python3 $F/5.2_correct_answer/gold.py ;;
    *) python3 $F/5.3_common_mistakes/$v.py ;;
  esac
  s=$(date +%s)
  TESTS_DIR=$F/5.4_verifier APP_DIR=/opt/zt/work/fakeapp REWARD_OUT=/opt/zt/work/e2e/$v.json python3 $F/5.4_verifier/report.py > /opt/zt/work/e2e/$v.log 2>&1
  python3 -c "
import json; r=json.load(open('/opt/zt/work/e2e/$v.json'))
print('%-8s reward %.2f strict %s cat %s  (%d s)  failed: %s' % ('$v', r['reward'], r.get('strict_pass'), r.get('failure_category'), $(date +%s)-$s, ' '.join(r.get('info',{}).get('failed',[]))))"
done
rm -rf /home/engineer
