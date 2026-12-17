#!/bin/bash
# sweep.sh <design.v> <first> <last> <sim: v|i>  -> one line per seed: seed, failed checks, SCEN metrics
export PATH=/opt/iv13/bin:/opt/vl548/bin:$PATH
S=/tmp/claude-0/s/857981155467/scratchpad/sw; mkdir -p $S
n=$(basename $1 .v); O=$S/$n.$4; mkdir -p $O
TB=/home/user/New-repo/pm2-rtl/dev/verifier/tb_hidden.sv
if [ "$4" = v ]; then
  [ -x $O/vsim ] || verilator --binary --timing -j 2 -Wno-fatal -Wno-lint -Wno-style --timescale 1ns/1ps --x-initial unique --x-assign unique --top-module tb_hidden -Mdir $O -o vsim $1 $TB >/dev/null 2>&1
  for s in $(seq $2 $3); do
    $O/vsim +verilator+seed+$(( s % 16 + 1 )) +verilator+rand+reset+2 +seed=$s +nonce=x > $O/s$s.txt 2>&1
    echo "$s $(grep -c 'CHECK x .* PASS' $O/s$s.txt) $(grep -o 'CHECK x [a-z_0-9]* FAIL' $O/s$s.txt | awk '{print $3}' | tr '\n' ' ')"
  done
else
  [ -f $O/sim.vvp ] || iverilog -g2012 -o $O/sim.vvp -s tb_hidden $1 $TB
  for s in $(seq $2 $3); do
    vvp -n $O/sim.vvp +seed=$s +nonce=x > $O/s$s.txt 2>&1
    echo "$s $(grep -c 'CHECK x .* PASS' $O/s$s.txt) $(grep -o 'CHECK x [a-z_0-9]* FAIL' $O/s$s.txt | awk '{print $3}' | tr '\n' ' ')"
  done
fi
