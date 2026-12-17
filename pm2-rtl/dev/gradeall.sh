#!/bin/bash
cd /home/user/New-repo/pm2-rtl/dev
S=/tmp/claude-0/s/857981155467/scratchpad
ls ref/naive_*.v | sort > $S/list.txt
i=0
while read f; do
  n=$(basename $f .v)
  if [ $((i % 2)) -eq 0 ]; then C=0,1; else C=2,3; fi
  CPUS=$C ./grade.sh $f $S/g_$n >> $S/gradeall.$1.txt &
  i=$((i+1))
  if [ $((i % 2)) -eq 0 ]; then wait; fi
done < $S/list.txt
wait
