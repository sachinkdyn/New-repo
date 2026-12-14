#!/bin/bash
# grade_all.sh <variants...>: grade each in parallel pinned to CPUs 0,1
. /opt/zt/env.sh; export ZEPHYR_WORKSPACE=/opt/zt/zephyrproject
R=/opt/zt/task/ref
for v in "$@"; do
  src=$R/gold_ign.c; conf=$R/gold_prj.conf
  [ -f $R/${v}_ign.c ] && src=$R/${v}_ign.c
  [ -f $R/${v}_prj.conf ] && conf=$R/${v}_prj.conf
  if [ $v = starter ]; then src=/opt/zt/task/ig2/src/ign.c; conf=/opt/zt/task/ig2/prj.conf; fi
  /opt/zt/work/mkproj.sh /opt/zt/work/p_$v $src $conf
  [ $v = starter ] && cp /opt/zt/task/ig2/src/main.c /opt/zt/task/ig2/src/ign.h /opt/zt/work/p_$v/src/
  ( s=$(date +%s); taskset -c 0,1 python3 /opt/zt/task/verifier/grade.py /opt/zt/work/p_$v /opt/zt/work/r_$v.json > /opt/zt/work/g_$v.log 2>&1; echo "$v done in $(( $(date +%s)-s )) s" ) &
done
wait
for v in "$@"; do python3 -c "
import json,sys; r=json.load(open('/opt/zt/work/r_$v.json')); c=r['checks']
p=sum(x['weight'] for x in c.values() if x['passed']); t=sum(x['weight'] for x in c.values())
print('%-8s %.2f  %s  fails: %s' % ('$v', p/t, r['failure_category'], ' '.join(k for k,x in c.items() if not x['passed'])))"; done
