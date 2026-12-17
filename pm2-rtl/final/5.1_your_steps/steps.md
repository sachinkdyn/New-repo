# Idea
The two LEDs of the zero-cross opto are unmatched. So the middle of each zero-cross pulse sits off the true zero by an amount that alternates in sign from one half-cycle to the next, is set by the unit, and is up to ~170 us. That is far beyond the 40 us the motor range needs. The zero therefore has to be rebuilt from consecutive pulses, where the offset cancels: z = (3m0 + 2m1 - m2)/4 and h = (m0 - m2)/2 from the last three pulse middles, or the equivalent from the line peaks between pulses. The gate is then timed from that rebuilt zero. On a lagging motor it must wait for the triac's extinction (sense_in falling) and not pulse into it, it must drop all line history across an interruption, and it must ignore the short site glitches.

Evidence the fact is worked out from:
- `PM-2_supply_and_zero_cross.txt:18-23`: zc_in high between -Vn and +Vp; Vp and Vn each 35-65 V, unequal, different per unit, only seen through zc_in.
- `PROMPT.md:35`: the commanded instant is counted from the true zero.
- `PROMPT.md:38`: 40 us.
- `design.v` header comment, lines 7-9: rev A takes the middle of each pulse as the zero.

The size of the offset follows from the envelope in the same document (lines 6-8): (Vn - Vp)/2 divided by the slope of the line at the threshold. At 207 V / 47 Hz, with 35 V and 65 V, that is 15 V / 86.5 V/ms = 173 us. The sign flips every half-cycle, so no fixed correction can absorb it.

# Difficulty
- **Fixed requirement:** rule 1 (`PROMPT.md:38`). Every turn-on must be within 40 us of z + angle/180 x (z - z'), with z the true zero. This collides with a zero-cross pulse whose middle is off by up to +-173 us, with a sign that alternates and a size that depends on the unit. Rev A's structure, one pulse gives one zero, cannot absorb it.
- **Second collision:** on motors the triac still conducts at the commanded instant (lag up to 65 deg, `PM-2_triac_gate_and_load.txt:37-40`). The obvious fixes break other stated limits:
  - holding the gate, or a pulse train, breaks the 300 us gate budget (`PROMPT.md:40`, load doc :27-30);
  - firing at the instant anyway gives no turn-on, which breaks rule 2 (`PROMPT.md:39`).
- **Third collision:** an interruption with a phase jump (supply doc :9-11). Old zeros, and a wait for extinction armed before the dropout, must not be used once the supply is back (rule 1 with the half-cycle's own length, `PROMPT.md:35`). sense_in is high during the whole interruption, so a pending wait fires on the stale schedule at return.
- **Central checks (9 of the 12 scored):** t_heater_50, t_site_63, t_generator, t_motor_late, t_motor_steps, t_transfer_heater, t_transfer_motor, t_combined_60, t_angle_latch. Each scenario has zero-timed turn-ons with |Vn - Vp| >= 13 V. That makes a pulse-middle zero at least 46 us off in every one of them (tb_hidden.sv:233-235, 255-257, 281).
- **Non-central checks:** one_per_half, gate_drive, absent_quiet. They are scored over all nine scenarios.
- **Must checks (pay nothing, rev A passes them):** reset_async, no_cmd_quiet.

# Requirements table
Scores are from `python3 verifier/report.py`, the template unedited, on the box's Icarus 13 and Verilator 5.048. 12 checks are scored, so one failed check gives 0.917.

| Sentence (file:line) | Check | Directed case (tb_hidden.sv) | Wrong design breaking only it | Score |
|---|---|---|---|---|
| Module, ports and widths fixed, no parameters (PROMPT.md:17) | elaborates (template must) | every bench | n/a (a port change fails to elaborate) | 0.00 |
| Source rules (PROMPT.md:19-26) | lint (template must) | report.py lint() | n/a (rev A and every design here pass lint) | - |
| Angle from the last strobe >= 2 ms before the zero; either one if < 2 ms (PROMPT.md:34) | t_angle_latch | angle_latch: a strobe 40-200 us after every 3rd zero swings the angle 150 <-> 20 (:459-464) | naive_k (uses the angle register as it stands when the pulse ends) | 0.917 |
| Strobes since rst_n rose; no firing before the first (PROMPT.md:34, :43 rule 6) | no_cmd_quiet (must) | every scenario 0.3-9 ms of reset plus 2-5 ms before the first strobe; after the mid-run reset the new strobe comes 35-45 ms later (:419) | naive_l (angle register not reset) | 0.00 |
| Two strobes on consecutive clocks: the later counts (load doc :16-17) | t_heater_50 | heater_50 strobes 40 then 120 on the next clock (:244) | naive_q (drops the second strobe) | 0.917 |
| Commanded instant z + angle/180 (z - z') from the true zero (PROMPT.md:35) | t_* (9) | every scenario | naive_a (zero = middle of each pulse), the obvious design | 0.25 |
| ... half-cycle's own length after an interruption or reset (PROMPT.md:35) | t_transfer_heater, t_transfer_motor, t_combined_60 | drops of 200 ms, 20 ms and 40-80 ms with a 60-300 deg phase jump (:309-310, :322, :335-338) | naive_d (no interruption handling: history and waits survive) | 0.667 |
| Rule 1: within 40 us (PROMPT.md:38) | t_* (9) | every scenario | naive_g (fires 39 us after its own estimate, 41-43 us after the instant: one past the limit) | 0.25 |
| Rule 1: 0-80 us after extinction if still conducting (PROMPT.md:38) | t_motor_late, t_motor_steps, t_transfer_motor, t_combined_60 | lag 65 deg with angles 20-32 (:280-286); lag 28-42 with angle steps across it | naive_f (fires 81-82 us after extinction: one past the limit) | 0.667 |
| Rule 2: at most one turn-on per half-cycle (PROMPT.md:39) | one_per_half | glitch and dropout scenarios | naive_d (fires twice in the half-cycle around a return; also fails the transfer timing) | 0.667 |
| Rule 2: exactly one from the 6th zero (PROMPT.md:39) | one_per_half | every scenario, after power-up, mid-run reset and return | naive_m (waits for 7 pulses), naive_p (heater design: fires into a conducting triac), naive_j | 0.917 / 0.917 / 0.917 |
| Rule 3: pulse >= 30 us (PROMPT.md:40, load doc :24) | gate_drive | every pulse | naive_n (25 us pulses) | 0.917 |
| Rule 3: <= 300 us of gate per half-cycle (PROMPT.md:40, load doc :27-30) | gate_drive | motor_late: waits of up to ~2.5 ms for extinction | naive_c (60/40 us pulse train while the triac conducts) | 0.917 |
| Rule 4: no pulse once absent > 3 ms (PROMPT.md:41) | absent_quiet | transfer_heater: the supply drops 3.7 ms before a 160 deg commanded instant (:308-309) | naive_o (pulses at the commanded instant whatever sense_in shows; calls the supply absent only after 4 ms) | 0.917 |
| Rule 5: gate to 0 at once on rst_n falling, 0 while low (PROMPT.md:42) | reset_async (must) | rst_n falls 0.2 us after a clock edge at power-up and in the middle of a gate pulse; gate checked 0.1 us later (:373-375, :407-411) | naive_i (synchronous reset) | 0.00 |
| Envelope: site interference, 10-30 us zc_in pulse 1-4 us after a turn-on near a zero (supply doc :29-33) | t_site_63, t_motor_steps, t_combined_60 | site_63 angles 20-28 and 152-160, glitch 30 us (:259); motor_steps 160 deg | naive_e (no pulse-width filter) | 0.75 |
| Envelope at 63 Hz / 253 V with low thresholds: shortest real pulse ~609 us (supply doc :6-8, :18-23) | one_per_half | site_63: 253 V, 63 Hz, thresholds 35-36 / 49-50 V (:253-257) | naive_j (glitch filter sized at 50 Hz, 620 us: wrong at one supported combination) | 0.917 |
| Motor lag 0-65 deg (load doc :37-40) | one_per_half (+ t_motor_*) | motor_late lag 65, angles 20-32 | naive_p (fires at the instant even while the triac conducts) | 0.917 |
| Accepts commands and never acts on them | t_* | every scenario with angle steps | naive_h (takes the first strobe after reset only) | 0.25 |
| Untouched starter | all scored | - | naive_b | 0.00 |

Every wrong design passes `lint` and `elaborates` and builds in Verilator. Apart from naive_b, each fails exactly the checks named in its row. Single-run sweep on Verilator, seeds 0-39 per design:
- naive_a, c, e, g, h, i, j, k, l, m, n, o, p, q and b fail the same set on 40 of 40 seeds.
- naive_d fails one_per_half on 36 of 40 single runs, besides its three transfer checks.
- naive_f fails t_combined_60 on 36 of 40 single runs, besides motor_late, motor_steps and transfer_motor.

A grade is 17 runs (Icarus plus 16 Verilator power-up seeds), and a check fails if any run fails it. So those two extra checks fail in every grade: the chance that all 17 runs pass is 0.1^17.

**Correct alternatives** (scored with `python3 verifier/report.py`, template unedited):
- **alt_b: 1.00.** It acts at the far end of every limit it can reach:
  - 30 us gate pulses;
  - zero-timed turn-ons 30 us late on purpose (worst measured 36.6 us, against 40);
  - extinction-timed turn-ons ~79 us after the triac stops (worst measured 79.5 us, against 80);
  - absence declared after 2.9 ms (against 3 ms);
  - glitch filter at 450 us (the shortest real pulse is ~495 us at 253 V / 63 Hz with 35 V + 35 V).
- **alt_c: 1.00.** It makes an open choice the text leaves: it rebuilds the zero from the line peaks between pulses, z = peak + h/2 with peak = (fall of the previous pulse + rise of this one)/2. It also uses a one-bit-per-clock divider with a countdown timer, 100 us pulses, absence at 1.8 ms and a 300 us filter.

# Limits table
| Number | Where | Stated in / why no correct design reaches it |
|---|---|---|
| 40 us tolerance (40.5 in the bench) | tb_hidden.sv:568 | PROMPT.md:38. The bench gives 0.5 us extra because gate edges are seen at the next half clock. Gold's worst is 6.6 us, alt_b's 36.6 us. |
| 0..80 us after extinction (-0.5..80.5) | tb_hidden.sv:560 | PROMPT.md:38. sense_in follows extinction within 1 us (the plant steps once per clock). Gold's worst is 3.5 us, alt_b's 79.5 us. |
| Pulse >= 30 us (29.5) | tb_hidden.sv:627 | PROMPT.md:40. Gold's shortest pulse is 60.0 us, alt_b's 30.0 us. |
| <= 300 us per half-cycle (300.5) | tb_hidden.sv:668 | PROMPT.md:40. Gold's most is 60.0 us. |
| Absent > 3 ms | tb_hidden.sv:631 | PROMPT.md:41. Real zero-cross pulses are at most 1.51 ms (207 V, 47 Hz, 65 + 65 V), so detection anywhere in 1.51-3 ms works. Gold detects at 2.0 ms, alt_b at 2.9 ms. |
| 2 ms command lead | tb_hidden.sv:533, :604 | PROMPT.md:34. Scheduled strobes come only between 60 and 120 deg of a half-cycle (:500), at least 3 ms from any zero. Only angle_latch strobes come after a zero, and those must not count for that half-cycle. |
| 6th zero | tb_hidden.sv:618 | PROMPT.md:39. Gold first fires at the half-cycle that starts at the zero after its 3rd good pulse (zero 3 or 4). Largest zero index of a first turn-on in the sweep: 6. That number includes heater_50 after the mid-run reset, where the strobe itself comes 35-45 ms after release. |
| Thresholds 35-65 V, lag 0-65, 207-253 V, 47-63 Hz, 2 Hz/s, drops 20-200 ms | tb_hidden.sv:230-237, 252-342 | Supply doc :6-11, :18-23, load doc :37-40. Each extreme is forced in one scenario: 35/65 V and 65 deg in motor_late, 253 V and 63 Hz in site_63, 207 V and 47 Hz in generator, 2 Hz/s in generator and combined_60, 20 ms in transfer_motor, 200 ms in transfer_heater. |
| Glitch 1-4 us delay, 10-30 us long, turn-on within 30 deg of a zero | tb_hidden.sv:259, :484 | Supply doc :29-33. |
| sense_in threshold 20 V | tb_hidden.sv:503 | Load doc :44-47. |
| Reset checks 0.1 us after rst_n falls | tb_hidden.sv:373-375, :409-411 | PROMPT.md:42 ("at once, without waiting for a clock edge"). |
| Mid-run reset 20-200 us long | tb_hidden.sv:416 | PROMPT.md:42, :54. |
| Scenario lengths 400-650 ms | tb_hidden.sv:242-342 | Not a deadline: half-cycles cut off by a scenario's end are not judged for rule 2 (:595). |
| Run timeout 300 s (report.py RUN_S) | report.py:50 | Gold takes about 37 s per Icarus run and about 1.5 s per Verilator run. |
| Extinction search, at most 1440 steps | tb_hidden.sv:160 | Bench-internal, bounded; it cannot end a run. |

Simulated combinations: there are no parameters, and the envelope is continuous. Every discrete option is simulated (heater/motor, glitch on/off, interruption, mid-run reset, back-to-back strobes, power-up mid-pulse), along with each extreme and odd values drawn from the seed. Not simulated: 47 Hz together with a motor at 65 deg lag (47 Hz is run with a 5-15 deg lag); voltages between the forced ends are drawn at random.

# Seed log
The reference (gold) was run on seeds 0 to 199 of the only `benches` entry (`pm2_line`), on Icarus 13.0 and Verilator 5.048, built the way `bench()` in `verifier/report.py` builds it:

```
iverilog -g2012 -o sim.vvp -s tb_hidden design.v tb_hidden.sv
for N in $(seq 0 199); do vvp -n sim.vvp +seed=$N +nonce=x; done

verilator --binary --timing -j 2 -Wno-fatal -Wno-lint -Wno-style --timescale 1ns/1ps \
  --x-initial unique --x-assign unique --top-module tb_hidden -Mdir obj -o vsim design.v tb_hidden.sv
for N in $(seq 0 199); do obj/vsim +verilator+seed+$((N % 16 + 1)) +verilator+rand+reset+2 +seed=$N +nonce=x; done
```

Failures: Icarus 0 of 200, Verilator 0 of 200. alt_b: 0 of 200 on Verilator. alt_c: 0 of 200 on Verilator.

Closest the reference came to each scored threshold, over all 400 runs:

| Threshold | Gold | alt_b |
|---|---|---|
| Rule 1, zero-timed, worst \|error\| (limit 40 us) | 6.6 us | 36.6 us |
| Rule 1, after extinction (limit 80 us) | 3.5 us | 79.5 us |
| Shortest pulse (limit 30 us) | 60.0 us | 30.0 us |
| Most gate time in one half-cycle (limit 300 us) | 60.0 us | 30.0 us |
| Rule 4 | no gate pulse more than 3 ms into an interruption (absent_quiet passed in all 400 runs) | |
| Rule 2 | zero misses; first turn-on at the zero index above | |

One full grade of gold with `report.py`, on 2 cores (taskset), takes 64 s. The grader timeout is 900 s and is left unchanged.

Notices: none name a person. Every file was written for this task. The line, triac and load models and the site interference are simulated or summarised, and the files label them that way.
