# PM-2 phase controller: firmware for motor tools

The PM-2 is a triac phase-angle controller. Its firmware (Zephyr, nucleo_f767zi) watches the mains through a zero-cross detector and fires the triac once in every half-cycle of the line, at the phase angle the tool's speed board asks for: the later in the half-cycle it fires, the less power reaches the load.

The project comes read-only in `/app/files/`: as `/app/files/pm2.zip`, or already unpacked in `/app/files/pm2/`. Copy it to your home folder and work there: your answer is the project in **`/home/engineer/pm2`**, for example `python3 -m zipfile -e /app/files/pm2.zip /home/engineer/pm2` or `cp -r /app/files/pm2 /home/engineer/pm2`, then `chmod -R u+w /home/engineer/pm2`. Check that `/home/engineer/pm2/CMakeLists.txt` exists (if there is a nested `pm2/` folder, move its contents up).

## The change
Until now the PM-2 has driven heaters on the 230 V / 50 Hz grid. That firmware is still in `src/pm.c`: it fires a fixed time after the rising edge of the zero-cross line. From the next batch on, the PM-2 goes into a range of universal-motor tools sold for workshops, including sites that run on generator sets and switch to a standby generator. Write the firmware for the new range.

**Graded: everything in `src/` and `prj.conf`.** The grader builds them with its own copies of `CMakeLists.txt` (it compiles every `src/*.c`), `app.overlay` (the pins), `src/main.c` and `src/pm.h`, and it adds `CONFIG_SERIAL=y` and `CONFIG_UART_INTERRUPT_DRIVEN=y` to your `prj.conf`. So keep `pm_start()` and `pm_set_angle()` as `pm.h` declares them, and don't rely on changes to those four files. `main.c` reads the angle commands from the console and calls `pm_set_angle()` from its thread. Build only into `build/` at the top of the project or outside it: any other build folder inside `/home/engineer/pm2` is sent with your answer.

Documents, in `/app/data/task/`:
- `PM-2_supply_and_zero_cross.txt`: the supply envelope, the zero-cross detector and the interference seen on site.
- `PM-2_triac_gate_and_load.txt`: pins, the triac, its gate supply, the loads and the triac voltage sense.

## Requirements
Words used below:
- A **zero** is an instant at which the line voltage crosses zero. A **half-cycle** runs from one zero to the next.
- A **turn-on** is an instant at which the triac starts to conduct.
- The **angle** is set on the console with a line `A <deg>`, a whole number of degrees from 20 to 160. The angle of a half-cycle is the last one whose command line ended at least 2 ms before the half-cycle's zero (for a command line that ended less than 2 ms before it, either the old or the new angle). Before the first command the unit does not fire.
- The **commanded instant** of a half-cycle that starts at zero z is z + angle/180 x (z - z'), where z' is the zero before z. If the supply was interrupted between z' and z, the length of the half-cycle itself is used instead of z - z'.
- The supply is **absent** while it is interrupted.

1. **Timing.** Every turn-on is within 40 us of the commanded instant of its half-cycle. If the triac is still conducting at the commanded instant, the turn-on must instead come 0 to 80 us after it stops conducting.
2. **One turn-on per half-cycle.** At most one turn-on in every half-cycle. Exactly one in every half-cycle that starts at the sixth zero after power-up or later, and at the sixth zero after the supply came back or later, as long as the supply is present for the whole half-cycle and an angle has been set.
3. **Gate drive.** Every gate pulse (PC0 high) lasts at least 30 us. The gate is on for at most 300 us in total in any half-cycle.
4. **Interruptions.** No gate pulse starts once the supply has been absent for more than 3 ms.

These hold everywhere in the envelope of the two documents: every supply voltage and frequency, frequency changes, interruptions, every unit's zero-cross detector, heaters and motor tools at every load, on site and on the lab rig, and power coming up at any point of the line's cycle. Everything not stated here (how you find the zeros, schedule the gate, use the kernel and its timers, Kconfig) is your engineering.

## How it is checked
The grader builds your project for nucleo_f767zi and runs it on Renode 1.17 against a model of the supply, the zero-cross detector, the triac and the load, in hidden runs of 0.5 to 0.75 s across the envelope, each with its own unit, supply and load. It sends angle commands on the console, records every PC0 edge and every triac turn-on in Renode's virtual time, and checks the four rules against the true line voltage. Nothing the firmware prints is scored.

Ten runs, one point each: a run scores only if every rule holds over the whole run. Score = points / 10.

## Tools in the box
Build from the Zephyr workspace:

    cd /opt/zephyrproject && west build -b nucleo_f767zi /home/engineer/pm2 -d /home/engineer/pm2/build

The lab has a rig with a PM-2 on a stiff 230 V / 50 Hz supply behind a contactor and a 2 kW heater as the load. Run your image there with a procedure:

    lab-bench /home/engineer/pm2/build/zephyr/zephyr.elf [procedure.txt]

A procedure has one step per line: `angle <deg>`, `run <ms>`, `drop <ms>` (opens the contactor) and `scope` (records PC8 and the line voltage's zeros over the next 40 ms); run `lab-bench --help` for details. The lab prints the unit's console and, for each step, the turn-ons, the half-cycles without one, the timing of each turn-on against the commanded instant, the gate pulses, and the most gate-on time in a half-cycle, as the rig's instruments measured them.
