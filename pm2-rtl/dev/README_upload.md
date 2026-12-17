# PM-2 rev B (RTL): kaunsi file kis screen par jaayegi

Ye task **"RTL design changes (Verilog)"** brief ke liye hai (grader box: "RTL: Icarus Verilog + Verilator").
Har folder ek builder screen ke liye hai.

## Pehle purana draft saaf karo
Draft ab tak Zephyr wali PM-2 files rakhta hai. Unhe hatao:
1. **3 Environment → Files:** `pm2.zip`, purane `PM-2_*.txt` aur `lab/` ki saari files (`run`, `pm2_lab_plant.py`, `pm2_lab_renode.py`) **Remove** karo.
2. **5.4 Scored steps → verifier/:** humari Zephyr wali 12 files (`grade.py`, `pm2_judge.py`, `pm2_plant.py`, `pm2_renode.py`, `pm2_scen.py`, `pristine_*` ki 6 files, aur Zephyr wala `report.py`) **Remove** karo.
3. **5.3:** purane `naive_a`…`naive_e` slots mein nayi files daalni hain (neeche dekho).

## Upload
| Folder | Builder screen | Kya karna hai |
|---|---|---|
| `3_environment/` (5 files) | 3 Environment → Files | **Upload files**, paanchon ek saath: `design.v`, `tb_smoke.v`, `Makefile`, `PM-2_supply_and_zero_cross.txt`, `PM-2_triac_gate_and_load.txt`. Ye sab `/app/data` mein jaayengi. Upload ke baad list mein sirf yahi 5 files honi chahiye. |
| `4_prompt/` | 4 Prompt | Title: `TITLE.txt` wali line. 4.2 Context mein `CONTEXT.md`. 4.3 Prompt mein `PROMPT.md` (upload karo ya poora copy-paste). |
| `5.1_your_steps/` | 5.1 Your steps | `steps.md` kholo, poora copy karke box mein paste karo. "One step a line" wala hint ignore karo, brief yahi note maangta hai. |
| `5.2_correct_answer/` | 5.2 Correct answer | **Upload a file** `gold.py`. Answer path `/app/data/design.v` hi rahega. |
| `5.3_common_mistakes/` (17) | 5.3 Common mistakes | Slot `naive_a` ← `naive_a.py`, phir **Add another common mistake**, slot `naive_b` ← `naive_b.py`, … `naive_q` tak. Letter match hona chahiye. |
| `5.4_verifier/` (4) | 5.4 Scored steps → verifier/ | **Add a file**: `rtl.json`, `tb_hidden.sv`, `alt_b.py`, `alt_c.py`. Builder ka apna `Dockerfile` aur `report.py` jaisa hai waisa rehne do. |
| `5.4_template_restore/` | Sirf agar zarurat ho | Agar `report.py` ya `Dockerfile` verifier/ se hat gaya hai, to yahan se wapas daalo. Ye template wala `report.py` hai, bina badla (sha256 `b12b83bc04f0796e…`). Dockerfile, builder ka RTL template hai. |
| `local_only/` | Upload mat karo | Local grading ke liye: `report.py` aur `grade.sh`. |

## Verify mein kya dikhna chahiye
- correct answer (gold): **1.00**
- `naive_a` 0.25, `naive_b` 0.00, `naive_g` 0.25, `naive_h` 0.25
- `naive_i` aur `naive_l` 0.00 (must check fail)
- `naive_d` 0.667, `naive_f` 0.667, `naive_e` 0.75
- `naive_c`, `naive_j`, `naive_k`, `naive_m`, `naive_n`, `naive_o`, `naive_p`, `naive_q`: 0.917 each
- Checks: `reset_async`, `no_cmd_quiet` (must), 9 `t_*` checks, `one_per_half`, `gate_drive`, `absent_quiet`.

Ek poora grade 2 CPU par lagbhag 1–1.5 minute leta hai (timeout 15 min, badalna nahi hai).

**7 Run** tum khud dabaoge, PROMPT.md aur steps.md padhne ke baad.
