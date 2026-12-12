#!/bin/sh
# Before the model starts (root): unpack the SG-4 project to /app/sg4 for the engineer user.
set -e
Z=$(ls /app/files/sg4.zip /app/data/task/sg4.zip /app/data/sg4.zip 2>/dev/null | head -n 1)
[ -n "$Z" ] || { echo "sg4.zip not found" >&2; exit 1; }
python3 -c "import sys, zipfile; zipfile.ZipFile(sys.argv[1]).extractall('/app')" "$Z"
chown -R engineer:engineer /app/sg4
chown engineer:engineer /app
