#!/bin/sh
# Before the model starts (root): unpack the SG-4 project to /app/sg4 for the engineer user,
# and copy the two documents into /app/sg4/docs/.
set -e
Z=$(ls /app/data/task/sg4.zip /app/files/sg4.zip /app/data/sg4.zip 2>/dev/null | head -n 1)
[ -n "$Z" ] || { echo "sg4.zip not found" >&2; exit 1; }
python3 -c "import sys, zipfile; zipfile.ZipFile(sys.argv[1]).extractall('/app')" "$Z"
mkdir -p /app/sg4/docs
for d in MD-40_extract.txt SG-4_mechanics.txt; do
  f=$(ls /app/data/task/$d /app/files/$d /app/data/$d 2>/dev/null | head -n 1)
  [ -n "$f" ] || { echo "$d not found" >&2; exit 1; }
  cp "$f" /app/sg4/docs/
done
chown -R engineer:engineer /app/sg4
chown engineer:engineer /app
