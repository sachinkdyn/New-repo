#!/bin/bash
# grade.sh <design.v> <root>   -- runs the unedited template report.py on a design
export PATH=/opt/iv13/bin:/opt/vl548/bin:$PATH
R=$2; rm -rf $R; mkdir -p $R/tests $R/app/data $R/out
cp /home/user/New-repo/pm2-rtl/dev/verifier/* $R/tests/
cp $1 $R/app/data/design.v
cd $R && taskset -c ${CPUS:-0,1} python3 tests/report.py $R > $R/out/stdout.txt 2>&1
python3 -c "import json;d=json.load(open('$R/out/reward.json'));print('$(basename $1 .v)',d['reward'],d['info']['failed'])"
