# IG-2 task: DOP builder mein kya kahan daalna hai

Brief: Firmware on simulated boards: Zephyr RTOS on Renode. Box settings mat badlo. Naya task banao.

| Builder step | Kya karna hai | File |
|---|---|---|
| 3.1 Title | `IG-2 ignition module: firmware for the 12-1 trigger wheel` | |
| 3.2 Context | khaali chhod do | |
| 3.3 Prompt | "Upload a file" se daalo (ya poora text paste karo) | `4_prompt/PROMPT.md` |
| 4 Files | `files` mein `ig2.zip` daalo: ye `/app/files/ig2/` mein khulti hai. Hook nahi chahiye. | `3_files/ig2.zip` |
| 4 Files | `task` folder mein dono docs daalo: ye `/app/data/task/` mein aate hain | `3_files/IG-2_engine_and_trigger_wheel.txt`, `3_files/IG-2_coil_driver_and_board.txt` |
| 4 Files | `task` ke andar `lab` naam ka folder banao aur teeno files daalo: ye hidden bench hai, model inhe padh nahi sakta | `3_files/lab/run`, `3_files/lab/ig2_engine.py`, `3_files/lab/ig2_renode.py` |
| 5.1 Your steps | paste karo | `5.1_steps/steps.md` |
| 5.2 Correct answer | upload karo; answer path: `/home/engineer/ig2/` | `5.2_correct_answer/gold.py` |
| 5.3 Common mistakes | paanchon upload karo | `5.3_common_mistakes/naive_a.py` … `naive_e.py` |
| 5.4 Verifier | is folder ki **saari 9 files** flat upload karo, bina kisi folder ke | `5.4_verifier/*` |
| 6 Verify | dabao; result SOUND aana chahiye | |
| 7 Run | sirf tum dabaoge | |

Agar builder `lab/run` ka executable bit hata de aur lab-bench na chale, mujhe batao. `run` ek Python script hai, aur uski pehli line `#!/usr/bin/env python3` hai.

## Lab files (root agent)
Box mein model `root` ban kar chalta hai, isliye wo `/opt/lab` padh sakta hai. Isliye lab ki files mein engine ka koi formula nahi hai, sirf dyno ke ek operating point ki calibration table hai (speed aur crank angle ke hisaab se crank ki speed). Load ka koi term nahi, spark noise ka koi code nahi. Hidden runs, load ki range aur noise ke exact numbers sirf grader (`verifier/`) mein hain, jo model ke box mein aate hi nahi. Support se `agent_user` ko `engineer` karwana phir bhi achha rahega.

## Grader kit README ke baare mein
- `report.py` kit wali file hi hai, bina kisi badlaav ke. Ise kit se dobara copy karke bhi upload kar sakte ho.
- README answer ke liye `/app/<project>/` kehta hai, par is box mein model `/app` mein likh nahi sakta (SG-4 mein yahi hua tha). Isliye Correct answer screen par `/home/engineer/ig2/` hi likhna. Grader answer ko `/app` mein bhi dhoondhta hai, toh koi bhi path chalega.
- `report.py` har note ke sirf pehle 600 characters rakhta hai. grade.py ke notes ab isi limit ke andar likhe jaate hain, aur har run ka time note ke end mein rehta hai.

## Expected scores
Ye scores is machine par asli grader se measure kiye: `report.py` → `grade.py`, Zephyr 4.4.2, Renode 1.17.

| Answer | Score | Kaunse hidden runs fail |
|---|---|---|
| gold | 1.00 | koi nahi |
| naive_a (10 kHz kernel tick) | 0.40 | mid_3200, high_6800, snap_2000_7000, snap_1300_5000, decel_7000_1500, emi_snap |
| naive_b (linear extrapolation) | 0.10 | high_6800 ke alawa sab |
| naive_c (dyno par calibrate kiya table) | 0.60 | crank_start, idle_1500, snap_1300_5000, decel_7000_1500 |
| naive_d (spark EMI filter nahi) | 0.80 | emi_2600, emi_snap |
| naive_e (coil guard nahi) | 0.90 | stall |
| starter (zip jaisa ka taisa) | 0.00 | sab |
| empty (koi answer nahi) | 0.00 | `no_answer_file` |

## Time
- Ek grade akele: ~55 s.
- 6 grades ek saath, 2 CPU par (DOP jaisa): har grade ~285 s. Limit 840 s hai.
- grade.py 760 s ke baad naye runs shuru nahi karta, aur result hamesha likh deta hai.

## SG-4 se seekhi baatein (sab yahan lagayi hain)
- Plant model (`ig2_engine.py`) sirf hidden lab aur grader mein hai, project mein nahi. Model use padh nahi sakta.
- Load aur temperature ka asar docs mein sirf shabdon mein hai ("35 % zyada / 30 % kam"). Dyno sirf load 1.0 par chalta hai. Isliye dyno par calibrate kiya hua jawab (naive_c) fail hota hai.
- Prompt mein check ke naam nahi hain; sirf rules aur "10 hidden runs" likha hai.
- Renode board ko bina SVD ke load karta hai, kyunki internet nahi hai aur download ka timeout ~100 s leta.
- Ek waqt mein ek hi Renode chalta hai, quantum 10 ms. Load mein bhi coil edges ka time bilkul same aata hai.
- Har error check ke note mein likha jaata hai: answer nahi mila, build fail, Renode, timeout. Note mein har run ka wall time bhi likha hota hai.
- Answer `/home/engineer/ig2` mein aata hai. Agar wahan na mile, grader `/home` aur `/app` mein bhi dhoondhta hai.

Verify mein kuch bhi fail ho, toh poora log ya screenshot bhejo.
