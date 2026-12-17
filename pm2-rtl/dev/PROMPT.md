# PM-2 phase controller: rev B for motor tools

The PM-2 is a triac phase-angle controller. Its control block, `pm2_phase`, runs in a small FPGA on a 1 MHz clock. It watches the mains through a zero-cross detector and fires the triac once in every half-cycle of the line, at the phase angle the tool's speed board asks for: the later in the half-cycle it fires, the less power reaches the load.

## The change
Until now the PM-2 has driven heaters on the 230 V / 50 Hz grid. That design, rev A, is in `/app/data/design.v`. It takes the middle of each zero-cross pulse as the zero, times the half-cycle from the last two middles, and fires a 500 us gate pulse at the commanded angle. From the next batch on, the PM-2 goes into a range of universal-motor tools sold for workshops, including sites that run on generator sets and switch over to a standby generator. Change `pm2_phase` so that it meets the requirements below for the new range.

## Files in `/app/data`
- `design.v`: rev A of `pm2_phase`. **This file is graded, and nothing else.** Your answer is `/app/data/design.v` as you leave it.
- `PM-2_supply_and_zero_cross.txt`: the supply envelope, the zero-cross detector and the interference seen on site.
- `PM-2_triac_gate_and_load.txt`: the controller's pins, the triac, its gate supply, the loads and the triac voltage sense.
- `tb_smoke.v` and `Makefile`: a smoke test, `make -s -C /app/data`. It builds `design.v` with Icarus Verilog and checks only that a heater on a stiff 50 Hz line with matched thresholds gets one gate pulse per half-cycle near 90 deg. Passing it is not the acceptance test.

If two of these disagree, this prompt governs, then the two documents. The comments in `design.v` and the smoke test describe rev A and a quick check; they set no requirement.

## Fixed
- The module stays `pm2_phase`, with these ports, names, directions and widths unchanged: `clk`, `rst_n`, `zc_in`, `sense_in`, `cmd_valid`, `cmd_angle[7:0]` (inputs), `gate` (output). It has no parameters, and the grader sets none. `design.v` may hold other modules besides `pm2_phase`.
- `clk` is 1 MHz (1 us per clock) and always runs. This is the only supported clock.
- `design.v` must be synthesizable RTL that the grader's source check accepts. The check forbids:
  - any compiler directive except `` `timescale `` and `` `default_nettype ``;
  - any system task or function except `$signed`, `$unsigned` and `$clog2`;
  - hierarchical names, escaped identifiers, `bind`, `defparam`, `import` and `export`;
  - `initial`, delays (`#`), `force`/`release`, `wait`, `fork`, `forever`, `while` and `event`;
  - any event control other than `@*` or a list of `posedge`/`negedge` signals opening an `always` block;
  - giving a register its power-up value where it is declared;
  - clocking on both edges of one signal.

  Rev A already meets these rules. The design must also build, alone, with Icarus Verilog 13 (`-g2012`) and Verilator 5.048.

## Requirements
Words used below:
- A **zero** is an instant at which the line voltage crosses zero. A **half-cycle** runs from one zero to the next.
- A **turn-on** is an instant at which the triac starts to conduct.
- The **angle** of a half-cycle comes from the last `cmd_valid` strobe at least 2 ms before the half-cycle's zero. For a strobe less than 2 ms before the zero, either the old or the new angle is accepted. Only strobes since `rst_n` last rose count: from then until the first strobe, the unit does not fire.
- The **commanded instant** of a half-cycle that starts at zero z is z + angle/180 x (z - z'), where z' is the zero before z. If the supply was interrupted between z' and z, or `rst_n` was low between them, the length of the half-cycle itself is used instead of z - z'.
- The supply is **absent** while it is interrupted.

1. **Timing.** Every turn-on is within 40 us of the commanded instant of its half-cycle. If the triac is still conducting at the commanded instant, the turn-on must instead come 0 to 80 us after the triac stops conducting.
2. **One turn-on per half-cycle.** At most one turn-on in every half-cycle. Exactly one in every half-cycle that starts at the sixth zero after `rst_n` rose, or later, and at the sixth zero after the supply came back, or later. This applies to every such half-cycle in which the supply is present and `rst_n` is high throughout, and whose angle comes from a strobe at least 2 ms before its zero.
3. **Gate drive.** Every gate pulse (`gate` high) lasts at least 30 us; a pulse cut short by `rst_n` is excepted. The gate is on for at most 300 us in total in any half-cycle.
4. **Interruptions.** No gate pulse starts once the supply has been absent for more than 3 ms.
5. **Reset.** While `rst_n` is low, `gate` is 0. When `rst_n` falls, `gate` goes to 0 at once, without waiting for a clock edge. When `rst_n` rises, the unit starts as it does from power-up: every register may hold any value until then.
6. **No angle, no gate.** No gate pulse before the first `cmd_valid` strobe since `rst_n` rose.

These hold everywhere in the envelope of the two documents: every supply voltage and frequency, frequency changes, interruptions, every unit's zero-cross detector, heaters and motor tools at every load, on site and on the lab rig, and `rst_n` rising at any point of the line's cycle. Everything not stated here is your engineering: how you find the zeros, how you schedule the gate, and the structure of the RTL.

## How it is checked
A hidden testbench simulates `design.v` against a model of the supply, the zero-cross detector, the triac and the load, with Icarus Verilog and with Verilator. Every flop and memory powers up random, Verilator runs 16 different power-up states, and each run draws its own stimulus from a random seed. One run plays nine scenarios in a row. Each scenario has its own unit (H11AA1 thresholds), supply and load from the envelope. Between them they cover:
- heaters, and motors at both ends of the lag range;
- 47 to 63 Hz, with frequency ramps, and 207 to 253 V;
- interruptions of 20 to 200 ms with a phase jump;
- the on-site interference;
- angle steps over the whole range, with strobes at any point of the line's cycle, including two on consecutive clocks;
- `rst_n` falling in the middle of a gate pulse;
- power-up at any point of the line's cycle.

The bench records every `gate` edge and every triac turn-on and checks the rules against the true line voltage. It scores twelve checks:
- `t_<scenario>` (nine checks): rule 1 in that scenario;
- `one_per_half`: rule 2 in all scenarios;
- `gate_drive`: rule 3 in all scenarios;
- `absent_quiet`: rule 4 in all scenarios.

Rules 5 and 6 are checked too, as `reset_async` and `no_cmd_quiet`. Rev A already meets them. If either fails, the score is 0. A check passes only if it passes in every run. Score = passed checks / 12.

You have Icarus Verilog and Verilator in the box. `make -s -C /app/data` runs the smoke test (it is not scored).
