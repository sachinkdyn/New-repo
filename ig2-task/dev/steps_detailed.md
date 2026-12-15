# IG-2 ignition on a 12-1 wheel: reference notes (not shown to the model)

**Idea:** Fire a spark to within 1 deg on a crank that slows and speeds up inside every revolution, by an amount that changes with load and temperature the firmware cannot see. Get there by predicting the 60 deg gap from what the current revolution shows, not from a dyno calibration. Run the timers at microsecond resolution. Keep the coil limit and the tooth count safe against a stalled crank and spark interference.

## What the model sees and what it does not
- It sees two documents with the operating envelope, the wheel, the pins, the dwell limits, the map, and the scope note on spark interference, plus the prompt.
- It gets a hidden lab dyno (`lab-bench`), which runs only at load 1.0, ramps at most 2,000 rpm/s, and has no interference. On a run it prints the advance error, the dwell and one revolution of tooth intervals.
- It does not see the grader's engine model, so it cannot replay the plant. The agent runs as root in this box, so it can read the lab's files: they hold no formula, only a calibration table of crank speed against speed and angle at the dyno's single operating point, and no spark interference. Everything readable there is what lab-bench already shows; the loads, transients and interference of the hidden runs exist only in the grader. The in-revolution swing is only described in words: up to 35 % larger or 30 % smaller than on the dyno, and the IG-2 has no load input.
- A predictor calibrated on the dyno therefore passes on the dyno and fails in service. The design has to adapt from the revolution in progress.

## The hidden runs (one point each, all four rules over the whole run)
Loads 0.7 to 1.35; the dyno runs at 1.0. Every run powers the unit with the crank at a different angle.

| Run | Conditions | Rule mostly at stake |
|---|---|---|
| crank_start | 0 → 450 rpm crank, start, run-up to 1,500 rpm | R1 at cranking (largest swing), R2 on the first sparks, R4 start-up |
| idle_1500 | 1,500 rpm, load 1.3 (swing larger than on the dyno) | R1 |
| mid_3200 | 3,200 rpm, load 0.8 | R1 (timer resolution) |
| high_6800 | 6,800 rpm, load 1.2 | R1 (timer resolution) |
| snap_2000_7000 | 2,000 → 7,000 rpm at 15,000 rpm/s, load 1.35 | R1 under acceleration |
| snap_1300_5000 | 1,300 → 5,000 rpm at 10,000 rpm/s, load 1.35 | R1 under acceleration at low rpm |
| decel_7000_1500 | 7,000 → 1,500 rpm at 8,000 rpm/s, load 0.7 | R1 under deceleration |
| stall | 1,500 rpm, jammed: stops inside one revolution during a dwell | R3 (coil never on > 4.0 ms) |
| emi_2600 | 2,600 rpm with spark interference on PC8 | R4 / R1 (interference pulse in the gap) |
| emi_snap | 2,000 → 6,000 rpm with interference | R4 / R1 under acceleration with interference |

Rules:
- R1: angle within 1.0 deg.
- R2: dwell between 2.5 and 4.0 ms.
- R3: the coil is never on for more than 4.0 ms.
- R4: no spark before the second tooth 11; at most one spark per tooth-11 to tooth-11 interval; exactly one per interval from the 6th tooth 1 on.

All four rules are stated word for word in the prompt. The envelope, including jerk-limited speed changes and stops within one revolution, is in the engine document. The interference figures are in the board document.

## Requirements table

| Requirement (PROMPT.md) | Scored by | Wrong answer that breaks it | Score |
|---|---|---|---|
| R1 timing, at every speed (kernel timer resolution) | mid_3200, high_6800, snap_*, decel, emi_snap | naive_a: k_timer at the default 10 kHz tick (up to 100 us late = up to 4 deg at 6,800 rpm) | 0.40 |
| R1 timing across the gap (compression slow-down) | all runs | naive_b: linear extrapolation from the last tooth interval | 0.10 |
| R1 timing at loads other than the dyno's | crank_start, idle_1500, snap_1300_5000, decel_7000_1500 | naive_c: gap correction measured on the dyno (table against rpm at load 1.0) | 0.60 |
| R4 sparks per revolution / R1 with spark interference | emi_2600, emi_snap | naive_d: no interference filter on PC8 | 0.80 |
| R3 coil limit when the crank stops | stall | naive_e: no coil-on guard | 0.90 |
| R2 dwell | covered in every run (first sparks after power-up, accelerations) | none of the wrong answers breaks only this | |

## Wrong answers (each fails only the runs named)
- **naive_a: the change a competent engineer makes first.** This is the reference design with `CONFIG_SYS_CLOCK_TICKS_PER_SEC` left at 10,000. It fails mid_3200, high_6800, snap_2000_7000, snap_1300_5000, decel_7000_1500 and emi_snap, with worst errors of 1.1 to 2.8 deg. It passes crank_start (+0.84), idle_1500, stall and emi_2600 (+0.88): at low speed 100 us is less than 1 deg. **Score 0.40.**
- **naive_b: the most likely shortcut.** It extrapolates the spark linearly from the T10→T11 interval: gap = 2 × that interval. It fires early everywhere the crank slows over the gap, by up to 11.6 deg at cranking. It fails every run except high_6800. **Score 0.10.**
- **naive_c: calibrated on the lab dyno.** The gap/tooth ratio is taken from a table against rpm that the dyno's capture gives at load 1.0. It fails crank_start (+6.95), idle_1500 (+1.27, load 1.3), snap_1300_5000 (+1.84) and decel_7000_1500 (−1.58, load 0.7). **Score 0.60.**
- **naive_d: ignores the scope note.** This is the reference without the interference filter. The 12 us pulse that falls in the gap is counted as a tooth, so sync is lost and sparks land at the missing-tooth position. It fails emi_2600 and emi_snap. **Score 0.80.**
- **naive_e: no coil-on guard.** This is the reference without the 3.95 ms limit timer. When the crank stops during a dwell, the coil stays on until the end of the run. It fails stall only. **Score 0.90.**
- **Starter (rev A single-pulse firmware):** 0.00.

## The reference (gold)
- It tracks teeth from the gap: two gaps 11 teeth apart before it fires. While in sync it counts teeth and checks the gap loosely.
- The speed comes from the T11 → T11 time, and the angle from the map.
- **Gap prediction.** At T1 it learns how much slower the gap was than T10→T11, as ratio_gap, and the curvature T10→T11 / T9→T10, as ratio_curv. At T11 it scales the learned gap ratio by (curvature now / curvature then)². That gives the time from T11 to the spark. It follows load, temperature and acceleration because it uses only the revolution in progress.
- **Dwell.** It is planned on every tooth from the predicted spark time: 3.2 ms (3.25 ms when the spark sits on T1). If the spark time falls after T1, the spark is fired at T1.
- **Timers.** Kernel tick 1 MHz, so k_timer lands within 1 us. The coil guard is 3.95 ms. EMI: an edge within 50 us after a spark is accepted only if PC8 is still low 25 us later.
- Measured worst case over the ten runs: −0.47 to +0.51 deg, dwell 3.0 to 3.4 ms. **Score 1.00.**

## Grading notes
- The grader builds `src/*` and `prj.conf` with its own `CMakeLists.txt` (it compiles every `src/*.c`) and `app.overlay`. It runs the ten runs one at a time on Renode 1.17, with the board loaded without its SVD (no network) and a 10 ms quantum.
- Crank edges are injected at exact microsecond times through `ScheduleAction`. Coil edges are stamped in virtual time. Repeat grades give identical notes, with or without load.
- Judge: every spark is compared with the true crank angle of the engine model at the instant PC0 falls.
- Timing on this machine:
  - one grade takes about 55 s;
  - 6 grades at once, pinned to 2 CPUs, take about 285 s each.
- grade.py stops starting runs after 760 s. Every error (no answer, build, Renode, timeout) goes into the check notes.
