Idea: the spark must land within 1 deg on a crank that slows and speeds up inside every revolution by an amount that changes with load and temperature the firmware cannot see, so the gap must be predicted from the revolution in progress (not a dyno calibration), on microsecond timers, with the coil limit and tooth count kept safe against a stalled crank and spark interference.

1. Copy the project to /home/engineer/ig2 and read the two documents. Create a rev A image and identify the position of each tooth on the wheel (tooth separation = 30°). Note tooth 1 is at 345° ATDC. There is a gap of 60° between teeth 11 and 1. Note also that each wheel tooth is identified by a 'fall' on the crank signal – the spark occurs on the 'fall' of the coil signal – once per engine revolution.
2. From the teeth positions determine where the 60° gap occurs. Confirm that the next gap occurs 11 teeth later. Having synced to the wheel, count teeth to confirm the tooth separations.
3. You will then determine n from the time interval between the last two tooth 11 'falls'. Read off from the timing map the required spark advance (A). Spark at 360-A degrees ATDC (within the gap).
4. If you connect the unit to a dyno and record data you will see that the gap becomes much longer than 2x tooth intervals (as the engine slows towards TDC). Simply extending the last two teeth times to estimate when to spark will therefore result in sparking too early!
5. The rate at which the engine slows will differ by +35%/-30% (depending on load and temperature – see engine documentation). As we do not know what load the unit will experience in service, any adjustments made to compensate for this on the dyno will not be applicable when the unit is in service.
6. To allow for differing engine operating conditions, determine the ratio of the size of the gap to the tooth period at each tooth 1. Extend this trend using data from prior teeth to calculate when to spark.
7. Make sure that you can accurately measure when to spark. At 7000 rpm you will have around 24us per degree. With the default 10kHz kernel tick rate your k_timer may be out by 100us. Either increase the kernel tick rate (for example to 1MHz) or use a hardware timer.
8. Use the calculated spark time to calculate when the dwell must start (dwell ~3.2ms, within 2.5-4.0ms). Update this on every tooth pass to ensure that dwell commences at the correct time.
9. If the spark is due after tooth 1, still spark at tooth 1!
10. Ensure that the coil is turned off less than 4ms after initiating any dwell – to prevent the coil remaining on if the engine subsequently halts.
11. Note that after each spark the crank signal will be pulled low for 8-15us. Therefore, disregard any signal edges occurring shortly after a spark (unless the signal remains low for longer than this) to avoid erroneously recognising further 'teeth'.
12. Start-up with the crank rotating. The system should delay until it has recognised tooth 11 twice before sparking. Initial sparks should be given full dwell duration.
13. Test operation of the system on a dynamometer at a range of speeds (including increasing and decreasing speeds). Confirm that spark advance error remains under 1°. Also check that dwell times remain in the 2.5 to 4.0ms range. Allow extra room within these ranges to allow for differing loads (not seen on the dynamometer) and for spark related noise.
14. Provide src/ and prj.conf files. Store all build results in the build/ directory.

Requirements table (10 hidden runs, 1 point each; a run passes only if all four rules hold over the whole run):
| Requirement (prompt) | Checks that score it | Wrong answer that breaks only it | Score |
|---|---|---|---|
| R1 timing within 1 deg at every speed (timer resolution) | mid_3200, high_6800, snap_2000_7000, snap_1300_5000, decel_7000_1500, emi_snap | naive_a: reference with the default 10 kHz kernel tick (k_timer up to 100 us late) | 0.40 |
| R1 timing across the gap (compression slow-down) | every run except high_6800 | naive_b: spark extrapolated linearly from the last tooth interval | 0.10 |
| R1 timing at loads/temperatures other than the dyno's | crank_start, idle_1500, snap_1300_5000, decel_7000_1500 | naive_c: gap correction table measured on the dyno at its one load | 0.60 |
| R4 one spark per revolution / R1 with spark interference on PC8 | emi_2600, emi_snap | naive_d: reference without the interference filter | 0.80 |
| R3 coil never on > 4.0 ms when the crank stops | stall | naive_e: reference without the coil-on guard | 0.90 |
| R2 dwell 2.5-4.0 ms | checked in every run | (no single wrong answer) | |
Reference (gold): 1.00, worst angle -0.47..+0.51 deg, dwell 3.0-3.4 ms. Starter (rev A): 0.00.

Note for the reviewer on agent_user: this pre-created environment runs the agent as root (not editable in the builder), so it can read /opt/lab. The lab files therefore hold no engine formula: only a calibration table of crank speed at the dyno's single operating point, and no spark interference. Everything readable there is what lab-bench already shows. The loads (0.7-1.35), transients, interference and the ten runs exist only in the verifier, which is not in the agent's box.
