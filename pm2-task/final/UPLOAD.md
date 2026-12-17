# PM-2 task: DOP builder mein kya kahan daalna hai

Brief: Firmware on simulated boards: Zephyr RTOS on Renode. Box settings mat badlo. **Naya task banao** (IG-2 wala mat chhedo).

| Builder step | Kya karna hai | File |
|---|---|---|
| 3.1 Title | `PM-2 phase controller: firmware for motor tools` | |
| 3.2 Context | neeche wala text paste karo | |
| 3.3 Prompt | "Upload a file" se daalo (ya poora text paste karo) | `4_prompt/PROMPT.md` |
| 4 Files | `files` mein `pm2.zip` daalo. Hook nahi chahiye. | `3_files/pm2.zip` |
| 4 Files | `task` folder mein dono docs daalo: ye `/app/data/task/` mein aate hain | `3_files/PM-2_supply_and_zero_cross.txt`, `3_files/PM-2_triac_gate_and_load.txt` |
| 4 Files | `task` ke andar `lab` naam ka folder banao aur teeno files daalo (hidden bench) | `3_files/lab/run`, `3_files/lab/pm2_lab_plant.py`, `3_files/lab/pm2_lab_renode.py` |
| 5.1 Your steps | paste karo | `5.1_steps/steps.md` |
| 5.2 Correct answer | upload karo; answer path: `/home/engineer/pm2/` | `5.2_correct_answer/gold.py` |
| 5.3 Common mistakes | paanchon upload karo | `5.3_common_mistakes/naive_a.py` … `naive_e.py` |
| 5.4 Verifier | is folder ki **saari 12 files** flat upload karo, bina kisi folder ke | `5.4_verifier/*` |
| 6 Verify | dabao; result SOUND aana chahiye | |
| 7 Run | sirf tum dabaoge | |

## 3.2 Context (copy-paste)
```
You will be working on the firmware of the PM-2, a triac phase-angle controller. You have the firmware (rev A, written for heaters), the supply and zero-cross document, the triac/gate/load document, and a lab rig (lab-bench) with a heater load.

10:05 - Sales confirm the PM-2 goes into the new universal-motor tool range (polishers, mixers, routers), sold to workshops
10:12 - Several of those workshops run on generator sets and switch to a standby generator: frequency drifts, and the supply drops out for up to 200 ms
10:20 - Every turn-on must be within 40 us of its commanded angle, measured from the true voltage zero, on every unit
10:26 - The lab rig has a stiff 230 V / 50 Hz supply and a 2 kW heater only; no motor, no generator
10:31 - Note the interference seen on two customer sites (supply document) and the gate-supply limit (triac document)
10:40 - Write the firmware for the motor range; it will be tested against the full supply and load envelope before release.
```

## Lab files (root agent)
Box mein model `root` ban kar chalta hai, isliye wo `/opt/lab` padh sakta hai. Isliye lab ki files mein sirf rig ka model hai: heater load (bina motor lag ke), stiff supply (bina site glitch ke), aur contactor jo supply ko same phase par wapas laata hai. Motor ka current model, site glitch, phase jump aur dusre units ke thresholds sirf grader (`verifier/`) mein hain, jo model ke box mein aata hi nahi.

## Expected scores
Ye scores is machine par asli grader se measure kiye: `report.py` → `grade.py`, Zephyr 4.4.2, Renode 1.17. 8 grades ek saath chalaye, 2 CPU par.

| Answer | Score | Kaunse hidden runs fail |
|---|---|---|
| gold | 1.00 (do baar, same notes) | koi nahi |
| naive_a (latest pulse ka centre = zero) | 0.40 | heater_207_50, heater_253_60, generator_drift, transfer_heater, transfer_motor, combined_60 |
| naive_b (heater jaisa ek pulse, motor lag ignore) | 0.50 | motor_full, motor_steps, motor_60, transfer_motor, combined_60 |
| naive_c (triac on hone tak har 150 us par gate repeat) | 0.70 | motor_full, motor_steps, motor_60 |
| naive_d (supply interruption handle nahi) | 0.70 | transfer_heater, transfer_motor, combined_60 |
| naive_e (PC8 par filter nahi) | 0.80 | heater_253_60, site_high_power |
| starter (zip jaisa ka taisa) | 0.00 | sab |
| empty (koi answer nahi) | 0.00 | `no_answer_file` |

## Time
- Ek grade akele: ~55 s (build ~16 s + 10 runs × ~4 s).
- 8 grades ek saath, 2 CPU par: har grade ~385 s. Limit 840 s hai.
- grade.py 760 s ke baad naye runs shuru nahi karta, aur result hamesha likh deta hai.

## IG-2 aur SG-4 se seekhi baatein (sab yahan lagayi hain)
- Plant ka asli model (motor lag, site glitch, phase jump, unit-to-unit thresholds) sirf grader mein hai. Lab rig mein ye cheezein dikhti hi nahi, isliye rig par tune kiya hua jawab fail hota hai.
- Asymmetry ka number kisi doc mein nahi hai. Sirf circuit aur threshold ki range di hai, correction engineer ko khud nikaalna hai.
- Ek rule (gate par 300 us per half-cycle) "gate ko on rakho jab tak triac fire na ho" wala aasaan raasta band karta hai.
- Prompt mein check ke naam nahi hain.
- Renode board ko bina SVD ke load karta hai, aur ek waqt mein ek hi Renode chalta hai.
- Har error check ke note mein likha jaata hai.

Verify mein kuch bhi fail ho, toh poora log ya screenshot bhejo.
