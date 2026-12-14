#!/bin/bash
# mkproj.sh <dest> <ign.c> <prj.conf>
set -e
D=$1; rm -rf $D; mkdir -p $D/src
cp /opt/zt/task/ig2/CMakeLists.txt /opt/zt/task/ig2/app.overlay $D/
cp /opt/zt/task/ref/main.c /opt/zt/task/ref/ign.h $D/src/
cp $2 $D/src/ign.c; cp $3 $D/prj.conf
