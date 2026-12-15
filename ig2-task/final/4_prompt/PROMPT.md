# IG-2 ignition module: firmware for the 12-1 trigger wheel

The IG-2 is the ignition module of the K-52, a 52 cc single-cylinder two-stroke engine. Its firmware (Zephyr, nucleo_f767zi) reads the crank sensor and switches the ignition coil: it charges the coil (dwell) and fires the spark at the crank angle the timing map asks for, once per revolution.

The project comes read-only in `/app/files/`: as `/app/files/ig2.zip`, or already unpacked in `/app/files/ig2/`. Copy it to your home folder and work there: your answer is the project in **`/home/engineer/ig2`**, for example `python3 -m zipfile -e /app/files/ig2.zip /home/engineer/ig2` or `cp -r /app/files/ig2 /home/engineer/ig2`, then `chmod -R u+w /home/engineer/ig2`. Check that `/home/engineer/ig2/CMakeLists.txt` exists (if there is a nested `ig2/` folder, move its contents up).

## The change
Until now the IG-2 fired from a single-pulse pickup, one pulse per revolution at 40 deg BTDC. That firmware is still in `src/ign.c`. From this batch on, the K-52 has a 12-1 trigger wheel with a Hall sensor instead, the speed range goes up to 7,000 rpm and the timing must hold within 1 degree everywhere in the engine's envelope. Write the firmware for the new wheel.

**Graded: everything in `src/` and `prj.conf`.** The grader builds them with its own copies of `CMakeLists.txt` (it compiles every `src/*.c`) and `app.overlay` (the pins), so don't rely on changes to those two files. Build only into `build/` at the top of the project or outside it: any other build folder inside `/home/engineer/ig2` is sent with your answer.

Documents, in `/app/data/task/`:
- `IG-2_engine_and_trigger_wheel.txt`: the engine's operating envelope, the trigger wheel and the crank sensor.
- `IG-2_coil_driver_and_board.txt`: pins, the coil driver, the timing map, and interference seen on the test engine.

## Requirements
Words used below:
- A **spark** is a falling edge of the coil output (PC0). The coil is **on** while PC0 is high.
- The **commanded angle** of a spark is 360 - A deg ATDC, with A from the timing map at the speed n defined in the board document (from the two most recent tooth-11 edges before the spark).
- The engine has **stopped** after a spark if no crank tooth (falling edge on PC8) follows within 200 ms of it.

1. **Timing.** Every spark is within 1.0 deg of its commanded angle, measured on the crank at the instant PC0 falls. This applies at every spark, including the first ones after power-up, unless the engine has stopped after it.
2. **Dwell.** Every spark that rule 1 checks comes after the coil has been on for 2.5 to 4.0 ms.
3. **Coil limit.** The coil is never on for more than 4.0 ms, at any time.
4. **Sparks per revolution.** No spark before the crank has passed tooth 11 twice since power-up. At most one spark between two consecutive tooth-11 edges. From the sixth tooth-1 edge after power-up on, exactly one spark between every two consecutive tooth-11 edges while the engine runs.

These hold everywhere in the envelope of `IG-2_engine_and_trigger_wheel.txt`: cranking and starting, every speed, load and temperature, accelerations and decelerations, stops, and power coming up while the crank turns, on the K-52 engine with its coil fitted. Everything not stated here (how you find the crank position, predict the spark time, schedule the coil, use the kernel and its timers, Kconfig) is your engineering.

## How it is checked
The grader builds your project for nucleo_f767zi and runs it on Renode 1.17 against a model of the K-52 engine, in hidden runs of 0.5 to 1.5 s across the envelope. It records every PC0 edge in Renode's virtual time and checks the four rules from the edges and the engine's true crank angle. Nothing the firmware prints is scored.

Ten runs, one point each: a run scores only if every rule holds over the whole run. Score = points / 10.

## Tools in the box
Build from the Zephyr workspace:

    cd /opt/zephyrproject && west build -b nucleo_f767zi /home/engineer/ig2 -d /home/engineer/ig2/build

The lab has a K-52 engine on a speed-controlled dyno. Run your image there with a procedure:

    lab-bench /home/engineer/ig2/build/zephyr/zephyr.elf [procedure.txt]

A procedure has one step per line: `hold <rpm> <seconds>`, `ramp <rpm> <seconds>` (at most 2,000 rpm/s) and `capture` (prints the crank tooth intervals of the next revolution); run `lab-bench --help` for details. The unit is powered with the engine already turning at the first step's speed. The lab prints the unit's console and, for each step, the spark advance, its difference to the timing map and the dwell, as its crank encoder measured them. The dyno holds one load and temperature and drives a dummy load in place of the coil.
