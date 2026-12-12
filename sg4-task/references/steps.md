# SG-4 on the MD-40: author's note (the model never sees this)

## Idea
On a drive with a dynamic brake and a brake resistor that heats up, the safe-looking stop (full brake to rest on every photo-eye activation) trips the drive when activations repeat, and an activation can also come while the leaf still coasts after a press has stopped it; the engineer has to keep a model of the leaf's speed from the outputs and brake only down to the highest speed from which a coast still meets the 200 mm and 2.0 s limits, so the heat budget lasts for any number of activations.

## Numbers behind it (all in the handouts)
- Coast from 250 mm/s: 225 mm and 1.8 s, so a pure coast breaks the 200 mm limit (and 1.8 s + 0.2 s DIR set-up meets 2.0 s with no margin). Braking is needed near full speed.
- A full brake from 250 mm/s adds 1.00 heat; the trip is above 1.50 and the resistor sheds 0.02/s. Two full brakes less than 25 s apart trip the drive.
- Brake from 250 to ~222 mm/s (46 ms), then coast: ~0.21 heat per activation, ~188 mm, open run after ~1.85 s. Seven such activations back to back fit in the 1.50 budget (a full brake allows one), and gold did not trip in 300 random 60 s press and beam sequences.
- The leaf's speed is not measured: it follows from the outputs and the rates in the extract (soft start, coast, brake). The same model tells when the motor is below 2 mm/s (DIR may change) and how far a coast still runs.

## Requirements table
| Requirement (PROMPT.md) | Check that scores it | Points | Wrong answer that breaks only it | Its score |
|---|---|---|---|---|
| R1 button, R2 ends with bounce, R7 DIR set-up and stopped-before-DIR | basic_operation (g_basic1, g_basic2) | 1 | starter (RD-1 code: DIR and EN together) breaks this and everything | 0.00 |
| R3 auto-close, beam hold-off | auto_close (g_auto) | 1 | (starter) | 0.00 |
| R4 200 mm / 2.0 s at ramp speeds 82, 200, 241 mm/s | beam_on_closing_ramp (d_ramp1-3) | 1 | naive_c: never brakes, coasts | 0.375 (also fails the two below) |
| R4 activation while coasting after a press-stop | beam_while_coasting (d_coast1, d_coast2) | 2 | naive_b: watches the beam only while EN is high | 0.75 |
| R7 brake resistor heat over repeated activations | repeated_beam_breaks (d_heat) | 2 | naive_a: full brake to rest on every activation | 0.75 |
| R5 soft shutdown, count reset only at an end | second_activation (d_count1, d_count2) | 1 | gold with the count also reset by a press (author test only) | 0.875 |

Scores measured with the real grader (report.py + grade.py, Renode 1.17, nucleo_f767zi): gold 1.00, naive_a 0.75 (fails repeated_beam_breaks only), naive_b 0.75 (fails beam_while_coasting only), naive_c 0.375 (fails beam_on_closing_ramp, beam_while_coasting, repeated_beam_breaks), starter 0.00. One full grade takes about 2.2 minutes.

## Scenarios (hidden, `scen_*.txt`, `<t_ms> <line>`)
- g_basic1: open; close; stop at cruise; reopen; stop on the ramp; reverse to close while still coasting.
- g_basic2: press at the open end with the beam broken (ignored), then a close by press.
- g_auto: auto-close held off by beam breaks around the 15 s point.
- d_ramp1-3: activations during the closing ramp at about 82, 200 and 241 mm/s.
- d_coast1: activation 50 ms after a press ended a close run at full speed (still ~243 mm/s: needs the brake).
- d_coast2: activation 1.0 s after the press (~111 mm/s, coasting: no brake needed, but the reversal is required).
- d_heat: three full-speed activations about 9.5 s apart.
- d_count1: two activations in one close, soft shutdown, press opens. d_count2: the count starts again after the open end.

## How the grader decides
`sg4check.py` replays the leaf and the MD-40 from the EN/DIR/BRK edges with the extract's rates (0.1 ms steps) and checks every rule from that replay and the rig lines sent; it never reads the firmware's state or its console. Other designs (different margins, braking to rest at low speed, stopping by brake on a press, other state machines) pass as long as the edges meet the rules. A fuzz run of 300 random press/beam sequences on the host harness gave gold 299 passes; the one failure was a press in the same millisecond as the open-end arrival, which the prompt now excludes from the tests.
