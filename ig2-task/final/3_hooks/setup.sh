#!/bin/sh
# Unpack the IG-2 project to /app/ig2 for the engineer user (leave it alone if it is already there).
set -e
if [ ! -f /app/ig2/CMakeLists.txt ]; then
  Z=$(ls /app/files/ig2.zip /app/data/task/ig2.zip 2>/dev/null | head -n 1)
  [ -n "$Z" ] || { echo "ig2.zip not found" >&2; exit 1; }
  mkdir -p /app/ig2
  python3 -c "import sys, zipfile; zipfile.ZipFile(sys.argv[1]).extractall(sys.argv[2])" "$Z" /app/ig2.tmp
  if [ -f /app/ig2.tmp/ig2/CMakeLists.txt ]; then cp -a /app/ig2.tmp/ig2/. /app/ig2/; else cp -a /app/ig2.tmp/. /app/ig2/; fi
  rm -rf /app/ig2.tmp
fi
chown -R engineer:engineer /app/ig2 2>/dev/null || true
chmod -R u+rwX,go+rX /app/ig2
# the hidden bench stays private to the lab user
if [ -d /opt/lab ]; then chmod -R go-rwx /opt/lab || true; fi
