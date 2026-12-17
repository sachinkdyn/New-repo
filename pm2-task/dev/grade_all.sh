#!/bin/bash
# grade_all.sh <variants...>: run the kit report.py -> grade.py for each variant (sequential, 2 CPUs)
. /opt/zt/env.sh; export ZEPHYR_WORKSPACE=/opt/zt/zephyrproject
R=/opt/zt/pm2/ref; W=/opt/zt/pm2/work
for v in "$@"; do
  src=$R/gold_pm.c; conf=$R/gold_prj.conf
  [ -f $R/${v}_pm.c ] && src=$R/${v}_pm.c
  [ -f $R/${v}_prj.conf ] && conf=$R/${v}_prj.conf
  D=$W/app_$v; rm -rf $D; mkdir -p $D/src
  cp /opt/zt/pm2/proj/CMakeLists.txt /opt/zt/pm2/proj/app.overlay $D/; cp /opt/zt/pm2/proj/src/main.c /opt/zt/pm2/proj/src/pm.h $D/src/
  cp $src $D/src/pm.c; cp $conf $D/prj.conf
  mkdir -p $W/out_$v
  s=$(date +%s)
  TESTS_DIR=/opt/zt/pm2/verifier APP_DIR=$D REWARD_OUT=$W/out_$v/reward.json taskset -c 0,1 python3 /opt/zt/pm2/verifier/report.py > $W/g_$v.log 2>&1
  python3 -c "
import json; r=json.load(open('$W/out_$v/reward.json'))
print('%-9s reward %.2f strict %s cat %s  [%d s]' % ('$v', r['reward'], r.get('strict_pass'), r.get('failure_category'), $(date +%s)-$s))
for k,m in (r.get('info',{}).get('messages') or {}).items(): print('    ', k, '|', str(m)[:150])"
done
