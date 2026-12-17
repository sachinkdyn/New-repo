#!/bin/bash
# mk.sh <name> <pm.c> <prj.conf> : build into /opt/zt/pm2/work/b_<name>
set -e
. /opt/zt/env.sh
D=/opt/zt/pm2/work/p_$1; rm -rf $D; mkdir -p $D/src
cp /opt/zt/pm2/proj/CMakeLists.txt /opt/zt/pm2/proj/app.overlay $D/
cp /opt/zt/pm2/proj/src/main.c /opt/zt/pm2/proj/src/pm.h $D/src/
cp $2 $D/src/pm.c; cp $3 $D/prj.conf
cd /opt/zt/zephyrproject && west build -p always -b nucleo_f767zi $D -d /opt/zt/pm2/work/b_$1 -- -DEXTRA_CONF_FILE=/opt/zt/pm2/proj/grader.conf > /opt/zt/pm2/work/build_$1.txt 2>&1 || { tail -20 /opt/zt/pm2/work/build_$1.txt; exit 1; }
echo built $1
