# SG-4 slide gate: controller for the MD-40 drive

The SG-4 is a sliding gate for driveways. Its controller (Zephyr, nucleo_f767zi) opens and closes the leaf on a wall button or remote, closes it by itself after a while, and keeps people and cars safe with a photo-eye across the gateway.

The project is unpacked, read-only, in `/app/files/sg4/` (the folder that holds `CMakeLists.txt`). Copy it to your home folder and work there: your answer is the project in **`/home/engineer/sg4`**, for example `cp -r /app/files/sg4 /home/engineer/sg4 && chmod -R u+w /home/engineer/sg4` (if the copy has a nested `sg4/` folder, move its contents up so that `/home/engineer/sg4/CMakeLists.txt` exists).

Until now the SG-4 shipped with the RD-1 reversing relay drive. From this batch on it ships with the **MD-40 drive**, which soft-starts the motor, has a dynamic brake and protects itself. The current controller (`src/gate.c`) was written for the RD-1: it changes direction with the motor running and never uses the brake. On the MD-40 that trips the drive at the first run.

Rewrite `src/gate.c` for the MD-40. **Only `src/gate.c` is graded.** The grader builds it with its own copies of `src/main.c`, `src/gate.h`, `src/rig.c`, `src/rig.h`, `prj.conf` and `CMakeLists.txt`, so don't rely on changes to those files.

Documents, in `/app/data/task/`:
- `MD-40_extract.txt`: the drive's inputs, the leaf's motion on it, its protections and the brake resistor heat.
- `SG-4_mechanics.txt`: travel, limit switches (they bounce), photo-eye, button.

## What main.c does (fixed)
- Calls `gate_tick(now_ms, &in)` once per 1 ms tick, on a single thread, and drives the MD-40 inputs from the bits it returns: EN on PB0, DIR on PB7, BRK on PB14. In a tick it switches outputs off before it switches outputs on. See `src/gate.h` for the exact contract. If a call takes longer than a tick, the missed ticks are skipped and the next call gets the current time.
- The unit runs on the bench rig: `src/rig.c` models the leaf, the MD-40 and the limit switches from the two documents, and gives `gate_tick` the switch and FAULT inputs. Your controller only sees what the real unit would see: the inputs in `struct gate_in`. The leaf's position and speed are not measured.
- Rig commands come in on the console (usart3, 115200 8N1): `BTN` is one button press, `EYE 1` the beam is broken, `EYE 0` the beam is clear. The unit prints `SG4 READY` at boot and `MD-40 FAULT` if the drive trips.
- At power-on the leaf is at rest at the closed end, DIR, EN and BRK are low.

## Requirements
Words used below:
- A **run** starts when EN rises and ends when EN falls. Its direction is DIR (1 = open).
- The leaf is **moving toward closed** while its speed toward the closed end is 2 mm/s or more, whether a run drives it or it coasts or brakes after one.
- An **activation** is a beam break (clear to broken) while the leaf moves toward closed.

1. **Button.** On a press:
   - during a run: the run ends within 50 ms;
   - after a soft shutdown (rule 5): an open run starts within 2.5 s;
   - while a run asked for earlier (by a press or rule 4) has not started yet: the press is ignored;
   - otherwise, leaf at rest at the closed end: an open run starts within 2.5 s;
   - leaf at rest at the open end: a close run starts within 2.5 s, unless the beam is broken, then the press is ignored;
   - leaf anywhere else (between the ends, or still moving after a run ended): a run opposite to the last run starts within 2.5 s; if that is a close run and the beam is broken, the press is ignored.
2. **Ends.** A run toward an end ends within 50 ms of the leaf reaching that end (the first make of the limit switch). Contact bounce must not start anything.
3. **Auto-close.** When the leaf has reached the open end and no run has started since, a close run starts at a time in [T, T + 0.5 s], where T = max(arrival at the open end + 15 s, the last time the beam went clear + 5 s). While the beam is broken it does not start. A press that starts a run takes over from it; a press that is ignored leaves it as it was.
4. **Safety.** On the first activation since the leaf last reached either end:
   - from the moment of the break, the leaf travels at most 200 mm further toward closed;
   - an open run starts within 2.0 s of the break, and runs to the open end (a press during it ends it, as in rule 1).
   - A run asked for and not started yet is dropped.
5. **Second activation.** On the second (or later) activation since the leaf last reached either end: the leaf travels at most 200 mm further toward closed, and then nothing runs until the next press (soft shutdown). A run asked for and not started is dropped. A button press does not reset the count; reaching an end does.
6. **Beam.** A close run never starts while the beam is broken. A close run asked for and not started yet is dropped when the beam breaks, and does not start later by itself. A beam break while the leaf opens or stands still does nothing else.
7. **Drive.** The MD-40 never trips (its four protections in `MD-40_extract.txt`).
8. A run starts only when a rule above asks for it, and ends only when a rule above ends it (a press, an end, an activation).

Presses and beam breaks can come at any time and in any number, also while the leaf coasts or brakes, and a test run lasts up to 60 s. The tests avoid moments where the rules would be ambiguous: no press or beam change comes within 50 ms of the leaf reaching an end or of its speed crossing 2 mm/s. Everything not stated here (state machine, filtering, how and when you brake, timing within the limits) is your engineering.

## How it is checked
The grader builds the project for nucleo_f767zi and runs it on Renode 1.17 under hidden rig scenarios (button presses and beam breaks at chosen times). It records the EN, DIR and BRK edges in Renode's virtual time, replays the leaf and the MD-40 from those edges with the rates in `MD-40_extract.txt`, and checks every rule above from the replay. Nothing the firmware prints is scored.

Six checks; a check passes only if every one of its scenarios meets every rule:

| Check | Points | Scenarios |
|---|---|---|
| Basic operation | 1 | open, close, stop and reverse by button; press at the open end with the beam broken |
| Auto-close | 1 | auto-close held off by the beam |
| Beam on the closing ramp | 1 | activations at several speeds while a close run ramps up |
| Beam while coasting | 2 | activations after a press has ended a close run, while the leaf still coasts |
| Repeated beam breaks | 2 | several activations at full closing speed within one test run |
| Second activation | 1 | soft shutdown, and the count starting again after an end |

Score = points of the checks passed, out of 8. A tripped drive fails the scenario.

Allowances (because the replay and the rig sample differently): 2 ms on the 50 ms, 2.0 s and 2.5 s limits and on the auto-close window, and 2 mm on the 200 mm limit.

The simulator only runs the firmware: it reports edges and console lines, not whether a rule was broken. Checking the rules is your job.

## Tools in the box
Build from the Zephyr workspace into the project's `build/` folder (any other build folder inside `/home/engineer/sg4` is sent with your answer):

    cd /opt/zephyrproject && west build -b nucleo_f767zi /home/engineer/sg4 -d /home/engineer/sg4/build

Run it on Renode with a rig scenario (one `<t_ms> <line>` per row, see `test/example.txt`) for a number of seconds of virtual time:

    python3 /home/engineer/sg4/test/renode_run.py /home/engineer/sg4/build/zephyr/zephyr.elf /home/engineer/sg4/test/example.txt ~/out.log 40

The log has `I <t_us> <line>` for each rig line sent, `E <t_us> <EN|DIR|BRK> <level>` for each output edge and `M <t_us> <text>` for each console line.

Fast host run (no Renode), same scenario and log format:

    make -C /home/engineer/sg4/test && /home/engineer/sg4/test/host /home/engineer/sg4/test/example.txt 40
