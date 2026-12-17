# make -s : build design.v with the smoke test and run it (Icarus Verilog).
SIM ?= /tmp/pm2_smoke.vvp
all:
	iverilog -g2012 -Wall -Wno-timescale -o $(SIM) -s tb_smoke design.v tb_smoke.v
	vvp -n $(SIM) | grep -v '\$$finish' > /tmp/pm2_smoke.log; cat /tmp/pm2_smoke.log; grep -q "SMOKE PASS" /tmp/pm2_smoke.log
.PHONY: all
